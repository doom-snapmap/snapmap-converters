from binascii import crc_hqx
# ---
def skeleton_path(args):
    stem = asset_name(getattr(args, "rig", None) or args.name)
    return f"md6/{namespace(args)}{stem}.md6skl".encode("ascii")


def get_rig(scene, target=None):
    """Resolve skin joints to scene nodes and put parents before children."""
    bind = {}
    armatures = set()
    for node in scene.nodes:
        for mesh in node.meshes:
            for bone in mesh.bones:
                name = bone.node_name or bone.name
                if bone.armature_name:
                    armatures.add(bone.armature_name)
                # An offset maps mesh space into joint space. Its inverse restores the rest pose.
                matrix = node.world @ np.linalg.inv(np.array(bone.offset_matrix))
                if name in bind and not np.allclose(bind[name], matrix, atol=1e-4):
                    raise ValueError(f"{name}: meshes disagree about the bind pose. Export one rig.")
                bind[name] = matrix
    if len(armatures) > 1:
        raise ValueError("Export one armature per file.")
    selected = set(bind)
    if not selected and target:
        # A motion-only export can still identify joints using its target skeleton.
        selected.update(name for name, _ in joint_table(target) if name.lower() != "origin")
    matches = {}
    for i, node in enumerate(scene.nodes):
        if node.name in selected or node.name.lower() == "origin" and selected:
            if node.name in matches:
                raise ValueError(f"Duplicate joint name {node.name!r}. Give every joint a unique name.")
            matches[node.name] = i
    if selected - matches.keys():
        raise ValueError(f"Missing joint nodes: {sorted(selected - matches.keys())[:5]}")
    joints = set(matches.values())
    # Preserve intermediary joints and an explicit origin above the skin.
    for index in list(joints):
        parent = scene.nodes[index].parent
        between = []
        while parent >= 0 and parent not in joints:
            between.append(parent)
            parent = scene.nodes[parent].parent
        if parent in joints:
            joints.update(i for i in between if "$AssimpFbx$" not in scene.nodes[i].name)
    ordered = sorted(joints)
    explicit = bool(ordered and scene.nodes[ordered[0]].name.lower() == "origin")
    if not explicit:
        ordered.insert(0, -1)
    names = [scene.nodes[i].name if i >= 0 else "origin" for i in ordered]
    require_playback_joints(len(names), "Skeleton")
    if not all(names) or len({name.casefold() for name in names}) != len(names):
        raise ValueError("Use distinct joint names and reserve origin for the root.")
    lookup = {node: j for j, node in enumerate(ordered)}
    parents = [-1]
    for i in ordered[1:]:
        parent = scene.nodes[i].parent
        while parent >= 0 and parent not in lookup:
            parent = scene.nodes[parent].parent
        if explicit and parent < 0:
            raise ValueError("All joints must descend from the origin joint.")
        parents.append(lookup.get(parent, 0))
    rest = [bind.get(scene.nodes[i].name, scene.nodes[i].world) if i >= 0 else np.eye(4) for i in ordered]
    return SimpleNamespace(names=names, parents=parents, nodes=ordered, lookup=lookup, rest=rest, scene=scene)


def quaternion(matrix):
    """Extract XYZW from a rotation matrix using its largest component for stability."""
    a, b, c = matrix.diagonal()[:3]
    x, y, z = matrix[0, 1] + matrix[1, 0], matrix[0, 2] + matrix[2, 0], matrix[1, 2] + matrix[2, 1]
    u, v, w = matrix[2, 1] - matrix[1, 2], matrix[0, 2] - matrix[2, 0], matrix[1, 0] - matrix[0, 1]
    # Each row is proportional to the same quaternion. Near 180 degrees W can be zero.
    rows = ((1+a-b-c, x, y, u), (x, 1-a+b-c, z, v), (y, z, 1-a-b+c, w), (u, v, w, 1+a+b+c))
    row = rows[max(range(4), key=lambda i: rows[i][i])]
    length = math.sqrt(sum(k*k for k in row))
    return tuple(float(value / length) for value in row)


def pose_matrices(rig, scale, matrices=None):
    world, rotations, translations = [], [], []
    for index, (name, parent) in enumerate(zip(rig.names, rig.parents)):
        node = rig.nodes[index]
        raw = rig.rest[index] if matrices is None or node < 0 else matrices[node]
        # World translation already includes parent scale. Remove scale only from the rotation basis.
        size = np.linalg.norm(raw[:3, :3], axis=0)
        if not np.isfinite(raw).all() or min(size) <= 0 or max(size) > min(size) * 1.0001:
            raise ValueError(f"{name}: apply nonuniform scale before exporting the rig.")
        matrix = raw.copy()
        matrix[:3, :3] /= size
        matrix[:3, 3] *= scale
        if abs(np.linalg.det(matrix[:3, :3]) - 1) > 1e-5:
            raise ValueError(f"{name}: remove shear or mirrored joint transforms.")
        world.append(matrix)
        local = np.linalg.inv(world[parent]) @ matrix if parent >= 0 else matrix
        rotations.append(quaternion(local))
        translations.append(tuple(map(float, local[:3, 3])))
    return world, rotations, translations


def cook_skeleton(rig, scale):
    world, rotation, translation = pose_matrices(rig, scale)
    inverse = [np.linalg.inv(matrix)[:3].ravel().tolist() for matrix in world]
    # The clip repeats this compatibility word derived from the ordered parent indices.
    crc = crc_hqx(struct.pack(f">{len(rig.parents)}h", *rig.parents), 0xffff)
    raw = build(rig.names, rig.parents, rotation, [(1., 1., 1.)] * len(rig.names), translation, inverse, crc)
    if joint_table(raw) != list(zip(rig.names, rig.parents)):
        raise ValueError("Skeleton readback failed")
    print(f"{len(rig.names)} joints, compatibility word 0x{crc:04x}")
    return raw
