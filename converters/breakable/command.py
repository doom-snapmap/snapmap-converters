import dataclasses
import zlib
# ---
def configure():
    p = model_options("Cook rigid mesh objects as DOOM 2016 breakable pieces.")
    p.add_argument("--collision-material", default="textures/common/collision/collision_metal",
                   help="engine collision material path")
    return describe(
        p,
        "OBJ, FBX, GLB or glTF with separate rigid 3D piece objects",
        "meshes/<name>.dmodel, decls/breakable/<name>.decl",
        r"py breakable.py crate_pieces.fbx .\my-mod --name props/crate --material materials/props/crate",
    )


def convert(args):
    draws = read_draws(load_scene(args), args)
    if len({d.obj.name for d in draws}) != len(draws):
        raise ValueError("Use one material slot per rigid piece. Split multi-material objects first.")
    if len(draws) > 255:
        raise ValueError("Split the scene into groups of at most 255 rigid pieces")
    pieces, materials = [], {}
    for i, d in enumerate(draws):
        # Render vertices retain the original detail. Physics gets one enclosing hull per piece.
        points = d.positions / UNITS_PER_METRE
        if np.linalg.matrix_rank(points - points.mean(axis=0)) < 3:
            raise ValueError(f"{d.obj.name}: a collision hull needs volume. Give flat pieces thickness.")
        verts = list(zip(points, d.uvs, d.normals, d.tangents, d.signs))
        name = f"piece_{i+1}"
        pieces.append(Piece(name, i, name, (), verts, d.faces.ravel().tolist(), support_hull(points)))
        materials[name] = d.material
        print(f"{name}: {d.obj.name}")
    if not re.fullmatch(r"[a-zA-Z0-9_/-]+", args.collision_material):
        raise ValueError("Use an engine collision material name")
    model, _ = build_dmodel(pieces, np.eye(3), materials, {p.name: args.collision_material for p in pieces},
                            collision_source="render hull")
    if any(len(s.verts) > 65535 for s in model.surfaces):
        raise ValueError("Split the scene so each contiguous material group fits 65,535 vertices")
    raw = emit(model)
    if emit(parse(raw)) != raw:
        raise ValueError("Breakable model failed binary readback")
    # The breakable decl numbers pieces from one. Vertex associations use zero-based indices.
    lines = ["{", f"    model meshes/{args.name}.lwo", "    pieceNames {"]
    lines.extend(f'        {i+1} "{p.name}"' for i, p in enumerate(pieces))
    lines += ["    }", "    useablePieces { " + " ".join("1" for _ in pieces) + " }",
              "    worldCollisionOnly true", "}", ""]
    args.next_step = f"Reference decls/breakable/{args.name} from the owning entity and test the pieces in Play."
    return {f"meshes/{args.name}.dmodel": raw, f"decls/breakable/{args.name}.decl": "\n".join(lines)}
