# ---
def configure():
    p = lit_options(arguments("Build a standalone lit material for static surfaces from ordinary image maps."))
    p.add_argument("--normal", type=Path, help="RGB tangent-space normal map")
    p.add_argument("--flip-green", action="store_true", help="invert normal Y for positive-up normal maps")
    spec = p.add_mutually_exclusive_group()
    spec.add_argument("--specular", type=Path, help="RGB specular reflectance")
    spec.add_argument("--metallic", type=Path, help="approximate specular from the mask in red and base color")
    gloss = p.add_mutually_exclusive_group()
    gloss.add_argument("--smoothness", type=Path, help="smoothness in red, already encoded")
    gloss.add_argument("--roughness", type=Path, help="linear roughness in red")
    p.add_argument("--orm", type=Path, help="packed roughness (G) and metalness (B)")
    return describe(
        p,
        "Base color image plus optional normal, specular/metallic and smoothness/roughness/ORM maps",
        "materials/<name>.decl and four images/<name>_*.bimage maps",
        r"py material.py albedo.png .\my-mod --normal normal.png --orm orm.png --name props/panel",
        r"py material.py albedo.png .\my-mod --normal normal.png --roughness rough.png --metallic metal.png",
    )


def encode_srgb(linear):
    # Invert the transfer used by the Studio exporter for power and reflectance.
    value = np.where(linear <= .0031308, 12.92 * linear, 1.055 * linear ** (1/2.4) - .055)
    return Image.fromarray(np.rint(value * 255).clip(0, 255).astype("u1"))


def convert(args):
    if args.orm and any([args.specular, args.metallic, args.smoothness, args.roughness]):
        raise ValueError("Use --orm alone or pass separate reflection and gloss maps")
    if args.flip_green and not args.normal:
        raise ValueError("--flip-green needs --normal")
    color = rgba(args.source)
    normal = rgba(args.normal).convert("RGB") if args.normal else Image.new("RGB", (4, 4), (128, 128, 255))
    if args.flip_green:
        x, y, z = normal.split()
        normal = Image.merge("RGB", (x, ImageOps.invert(y), z))
    # Neutral fallbacks give diffuse-only artwork a flat, matte finish.
    spec = rgba(args.specular).convert("RGB") if args.specular else Image.new("RGB", (4, 4))
    gloss = rgba(args.smoothness).getchannel("R") if args.smoothness else Image.new("L", (4, 4))
    packed = rgba(args.orm) if args.orm else None
    if args.roughness or packed:
        roughness = packed.getchannel("G") if packed else rgba(args.roughness).getchannel("R")
        gloss = encode_srgb(1 - np.asarray(roughness, dtype=np.float32) / 255)
    if args.metallic or packed:
        # This is a workflow approximation. Use a measured specular map for direct control.
        mask = packed.getchannel("B") if packed else rgba(args.metallic).getchannel("R")
        if mask.size != color.size:
            raise ValueError("The metallic or ORM map must match the base color dimensions")
        m = np.asarray(mask, dtype=np.float32)[..., None] / 255
        c = np.asarray(color.convert("RGB"), dtype=np.float32) / 255
        linear = np.where(c <= .04045, c / 12.92, ((c + .055) / 1.055) ** 2.4)
        spec = encode_srgb(.04 * (1 - m) + linear * m)
        diffuse = encode_srgb(linear * (1 - m))
        diffuse.putalpha(color.getchannel("A"))
        color = diffuse
    return lit_material(args, {"albedo": color, "normal": normal, "specular": spec, "smoothness": gloss})
