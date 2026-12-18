"""Make small, original OBJ, glTF and GLB inputs for testing without any modeling software."""
import json
import math
import struct

import numpy as np


def samples(folder):
    # Give the cube four separate vertices per side to exercise hard edges and UV seams.
    positions, normals, uvs, indices = [], [], [], []
    for axis in range(3):
        for sign in (-1, 1):
            normal = np.eye(3)[axis] * sign
            right = np.eye(3)[(axis+1) % 3]
            up = np.cross(normal, right)
            start = len(positions)
            for u, v in ((0, 0), (1, 0), (1, 1), (0, 1)):
                positions.append([0, .5, 0] + normal*.5 + right*(u-.5) + up*(v-.5))
                normals.append(normal)
                uvs.append((u, v))
            indices.extend(start + n for n in (0, 1, 2, 0, 2, 3))
    obj = ["mtllib cube.mtl", "o Cube"]
    for tag, values in (("v", positions), ("vt", uvs), ("vn", normals)):
        obj.extend(tag + " " + " ".join(map(str, row)) for row in values)
    obj.append("usemtl Paint")
    for i in range(0, len(indices), 3):
        obj.append("f " + " ".join(f"{j+1}/{j+1}/{j+1}" for j in indices[i:i+3]))
    (folder / "cube.obj").write_text("\n".join(obj) + "\n", encoding="ascii")
    (folder / "cube.mtl").write_text("newmtl Paint\nKd 1 1 1\n", encoding="ascii")

    data = bytearray()
    views, accessors = [], []

    def add(rows, kind, dtype="<f4"):
        array = np.array(rows, dtype=dtype)
        data.extend(bytes(-len(data) % 4))
        views.append(dict(buffer=0, byteOffset=len(data), byteLength=array.nbytes))
        data.extend(array.tobytes())
        entry = dict(bufferView=len(views)-1, componentType=5126 if dtype == "<f4" else 5123,
                     count=len(rows), type=kind)
        if kind == "SCALAR" or not accessors:
            entry.update(min=array.min(axis=0).reshape(-1).tolist(), max=array.max(axis=0).reshape(-1).tolist())
        accessors.append(entry)
        return len(accessors)-1

    # Each corner is attached to both joints. Only the lever moves.
    attrs = dict(POSITION=add(positions, "VEC3"), NORMAL=add(normals, "VEC3"), TEXCOORD_0=add(uvs, "VEC2"),
                 JOINTS_0=add([[0, 1, 0, 0]]*24, "VEC4", "<u2"), WEIGHTS_0=add([[.25, .75, 0, 0]]*24, "VEC4"))
    primitive = dict(attributes=attrs, indices=add(indices, "SCALAR", "<u2"), material=0)
    inverse = np.eye(4)
    inverse[1, 3] = -.5
    matrices = add([np.eye(4), inverse.T], "MAT4")
    times = add([0, 35/30, 70/30], "SCALAR")
    amounts = (0, .6, -.25)
    translations = add([[v, .5, 0] for v in amounts], "VEC3")
    rotations = add([[0, 0, math.sin(v/2), math.cos(v/2)] for v in amounts], "VEC4")
    clip = dict(name="Move", samplers=[dict(input=times, output=i) for i in [translations, rotations]],
                channels=[dict(sampler=i, target=dict(node=2, path=name))
                          for i, name in enumerate(("translation", "rotation"))])
    doc = dict(asset=dict(version="2.0"), scene=0, scenes=[dict(nodes=[0, 1])],
               nodes=[dict(name="Cube", mesh=0, skin=0), dict(name="stand", children=[2]),
                      dict(name="lever", translation=[0, .5, 0])],
               skins=[dict(joints=[1, 2], inverseBindMatrices=matrices, skeleton=1)],
               meshes=[dict(primitives=[primitive])], materials=[dict(name="Paint")], animations=[clip],
               buffers=[dict(byteLength=len(data))], bufferViews=views, accessors=accessors)
    # GLB stores the same buffers inside two aligned chunks.
    text = json.dumps(doc).encode("ascii")
    text += b" " * (-len(text) % 4)
    header = struct.pack("<4sIII4s", b"glTF", 2, 28+len(text)+len(data), len(text), b"JSON")
    (folder / "arm.glb").write_bytes(header + text + struct.pack("<I4s", len(data), b"BIN\0") + data)
    doc["buffers"][0]["uri"] = "arm.bin"
    (folder / "arm.bin").write_bytes(data)
    (folder / "arm.gltf").write_text(json.dumps(doc), encoding="ascii")
