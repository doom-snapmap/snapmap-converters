import ctypes
from functools import cache
# ---
def configure():
    p = lit_options(arguments("Convert a material in the installed DOOM 2016 virtualtextures folder to loose maps."))
    p.add_argument("material", help="full material name from the atlas")
    p.add_argument("--mip", type=int, default=0, choices=range(0, 10), help="0 for full resolution, 1 for half, etc.")
    p.set_defaults(prepare=lambda args: args.material.split("/")[-1])
    return describe(
        p,
        "Installed DOOM 2016 virtualtextures directory and full atlas material path",
        "materials/<name>.decl and four images/<name>_*.bimage maps",
        r'py vmtr.py "D:\SteamLibrary\steamapps\common\DOOM\virtualtextures" out models/mapobjects/prop/arcademachine',
        r'py vmtr.py "D:\Games\DOOM\virtualtextures" .\my-mod textures/exterior/walls/ind_panels_exterior_wc --mip 1',
    )


@cache
def dll():
    # Load only the decoder shipped next to this script. No game process or game DLL is used.
    helper = Path(__file__).resolve().parent / "native/hdp.dll"
    if sys.platform != "win32" or ctypes.sizeof(ctypes.c_void_p) != 8 or not helper.is_file():
        raise ValueError("Use 64-bit Python on Windows and keep native/hdp.dll beside vmtr.py.")
    lib = ctypes.CDLL(str(helper))
    lib.hdp_decode.argtypes = [ctypes.c_char_p, ctypes.c_int, ctypes.POINTER(Hdr),
                               ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_void_p]
    lib.hdp_decode.restype = ctypes.c_int
    return lib


def lookup(folder, name):
    # Atlas placement belongs to the current installation. Old inline material coordinates can differ.
    for table in sorted(folder.glob("_vmtr*.vmtr")):
        with table.open(encoding="latin1") as stream:
            for line in stream:
                fields = line.split('"')
                if len(fields) >= 3 and fields[1].lower() == name.lower():
                    return tuple(map(int, fields[0].split()[:4]))
    raise ValueError(f"No exact atlas entry for {name!r}. Use the full material path without .decl.")


def decode_tile(body):
    page = parse_page(body)
    if page["size"] != len(body) or page["absent"] & 0x87 or not all(page["lengths"][:3]):
        raise ValueError("Expected a complete three-plane surface page, without lightmap encoding")
    # Remove four duplicated border pixels on each side before joining adjacent 120 px tiles.
    planes = [np.frombuffer(decode(page["streams"][key]), dtype=np.uint8).reshape(128, 128, 4)[4:124, 4:124]
              for key in ("p0", "p1", "p2")]
    color, spec, power = planes
    nx, ny = color[..., 3], spec[..., 3]
    # The two normal components occupy separate alpha channels. Recover the positive hemisphere.
    x, y = nx.astype(float) / 127.5 - 1, ny.astype(float) / 127.5 - 1
    nz = np.rint(127.5 * (1 + np.sqrt(np.maximum(0, 1 - x*x - y*y)))).astype("u1")
    albedo = color.copy()
    albedo[..., 3] = 255
    if page["flags"] & FLAG_COVER_BITS:
        mask = (bytes([page["cover_byte"]]) * 2048 if page["absent"] & ABSENT_COVER_CONST
                else page["streams"]["cover"])
        bits = np.unpackbits(np.frombuffer(mask, np.uint8), bitorder="little").reshape(128, 128)
        albedo[..., 3] = bits[4:124, 4:124] * 255
    return albedo, np.stack([nx, ny, nz], axis=-1), spec[..., :3], power[..., 3]


def convert(args):
    require_images()
    folder = args.source
    if not (folder / "_vmtr.vmtr").is_file():
        raise ValueError("Select the virtualtextures folder alongside DOOM's base folder")
    x, y, w, h = lookup(folder, args.material)
    level = args.mip
    if min(x, y) < 0 or min(w, h) < 1 or max(x+w, y+h) > 245760:
        raise ValueError("Invalid atlas bounds")
    if max(w, h) > (8192 << level):
        raise ValueError("Choose a smaller mip with --mip to keep the working image within 8192 pixels")
    if min(w, h) < (1 << level) or any(n % (1 << level) for n in [x, y, w, h]):
        raise ValueError("Mip does not align to the material edges. Use a smaller --mip number.")
    print(f"Atlas x={x}, y={y}, width={w}, height={h}")
    x, y, w, h = (v >> level for v in (x, y, w, h))
    # Only open squares intersecting this rectangle. Their page tables use global coordinates.
    maps = {role: Image.new(mode, (w, h)) for role, mode in
            (("albedo", "RGBA"), ("normal", "RGB"), ("specular", "RGB"), ("smoothness", "L"))}
    readers, count = {}, 0
    try:
        for j in range(y // 120, (y + h + 119) // 120):
            for i in range(x // 120, (x + w + 119) // 120):
                square = 1 + ((i << level) // 512) + 4 * ((j << level) // 512)
                if square not in readers:
                    member = MegaMember(folder / f"_vmtr_sq{square}.mega2")
                    readers[square] = member, member.path.open("rb")
                member, stream = readers[square]
                hit = member.locate(level, i, j)
                if not hit:
                    raise ValueError(f"Missing mip {level} page ({i}, {j}) in square {square}")
                stream.seek(hit["offset"])
                planes = decode_tile(stream.read(hit["bytes"]))
                for image, plane in zip(maps.values(), planes, strict=True):
                    image.paste(Image.fromarray(plane), (120*i - x, 120*j - y))
                count += 1
    finally:
        for _, stream in readers.values():
            stream.close()
    print(f"Decoded {count} pages in squares {sorted(readers)}. RGB ranges: {maps['albedo'].getextrema()[:3]}")
    return lit_material(args, maps)
