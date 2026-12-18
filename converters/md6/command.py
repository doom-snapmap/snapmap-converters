from dataclasses import dataclass, field
from typing import List
# ---
def configure():
    p = model_options("Convert a scene to a DOOM 2016 MD6 model and skeleton.")
    p.add_argument("--clip", action="append", default=[], metavar="ALIAS=STEM",
                   help="declare a matching animation, e.g. idle=robot/idle, repeatable")
    p.add_argument("--limit-weights", action="store_true", help="keep the four strongest influences per vertex")
    return p


def bindings(draw, rig_data, args):
    # A bone-parented attachment follows one joint. A skinned object uses its vertex groups.
    rig, names, _, _ = rig_data
    obj = draw.obj
    linked = rig and obj.find_armature() == rig
    rigid = 0
    if rig and obj.parent == rig and obj.parent_type == "BONE":
        rigid = names.index(obj.parent_bone)
        linked = False
    lookup = {g.index: names.index(g.name) for g in obj.vertex_groups if g.name in names}
    if rig and not linked and not rigid:
        print(f"Warning: {obj.name} has no skin binding. Attaching it to joint 0.")
    truncated = 0
    skin = []
    for index in draw.source_indices:
        influences = [(rigid, 1.)]
        if linked:
            influences = [(lookup[g.group], g.weight) for g in obj.data.vertices[index].groups
                          if g.group in lookup and g.weight > 0]
            if not influences:
                raise ValueError(f"{obj.name}: vertex {index} has no bone weights")
            if len(influences) > 4:
                if not args.limit_weights:
                    raise ValueError(f"{obj.name}: vertex {index} has over four influences. Reduce them or pass --limit-weights.")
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
    model, _ = build_2016(surfaces, skeleton_path(args), b"", real_bindings=True,
                          num_skl_joints=len(rig[1]), material_of=materials)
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
    return {stem + ".bmd6model": body, stem + ".bmd6skl": skeleton, stem + ".md6.decl": decl}
