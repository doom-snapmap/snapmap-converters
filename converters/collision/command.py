from dataclasses import dataclass
from itertools import product
from functools import cache
import numpy as np
# ---
def configure():
    p = collision_options(portal_options(room_options("Build or validate DOOM 2016 BCM8 collision.")))
    p.add_argument("--module", metavar="STEM", type=asset_name,
                   help="write under STEM/ relative to the output, e.g. give my-mod/map-modules as output")
    return describe(
        p,
        "Capsule JSON, OBJ, FBX, GLB, glTF, BMODEL or existing BCM8",
        "collision/<name>.bcm or world, floor and optional flight volumes in map-modules/<id>/ with --room",
        r"py collision.py capsule.json .\my-mod --name actors/robot",
        "py collision.py room.obj my-mod --room hall --z-up --scale 1 --flight=-128,-128,16,128,128,200",
        "py collision.py room.obj my-mod/map-modules --module hall --z-up --scale 1",
        "py collision.py --validate my-mod/map-modules/hall",
    )


def convert(args):
    require_numpy()
    if args.validate:
        files = sorted(args.source.rglob("*.bcm")) if args.source.is_dir() else [args.source]
        require(files, "No BCM8 files found")
        for path in files:
            model = validate_bcm(path.read_bytes())
            print(f"{path.name} valid BCM8, {len(model.areas)} areas, contents {model.header[13]:#x}")
        return {}
    require(args.module or (not args.flight and args.portals == "none" and not args.portal),
            "Use --room or --module with flight boxes or doorways")
    if not args.room:
        path = args.module or f"collision/{args.name}.bcm"
        args.next_step = f'Check with py collision.py --validate "{args.output/path}"'
    if args.source.suffix.lower() != ".json":
        surfaces = room_surfaces(args)
        if args.module:
            bounds = room_bounds(args, np.concatenate([s.triangles for s in surfaces]))
            cut_doorways(surfaces, room_doors(args, bounds))
        tri, mats, tagged = room_geometry(args, surfaces)
        if args.module:
            return collision_files(args.module, tri, mats, floor_supports(tri, tagged), list(map(parse_box, args.flight)))
        data = encode_bcm(tri, mats)
        model = validate_bcm(data)
        print(f"{len(tri)} triangles, {len(model.areas)} areas")
        return {f"collision/{args.name}.bcm": data}
    require(not args.module, "Use a room mesh for module collision")
    data = load_json(args.source)
    if not isinstance(data, dict) or set(data) != {"radius", "height"}:
        raise ValueError("Provide exactly radius and total height in DOOM units")
    r, h = positive(data["radius"]), positive(data["height"])
    if h < 2 * r:
        raise ValueError("Total height must include both end caps (height >= 2 * radius)")
    # The writer measures from the centre to the start of a cap, excluding its radius.
    shape = build(r, h * 0.5 - r)
    validate_bcm(shape.bcm)
    print(f"Volume {shape.volume:.4g} cubic units, surface error bound {shape.error_bound:.4g} units")
    return {f"collision/{args.name}.bcm": shape.bcm}
