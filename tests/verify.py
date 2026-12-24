"""Exercise the extracted downloads in a temporary folder. Optional local exports and PC textures extend the checks."""
import argparse
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import re
import shutil
import struct
import subprocess
import sys
from tempfile import TemporaryDirectory
import wave
from zipfile import ZipFile

import numpy as np
from PIL import Image

from fixture import samples
from rooms import verify_rooms

HERE = Path(__file__).resolve().parent
MOD_GUIDE = "docs/mod-assembly.md"
SOURCE = "https://github.com/doom-snapmap/snapmap-converters/blob/main/"
EXPECTED = {"bmodel", "md6", "animation", "rebind", "breakable", "particle", "collision", "sbsp", "nav", "module",
            "texture", "material", "vmtr", "cubemap", "decal", "icon", "wem"}


def load_script(path):
    # Read each output with its own packaged parser. No source tree is on the converter's path.
    spec = importlib.util.spec_from_file_location("test_" + path.stem, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def first_pixel(data):
    # Decode a BC3 block with Pillow for an independent color check.
    return Image.frombytes("RGBA", (16, 16), data, "bcn", 3).getpixel((0, 0))


def command(argv, root, *, success=True):
    # A Windows pipe may use a different encoding from the locale. Isolated Python ignores the override.
    encoding = None if "-I" in argv else os.getenv("PYTHONIOENCODING", "").partition(":")[0] or None
    result = subprocess.run(argv, cwd=root, capture_output=True, text=True, encoding=encoding,
                            errors="replace", timeout=300)
    if (result.returncode == 0) != success:
        raise RuntimeError(f"{argv}\n{result.stdout[-1800:]}\n{result.stderr[-1800:]}")
    assert "Traceback (most recent call last)" not in result.stderr, result.stderr
    return result.stdout


def verify_guides(bundle):
    """Check the instructions a mod author receives in the downloaded bundle."""
    prefix = "doom2016-community-converters/"
    readme = bundle.read(prefix + "README.md").decode("utf-8")
    links = re.findall(r"\]\(([^)]+)\)", readme)
    for url in links:
        if not url.startswith("https://"):
            assert prefix + url in bundle.namelist(), url
    assert {f"doom2016-{tool}.zip" for tool in EXPECTED} <= set(links)
    assert links[-1] == MOD_GUIDE
    assert SOURCE + "docs/contributing.md" in links

    # Read the example's files directly from the Markdown so the test follows the printed instructions.
    guide = bundle.read(prefix + MOD_GUIDE).decode("utf-8")
    sections = dict(re.findall(r"^### Create `([^`]+)`\n(.*?)(?=^##|\Z)", guide, re.M | re.S))

    def example(path):
        return sections[path].split("```", 2)[1].split("\n", 1)[1]

    descriptor = json.loads(guide.split("```json\n", 1)[1].split("```", 1)[0])
    assert set(descriptor) == {"name", "description", "author", "tags"}
    prop = example("entities/panel.decl")
    assert all(key in prop for key in ("type prop", 'model "meshes/panel.bmodel"', 'icon "materials/icons/panel"',
                                       'name "Wall Panel"', 'category "Workshop Props"', "collision yes"))
    guard = example("entities/guard.decl")
    assert all(key in guard for key in ("type enemy", "toybox yes", "head_joint Head", 'model "meshes/actors/guard.md6"'))
    assert set(re.findall(r"^\| `(\w+)` \|", guide, re.M)) == EXPECTED
    assert 'animation "animations/rifle/fire.md6anim"' in guide and "at 3 fire" in guide
    assert "py icon.py panel_icon.png $mod --name panel" in guide


def verify_rig_reports(temp, run, read, md6, anim):
    """Round-trip the names authors copy into declarations and check source versus cooked frame timing."""
    scene = json.loads((temp/"arm.gltf").read_text())
    scene["nodes"][1]["name"] = "\u00c9paule.A"
    scene["nodes"][2]["name"] = "Head.Joint_L"
    action = scene["animations"][0]
    action["name"] = "Robot|Fire Left"
    scene["animations"].append(dict(action, name="Idle"))
    source = "custom_rig.gltf"
    scene["buffers"][0]["uri"] = "custom_rig.bin"
    samples = scene["accessors"][action["samplers"][0]["input"]]
    offset = scene["bufferViews"][samples["bufferView"]]["byteOffset"]
    data = bytearray((temp/"arm.bin").read_bytes())
    samples["max"] = [0.05]
    struct.pack_into("<3f", data, offset, 0, .025, .05)
    (temp/source).write_text(json.dumps(scene))
    (temp/"custom_rig.bin").write_bytes(data)
    model = ["--mod", "mod.json", "--name", "weapons/left", "--clip", "shoot=left/fire"]
    report = run("md6", source, *model)
    path = "meshes/weapons/left.bmd6skl"
    assert md6.joint_table(read(path))[-1] == ("Head.Joint_L", 1)
    profile = anim.profile_from_bmd6skl(read(path), b"md6/mods/demo1234/weapons/left.md6skl")
    assert profile.joint_indices["\u00c9paule.A"] == profile.resolve_joint("\u00e9paule.a") == 1
    assert profile.joint_indices["Head.Joint_L"] == profile.resolve_joint(" head.joint_l ") == 2
    assert "Clip alias shoot -> animations/left/fire.md6anim" in report
    assert b'anim "animations/left/fire.md6anim"' in read("meshes/weapons/left.md6.decl")
    assert 'Action "Idle"' in report
    clip = ["--mod", "mod.json", "--rig", "weapons/left", "--skeleton", "out/"+path, "--name", "left/fire"]
    run("animation", source, *clip, success=False)
    run("animation", source, *clip, "--action", "robot|fire left", success=False)
    result = run("animation", source, *clip, "--action", "Robot|Fire Left", "--fps", "60", "--start", "2", "--end", "4")
    for out in (report, result):
        names = json.loads(out.split("Cooked joints in order: ", 1)[1].splitlines()[0])
        assert names == ["origin", "\u00c9paule.A", "Head.Joint_L"]
        assert 'Action "Robot|Fire Left": 3 source key times' in out and "source key rate 40 fps" in out, out
    assert "3 frames at 60 fps" in result and "cooked frames 1 through 3" in result
    info = anim.verify_player_clip(read("animations/left/fire.bmd6anim"))
    assert info["skel"] == "md6/mods/demo1234/weapons/left.md6skl"
    assert (info["num_frames"], info["frame_rate"]) == (3, 60)
    # Uneven keys have no single frame rate. A preview must leave all existing outputs untouched.
    struct.pack_into("<3f", data, offset, 0, .01, .05)
    (temp/"custom_rig.bin").write_bytes(data)
    decl = temp/"out/meshes/weapons/left.md6.decl"
    decl.write_text("hand-edited")
    preview = run("md6", source, *model, "--dry-run", "--force")
    assert "source fps unknown (variable key spacing)" in preview
    assert preview.count("Would replace") == 3 and decl.read_text() == "hand-edited"
    tracks = {"num_frames": 2, "fps": 24, "translations": {"Head.Joint_L": [[0, 1, 0], [0, 2, 0]]}}
    (temp/"head.json").write_text(json.dumps(tracks))
    result = run("animation", "head.json", "--skeleton", "out/"+path, "--rig", "weapons/left", "--mod", "mod.json")
    assert "2 source frames at 24 fps" in result and "Head.Joint_L" in result


def verify(args, temp):
    checked = set()
    scripts = {}
    for entry in (args.dist / "SHA256SUMS.txt").read_text().splitlines():
        checksum, filename = entry.split()
        path = args.dist / filename
        assert hashlib.sha256(path.read_bytes()).hexdigest() == checksum
        name = path.stem.removeprefix("doom2016-")
        with ZipFile(path) as archive:
            assert archive.testzip() is None
            assert all(item.startswith(path.stem + "/") and ".." not in item.split("/") for item in archive.namelist())
            archive.extractall(temp)
        scripts[name] = temp / path.stem / (name + ".py")
        assert (scripts[name].parent / "README.md").stat().st_size > 1200
        assert (scripts[name].parent / "LICENSE").is_file()
        help_flag = command([sys.executable, "-I", "-S", scripts[name], "--help"], temp)
        help_cmd = command([sys.executable, "-I", "-S", scripts[name], "help"], temp)
        assert help_flag == help_cmd and all(s in help_cmd for s in ("\nUses\n", "\nExamples\n", "\nOptions\n")), name
        assert "--dry-run" in help_cmd
        if name in {"collision", "nav", "sbsp"}:
            assert "--room" in help_cmd and "map-modules/" in help_cmd
        assert "bpy" not in scripts[name].read_text(encoding="utf-8")
        readme = (scripts[name].parent / "README.md").read_text(encoding="utf-8")
        assert "Quick command" in readme
        assert SOURCE + MOD_GUIDE in readme
    assert set(scripts) == EXPECTED
    with ZipFile(args.dist / "doom2016-community-converters.zip") as bundle:
        verify_guides(bundle)
        for key in [*(script.parent.name + ".zip" for script in scripts.values()), "README.md", MOD_GUIDE, "SHA256SUMS.txt"]:
            assert bundle.read("doom2016-community-converters/" + key) == (args.dist / key).read_bytes()

    bimage = load_script(scripts["texture"])
    bmodel = load_script(scripts["bmodel"])
    ima = load_script(scripts["wem"])
    anim = load_script(scripts["animation"])
    assert (scripts["vmtr"].parent / "native/idjxr/LICENSE").is_file()
    if sys.platform == "win32":
        # Let Windows release the DLL when the child exits, before removing the temporary folder.
        probe = "import runpy, sys; runpy.run_path(sys.argv[1])['dll']().hdp_decode"
        command([sys.executable, "-P", "-c", probe, scripts["vmtr"]], temp)

    def sample(raw):
        clip = anim.AnimBlob(anim.parse_container(raw)["blob"], ">")
        return [anim.decode_frame(clip, i, "msb_stored", "contiguous") for i in range(clip.h["numFrames"])]

    def run(tool, source, *options, success=True, dest="out"):
        cmd = [sys.executable, "-P", scripts[tool]]
        output = command([*cmd, source, dest, *options], temp, success=success)
        if success:
            checked.add(tool)
        print(f"{tool} {source} {'passed' if success else 'rejected as expected'}", flush=True)
        return output

    folder = temp / "out"

    def read(path):
        return (folder / path).read_bytes()

    (temp / "mod.json").write_text(json.dumps({"name":"Test", "snapmap-plus":{"format":2,"salt":"demo1234"}}))
    art = Image.new("RGBA", (17, 79), (204, 100, 10, 200))
    art.save(temp / "orange.png")
    Image.new("RGB", (16, 16), (128, 128, 255)).save(temp / "n.png")
    for fmt, fmt_id in [("bc1", 10), ("bc3", 11), ("bc7", 23), ("rgba8", 3)]:
        src = "n.png" if fmt_id == 10 else "orange.png"
        run("texture", src, "--name", fmt, "--format", fmt, "--material")
        image = bimage.parse(read(f"images/{fmt}.bimage"))
        assert image.fmt == fmt_id
        for m in image.mips:
            size = m.width*m.height*4 if fmt_id == 3 else ((m.width+3)//4)*((m.height+3)//4)*(8 if fmt_id == 10 else 16)
            assert len(m.data) == size
        if fmt_id == 3:
            assert image.mips[0].data == art.tobytes()
    run("texture", "orange.png", "--name", "glow", "--emissive", "1", "--single")
    run("texture", "orange.png", "--format", "bc1", success=False)
    run("texture", "orange.png", "--name", "../bad", success=False)
    run("texture", "orange.png", "--name", "bc3", success=False)
    run("icon", "orange.png")
    tile = bimage.parse(read("images/icons/orange.bimage"))
    assert (tile.width, tile.height, tile.fmt, len(tile.mips)) == (256, 256, 11, 1)
    assert b'guiblend' in read("materials/icons/orange.decl")
    run("material", "orange.png", "--normal", "n.png", "--orm", "orange.png", "--name", "paint")
    assert b'outsidenonvmtr' in read("materials/paint.decl")
    normal = bimage.parse(read("images/paint_normal.bimage"))
    pix = first_pixel(normal.mips[0].data)
    assert abs(pix[1]-128) <= 4 and pix[2] > 250 and pix[3] == 128
    run("decal", "n.png", "--normal", "n.png", "--specular", "n.png")
    assert read("atlases/decals/decals/n.bimage") == read("images/decals/n.bimage")
    assert bimage.parse(read("images/decals/n.bimage")).fmt == 23
    (temp / "sky").mkdir()
    for i, stem in enumerate(bimage.CUBE_FACES):
        Image.new("RGB", (16, 16), (i*40, 50, 10)).save(temp / "sky" / (stem + ".png"))
    run("cubemap", "sky", "--sky")
    cube = bimage.parse(read("images/sky.bimage"))
    assert cube.texture_type == 2 and len(cube.mips) == 18
    for i, mip in enumerate(cube.mips[:6]):
        assert abs(first_pixel(mip.data)[0]-i*40) < 8
    for height in [24, 64]:
        (temp / "body.json").write_text(json.dumps({"radius":12, "height":height}))
        run("collision", "body.json", "--force")
        shape = read("collision/body.bcm")
        assert shape[:4] == shape[-4:] == b"BCM8" and struct.unpack_from(">I", shape, 57)[0] == 7
    pcm = np.zeros((301, 2), np.int16)
    pcm[64, 0], pcm[128, 1] = 5000, -3111
    with wave.open(str(temp / "tap.wav"), "wb") as output:
        output.setparams((2, 2, 48000, 301, "NONE", ""))
        output.writeframes(pcm.tobytes())
    run("wem", "tap.wav")
    media = ima.parse_wem(read("tap.wem"))
    assert media['rate'] == 48000 and media['channels'] == 2
    assert np.array_equal(ima.decode(media["data"], 2, 301)[::64], pcm[::64])

    (temp / "nod.json").write_text(json.dumps({"profile":"mp_male", "num_frames":3,
        "rotations":{"head":[[0,0,0,1],[.087156,0,0,.996195],[0,0,0,1]]}}))
    assert "3 source frames at 30 fps (default)" in run("animation", "nod.json")
    assert len(sample(read("animations/nod.bmd6anim"))) == 3

    # Mimic an isolated stock prop with one inline surface and an empty remap table.
    stock = "models/mapobjects/prop/arcademachine"
    corners = [(0, 0, 0), (0, 1, 0), (1, 0, 0)]
    verts = [bmodel.make_vertex(p, p[:2], [128, 128, 255, 0], [255, 128, 128, 0]) for p in corners]
    draw = bmodel.DrawSurface(stock.encode(), verts, [0, 1, 2], (0, 0, 0), (1, 1, 0))
    raw = bmodel.emit_surfaces(bmodel.EDITOR_HEADER, [draw])
    raw = raw[:-(20 + len(stock))] + bytes(4)
    (temp / "triangle.bmodel").write_bytes(raw)
    assert stock in run("rebind", "triangle.bmodel")
    assert not (folder / "meshes/triangle.bmodel").exists()
    run("rebind", "triangle.bmodel", "--replace", stock + "=materials/paint", "--mod", "mod.json")
    result = bmodel.parse_surfaces(read("meshes/triangle.bmodel"))
    assert not result["ranges"] and result["surfaces"][0]["material"] == b"mods/demo1234/paint"
    assert result["surfaces"][0]["verts"] == verts

    # Optionally repeat with the same test scene exported by a real DCC, including FBX.
    if args.samples:
        for name in ("cube.obj", "cube.mtl", "arm.fbx", "arm.glb", "arm.gltf", "arm.bin"):
            shutil.copyfile(args.samples / name, temp / name)
    else:
        samples(temp)
    formats = ["obj", "glb", "gltf"] + (["fbx"] if args.samples else [])
    md6 = load_script(scripts["md6"])
    dmodel = load_script(scripts["breakable"])
    # Export the same rig in three formats. Check winding, scale, weights and sampled motion.
    # A plain command defaults to out/ and reads the material even without an MTL.
    (temp / "My Prop.obj").write_text("# test exported by SnapMap+ from DOOM (2016)\n" +
        (temp / "cube.obj").read_text().replace("mtllib cube.mtl", "").replace("Paint", stock))
    command([sys.executable, "-P", scripts["bmodel"], "My Prop.obj"], temp)
    obj = bmodel.parse_surfaces(read("meshes/my_prop.bmodel"))["surfaces"][0]
    assert obj["material"] == stock.encode()
    assert np.allclose(np.ptp([struct.unpack_from(">3f", v) for v in obj["verts"]], axis=0), 1.)
    # Using a mod as the output must only read its existing identity.
    (folder / "mod.json").write_bytes((temp / "mod.json").read_bytes())
    hint = run("bmodel", "cube.obj", "--name", "props/test", "--material", "materials/paint")
    assert 'model "meshes/props/test.bmodel"' in hint and "type prop" in hint
    embedded = bmodel.parse_surfaces(read("meshes/props/test.bmodel"))["surfaces"][0]["material"]
    assert embedded == b"mods/demo1234/paint" and read("mod.json") == (temp / "mod.json").read_bytes()
    (temp / "foreign.json").write_text(json.dumps({"snapmap-plus": {"salt": "real1234"}}))
    run("bmodel", "cube.obj", "--mod", "foreign.json", "--material", "materials/paint", success=False)
    for bad in ("zzstock0", "ABCDEF90", "1bad1234", "short"):
        (folder / "mod.json").write_text(json.dumps({"snapmap-plus": {"salt": bad}}))
        run("bmodel", "cube.obj", "--material", "materials/paint", success=False)
    (folder / "mod.json").unlink()
    command([sys.executable, "-I", "-S", scripts["bmodel"], "cube.obj"], temp, success=False)
    command([sys.executable, "-I", "-S", scripts["animation"], "nod.json", "json-only"], temp)
    run("animation", "cube.obj", success=False)
    run("animation", "arm.glb", "--action", "NoSuchAction", success=False)
    trimmed = run("animation", "arm.glb", "--name", "trim", "--start", "5", "--end", "15")
    assert "frames 5 to 15" in trimmed and "cooked frames 1 through 11" in trimmed
    assert len(sample(read("animations/trim.bmd6anim"))) == 11
    for ext in formats:
        source = "cube.obj" if ext == "obj" else "arm." + ext
        run("bmodel", source, "--name", ext, "--slot", "Paint=materials/paint", "--mod", "mod.json")
        static = bmodel.parse_surfaces(read(f"meshes/{ext}.bmodel"))["surfaces"][0]
        assert static["material"] == b"mods/demo1234/paint" and static["ni"] == 36
        pts = np.array([struct.unpack_from(">3f", v) for v in static["verts"]])
        normals = np.array([list(v[20:23]) for v in static["verts"]]) / 127.5 - 1
        ids = np.array(static["indices"]).reshape(-1, 3)
        a, b, c = pts[ids].transpose(1,0,2)
        assert np.all(np.sum(np.cross(b-a, c-a) * normals[ids[:,0]], axis=1) < 0)
        assert np.allclose(np.ptp(pts, axis=0), 1/.01905, atol=.001)
        clip = [] if ext == "obj" else ["--clip", f"move=clips/{ext}"]
        report = run("md6", source, "--name", f"rig/{ext}", "--mod", "mod.json", *clip)
        target = f"meshes/rig/{ext}.bmd6skl"
        skel = read(target)
        joints = md6.joint_table(skel)
        assert json.dumps([name for name, _ in joints]) in report
        mesh = md6.parse_mesh(read(f"meshes/rig/{ext}.bmd6model"))
        assert mesh.skeleton_name == f"md6/mods/demo1234/rig/{ext}.md6skl".encode()
        if ext == "obj":
            assert joints == [("origin", -1)]
            continue
        assert f"animations/clips/{ext}.md6anim".encode() in read(f"meshes/rig/{ext}.md6.decl")
        assert joints == [("origin", -1), ("stand", 0), ("lever", 1)], joints
        vertex = mesh.meshes[0].verts
        assert vertex[28:30] == bytes((2, 1)) and abs((vertex[27]&127)/254-.25)<.003
        summary = run("animation", source, "--name", f"clips/{ext}", "--mod", "mod.json", "--rig", f"rig/{ext}",
                      "--skeleton", "out/"+target, "--fps", "30")
        assert json.dumps([name for name, _ in joints]) in summary
        assert f'animation "animations/clips/{ext}.md6anim"' in summary
        if not args.samples:
            assert all('Action "Move": 3 source key times' in result for result in (report, summary))
            assert "71 frames at 30 fps" in summary
        raw = read(f"animations/clips/{ext}.bmd6anim")
        c = anim.parse_container(raw)
        assert c["skel"] == mesh.skeleton_name and struct.unpack_from(">H", c["blob"], 0x92)[0] == md6._parse(skel)["crc"]
        frames = sample(raw)
        positions = np.array([t[2] for _, t in frames])
        distance = np.linalg.norm(positions - positions[0], axis=1)
        rot = np.array([r[2] for r, _ in frames])
        angle = 2*np.arccos(np.clip(np.abs(rot @ rot[0]), 0, 1))
        print(ext, len(frames), distance.max(), distance[-1], angle.max(), angle[-1], flush=True)
        assert abs(len(frames)-71) <= 2 and abs(distance.max()-.6/.01905) < .4 and abs(distance[-1]-.25/.01905) < .4
        assert abs(angle.max()-.6)<.01 and abs(angle[-1]-.25)<.01
    run("rebind", "out/meshes/obj.bmodel", "--name", "fixed", "--replace", "mods/demo1234/paint=colors/white")
    repaired = bmodel.parse_surfaces(read("meshes/fixed.bmodel"))
    assert repaired["ranges"][0][0] == repaired["surfaces"][0]["material"] == b"colors/white"
    run("rebind", "out/meshes/obj.bmodel", "--replace", "c:/placeholder=colors/white", success=False)
    for suffix in ("obj", "mtl"):
        data = (temp / f"cube.{suffix}").read_text()
        (temp / f"auto.{suffix}").write_text(data.replace("cube.mtl", "auto.mtl").replace("Paint", stock))
    run("bmodel", "auto.obj")
    assert bmodel.parse_surfaces(read("meshes/auto.bmodel"))["surfaces"][0]["material"] == stock.encode()
    run("bmodel", "auto.obj", "--name", "bad", "--material", "c:/placeholder", success=False)
    run("breakable", "cube.obj")
    broken = dmodel.parse(read("meshes/cube.dmodel"))
    assert len(broken.hulls) == 1 and len(broken.hulls[0].verts) == 8
    run("particle", "cube.obj")
    magic, stamp, n = struct.unpack_from(">4sII", read("meshes/cube.pmodel"))
    assert magic == b"\x01LMP" and n == 24
    (temp / "custom.json").write_text(json.dumps({"num_frames":3, "translations":{"lever":[[0,0,0],[1,2,3],[0,0,0]]}}))
    run("animation", "custom.json", "--skeleton", "out/meshes/rig/glb.bmd6skl", "--mod", "mod.json", "--rig", "rig/glb")
    assert sample(read("animations/custom.bmd6anim"))[1][1][2] == [1,2,3]
    if not args.samples:
        verify_rig_reports(temp, run, read, md6, anim)

    # Attach-tag empties sharing a bone's name must not collide with joints or animation tracks.
    tagged = json.loads((temp / "arm.gltf").read_text())
    tagged["nodes"].append({"name": "lever", "extras": {"doomAttachTag": True, "joint": "lever"}})
    tagged["nodes"][2]["children"] = [len(tagged["nodes"]) - 1]
    (temp / "arm_tagged.gltf").write_text(json.dumps(tagged))
    run("md6", "arm_tagged.gltf", "--name", "rig/tagged", "--mod", "mod.json")
    assert md6.joint_table(read("meshes/rig/tagged.bmd6skl")) == [("origin", -1), ("stand", 0), ("lever", 1)]
    run("animation", "arm_tagged.gltf", "--name", "clips/tagged", "--mod", "mod.json", "--rig", "rig/tagged",
        "--skeleton", "out/meshes/rig/tagged.bmd6skl", "--fps", "30")
    assert len(sample(read("animations/clips/tagged.bmd6anim"))) == len(frames)

    # Two actual skin joints sharing a name must still be rejected.
    dup_joints = json.loads((temp / "arm.gltf").read_text())
    dup_joints["nodes"][1]["name"] = "lever"
    (temp / "arm_dup.gltf").write_text(json.dumps(dup_joints))
    run("md6", "arm_dup.gltf", "--name", "rig/dup", "--mod", "mod.json", success=False)

    # Legacy Snapmap+ game-unit GLTFs keep 1.0 units; meter-marked Snapmap+ GLTFs apply UNITS_PER_METRE.
    legacy_gltf = json.loads((temp / "arm.gltf").read_text())
    legacy_gltf["asset"]["generator"] = "SnapMap+ Asset Workbench"
    (temp / "legacy_sm.gltf").write_text(json.dumps(legacy_gltf))
    run("bmodel", "legacy_sm.gltf", "--name", "legacy_sm", "--slot", "Paint=colors/white")
    legacy_pts = np.array([struct.unpack_from(">3f", v) for v in bmodel.parse_surfaces(read("meshes/legacy_sm.bmodel"))["surfaces"][0]["verts"]])
    assert np.allclose(np.ptp(legacy_pts, axis=0), 1., atol=.001)
    legacy_gltf["nodes"][0]["extras"] = {"doomUnits": "meters"}
    (temp / "meters_sm.gltf").write_text(json.dumps(legacy_gltf))
    run("bmodel", "meters_sm.gltf", "--name", "meters_sm", "--slot", "Paint=colors/white")
    meter_pts = np.array([struct.unpack_from(">3f", v) for v in bmodel.parse_surfaces(read("meshes/meters_sm.bmodel"))["surfaces"][0]["verts"]])
    assert np.allclose(np.ptp(meter_pts, axis=0), 1/.01905, atol=.001)

    verify_rooms(temp, run, load_script(scripts["module"]), formats)

    if args.vt:
        for path in ("textures/exterior/walls/ind_panels_exterior_wc", "textures/mp/mp_graphite/ca_mp_graphite_hangar_trim_y",
                     "models/mapobjects/doors/industrial/industrial_airlock_sm_frame_org", "models/mapobjects/prop/arcademachine"):
            name = path.split("/")[-1]
            result = run("vmtr", args.vt, path, "--mip", str(args.mip), "--name", name)
            print(result.splitlines()[1])
            image = bimage.parse(read(f"images/{name}_albedo.bimage"))
            assert image.width == (3840 if path.startswith("textures/") else 1920) >> args.mip
            assert len(set(image.mips[0].data)) > 128
    else:
        print("Skipping installed atlas samples. Supply --vt to include them.")
        scripts.pop("vmtr")
    assert set(scripts) == checked
    print("Passed:", len(checked), sorted(checked))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("dist", type=Path)
    parser.add_argument("--samples", type=Path)
    parser.add_argument("--vt", type=Path)
    parser.add_argument("--mip", type=int, default=2)
    options = parser.parse_args()
    if not __debug__:
        parser.error("Run tests without -O so assertions are enabled")
    if options.vt:
        options.vt = options.vt.resolve()
    with TemporaryDirectory(prefix="assets-") as work:
        verify(options, Path(work))
