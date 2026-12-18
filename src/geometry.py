from dataclasses import dataclass
import numpy as np
# ---
def model_options(title, *, materials=True):
    p = scene_options(arguments(title))
    if materials:
        p.add_argument("--material", help="override imported material paths on unmapped surfaces")
        p.add_argument("--slot", action="append", default=[], metavar="SLOT=PATH",
                       help="map a Blender material name to a DOOM material, repeatable")
    return p


def resolve_materials(args, draws):
    prefix = namespace(args)
    slots = {}
    for entry in args.slot:
        key, sep, value = entry.partition("=")
        if not sep or not key or key in slots:
            raise ValueError(f"Expected one SLOT=PATH per slot, got {entry!r}")
        slots[key] = value
    names = {draw.slot for draw in draws}
    if slots.keys() - names:
        raise ValueError(f"Unknown slot. Available imported materials: {sorted(names)}")
    for draw in draws:
        value = slots.get(draw.slot, args.material)
        # Preserve explicit game paths even if the game is closed. A label alone cannot locate a material.
        if value is None:
            value = draw.slot.replace("\\", "/")
            if "/" not in value:
                print(f"Warning: no material path for {draw.slot or draw.obj.name}. Using colors/white.")
                value = "colors/white"
            elif not value.startswith(("textures/", "models/", "material/", "materials/", "colors/", "mods/")):
                raise ValueError(f"Map {draw.slot!r} with --slot or --material. Use the DOOM material name.")
        if value.startswith("materials/"):
            if not prefix:
                raise ValueError("For materials/... supply --mod pointing to the target mod.json")
            value = prefix + asset_name(value[len("materials/"):])
        if (not re.fullmatch(r"[a-zA-Z0-9_-][a-zA-Z0-9_./-]*", value) or ".." in value
                or value.lower().endswith((".decl", ".png", ".jpg", ".tga", ".dds", ".bimage"))):
            raise ValueError(f"Invalid material reference {value!r}. Supply a name without .decl.")
        draw.material = value
        print(f"{draw.obj.name} / {draw.slot or '(none)'} -> {value} ({len(draw.faces)} triangles)")


@dataclass
class Draw:
    obj: object
    slot: str
    source_indices: list
    positions: np.ndarray
    uvs: np.ndarray
    normals: np.ndarray
    tangents: np.ndarray
    signs: np.ndarray
    faces: np.ndarray
    material: str = ""


def read_draws(scene, args):
    draws = []
    for obj in sorted(scene.objects, key=lambda ob: ob.name):
        if obj.type != "MESH":
            continue
        mesh = obj.data
        mesh.calc_loop_triangles()
        if not mesh.loop_triangles:
            continue
        m = np.array(obj.matrix_world, dtype=float)
        determinant = np.linalg.det(m[:3, :3])
        if not np.isfinite(m).all() or abs(determinant) < 1e-20:
            raise ValueError(f"{obj.name}: invalid or singular transform")
        inverse = np.linalg.inv(m[:3, :3])
        layer = mesh.uv_layers.active
        if layer is None:
            print(f"Warning: {obj.name} has no UVs. Using (0,0).")
        groups = {}
        for tri in mesh.loop_triangles:
            # Blender faces are CCW. A reflection already reverses the winding.
            loops = list(tri.loops)
            if determinant > 0:
                loops[1], loops[2] = loops[2], loops[1]
            keys, faces = groups.setdefault(tri.material_index, ({}, []))
            face = []
            for i in loops:
                uv = layer.data[i].uv if layer else None
                st = (uv.x, 1 - uv.y) if uv is not None else (0., 0.)
                # Split shared points at UV seams or hard edges so each exported vertex has one basis.
                key = mesh.loops[i].vertex_index, st, tuple(mesh.corner_normals[i].vector)
                face.append(keys.setdefault(key, len(keys)))
            faces.append(face)
        for index, (keys, faces) in groups.items():
            if len(keys) > 65535:
                raise ValueError(f"{obj.name}: split this surface below 65,536 vertices including UV/normal seams")
            ids, uvs, normals = zip(*keys)
            positions = np.array([tuple(mesh.vertices[i].co) for i in ids])
            positions = (positions @ m[:3, :3].T + m[:3, 3]) * args.scale
            # Row vectors use the inverse here, equivalent to inverse-transpose for column vectors.
            normals = _normalize(np.array(normals) @ inverse)
            uvs = np.array(uvs)
            faces = np.array(faces, dtype=int)
            if not all(np.isfinite(a).all() for a in (positions, normals, uvs)):
                raise ValueError(f"{obj.name}: non-finite geometry")
            if (np.linalg.norm(normals, axis=1) < 0.9).any():
                raise ValueError(f"{obj.name}: repair zero-area faces or missing normals")
            tangents, signs = _tangents(positions, uvs, normals, faces)
            slot = obj.material_slots[index].name if index < len(obj.material_slots) else ""
            draws.append(Draw(obj, slot, list(ids), positions, uvs, normals, tangents, signs, faces))
    if not draws:
        raise ValueError("The file has no mesh triangles")
    if hasattr(args, "material"):
        resolve_materials(args, draws)
    return draws
