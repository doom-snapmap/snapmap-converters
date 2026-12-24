# ---
def bc7_levels(image, single):
    # BC7 mode 6 interpolates two RGBA endpoints within each 4 x 4 block.
    level = 0
    while True:
        pixels = np.asarray(image)
        payload = b"".join(_blocks(pixels[y:y+64]) for y in range(0, image.height, 64))
        yield BimageMip(level, 0, *image.size, payload)
        if single or max(image.size) <= 4:
            return
        image = image.resize(tuple(max(1, n // 2) for n in image.size), Image.Resampling.BOX)
        level += 1


def configure():
    p = arguments("Cook a 2D DOOM 2016 texture.")
    p.add_argument("--format", choices=["bc1", "bc3", "bc7", "rgba8"], default="bc3",
                   help="block compression or uncompressed RGBA8")
    p.add_argument("--single", action="store_true", help="write the base level only")
    style = p.add_mutually_exclusive_group()
    style.add_argument("--material", action="store_true", help="also write an unlit textureonly material")
    style.add_argument("--emissive", type=positive, help="write an emissive material at the given intensity")
    return describe(
        p,
        "PNG, TGA, JPG or WebP image",
        "images/<name>.bimage (and optional materials/<name>.decl)",
        r"py texture.py sign.png .\my-mod --name props/sign --material",
        r"py texture.py glow.png .\my-mod --name fx/glow --emissive 2.5",
    )


def convert(args):
    # Compressing transparent pixels into the opaque profile would silently erase the cutout.
    image = rgba(args.source)
    fmt = {"bc1": FMT_BC1, "bc3": FMT_BC3, "bc7": FMT_BC7, "rgba8": FMT_RGBA8}[args.format]
    if fmt == FMT_BC1 and image.getchannel("A").getextrema()[0] < 255:
        raise ValueError("BC1 drops alpha. Choose bc3 or rgba8 for transparent artwork.")
    cooked = Bimage(width=image.width, height=image.height,
                    fmt_block=bytes((fmt, 0, 0, 0, 5, 0, 0, 0, 0, 0)),
                    mips=list(bc7_levels(image, args.single) if fmt == FMT_BC7 else
                              levels(image, fmt, single=args.single)))
    files = {f"images/{args.name}.bimage": checked_image(cooked)}
    # A declaration names the logical TGA. The game requests its cooked BIMAGE on disk.
    if args.material:
        files[f"materials/{args.name}.decl"] = (
            '{\n    stageprogram textureonly\n' + f'    texturemap "images/{args.name}.tga"\n' + '}\n')
    if args.emissive:
        files[f"materials/{args.name}.decl"] = (
            '{\n    stageprogram basicemissive\n' + f'    transmap "images/{args.name}.tga"\n'
            '    color { 1, 1, 1, 1 }\n    color2 { 1, 1, 1, 1 }\n'
            f'    factor {args.emissive:.6f}\n' + TAIL + '}\n')
    if args.material or args.emissive:
        args.next_step = f"Use materials/{args.name} on the mesh and check the surface in Play."
    else:
        args.next_step = f"Reference images/{args.name}.tga from the material and keep the .bimage on disk."
    return files
