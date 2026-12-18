def _blocks(pixels):
    """BC7 mode 6, with two full RGBA endpoints and four-bit interpolation."""
    height, width, _ = pixels.shape
    padded = np.pad(pixels, ((0, -height % 4), (0, -width % 4), (0, 0)), mode="edge")
    pixels = padded.reshape(padded.shape[0] // 4, 4, -1, 4, 4).transpose(0, 2, 1, 3, 4).reshape(-1, 16, 4)
    pixels = pixels.astype(np.int32)
    rows = np.arange(len(pixels))
    def farthest(point):
        return pixels[rows, np.square(pixels - point[:, None]).sum(axis=2).argmax(axis=1)]
    low = farthest(pixels.mean(axis=1).astype(np.int32))
    high = farthest(low)
    def quantize(endpoint):
        # One shared p-bit per endpoint. Pick whichever parity least changes RGBA.
        def choose(parity):
            return np.clip(np.rint((endpoint - parity) * .5).astype(np.int32), 0, 127) * 2 + parity
        even, odd = choose(0), choose(1)
        use_odd = np.square(odd - endpoint).sum(axis=1) < np.square(even - endpoint).sum(axis=1)
        return np.where(use_odd[:, None], odd, even)
    low, high = quantize(low), quantize(high)
    delta = high - low
    length2 = np.maximum(1, np.square(delta).sum(axis=1))
    weights = np.clip(((pixels - low[:, None]) * delta[:, None]).sum(axis=2) / length2[:, None], 0, 1)
    # Fixed interpolation weights from the BC7 format. The anchor omits its high index bit.
    midpoints = (np.array([0, 4, 9, 13, 17, 21, 26, 30, 34, 38, 43, 47, 51, 55, 60, 64]) / 64)
    indices = np.searchsorted((midpoints[:-1] + midpoints[1:]) * .5, weights)
    swap = indices[:, 0] >= 8
    low, high = np.where(swap[:, None], high, low), np.where(swap[:, None], low, high)
    indices[swap] = 15 - indices[swap]
    packed = np.zeros((len(pixels), 16), dtype=np.uint8)
    bit = 0
    def put(value, count):
        nonlocal bit
        offset = bit % 8
        packed[:, bit // 8] |= np.asarray(value << offset, dtype=np.uint32).astype(np.uint8)
        if offset + count > 8:
            packed[:, bit // 8 + 1] |= np.asarray(value >> (8 - offset), dtype=np.uint8)
        bit += count
    put(64, 7)
    for channel in range(4):
        put(low[:, channel] >> 1, 7)
        put(high[:, channel] >> 1, 7)
    put(low[:, 0] & 1, 1)
    put(high[:, 0] & 1, 1)
    for texel in range(16):
        put(indices[:, texel], 3 if texel == 0 else 4)
    return packed.tobytes()
