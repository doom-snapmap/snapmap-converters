# Partition the image into 4 x 4 blocks, then choose endpoints and per-pixel palette indices.
def _encode_mip_numpy(pixels, width: int, height: int, image_format: int) -> bytes:
    arr = np.asarray(pixels, dtype=np.uint8).reshape(height, width, 4)
    if image_format == FMT_RGBA8:
        return arr.tobytes()

    bw = max(1, (width + 3) // 4)
    bh = max(1, (height + 3) // 4)
    pw = bw * 4
    ph = bh * 4
    if pw != width or ph != height:
        ys = np.minimum(np.arange(ph), height - 1)
        xs = np.minimum(np.arange(pw), width - 1)
        arr = arr[ys[:, None], xs[None, :]]
    # Flatten each 4 x 4 patch into sixteen RGBA pixels.
    blocks = arr.reshape(bh, 4, bw, 4, 4).transpose(0, 2, 1, 3, 4).reshape(bh * bw, 16, 4)
    n = blocks.shape[0]

    # Approximate the color range with the lightest and darkest pixels in each block.
    rgb = blocks[:, :, :3].astype(np.int32)
    lum = rgb[:, :, 0] * 299 + rgb[:, :, 1] * 587 + rgb[:, :, 2] * 114
    low_idx = np.argmin(lum, axis=1)
    high_idx = np.argmax(lum, axis=1)
    idx_n = np.arange(n)
    low_rgb = blocks[idx_n, low_idx, :3].astype(np.uint16)
    high_rgb = blocks[idx_n, high_idx, :3].astype(np.uint16)

    c0 = ((high_rgb[:, 0] >> 3) << 11) | ((high_rgb[:, 1] >> 2) << 5) | (high_rgb[:, 2] >> 3)
    c1 = ((low_rgb[:, 0] >> 3) << 11) | ((low_rgb[:, 1] >> 2) << 5) | (low_rgb[:, 2] >> 3)
    swap = c0 < c1
    c0_new = np.where(swap, c1, c0)
    c1_new = np.where(swap, c0, c1)
    c0, c1 = c0_new, c1_new

    def unpack565(c: np.ndarray) -> np.ndarray:
        r = ((c >> 11) & 31).astype(np.int32)
        g = ((c >> 5) & 63).astype(np.int32)
        b = (c & 31).astype(np.int32)
        return np.stack(((r << 3) | (r >> 2), (g << 2) | (g >> 4), (b << 3) | (b >> 2)), axis=-1)

    p0 = unpack565(c0)
    p1 = unpack565(c1)
    p2 = (2 * p0 + p1) // 3
    p3 = (p0 + 2 * p1) // 3
    # BC1 has two endpoints and two interpolated colors per block.
    pal = np.stack((p0, p1, p2, p3), axis=1)
    # Select the nearest palette entry for each pixel.
    diff = rgb[:, :, None, :] - pal[:, None, :, :]
    dists = np.sum(diff * diff, axis=-1)
    best = np.argmin(dists, axis=-1).astype(np.uint32)
    same = (c0 == c1)
    shifts = (2 * np.arange(16, dtype=np.uint32))[None, :]
    packed = np.bitwise_or.reduce(best << shifts, axis=1)
    packed = np.where(same, np.uint32(0), packed)

    bc1 = np.empty((n, 8), dtype=np.uint8)
    bc1[:, 0] = c0 & 0xFF
    bc1[:, 1] = (c0 >> 8) & 0xFF
    bc1[:, 2] = c1 & 0xFF
    bc1[:, 3] = (c1 >> 8) & 0xFF
    bc1[:, 4] = packed & 0xFF
    bc1[:, 5] = (packed >> 8) & 0xFF
    bc1[:, 6] = (packed >> 16) & 0xFF
    bc1[:, 7] = (packed >> 24) & 0xFF

    if image_format == FMT_BC1:
        return bc1.tobytes()

    if image_format == FMT_BC3:
        # BC3 stores the alpha endpoints and sixteen 3-bit indices ahead of the color block.
        alphas = blocks[:, :, 3].astype(np.int32)
        a0 = np.max(alphas, axis=1)
        a1 = np.min(alphas, axis=1)
        a_pal = np.stack(
            [a0, a1] + [((7 - k) * a0 + k * a1) // 7 for k in range(1, 7)],
            axis=1,
        )  # (N, 8)
        a_best = np.argmin(np.abs(alphas[:, :, None] - a_pal[:, None, :]), axis=-1).astype(np.uint64)
        a_shifts = (3 * np.arange(16, dtype=np.uint64))[None, :]
        a_bits = np.bitwise_or.reduce(a_best << a_shifts, axis=1)
        a_bits = np.where(a0 == a1, np.uint64(0), a_bits)

        out = np.empty((n, 16), dtype=np.uint8)
        out[:, 0] = a0.astype(np.uint8)
        out[:, 1] = a1.astype(np.uint8)
        for byte_idx in range(6):
            out[:, 2 + byte_idx] = ((a_bits >> np.uint64(8 * byte_idx)) & np.uint64(0xFF)).astype(np.uint8)
        out[:, 8:16] = bc1
        return out.tobytes()

    raise BimageError("no encoder for format %d" % image_format)
