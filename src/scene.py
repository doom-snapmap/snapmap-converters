from types import SimpleNamespace
import numpy as np
# ---
def _gltf_meta(path, ext):
    try:
        with path.open("rb") as stream:
            if ext == ".glb":
                header = stream.read(20)
                if len(header) < 20 or header[:4] != b"glTF":
                    return False, set()
                _, version, _, chunk_len, chunk_type = struct.unpack("<4sIIII", header)
                if version != 2 or chunk_type != 0x4E4F534A:
                    return False, set()
                doc = json.loads(stream.read(chunk_len).decode("utf-8"))
            else:
                doc = json.loads(stream.read().decode("utf-8-sig"))
    except (OSError, UnicodeDecodeError, ValueError, struct.error):
        return False, set()
    nodes = doc.get("nodes") if isinstance(doc, dict) else None
    if not isinstance(nodes, list):
        return False, set()
    gen = (doc.get("asset") or {}).get("generator", "")
    meters = any((n.get("extras") or {}).get("doomUnits") == "meters" for n in nodes if isinstance(n, dict))
    game_units = gen == "SnapMap+ Asset Workbench" and not meters
    parents = {}
    for idx, node in enumerate(nodes):
        if isinstance(node, dict):
            for child in node.get("children") or ():
                if isinstance(child, int) and 0 <= child < len(nodes):
                    parents[child] = idx
    joints = {j for s in (doc.get("skins") or ()) if isinstance(s, dict)
              for j in (s.get("joints") or ()) if isinstance(j, int) and 0 <= j < len(nodes)}
    paths = set()
    for j in joints:
        chain, cur, seen = [], j, set()
        while cur is not None and cur not in seen:
            seen.add(cur)
            item = nodes[cur]
            chain.append(item.get("name", "") if isinstance(item, dict) else "")
            cur = parents.get(cur)
        paths.add(tuple(reversed(chain)))
    return game_units, paths


def _fbx_prop(buf, pos):
    code = chr(buf[pos])
    pos += 1
    fixed = {"Y": ("<h", 2), "C": ("<?", 1), "I": ("<i", 4), "F": ("<f", 4), "D": ("<d", 8), "L": ("<q", 8)}
    if code in fixed:
        fmt, size = fixed[code]
        return struct.unpack_from(fmt, buf, pos)[0], pos + size
    if code in ("S", "R"):
        (ln,) = struct.unpack_from("<I", buf, pos)
        raw = buf[pos + 4: pos + 4 + ln]
        return (raw.decode("utf-8", "replace") if code == "S" else raw), pos + 4 + ln
    if code in "fdilbc":
        _, _, comp_len = struct.unpack_from("<3I", buf, pos)
        return None, pos + 12 + comp_len
    raise ValueError("Unsupported FBX property")


def _fbx_elems(buf, pos, limit, is64):
    hdr = 25 if is64 else 13
    fmt = "<3QB" if is64 else "<3IB"
    while pos + hdr <= limit:
        end_off, num_props, prop_len, name_len = struct.unpack_from(fmt, buf, pos)
        pos += hdr
        if end_off == 0 or end_off > limit:
            break
        name = buf[pos: pos + name_len].decode("ascii", "replace")
        pos += name_len
        p_end = pos + prop_len
        props, cur = [], pos
        for _ in range(min(num_props, 4)):
            val, cur = _fbx_prop(buf, cur)
            props.append(val)
        yield name, props, p_end, end_off
        pos = end_off


def _fbx_joint_paths(path):
    try:
        raw = path.read_bytes()
        if len(raw) < 27 or not raw.startswith(b"Kaydara FBX Binary  \x00\x1a\x00"):
            return set()
        (version,) = struct.unpack_from("<I", raw, 23)
        is64 = version >= 7500
        models, clusters, links = {}, set(), []
        for name, _, cpos, end_off in _fbx_elems(raw, 27, len(raw), is64):
            if name == "Objects":
                for cn, cp, _, _ in _fbx_elems(raw, cpos, end_off, is64):
                    if cn == "Model" and len(cp) >= 3 and isinstance(cp[1], str):
                        models[cp[0]] = (cp[1].split("\x00", 1)[0], cp[2])
                    elif cn == "Deformer" and len(cp) >= 3 and cp[2] == "Cluster":
                        clusters.add(cp[0])
            elif name == "Connections":
                for cn, cp, _, _ in _fbx_elems(raw, cpos, end_off, is64):
                    if cn == "C" and len(cp) >= 3:
                        links.append((cp[1], cp[2]))
    except (OSError, ValueError, struct.error):
        return set()
    parents, cluster_targets = {}, set()
    for child, parent in links:
        if child in models and (parent == 0 or parent in models):
            parents[child] = parent
        elif child in models and parent in clusters:
            cluster_targets.add(child)
    joint_ids = {oid for oid, (_, kind) in models.items() if kind in ("LimbNode", "Limb") or oid in cluster_targets}
    paths = set()
    for oid in joint_ids:
        chain, cur, seen = [], oid, set()
        while cur and cur in models and cur not in seen:
            seen.add(cur)
            chain.append(models[cur][0])
            cur = parents.get(cur, 0)
        paths.add(tuple(reversed(chain)))
    return paths


def scene_options(p, *, mod=True):
    p.add_argument("--scale", type=positive, help="DOOM units per meter, or 1 for a game-unit export")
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
    game_units, joint_paths = False, set()
    if ext == ".obj":
        with path.open("rb") as stream:
            game_units = b"exported by SnapMap+ from DOOM (2016)" in stream.readline(4096)
    elif ext in (".glb", ".gltf"):
        game_units, joint_paths = _gltf_meta(path, ext)
    elif ext == ".fbx":
        joint_paths = _fbx_joint_paths(path)
    if args.scale is None:
        args.scale = 1.0 if game_units else UNITS_PER_METRE
        if game_units:
            print(f"Snapmap+ {ext[1:].upper()} in game units detected. Keeping game units.")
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
    if getattr(args, "z_up", False):
        basis = np.eye(4)
    nodes = []
    pending = [(data.root_node, -1, ())]
    while pending:
        node, parent, chain = pending.pop()
        local = np.array(node.transformation, dtype=float)
        world = (basis if parent < 0 else nodes[parent].world) @ local
        if not np.isfinite(world).all():
            raise ValueError(f"{node.name}: invalid transform")
        index = len(nodes)
        next_chain = chain if parent < 0 or "$AssimpFbx$" in node.name else (*chain, node.name)
        rooted = (data.root_node.name, *next_chain)
        is_joint = parent >= 0 and "$AssimpFbx$" not in node.name and bool({next_chain, rooted} & joint_paths)
        nodes.append(SimpleNamespace(name=node.name, parent=parent, local=local, world=world, is_joint=is_joint,
                                     meshes=[data.meshes[i] for i in node.mesh_indices]))
        # Stable sibling order keeps joint indices consistent across separate exports.
        pending.extend((child, index, next_chain) for child in sorted(node.children, key=lambda n: n.name, reverse=True))
    return SimpleNamespace(data=data, nodes=nodes, basis=basis)
