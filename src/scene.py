from types import SimpleNamespace
import numpy as np
# ---
def scene_options(p, *, mod=True):
    p.add_argument("--scale", type=positive, help="DOOM units per meter, or 1 for an OBJ in game units")
    if mod:
        p.set_defaults(prepare=select_mod)
        p.add_argument("--mod", type=Path, help="existing Snapmap+ mod folder or mod.json")
    return p


def load_scene(args):
    """Read a finished export without launching its authoring application."""
    path = args.source.resolve()
    ext = path.suffix.lower()
    if ext not in (".obj", ".fbx", ".glb", ".gltf"):
        raise ValueError("Export an OBJ, FBX, GLB or glTF file first.")
    if args.scale is None:
        args.scale = UNITS_PER_METRE
        if ext == ".obj":
            # Snapmap+ writes game coordinates. Generic OBJ files have no unit metadata.
            with path.open("rb") as stream:
                if b"exported by SnapMap+ from DOOM (2016)" in stream.readline(4096):
                    args.scale = 1.0
                    print("Snapmap+ OBJ detected. Keeping game units.")
    try:
        if np is None:
            raise ImportError
        import assimp_py as ai
        if not hasattr(ai, "Process_PopulateArmatureData"):
            raise ImportError
    except ImportError:
        raise ValueError('Install the model reader with py -3.12 -m pip install numpy assimp-py==1.2.0') from None

    # GlobalScale accounts for the exporter's unit metadata, including FBX centimeters.
    flags = (ai.Process_Triangulate | ai.Process_GenNormals | ai.Process_JoinIdenticalVertices
             | ai.Process_PopulateArmatureData | ai.Process_GlobalScale)
    try:
        data = ai.import_file(str(path), flags)
    except (RuntimeError, ValueError, OSError) as exc:
        raise ValueError(f"Cannot read {path.name}. Check the export and any external buffers. {exc}") from None

    # Convert Y-up to Z-up once, at the root. Keep local transforms for animation.
    basis = np.array([[1, 0, 0, 0], [0, 0, -1, 0], [0, 1, 0, 0], [0, 0, 0, 1]], dtype=float)
    nodes = []
    pending = [(data.root_node, -1)]
    while pending:
        node, parent = pending.pop()
        local = np.array(node.transformation, dtype=float)
        world = (basis if parent < 0 else nodes[parent].world) @ local
        if not np.isfinite(world).all():
            raise ValueError(f"{node.name}: invalid transform")
        index = len(nodes)
        nodes.append(SimpleNamespace(name=node.name, parent=parent, local=local, world=world,
                                     meshes=[data.meshes[i] for i in node.mesh_indices]))
        # Stable sibling order keeps joint indices consistent across separate exports.
        pending.extend((child, index) for child in sorted(node.children, key=lambda n: n.name, reverse=True))
    return SimpleNamespace(data=data, nodes=nodes, basis=basis)
