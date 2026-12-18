# ---
def levels(image, fmt, *, single=False, face=0):
    floor = 1 if fmt == FMT_RGBA8 else 4
    level = 0
    while True:
        yield record(image, fmt, level, face)
        if single or max(image.size) <= floor:
            return
        image = image.resize(tuple(max(1, n // 2) for n in image.size), Image.Resampling.BOX)
        level += 1
