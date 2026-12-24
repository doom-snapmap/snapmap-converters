from dataclasses import dataclass, field
from typing import List
# ---
def configure():
    p = model_options("Cook an MD6 model and skeleton. List exact joints, exported actions and source key timing.")
    p.add_argument("--clip", action="append", default=[], metavar="ALIAS=STEM",
                   help="map a lowercase alias to a clip stem, e.g. idle=robot/idle. Cook each clip with animation.py")
    p.add_argument("--limit-weights", action="store_true", help="keep the four strongest influences per vertex")
    return describe(
        p,
        "Rigged FBX, GLB or glTF, or rigid OBJ",
        "meshes/<name>.bmd6model, meshes/<name>.bmd6skl, meshes/<name>.md6.decl",
        "py md6.py robot.glb",
        r"py md6.py robot.fbx .\my-mod --name actors/robot --material materials/robot/body --clip idle=robot/idle",
    )


def bindings(draw, rig, args):
    mesh = draw.mesh
    weights = [[] for _ in range(mesh.num_vertices)]
    for bone in mesh.bones:
        if not bone.num_weights:
            continue
        joint = rig.names.index(bone.node_name or bone.name)
        for vertex, weight in zip(bone.weight_vertex_ids, bone.weights, strict=True):
            if not math.isfinite(weight) or weight < 0:
                raise ValueError(f"{draw.obj.name}: invalid weight at vertex {vertex}")
            if weight:
                weights[vertex].append((joint, weight))
    # A rigid attachment follows its closest ancestor joint. An ordinary OBJ uses origin.
    parent = draw.node_index
    while parent >= 0 and parent not in rig.lookup:
        parent = rig.scene.nodes[parent].parent
    rigid = rig.lookup.get(parent, 0)
    truncated = 0
    skin = []
    for index, influences in enumerate(weights):
        if not mesh.bones:
            influences = [(rigid, 1.)]
        if not influences:
            raise ValueError(f"{draw.obj.name}: vertex {index} has no bone weights")
        if len(influences) > 4:
            if not args.limit_weights:
                raise ValueError(f"{draw.obj.name}: vertex {index} has more than four weights. Reduce them or use --limit-weights.")
            influences = sorted(influences, key=lambda pair: -pair[1])[:4]
            truncated += 1
        # Normalize before dividing the three secondary influences between two packed bytes.
        total = sum(w for _, w in influences)
        skin.append(_skin([(j, w / total) for j, w in influences], 0))
    if truncated:
        print(f"Warning: reduced {truncated} split vertices to four influences")
    return skin


def convert(args):
    scene = load_scene(args)
    rig = get_rig(scene)
    skeleton = cook_skeleton(rig, args.scale)
    for clip in scene.data.animations:
        report_action(clip)
    surfaces, materials = [], {}
    for i, d in enumerate(read_draws(scene, args)):
        skin = bindings(d, rig, args)
        # Each draw stores local indices relative to a 16-joint boundary.
        low = min(min(indices) for indices, _, _ in skin) & ~15
        high = max(max(indices) for indices, _, _ in skin)
        verts = []
        for j, (indices, w1, w23) in enumerate(skin):
            verts.append((d.positions[j], d.uvs[j], d.normals[j], d.tangents[j],
                          int(d.signs[j]) | w1, bytes(n-low for n in indices), w23))
        key = f"surface_{i}"
        materials[key] = d.material.encode()
        surfaces.append(dict(name=key, verts=verts, idx=d.faces.ravel().tolist(),
                             target_joint_window=(low, high - low + 1)))
    model, (bmin, bmax) = build_2016(surfaces, skeleton_path(args), b"", real_bindings=True,
                                     num_skl_joints=len(rig.names), material_of=materials)
    span = max(b - a for a, b in zip(bmin, bmax))
    if args.scale != 1.0 and span > 1000.0:
        print(f"Warning: cooked model spans {span:.0f} DOOM units. Pass --scale 1 if exported in game units.")
    body = serialize_mesh(model)
    if serialize_mesh(parse_mesh(body)) != body:
        raise ValueError("Mesh readback failed")
    stem = f"meshes/{args.name}"
    ref = stem if args.mod else f"md6/{args.name}"
    aliases = {}
    for arg in args.clip:
        alias, sep, path = arg.partition("=")
        if not sep or asset_name(alias) in aliases:
            raise ValueError("Each --clip needs a unique alias and path, e.g. idle=robot/idle")
        prefix = "animations/" if args.mod else "md6/"
        aliases[alias] = prefix + asset_name(path) + ".md6anim"
    clips = "".join('        alias {\n' + f'            name "{alias}"\n            anim "{path}"\n'
                    + '        }\n' for alias, path in aliases.items())
    decl = ('{\n    init {\n' + f'        mesh "{ref}.md6mesh"\n'
            '        offset ( 0 0 0 )\n        calcRefBoundsFromJoints 0\n    }\n'
            '    userProps {\n    }\n    jointGroups {\n    }\n    events {\n    }\n    aliases {\n'
            + clips + '    }\n'
            + md6def_tail() + '}\n')
    print(f"Embedded skeleton: {model.skeleton_name.decode()}")
    for alias, path in aliases.items():
        print(f"Clip alias {alias} -> {path}")
    if args.mod:
        args.next_step = (f'Use model "{stem}.md6" in a weapon viewmodel or enemy declaration. '
                          f'For animation.py use --rig {args.name} --skeleton "{args.output/stem}.bmd6skl".')
    else:
        args.next_step = "For Snapmap+, convert again with a refreshed mod folder as output or pass --mod."
    return {stem + ".bmd6model": body, stem + ".bmd6skl": skeleton, stem + ".md6.decl": decl}
