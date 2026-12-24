# ---
def lit_options(p):
    p.add_argument("--format", choices=("bc3", "rgba8"), default="bc3")
    p.add_argument("--surface", default="surftype_metal", help="DOOM surface type, e.g. surftype_metal")
    return p


def lit_material(args, maps):
    """Pair each loose map with the sampler expected by outsidenonvmtr."""
    if not re.fullmatch("surftype_[a-z0-9_]+", args.surface):
        raise ValueError("Supply an engine surface type such as surftype_metal")
    files, slots = {}, {}
    fmt = FMT_BC3 if args.format == "bc3" else FMT_RGBA8
    for role, image in maps.items():
        stem = f"images/{args.name}_{role}"
        slots[role] = stem + ".tga"
        chain = Bimage(width=image.width, height=image.height,
                       fmt_block=bytes((fmt, 0, 0, 0, 5, 0, 0, 0, 0, 0)))
        while True:
            # Filter normals before repacking X. Treating X as opacity biases the next level.
            rgba_image = image.convert("RGBA")
            if role == "normal":
                rgba_image.putalpha(image.getchannel("R"))
            chain.mips.append(record(rgba_image, fmt, len(chain.mips)))
            if image.size == (1, 1):
                break
            image = image.resize(tuple(max(1, s // 2) for s in image.size), Image.Resampling.BOX)
        files[stem + ".bimage"] = checked_image(chain)
    # The static variant supplies the matching depth and shadow programs.
    files[f"materials/{args.name}.decl"] = standalone_weapon_material(slots, pickup=True, surfacetype=args.surface)
    print(f"Reference as materials/{args.name}")
    args.next_step = "Keep all four maps with the material and check the surface on a lit static prop."
    return files
