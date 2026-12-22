# ---
def cook_cube(source, name, sky):
    if not source.is_dir():
        raise ValueError("Pass a folder containing six named faces")
    faces = []
    side = None
    for i, key in enumerate(CUBE_FACES):
        # Use axis names so alphabetical file order cannot swap opposite faces.
        paths = [p for p in source.iterdir() if p.is_file() and p.stem.lower() == key]
        if len(paths) != 1:
            raise ValueError(f"Expected exactly one {key} image, found {len(paths)}")
        face = rgba(paths[0])
        side = side or face.width
        if side < 4 or side & (side - 1) or face.size != (side, side):
            raise ValueError(f"{key} is {face.size}. Use identical power-of-two squares at least 4 pixels wide.")
        faces.append(list(levels(face, FMT_BC3, face=i)))
    # Transpose the six mip chains into six face records per level.
    cube = Bimage(texture_type=TEXTURE_TYPE_CUBIC, width=side, height=side,
                  fmt_block=bytes((FMT_BC3, 0, 0, 0, 5, 0, 0, 0, 1, 0)),
                  mips=[m for group in zip(*faces, strict=True) for m in group])
    files = {f"images/{name}.bimage": checked_image(cube)}
    if sky:
        files[f"materials/{name}.decl"] = "{\n    type sky\n" + f"    image images/{name}.tga\n" + "}\n"
    return files
