def cook(image):
    """Match the stock atlas image's BC7 format, filter and mip floor."""
    image = image.convert("RGBA")
    if min(image.size) < 4:
        raise ValueError("Decal atlas images require dimensions of at least four texels")
    result = Bimage(width=image.width, height=image.height,
                           fmt_block=bytes((FMT_BC7, 0, 0, 0, 5, 0, 0, 0, 0, 0)))
    while min(image.size) >= 4:
        pixels = np.asarray(image)
        # Compress rows in stripes to cap working memory for high-resolution source textures.
        compressed = b"".join(_blocks(pixels[y:y + 64]) for y in range(0, image.height, 64))
        result.mips.append(BimageMip(len(result.mips), 0, *image.size, compressed))
        image = image.resize(tuple(max(1, d // 2) for d in image.size), Image.Resampling.BOX)
    return serialize(result)
