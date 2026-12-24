# ---
def configure():
    p = arguments("Fit artwork to a transparent 256 px Toybox tile and write its GUI material.")
    p.add_argument("--fraction", type=positive, default=0.92, help="maximum art span as a fraction of 256")
    p.add_argument("--canvas", action="store_true", help="use an already framed 256 x 256 input unchanged")
    return describe(
        p,
        "Transparent PNG, TGA or WebP artwork",
        "images/icons/<name>.bimage (256x256 BC3) and materials/icons/<name>.decl",
        r"py icon.py render.png .\my-mod --name hellknight",
    )


def convert(args):
    image = rgba(args.source)
    bounds = image.getchannel("A").getbbox()
    if not bounds:
        raise ValueError("The entire image is transparent")
    if args.fraction > 1:
        raise ValueError("--fraction cannot exceed 1")
    if args.canvas:
        if image.size != (256, 256):
            raise ValueError("--canvas needs a 256 x 256 image")
        tile = image
    else:
        # Fit the visible rectangle without stretching the subject or retaining transparent margins.
        art = image.crop(bounds)
        scale = args.fraction * 256 / max(art.size)
        art = art.resize(tuple(max(1, round(x * scale)) for x in art.size), Image.Resampling.LANCZOS)
        tile = Image.new("RGBA", (256, 256))
        tile.paste(art, ((256 - art.width) // 2, (256 - art.height) // 2))
    # The Toybox uses one 256 px BC3 level paired with the GUI blend program.
    cooked = Bimage(width=256, height=256, mips=[record(tile, FMT_BC3, 0)])
    ref = f"icons/{args.name}"
    print(f"Toybox material: materials/{ref}")
    args.next_step = f'Add icon "materials/{ref}" to the prop or placeable enemy and refresh the Toybox.'
    return {f"images/{ref}.bimage": checked_image(cooked),
            f"materials/{ref}.decl": material_decl(f"images/{ref}.tga")}
