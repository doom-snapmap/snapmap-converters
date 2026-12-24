from itertools import groupby
# ---
def configure():
    p = portal_options(room_options("Compile and check DOOM 2016 monster navigation."))
    p.add_argument("--classes", default="48,96,128", help="comma-separated monster widths")
    p.add_argument("--check-join", action="store_true", help="test opposing copies at all four yaws")
    return describe(p, "Room mesh, world BCM8 or compiled BAAS for validation",
                    "<name>.baas_monster48, .baas_monster96 and .baas_monster128 in map-modules/<id>/ with --room",
                    "py nav.py room.obj my-mod --room hall --z-up --scale 1",
                    "py nav.py compile room.bmodel --portals four_way --check-join",
                    "py nav.py world.bcm my-mod/map-modules/hall --name hall",
                    "py nav.py --validate my-mod/map-modules/hall")


def convert(args):
    require_numpy()
    files = {}
    if args.validate or ".baas_monster" in args.source.name:
        paths = sorted(args.source.glob("*.baas_monster*")) if args.source.is_dir() else [args.source]
        require(paths, "No BAAS files found")
        for path in paths:
            size = int(path.suffix.split("monster")[-1])
            nav = validate_aas2(path.read_bytes(), size)
            print(f"Valid monster{size}, {len(nav.areas)-1} areas and {len(nav.reachabilities)} WALKs")
            if args.check_join:
                doors = list(nav_doors(nav))
                if args.portals != "none" or args.portal:
                    require(args.bounds, "Provide --bounds to compare a BAAS with external portal coordinates")
                    doors = room_doors(args, parse_box(args.bounds))
                require(doors, "No doorway ledges to check")
                for door in doors:
                    check_nav_join(nav, door)
                print(f"Checked {len(doors)} doorways at four yaws")
        return {}
    tri, tagged = read_room_triangles(args)
    bounds = room_bounds(args, tri)
    doors = room_doors(args, bounds)
    floor = floor_supports(tri, tagged)
    # A cooked collision file is authoritative. Never pretend to cut a wall in an existing BCM8.
    if doors and args.source.suffix.lower() != ".bcm":
        surface = RoomSurface("", "", tri)
        cut_doorways([surface], doors)
        tri = surface.triangles
    require(doors or not args.check_join, "Specify --portals or --portal to check a join")
    if not args.room:
        args.next_step = f'Check the navigation files with py nav.py --validate "{args.output}"'
    for size in dict.fromkeys(map(int, args.classes.split(","))):
        data = encode_aas2(size, bounds, doors, floor, tri)
        nav = read_aas2(data)
        if args.check_join:
            for door in doors:
                check_nav_join(nav, door)
            print(f"monster{size} checked {len(doors)} doorways at four yaws")
        files[f"{args.name}.baas_monster{size}"] = data
    return files
