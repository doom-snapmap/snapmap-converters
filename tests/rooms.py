"""Synthetic rooms and optional, in-memory stock round trips for the extracted converters."""
from copy import deepcopy
import json
import os
from pathlib import Path
import struct
import zlib

import numpy as np


def reject(fn, *args):
    try:
        fn(*args)
    except ValueError:
        return
    raise AssertionError(f"{fn.__name__} accepted malformed input")


def roundtrip(check, data):
    result = check(data)
    assert result.pack() == data
    for bad in (b"", data[:-1], data+b"x", b"bad!"+data[4:]):
        reject(check, bad)
    return result


def patch(data, pos, fmt, *values):
    bad = bytearray(data)
    struct.pack_into(">"+fmt, bad, pos, *values)
    return bytes(bad)


def rect(x0, y0, x1, y1, z=0):
    points = np.array([[x0, y0, z], [x1, y0, z], [x1, y1, z], [x0, y1, z]], float)
    return points[[[0, 1, 2], [0, 2, 3]]]


def collision(m):
    assert m._scratch([0, 0, 0, 1058, 0, 3174, 3174, 0]) == 928
    assert m._scratch([0, 0, 0, 1058, 0, 3174, 3174, 9]) == 944
    for n in (1058, 1059, 2500):
        faces = [[(2*i, 0, 0), (2*i+1, 0, 0), (2*i, 1, 0)] for i in range(n)]
        mats = [(1, 0, 1, 0xffffff00), (0x18, 0x4100, 2, 0xffffff00)]
        data = m.encode_bcm(faces, [mats[i%2] for i in range(n)])
        model = roundtrip(m.validate_bcm, data)
        assert len(model.nodes)+1 == len(model.areas) and (n == 1058) == (len(model.areas) == 1)
        assert model.header[13] == 0x19
        for i, mat in enumerate(mats):
            a, b, c = model.triangles(mat[0]).transpose(1, 0, 2)
            assert np.cross(b-a, c-a)[:, 2].sum() == (n+1-i)//2
        for area in model.areas:
            assert m._scratch(list(map(len, area.tables))) <= 928
    reject(m.validate_bcm, patch(data, 69, "i", 0))
    reject(m.validate_bcm, patch(data, 49, "I", 0x9400))
    for mask in (0x400, 0x1000, 0x8000):
        reject(m.encode_bcm, faces[:1], [(mask, 0, 1, 0)])
    data = m.encode_bcm([[(-50000, 0, 0), (50000, 0, 0), (0, 1, 0)]])
    model = m.validate_bcm(data)
    poly, = model.areas[0].tables[3]
    assert poly[:6] == (-32768, 0, 0, 32767, 1, 0) and model.triangles()[0, 0, 0] == -50000
    material = 65 + 32 + struct.unpack_from(">I", data, 65+32+36+2*8+4)[0]
    reject(m.validate_bcm, patch(data, material, "I", 0x9401))
    box = m.flight_box([-100, -80, -90, 100, 80, 90])
    volume = roundtrip(m.validate_bcm, box)
    assert len(box) == 709 and volume.header[13] == 0x4000
    assert list(map(len, volume.areas[0].tables)) == [1, 7, 1, 6, 28, 12, 8, 1, 6]
    reject(m.validate_bcm, patch(box, len(box)-8, "f", 90))
    reversed_floor = rect(-1, -1, 1, 1)[:, ::-1]
    reject(m.floor_supports, reversed_floor)
    assert len(m.floor_supports(reversed_floor, [True, True])) == 2


def sound(m):
    bounds = (-512, -256, 0, 256, 256, 256)
    shell = m.encode_sbsp(bounds)
    assert len(shell) == 240 and shell[:4] == b"SND\x0b"
    room = roundtrip(m.validate_sbsp, shell)
    assert room.at((0, 0, 64)) == 1
    wrapper = m.postmerge_sound(room)
    assert wrapper.nodes[1][1] == wrapper.nodes[1][2] and wrapper.at((0, 0, 64)) == 2
    spec = {"zones": [[-512, -256, 0, 0, 256, 256], [0, 0, 0, 256, 256, 256]]}
    data = m.compile_sbsp(bounds, spec)
    snd = roundtrip(m.validate_sbsp, data)
    assert snd.at((-300, -100, 10)) == 1 and snd.at((40, -100, 10)) == 0
    assert snd.at((.1, 128, 128)) == 2 and snd.at((-.1, 128, 128)) == 1
    assert sorted(snd.incidence) == [(-1,), (1,)]
    joined = m.postmerge_sound(snd, m.Door((256, 0, 0, 256, 256, 256), 0, 256),
                               room, m.Door((-256, 256, 0, 0, 256, 256), 1, 256))
    front, back = joined.faces[-1][3:5]
    assert front == joined.at((.1, 0, 0)) == 5 and back == joined.at((-.1, 0, 0)) == 3
    assert joined.incidence[joined.areas[front][1]] == (len(joined.faces)-1,)
    assert joined.incidence[joined.areas[back][1]] == (1-len(joined.faces),)
    for table, i, value in (("planes", 0, (2, 0, 0, 0)), ("nodes", 1, (0, 1, 0)),
                            ("areas", 1, (129, 0, 0, 1)), ("areas", 2, (1, 1, 0, 2)),
                            ("faces", 1, (0, 4, 0, 1, 2, 0, 12, 0)), ("incidence", 1, snd.incidence[0])):
        bad = deepcopy(snd)
        getattr(bad, table)[i] = value
        reject(m.validate_sbsp, bad.pack())
    reject(m.validate_sbsp, patch(data, 4, "I", 0xffffffff))
    reject(m.check_sound_join, snd, m.Door((256, -200, 0, 256, -20, 256), 0, 180))
    return spec


def navigation(m):
    bounds = (-512, -512, 0, 512, 512, 600)

    def bake(*surfaces, blocker=None, size=48):
        floor = np.concatenate(surfaces)
        solids = floor if blocker is None else np.concatenate((floor, blocker))
        return roundtrip(m.validate_aas2, m.encode_aas2(size, bounds, [], floor, solids))

    lo, hi = rect(-512, -512, 512, 512), rect(-512, -512, 512, 512, 256)
    decks = bake(lo, hi)
    assert decks.at((0, 0, 2)) == 1 and decks.at((0, 0, 258)) == 2 and not decks.reachabilities
    assert decks.at((0, 0, -10)) == 0 and decks.at((0, 0, -9)) == 1
    ceiling = rect(-256, -256, 256, 256, 110)[:, ::-1]
    assert bake(lo, blocker=ceiling).at((0, 0, 2))
    tall = bake(lo, blocker=ceiling, size=128)
    assert tall.at((320, 0, 2)) == 0 and tall.at((321, 0, 2))
    wall = lo.copy()
    wall[:, :, 2] = wall[:, :, 0]/4 + 128
    wall[:, :, 0] = 0
    split = bake(lo, blocker=wall)
    assert len(split.clusters) == 3 and not split.at((0, 0, 2))
    assert split.areaBounds[1][3] == -24 and split.areaBounds[2][0] == 24
    wall[:, :, 0] = wall[:, :, 1]
    diagonal = bake(lo, blocker=wall)
    assert not diagonal.at((47, 0, 2)) and diagonal.at((72, 0, 2))
    elbow = bake(rect(-512, -512, 0, 512), rect(0, 0, 512, 512))
    assert not elbow.at((100, -100, 2)) and elbow.reachabilities and len(elbow.clusters) == 2
    layers = [rect(-512, -512, -128, 512), rect(128, -512, 512, 512),
              rect(-128, -512, 128, -128), rect(-128, 128, 128, 512)]
    ring = bake(*layers)
    assert not ring.at((0, 0, 2)) and ring.at((154, 0, 2))
    assert len(ring.clusters) == 2 and len(ring.reachabilities) == 24
    tri = np.concatenate(layers + [hi])
    support = m.validate_bcm(m.encode_bcm(m.floor_supports(tri))).triangles()
    assert np.array_equal(tri, support)
    ramp = lo.copy()
    ramp[:, :, 2] = (ramp[:, :, 0]+512)/8
    assert len(bake(ramp).clusters) == 2
    left = rect(-512, -512, 0, 512)
    door = m.Door((512, -256, 0, 512, 256, 256), 0, 384)
    reject(m.encode_aas2, 48, bounds, [door], rect(-512, -512, 496, 512), lo)
    for rise in (18, 19):
        steps = bake(left, rect(0, -512, 512, 512, rise))
        assert bool(steps.reachabilities) == (rise == 18)
    for table, value in (("nodes", (0, 0, 1, 0)), ("areaBounds", (0,)*6)):
        bad = deepcopy(ring)
        getattr(bad, table)[1] = value
        reject(m.validate_aas2, bad.pack())
    bad = deepcopy(ring)
    bad.obstaclePVS.clear()
    reject(m.validate_aas2, bad.pack())
    bad = deepcopy(ring)
    bad.reachabilities[0] = (*bad.reachabilities[0][:-2], 0, -1)
    reject(m.validate_aas2, bad.pack())
    reject(m.validate_aas2, patch(ring.pack(), 394, "I", 0xffffffff))
    # Force both a literal and an extended zero run, separated by more than the influence radius.
    sparse = np.concatenate([rect(i*180-9000, 0, i*180-8896, 128) for i in range(100)])
    nav = m.validate_aas2(m.encode_aas2(48, (-9100, 0, 0, 9100, 128, 256), [], sparse, sparse))
    assert any(t >= 192 for t, in nav.obstaclePVS) and nav.pvs(1) & 2 and not nav.pvs(1) & (1 << 100)


def lighting(m):
    for n in (1, 2, 4):
        data = m.encode_ambientsh([(128*(2*(i&1)-1), 128*(2*(i>>1)-1), 64) for i in range(n)],
                                  [[.02, .01, .005] + [0.]*24]*n)
        field = roundtrip(m.validate_ambientsh, data)
        assert len(field.samples) == n
        reject(m.validate_ambientsh, patch(data, 12, "I", 0))
        reject(m.validate_ambientsh, patch(data, 12, "I", 0x400000ff))
        reject(m.validate_ambientsh, patch(data, 12+32*len(field.nodes), "H", 0x7e00))
    assert any(len(set(row)) < len(row) and min(row) < 1 << 30 for row in field.nodes)


def stock(m):
    root = os.getenv("DOOM_INSTALL")
    if not root:
        print("Skipping stock module round trips. DOOM_INSTALL is unset.")
        return
    base = Path(root)
    if (base/"base").is_dir():
        base /= "base"
    checks = {".bcm": m.read_bcm, ".sbsp": m.read_sbsp, ".ambientsh": m.read_ambientsh,
              **{f".baas_monster{i}": m.read_aas2 for i in (48, 96, 128)}}
    found = set()
    for archive in ("snap_gameresources", "gameresources"):
        index = base/(archive+".pindex")
        if not index.exists():
            continue
        data = index.read_bytes()
        assert data[:4] == b"\x05SER"
        pos = 36
        for _ in range(struct.unpack_from(">I", data, 32)[0]):
            pos += 4
            fields = []
            for _ in range(3):
                length, = struct.unpack_from("<I", data, pos)
                pos += 4
                fields.append(data[pos:pos+length].rstrip(b"\0").decode("latin1").lower())
                pos += length
            offset, size, compressed = struct.unpack_from(">QII", data, pos)
            pos += 21
            if not size or "maps/modules/" not in fields[1]:
                continue
            for ext, reader in checks.items():
                if ext in found or not any(name.endswith(ext) for name in fields[1:]):
                    continue
                path = base/(archive + (".patch" if data[pos-1] else ".resources"))
                with path.open("rb") as f:
                    f.seek(offset)
                    raw = f.read(compressed)
                if compressed != size:
                    raw = zlib.decompressobj(-15).decompress(raw)
                assert len(raw) == size and reader(raw).pack() == raw, fields
                found.add(ext)
            if found == set(checks):
                break
    assert found == set(checks), f"Missing stock module payloads {set(checks)-found}"
    print("Stock module round trips passed", sorted(found))


def verify_rooms(temp, run, m, formats):
    collision(m)
    spec = sound(m)
    navigation(m)
    lighting(m)
    stock(m)
    for ext in formats:
        run("collision", "cube.obj" if ext == "obj" else "arm."+ext, "--name", "shape_"+ext)
    run("collision", "out/collision/body.bcm", "--validate")
    mesh = "out/meshes/obj.bmodel"
    run("collision", mesh, "--scale", "20", "--flip", "--module", "entry",
        "--flight=-120,-120,20,120,120,200")
    run("collision", "out/entry", "--validate")
    run("collision", mesh, "--contents", "0x400", success=False)
    spec["portals"] = [{"front": 2, "back": 1, "vertices": [[0, 0, 0], [0, 0, 256], [0, 256, 256], [0, 256, 0]]}]
    (temp/"elbow.json").write_text(json.dumps(spec))
    run("sbsp", "elbow.json")
    run("sbsp", "out/elbow.sbsp", "--validate")
    run("nav", "out/entry/_combo/world.bcm", "--classes", "48,96", "--name", "entry")
    run("nav", "out/entry.baas_monster48", "--validate")
    assert not (temp/"out/entry.baas_monster128").exists()
    (temp/"doors.json").write_text(json.dumps([{"facing": "south", "width": 320, "height": 224}]))
    run("collision", "cube.obj", "--scale", "1024", "--flip", "--module", "closed")
    run("nav", "out/closed/_combo/world.bcm", "--portals", "doors.json", "--check-join", success=False)
    run("collision", "cube.obj", "--scale", "1024", "--flip", "--module", "open", "--portal", "south,0,0,320,224")
    run("nav", "out/open/_combo/world.bcm", "--portals", "doors.json", "--name", "open", "--check-join")
    run("nav", "out/open.baas_monster128", "--validate", "--check-join")
    custom = m.validate_aas2((temp/"out/open.baas_monster128").read_bytes())
    assert custom.areaBounds[-1] == (-96, -576, 0, 96, -416, 0)
    lights = {"ambient": [.05, .04, .03], "lights": [
        {"type": "point", "position": [0, 0, 128], "radius": 128, "color": [1, 0, 0]},
        {"type": "sky", "color": [.01, .02, .03]}, {"type": "sun", "color": [0, 0, .5], "direction": [1, 0, 1]}]}
    (temp/"lights.json").write_text(json.dumps(lights))
    run("module", "cube.obj", "--scale", "1024", "--flip", "--name", "rooms/hub", "--portals", "four_way",
        "--title", "Four Way", "--sky", "sky", "--flight=-120,-120,20,120,120,200",
        "--ambient", "lights.json", dest="mod")
    root = temp/"mod/map-modules/rooms/hub"
    for name in ("walls_floor", "single_surface_walls", *(f"wall_{i}" for i in range(4))):
        assert (root/f"hub_{name}.bmodel").exists()
    for size in (48, 96, 128):
        nav = m.validate_aas2((root/f"hub.baas_monster{size}").read_bytes(), size)
        doors = list(m.nav_doors(nav))
        assert len(doors) == 4 and all(m.check_nav_join(nav, door) == 4 for door in doors)
        assert m.check_nav_join(nav, doors[1], nav, doors[0]) == 4
        r = size//2
        assert nav.areaBounds[-4] == (512-32-r, -192+r, 0, 512+r, 192-r, 0)
        reject(m.check_nav_join, nav, doors[0], nav, m.Door(doors[1].bounds, 1, 320))
    run("nav", str(root), "--validate", "--check-join")
    run("sbsp", str(root/"hub.sbsp"), "--validate", "--portals", "four_way")
    assert any(any(row[3:27]) for row in m.validate_ambientsh((root/"hub.ambientsh").read_bytes()).samples)
    run("module", "mod", "--validate")
    descriptor = (temp/"mod/mod.json").read_bytes()
    salt = json.loads(descriptor)["snapmap-plus"]["salt"]
    assert len(salt) == 8 and salt[0].isalpha() and salt.isalnum() and salt.islower() and salt != "zzstock0"
    # Compare the mod-root option with both the raw component forms and the complete room writer.
    options = ["--scale", "1024", "--flip", "--portals", "four_way"]
    paths = ["_combo/world.bcm", "hub_floor_collision.bcm", "volume_flight_0.bcm", "hub.sbsp",
             "hub.baas_monster48", "hub.baas_monster96", "hub.baas_monster128"]
    # The earlier --sky fixture deliberately removes the horizontal roof from collision.
    flight = ["--flight=-120,-120,20,120,120,200"]
    run("module", "cube.obj", "--name", "rooms/hub", *options, *flight, dest="enclosed")
    enclosed = temp/"enclosed/map-modules/rooms/hub"
    for tool in ("collision", "nav", "sbsp"):
        extra = flight if tool == "collision" else []
        out = run(tool, "cube.obj", "--room", "rooms/hub", *options, *extra, dest="components")
        assert "module.py --validate" in out and "--name rooms/hub" in out
        if tool == "collision":
            run(tool, "cube.obj", "--module", "rooms/hub", *options, *extra, dest="legacy/map-modules")
        else:
            run(tool, "cube.obj", "--name", "hub", *options, dest="legacy/map-modules/rooms/hub")
    for tree in ("legacy", "components"):
        component_root = temp/tree/"map-modules/rooms/hub"
        assert {p.relative_to(component_root).as_posix() for p in (temp/tree).rglob("*") if p.is_file()} == set(paths)
        for component in paths:
            assert (component_root/component).read_bytes() == (enclosed/component).read_bytes(), component
    run("collision", mesh, "--room", "hall", "--module", "hall", success=False)
    run("nav", mesh, "--room", "../hall", success=False)
    run("sbsp", mesh, "--room", "hall", "--name", "other", success=False)
    run("module", "cube.obj", "--name", "preview", *options, "--dry-run", dest="preview")
    assert not (temp/"preview").exists()
    run("module", "arm.glb", "--scale", "512", "--flip", "--name", "sealed", dest="mod")
    run("module", "mod", "--validate", "--name", "sealed")
    assert descriptor == (temp/"mod/mod.json").read_bytes()
    assert b"portalInfoDefault" not in (temp/"mod/decls/snapmoduleinfo/sealed.decl").read_bytes()
    (root/"hub_wall_2.bmodel").unlink()
    run("module", "mod", "--validate", "--name", "rooms/hub", success=False)
