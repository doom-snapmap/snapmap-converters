# ---
def configure():
    p = portal_options(room_options("Compile or validate a DOOM 2016 sound BSP."))
    p.add_argument("--zones", type=Path, help="JSON air boxes and optional internal portal quads")
    return describe(p, "Room mesh, BCM8, zone JSON or SND v11 for validation",
                    "<name>.sbsp with occupied air and signed sound connections",
                    "py sbsp.py compile room.bmodel --portals four_way",
                    "py sbsp.py elbow.json --name elbow",
                    "py sbsp.py --validate out/room.sbsp --portals four_way")


def convert(args):
    require_numpy()
    if args.validate:
        snd = validate_sbsp(args.source.read_bytes())
        print(f"Valid SND v11, {len(snd.areas)-1} areas, {len(snd.faces)-1} internal portals")
        if args.portals == "none" and not args.portal:
            return {}
        # Recover exterior limits of a generated axis-aligned tree.
        coords = [[-p[3]/p[k] for p in snd.planes if abs(p[k]) == 1] for k in range(3)]
        bounds = parse_box(args.bounds) if args.bounds else tuple(fn(c) for fn in (min, max) for c in coords)
    else:
        spec = load_json(args.zones) if args.zones else None
        if args.source.suffix.lower() == ".json":
            spec = load_json(args.source)
            zones = spec["zones"] if isinstance(spec, dict) else spec
            boxes = [parse_box(z["bounds"] if isinstance(z, dict) else z) for z in zones]
            bounds = parse_box(args.bounds) if args.bounds else bounds_of(np.array(boxes).reshape(-1, 3))
        else:
            tri, _ = read_room_triangles(args)
            bounds = room_bounds(args, tri)
        data = compile_sbsp(bounds, spec)
        snd = validate_sbsp(data)
    for door in room_doors(args, bounds):
        a, b = check_sound_join(snd, door)
        print(f"PostMerge +/-0.1 at {door.bounds} joins areas {a} and {b}")
    return {} if args.validate else {args.name + ".sbsp": data}
