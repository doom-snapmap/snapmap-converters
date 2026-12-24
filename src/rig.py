from binascii import crc_hqx
# ---
def skeleton_path(args):
    stem = asset_name(getattr(args, "rig", None) or args.name)
    return f"md6/{namespace(args)}{stem}.md6skl".encode("ascii")


def display_names(value, *, plain=False):
    # Keep spelling and punctuation, with JSON escapes only for characters the terminal cannot print.
    text = value if plain else json.dumps(value, ensure_ascii=False)
    try:
        text.encode(sys.stdout.encoding or "utf-8")
    except UnicodeEncodeError:
        return json.dumps(value)
    return text


def report_action(clip, tracks=None):
    """Describe source key timing separately from both the file clock and the output sampler."""
    if tracks is None:
        tracks = [getattr(channel, kind + "_key_times")
                  for channel in clip.channels for kind in ("position", "rotation", "scaling")
                  if getattr(channel, f"num_{kind}_keys") > 1]
    title = f"Action {display_names(clip.name)}"
    if not tracks:
        print(f"{title}: no moving tracks, source fps unknown")
        return
    keys = np.unique(np.concatenate(tracks).astype(float))
    clock = clip.ticks_per_second
    if not clock or not math.isfinite(clock) or clock <= 0 or not np.isfinite(keys).all():
        print(f"{title}: {len(keys)} source key times, source fps unknown (missing or invalid clock)")
        return
    duration = (keys[-1] - keys[0]) / clock
    if len(keys) < 3:
        rate = "source fps unknown (too few keys)"
    else:
        step = duration * clock / (len(keys) - 1)
        if np.allclose(np.diff(keys), step, rtol=1e-4, atol=0):
            rate = f"source key rate {(len(keys)-1)/duration:.7g} fps (inferred)"
        else:
            rate = "source fps unknown (variable key spacing)"
    print(f"{title}: {len(keys)} source key times in {duration:.7g} s, {clock:g} ticks/s, {rate}")


def report_joints(skeleton):
    print(f"Cooked joints in order: {display_names([name for name, _ in joint_table(skeleton)])}")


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
    target_parents = {}
    if target:
        table = joint_table(target)
        target_parents = {name: table[parent][0] for name, parent in table if parent >= 0}
        if not selected:
            # A motion-only export can still identify joints using its target skeleton.
            selected.update(name for name, _ in table if name.lower() != "origin")
    allowed = set(range(len(scene.nodes)))
    if len(armatures) == 1:
        arm_roots = [i for i, n in enumerate(scene.nodes) if n.name in armatures]
        if len(arm_roots) == 1:
            sub = set()
            for i, node in enumerate(scene.nodes):
                if node.parent == arm_roots[0] or node.parent in sub:
                    sub.add(i)
            if sub:
                allowed = sub
    has_hints = any(getattr(scene.nodes[i], "is_joint", False) for i in allowed)
    ancestors_of_selected = set()
    for i in allowed:
        if scene.nodes[i].name in selected:
            cur = scene.nodes[i].parent
            while cur >= 0:
                ancestors_of_selected.add(cur)
                cur = scene.nodes[cur].parent
    grouped = {}
    for i in sorted(allowed):
        node = scene.nodes[i]
        if node.name in selected:
            grouped.setdefault(node.name, []).append(i)
        elif selected and node.name.lower() == "origin" and not any(s.lower() == "origin" for s in selected):
            grouped.setdefault(node.name, []).append(i)
    matches = {}
    for key, cands in grouped.items():
        if len(cands) > 1 and has_hints:
            narrow = [i for i in cands if getattr(scene.nodes[i], "is_joint", False)]
            if narrow:
                cands = narrow
        if len(cands) > 1:
            narrow = [i for i in cands if not scene.nodes[i].meshes]
            if narrow:
                cands = narrow
        if len(cands) > 1 and key in target_parents:
            want_parent = target_parents[key]
            narrow = []
            for i in cands:
                cur = scene.nodes[i].parent
                while cur >= 0 and "$AssimpFbx$" in scene.nodes[cur].name:
                    cur = scene.nodes[cur].parent
                if cur >= 0 and scene.nodes[cur].name == want_parent:
                    narrow.append(i)
            if narrow:
                cands = narrow
        if len(cands) > 1:
            narrow = [i for i in cands if i in ancestors_of_selected]
            if narrow:
                cands = narrow
        if len(cands) > 1 or key in matches:
            raise ValueError(f"Duplicate joint name {key!r}. Give every joint a unique name.")
        matches[key] = cands[0]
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
    report_joints(raw)
    return raw
