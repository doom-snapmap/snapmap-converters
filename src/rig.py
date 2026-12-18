from binascii import crc_hqx
# ---
def skeleton_path(args):
    stem = asset_name(getattr(args, "rig", None) or args.name)
    return f"md6/{namespace(args)}{stem}.md6skl".encode("ascii")


def get_rig(scene):
    rigs = [obj for obj in scene.objects if obj.type == "ARMATURE"]
    if len(rigs) > 1:
        raise ValueError("Export one armature per file")
    rig = rigs[0] if rigs else None
    bones = list(rig.data.bones) if rig else []
    # A dedicated motion root keeps ordinary hip rotations away from the origin channel.
    roots = [b for b in bones if b.parent is None]
    has_origin = len(roots) == 1 and roots[0].name.lower() == "origin"
    ordered = [] if has_origin else [None]

    def visit(bone):
        ordered.append(bone)
        for child in sorted(bone.children, key=lambda b: b.name):
            visit(child)

    for root in sorted(roots, key=lambda b: b.name):
        visit(root)
    names = [b.name if b else "origin" for b in ordered]
    require_playback_joints(len(names), "Skeleton")
    if len({n.casefold() for n in names}) != len(names):
        raise ValueError("Use distinct bone names ignoring case. Reserve origin for the sole root.")
    parents = [names.index(b.parent.name) if b and b.parent else (0 if i else -1)
               for i, b in enumerate(ordered)]
    return rig, names, parents, ordered


def pose_matrices(rig_data, scale, *, animated=False):
    from mathutils import Matrix
    rig, names, parents, bones = rig_data
    world, rotations, translations = [], [], []
    for name, parent, bone in zip(names, parents, bones):
        matrix = Matrix.Identity(4)
        if bone:
            transform = rig.pose.bones[name].matrix if animated else bone.matrix_local
            matrix = rig.matrix_world @ transform
            # FBX imports may carry a uniform armature scale. Bake it into
            # positions exactly once and strip it from the rotation basis.
            size = matrix.to_scale()
            if min(size) <= 0 or max(size) > min(size) * 1.0001:
                raise ValueError(f"{name}: apply scale and remove negative or nonuniform bone scales")
            if animated:
                rest_size = (rig.matrix_world @ bone.matrix_local).to_scale()
                if abs(size.x / rest_size.x - 1) > 0.0001:
                    raise ValueError(f"{name}: animated scale is unsupported. Bake rotation and translation only.")
            for col in range(3):
                matrix.col[col] /= size[col]
            r = matrix.to_3x3()
            if abs(r.determinant() - 1) > 1e-5 or any(abs(r.col[i].dot(r.col[j])) > 1e-4
                                                     for i, j in ((0, 1), (1, 2), (0, 2))):
                raise ValueError(f"{name}: remove shear or mirrored bone transforms")
            matrix.translation *= scale
        world.append(matrix)
        local = world[parent].inverted() @ matrix if parent >= 0 else matrix
        q = local.to_quaternion().normalized()
        rotations.append((q.x, q.y, q.z, q.w))
        translations.append(tuple(local.translation))
    if not all(math.isfinite(v) for row in rotations + translations for v in row):
        raise ValueError("Skeleton contains non-finite transforms")
    return world, rotations, translations


def cook_skeleton(rig_data, scale):
    _, names, parents, _ = rig_data
    world, rotation, translation = pose_matrices(rig_data, scale)
    # The skinning matrix starts by taking each vertex back into the joint's bind space.
    inverse = [tuple(v for row in m.inverted()[:3] for v in row) for m in world]
    # Clips carry this same check word, derived from the ordered parent indices.
    crc = crc_hqx(struct.pack(f">{len(parents)}h", *parents), 0xffff)
    raw = build(names, parents, rotation, [(1., 1., 1.)] * len(names), translation, inverse, crc)
    if joint_table(raw) != list(zip(names, parents)):
        raise ValueError("Skeleton readback failed")
    print(f"{len(names)} joints, compatibility word 0x{crc:04x}")
    return raw
