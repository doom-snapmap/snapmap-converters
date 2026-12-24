import binascii
# ---
def prepare_component(args):
    if not args.room:
        return
    if args.validate or args.name is not None or getattr(args, "module", None):
        raise ValueError("Use --room ID with the mod root alone. Omit --name, --module and --validate.")
    base = "map-modules/" + args.room
    if hasattr(args, "module"):
        args.module = base
    args.name = base + "/" + args.room.rsplit("/", 1)[-1]
    args.next_step = (f'Keep all components under {base}/. To check the assembled room, run '
                      f'py module.py --validate "{args.output}" --name {args.room}')


def room_options(title, *, render=False):
    destination = "mod root or staging folder" if render else "component folder, or mod root with --room"
    p = model_options(title, materials=render, destination=destination)
    p.compile_mode = True
    p.set_defaults(split_draws=True)
    p.add_argument("--out", type=Path, metavar="DIR", help="alternative to positional output")
    up = p.add_mutually_exclusive_group()
    up.add_argument("--z-up", action="store_true", help="keep Z-up scene coordinates")
    up.add_argument("--y-up", "--yup", action="store_true", help="rotate Y-up to Z-up (scene default)")
    p.add_argument("--units", choices=["game", "meters"], help="override automatic source units")
    p.add_argument("--flip", action="store_true", help="reverse source triangle winding")
    p.add_argument("--floor-slot", action="append", default=[], metavar="NAME",
                   help="also use this material slot as placement support, repeatable")
    p.add_argument("--bounds", metavar="BOX", help="override room bounds with six comma-separated coordinates")
    p.add_argument("--validate", action="store_true", help="check existing output without writing files")
    if not render:
        p.add_argument("--room", type=asset_name, metavar="ID",
                       help="use the mod root as output and write under map-modules/ID/ with matching filenames")
        p.set_defaults(prepare=prepare_component)
    return p


def collision_options(p):
    def number(s):
        return int(s, 0)
    p.add_argument("--contents", type=number, default=1, help="default collision mask, decimal or hex")
    p.add_argument("--surface-flags", type=number, default=0, help="default SURF bits")
    p.add_argument("--surface-type", type=int, default=0, help="default footstep and impact type (0..41)")
    p.add_argument("--surfaces", type=Path, help="JSON mapping material slots to [contents, flags, type]")
    p.add_argument("--flight", action="append", default=[], metavar="BOX",
                   help="add flight box xmin,ymin,zmin,xmax,ymax,zmax, repeatable")
    return p


def parse_box(value):
    return checked_box([float(x) for x in value.split(",")] if isinstance(value, str) else value)


def load_json(path):
    return json.loads(Path(path).read_text(encoding="utf-8-sig"))


@dataclass
class RoomSurface:
    slot: str
    material: str
    triangles: np.ndarray
    corners: np.ndarray | None = None


def _room_bmodel(args, render):
    data = args.source.read_bytes()
    require(data[:4] in (MAGIC4, b"\x1aLMB"), "Expected an inline BMODEL")
    offset = 12
    for _ in range(_beu(data, 8)):
        item, offset = _read_surface(data, offset, geometry=False, version=data[0])
        require(item["desc"] == DESCRIPTOR and item["ni"] % 3 == 0
                and data[offset+28:offset+32] == data[:4], "Unsupported or damaged BMODEL draw")
        offset += 32
        raw = np.frombuffer(data, "u1", item["nv"] * 48, item["vertex_start"]).reshape(-1, 48)
        faces = np.frombuffer(data, ">u2", item["ni"], item["vertex_start"] + raw.size).reshape(-1, 3)
        require(len(faces) and faces.max() < len(raw), "Invalid BMODEL triangle indices")
        faces = faces[:, [0, 2, 1]]
        points = raw[:, :12].view(">f4").astype(float) * (args.scale or 1)
        name = item["material"].decode("utf-8")
        if render:
            require(not item["patches"], "Export virtual-texture draws as an ordinary scene before module conversion")
        if args.y_up:
            points = points[:, [0, 2, 1]] * [1, -1, 1]
            raw = raw.copy()
            for col in (20, 24):
                raw[:, col+1], raw[:, col+2] = 255 - raw[:, col+2], raw[:, col+1].copy()
        surface = RoomSurface(name, name, points[faces], raw[faces] if render else None)
        yield surface


def room_surfaces(args, *, render=False):
    if args.units:
        require(args.scale is None, "Choose --scale or --units")
        args.scale = 1 if args.units == "game" else UNITS_PER_METRE
    if args.source.suffix.lower() == ".bmodel":
        surfaces = list(_room_bmodel(args, render))
        if render and (args.material or args.slot):
            for surface in surfaces:
                surface.obj = SimpleNamespace(name="BMODEL")
                surface.faces = surface.triangles
            resolve_materials(args, surfaces)
    else:
        surfaces = []
        for draw in read_draws(load_scene(args), args):
            faces = draw.faces[:, [0, 2, 1]]
            raw = None
            if render:
                verts = [make_vertex(p, uv, packed_basis(n, 0), packed_basis(t, sign), color=b"\xff"*4)
                         for p, uv, n, t, sign in zip(draw.positions, draw.uvs, draw.normals, draw.tangents, draw.signs)]
                raw = np.frombuffer(b"".join(verts), "u1").reshape(-1, 48)[faces]
            surfaces.append(RoomSurface(draw.slot, draw.material, draw.positions[faces], raw))
    require(surfaces, "No mesh surfaces")
    for s in surfaces:
        s.triangles = s.triangles.astype(np.float32)
        require(np.isfinite(s.triangles).all(), "Nonfinite room vertices")
        if args.flip:
            s.triangles = s.triangles[:, ::-1]
            if render:
                s.corners = s.corners[:, ::-1].copy()
                s.corners[:, :, 20:23] = 255 - s.corners[:, :, 20:23]
    return surfaces


def room_geometry(args, surfaces):
    overrides = load_json(args.surfaces) if getattr(args, "surfaces", None) else {}
    require(isinstance(overrides, dict), "Expected a JSON object keyed by material slot")
    unused = (set(overrides) | set(args.floor_slot)) - {s.slot for s in surfaces}
    require(not unused, f"Unknown collision slots {sorted(unused)}")
    default = (getattr(args, "contents", 1), getattr(args, "surface_flags", 0), getattr(args, "surface_type", 0))
    mats, tagged = [], []
    for s in surfaces:
        values = overrides.get(s.slot, default)
        require(len(values) == 3 and all(isinstance(x, int) for x in values), "Expected [contents, flags, type]")
        mats.extend([(*values, 0xffffff00)] * len(s.triangles))
        tagged.extend([s.slot in args.floor_slot] * len(s.triangles))
    require(mats, "No collision surfaces")
    return np.concatenate([s.triangles for s in surfaces]), mats, tagged


def room_bounds(args, triangles):
    if args.bounds:
        return parse_box(args.bounds)
    b = list(bounds_of(triangles.reshape(-1, 3)))
    if b[2] == b[5]:
        b[5] += 256
    return checked_box(b)


def collision_files(name, triangles, materials, floor, flights):
    stem = name.rsplit("/", 1)[-1]
    files = {f"{name}/_combo/world.bcm": encode_bcm(triangles, materials),
             f"{name}/{stem}_floor_collision.bcm": encode_bcm(floor)}
    for i, box in enumerate(flights):
        files[f"{name}/volume_flight_{i}.bcm"] = flight_box(box - np.tile(box_center(box), 2))
    for data in files.values():
        validate_bcm(data)
    return files
