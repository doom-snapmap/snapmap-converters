import binascii
from dataclasses import dataclass
# ---
def configure():
    p = arguments("Inspect a static BMODEL or replace exact material references in a copy.")
    p.add_argument("--replace", action="append", default=[], metavar="OLD=NEW",
                   help="replace an exact embedded material name, repeatable")
    p.add_argument("--mod", type=Path, help="destination mod folder or mod.json for materials/... names")
    p.set_defaults(prepare=select_mod)
    return describe(
        p,
        "Cooked static inline .bmodel",
        "Printed material list, or meshes/<name>.bmodel when --replace is used",
        "py rebind.py prop.bmodel",
        r"py rebind.py prop.bmodel .\my-mod --replace models/old/mat=materials/props/new_mat",
    )


def convert(args):
    raw = args.source.read_bytes()
    model = parse_surfaces(raw)
    names = {s["material"] for s in model["surfaces"]} | {r[0] for r in model["ranges"]}
    for name in sorted(names):
        print(f"Material: {name.decode('latin-1')}")
    if not args.replace:
        print("Inspection only. Supply --replace OLD=NEW to write a copy.")
        return {}
    rules = {}
    for rule in args.replace:
        old, sep, new = rule.partition("=")
        key = old.encode("latin-1")
        if not sep or key not in names or key in rules:
            raise ValueError(f"Match one exact existing name once: {rule!r}")
        if new.startswith("materials/"):
            if not args.mod:
                raise ValueError("Supply --mod for a mod-local material")
            new = namespace(args) + asset_name(new[len("materials/"):])
        if not re.fullmatch("[a-zA-Z0-9_/-]+", new):
            raise ValueError("Use a logical material path without a drive letter or file extension")
        rules[key] = new.encode("ascii")
    # Replace only length-prefixed strings. Geometry, flags, bounds and unrelated hashes stay byte-identical.
    out = bytearray(raw[:12])
    offset = 12
    for surface in model["surfaces"]:
        old = surface["material"]
        new = rules.get(old, old)
        end = offset + 4 + len(old)
        out += struct.pack("<I", len(new)) + new
        out += struct.pack(">I", binascii.crc32(new)) if old != new else raw[end:end+4]
        _, after = _read_surface(raw, offset)
        offset = after + 32
        out += raw[end+4:offset]
    # The trailing per-surface range table carries a second copy of the name.
    out += struct.pack(">I", len(model["ranges"]))
    for old, surface, first, last in model["ranges"]:
        new = rules.get(old, old)
        out += struct.pack("<I", len(new)) + new + struct.pack(">3I", surface, first, last)
    result = bytes(out)
    parsed = parse_surfaces(result)
    for before, after in zip(model["surfaces"], parsed["surfaces"], strict=True):
        if before["verts"] != after["verts"] or before["indices"] != after["indices"]:
            raise ValueError("Geometry changed during readback")
    args.next_step = (f'Check the new slots with py rebind.py "{args.output}/meshes/{args.name}.bmodel". '
                      f'Use model "meshes/{args.name}.bmodel" in the prop.')
    return {f"meshes/{args.name}.bmodel": result}
