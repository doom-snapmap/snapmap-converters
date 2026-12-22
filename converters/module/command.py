from itertools import groupby
import secrets
# ---
def prepare_module(args):
    args.all_modules = args.validate and args.name is None
    if not args.validate:
        select_mod(args)


def configure():
    p = collision_options(portal_options(room_options("Build or check a complete SnapMap room mod.", render=True)))
    p.add_argument("--title", help="Blueprint display name")
    p.add_argument("--theme", default="industrial", type=asset_name, help="SnapMap theme suffix")
    p.add_argument("--environment", help="existing environment declaration")
    p.add_argument("--sky", help="sky material or directory of six cubemap faces for the roof")
    p.add_argument("--ambient", default="0.035", help="linear fill, comma-separated RGB or lighting JSON")
    p.add_argument("--zones", type=Path, help="sound zones and internal apertures as JSON")
    p.set_defaults(prepare=prepare_module)
    return describe(p, "BMODEL, OBJ, FBX, GLB or glTF room mesh, or a mod folder for validation",
                    "map-modules/, decls/snapmoduleinfo/ and a mod.json for a new destination",
                    "py module.py room.obj --z-up --scale 1 --name hall --portals four_way --out my-mod",
                    'py module.py chamber.bmodel my-mod --title "Upper Deck" --ambient 0.05,0.04,0.03',
                    "py module.py --validate my-mod --name hall")


def _mod_identity(args, files):
    if args.mod:
        return namespace(args)
    alphabet = "abcdefghijklmnopqrstuvwxyz"
    salt = secrets.choice(alphabet) + "".join(secrets.choice(alphabet+"0123456789") for _ in range(7))
    descriptor = {"name": args.title, "description": args.title, "snapmap-plus": {"format": 2, "salt": salt}}
    files["mod.json"] = json.dumps(descriptor, indent=2) + "\n"
    return f"mods/{salt}/"


def _sky_surface(args, files, surfaces, bounds):
    if not args.sky:
        return surfaces
    if Path(args.sky).is_dir():
        name = args.name + "/sky"
        files.update(cook_cube(Path(args.sky), name, True))
        material = namespace(args) + name
    elif args.sky.startswith("materials/"):
        material = namespace(args) + asset_name(args.sky[10:])
    else:
        material = asset_name(args.sky)
    # Replace the top cap or add a downward-facing sky when the mesh has an open roof.
    caps = []
    for surface in surfaces:
        top = (abs(surface.triangles[:, :, 2]-bounds[5]) < .001).all(1)
        if top.any():
            caps.append(surface.triangles[top])
            surface.triangles = surface.triangles[~top]
            surface.corners = surface.corners[~top]
    if not caps:
        points = np.array([(bounds[x], bounds[y], bounds[5]) for x, y in ((0, 1), (0, 4), (3, 4), (3, 1))])
        caps.append(points[[[0, 1, 2], [0, 2, 3]]])
    tris = np.concatenate(caps)
    upward = np.cross(tris[:, 1]-tris[:, 0], tris[:, 2]-tris[:, 0])[:, 2] > 0
    tris[upward] = tris[upward, ::-1]
    return [*surfaces, RoomSurface("", material, tris)]


def convert(args):
    require_numpy()
    if args.validate:
        require(args.source.is_dir(), "Validate a mod folder with --name STEM")
        args.mod = args.source / "mod.json"
        ns = namespace(args)
        keys = [args.name]
        root = args.source / "decls/snapmoduleinfo"
        if args.all_modules:
            keys = [asset_name(p.relative_to(root).with_suffix("").as_posix()) for p in sorted(root.rglob("*.decl"))]
            modules = args.source / "map-modules"
            require(set(keys) == {p.relative_to(modules).with_suffix("").as_posix() for p in modules.rglob("*.decl")},
                    "Module declarations and Blueprint cards must be paired")
        require(keys, "Missing module cards")
        for key in keys:
            validate_module(key, ns, lambda path: (args.source/path).read_bytes())
        return {}
    args.title = args.title or args.name.split("/")[-1].replace("_", " ").title()
    files = {}
    args.module_namespace = _mod_identity(args, files)
    surfaces = room_surfaces(args, render=True)
    bounds = room_bounds(args, np.concatenate([s.triangles for s in surfaces]))
    doors = room_doors(args, bounds)
    cut_doorways(surfaces, doors)
    render = _sky_surface(args, files, surfaces, bounds)
    tri, mats, tagged = room_geometry(args, surfaces)
    floor = floor_supports(tri, tagged)
    flights = list(map(parse_box, args.flight))
    require(all(all(bounds[i] <= b[i] < b[i+3] <= bounds[i+3] for i in range(3)) for b in flights),
            "Flight boxes must be inside the module")
    base = f"map-modules/{args.name}/"
    stem = base + args.name.split("/")[-1]
    model = _module_model(render)
    files[base+"_combo/_world.bmodel"] = model
    files[f"map-modules/palettes/mega_blessed/{args.name}.bmodel"] = model
    files.update(collision_files("map-modules/"+args.name, tri, mats, floor, flights))
    files[stem+".sbsp"] = compile_sbsp(bounds, load_json(args.zones) if args.zones else None)
    collidable = np.array([bool(m[0] & BCM_WALK_MASK) for m in mats])
    solids = tri[collidable]
    require(len(solids), "No solid collision for navigation")
    walk = floor_supports(solids, np.asarray(tagged)[collidable])
    for size in (48, 96, 128):
        files[stem+f".baas_monster{size}"] = encode_aas2(size, bounds, doors, walk, solids)
    lighting = load_json(args.ambient) if args.ambient.lower().endswith(".json") else list(map(float, args.ambient.split(",")))
    files[stem+".ambientsh"] = bake_ambientsh(read_aas2(files[stem+".baas_monster48"]), lighting)
    module_decls(args, files, bounds, floor, doors, flights)

    def read(path):
        data = files[path]
        return data.encode() if isinstance(data, str) else data

    validate_module(args.name, namespace(args), read, doors)
    return files
