# ---
def configure():
    p = arguments("Cook a BC7 decal, its companion image and projection material.")
    p.add_argument("--normal", type=Path, help="tangent-space RGB, with opacity copied from diffuse")
    p.add_argument("--specular", type=Path, help="specular image")
    return describe(
        p,
        "Transparent diffuse image plus optional --normal and --specular maps",
        "atlases/decals/decals/<name>*.bimage, images/decals/<name>*.bimage, materials/decals/<name>.decl",
        r"py decal.py scorch.png .\my-mod --normal scorch_n.png --specular scorch_s.png --name fx/scorch",
    )


def convert(args):
    diffuse = rgba(args.source)
    files = {}
    lines = []
    for slot, path, suffix in [("decaldiffusemap", args.source, ""),
                               ("decalbumpmap", args.normal, "_n"),
                               ("decalspecularmap", args.specular, "_s")]:
        if path is None:
            continue
        image = diffuse if not suffix else rgba(path)
        if image.size != diffuse.size:
            raise ValueError(f"All maps must match diffuse dimensions {diffuse.size}")
        # The normal texture follows the artwork's silhouette, including partially transparent edges.
        if slot == "decalbumpmap":
            image.putalpha(diffuse.getchannel("A"))
        body = cook(image)
        if serialize(parse(body)) != body:
            raise ValueError(f"Decal readback failed for {slot}")
        ref = f"decals/{args.name}{suffix}"
        # The projector and ordinary material lookup use two different resource roots.
        files[f"atlases/decals/{ref}.bimage"] = files[f"images/{ref}.bimage"] = body
        lines.append(f'{slot} "images/{ref}.tga"')
    files[f"materials/decals/{args.name}.decl"] = "{\n" + "\n".join(lines) + "\n" + TAIL + "}\n"
    args.next_step = f"Use materials/decals/{args.name} for projection. Keep both image sets and check opacity."
    return files
