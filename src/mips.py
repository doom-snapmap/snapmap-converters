# ---
def record(image, fmt, level, face=0):
    # Limit temporary block arrays to 64 rows. Pad the final stripe at the edges.
    if fmt == FMT_RGBA8:
        data = image.tobytes()
    else:
        blocks = []
        for y in range(0, image.height, 64):
            stripe = image.crop((0, y, image.width, min(y + 64, image.height)))
            blocks.append(_encode_mip_numpy(np.asarray(stripe), stripe.width, stripe.height, fmt))
        data = b"".join(blocks)
    return BimageMip(level, face, *image.size, data)
