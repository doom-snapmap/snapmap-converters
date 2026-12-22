# ---
def configure():
    p = arguments("Cook six square px, nx, py, ny, pz, nz images from a directory into one BC3 cubemap.")
    p.add_argument("--sky", action="store_true", help="also write a Snapmap+ sky material")
    return describe(
        p,
        "Directory containing six square power-of-two faces named px, nx, py, ny, pz, nz",
        "images/<name>.bimage (and optional materials/<name>.decl with --sky)",
        r"py cubemap.py .\sky_faces .\my-mod --name skies/nebula --sky",
    )


def convert(args):
    return cook_cube(args.source, args.name, args.sky)
