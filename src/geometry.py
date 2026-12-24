from dataclasses import dataclass
# ---
def model_options(title, *, materials=True, **options):
    p = scene_options(arguments(title, **options), mod=materials)
    if materials:
        p.add_argument("--material", help="override imported material paths on unmapped surfaces")
        p.add_argument("--slot", action="append", default=[], metavar="SLOT=PATH",
                       help="map an exported material name to a DOOM material, repeatable")
    return p


def resolve_materials(args, draws):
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
            prefix = namespace(args)
            if not prefix:
                raise ValueError("For materials/... supply --mod pointing to the target mod.json")
            value = prefix + asset_name(value[len("materials/"):])
        if (not re.fullmatch(r"[a-zA-Z0-9_-][a-zA-Z0-9_.-]*(?:/[a-zA-Z0-9_-][a-zA-Z0-9_.-]*)*", value) or ".." in value
                or value.lower().endswith((".decl", ".png", ".jpg", ".tga", ".dds", ".bimage"))):
            raise ValueError(f"Invalid material reference {value!r}. Supply a name without .decl.")
        draw.material = value
        print(f"{draw.obj.name} / {draw.slot or '(none)'} -> {value} ({len(draw.faces)} triangles)")


@dataclass
class Draw:
    obj: object
    slot: str
    mesh: object
    node_index: int
    positions: np.ndarray
    uvs: np.ndarray
    normals: np.ndarray
    tangents: np.ndarray
    signs: np.ndarray
    faces: np.ndarray
    material: str = ""


def read_draws(scene, args):
    draws = []
    for index, node in enumerate(scene.nodes):
        for mesh in node.meshes:
            if not mesh.num_faces:
                continue
            count = mesh.num_vertices
            if count > 65535 and not getattr(args, "split_draws", False):
                raise ValueError(f"{node.name}: split this surface below 65,536 vertices including UV and normal seams")
            if mesh.num_indices != 3 * mesh.num_faces:
                raise ValueError(f"{node.name}: export mesh faces only, without loose lines or points")
            basis = node.world[:3, :3]
            determinant = np.linalg.det(basis)
            if abs(determinant) < 1e-20:
                raise ValueError(f"{node.name}: remove zero scale before export")
            vertices = np.asarray(mesh.vertices, dtype=float).reshape(count, 3)
            positions = (vertices @ basis.T + node.world[:3, 3]) * args.scale
            # Normals transform by the inverse transpose. Here each normal is a row vector.
            original = np.asarray(mesh.normals, dtype=float).reshape(count, 3)
            normals = _normalize(original @ np.linalg.inv(basis))
            if mesh.texcoords:
                uvs = np.asarray(mesh.texcoords[0], dtype=float).reshape(count, -1)[:, :2].copy()
                if uvs.shape[1] != 2:
                    raise ValueError(f"{node.name}: export two-dimensional UVs")
                uvs[:, 1] = 1 - uvs[:, 1]
            else:
                print(f"Warning: {node.name} has no UVs. Using (0,0).")
                uvs = np.zeros((count, 2))
            if not all(np.isfinite(a).all() for a in (positions, normals, uvs)):
                raise ValueError(f"{node.name}: non-finite geometry. Check for degenerate faces.")
            if (np.linalg.norm(normals, axis=1) < 0.9).any():
                raise ValueError(f"{node.name}: repair zero-area faces or missing normals")
            # DOOM expects clockwise fronts. A reflected node already reverses winding.
            faces = np.asarray(mesh.indices, dtype=int).reshape(-1, 3)
            if determinant > 0:
                faces = faces[:, [0, 2, 1]]
            tangents, signs = _tangents(positions, uvs, normals, faces)
            slot = scene.data.materials[mesh.material_index].get("NAME", "") or ""
            draws.append(Draw(node, slot, mesh, index, positions, uvs, normals, tangents, signs, faces))
    if not draws:
        raise ValueError("The file has no mesh triangles")
    if hasattr(args, "material"):
        resolve_materials(args, draws)
    return draws
