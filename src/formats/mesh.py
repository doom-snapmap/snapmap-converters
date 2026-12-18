def build_2016(
    meshes,
    skeleton_name: bytes,
    material: bytes,
    force_mesh_name: bytes | None = None,
    real_bindings: bool = False,
    num_skl_joints: int = 129,
    material_of=None,
):
    """Combine the surfaces and joint windows into one MD6 mesh with model and surface bounds."""

    padded_joint_count = (num_skl_joints + 7) & ~7
    result = Md6MeshFile(
        timestamp_model=b"\x52\x44\xb4\x20",
        timestamp_skel=b"\x52\x44\xb4\x20",
        skeleton_name=skeleton_name,
        remap_flag=1,
        joint_remap=(
            bytes(range(padded_joint_count))
            if real_bindings
            else bytes(range(8))
        ),
        mid_block=b"\x00" * 40,
    )
    global_minimum = [1e30] * 3
    global_maximum = [-1e30] * 3

    for mesh_index, source_mesh in enumerate(meshes):
        mesh_material = (
            material_of.get(source_mesh["name"], material)
            if material_of
            else material
        )
        joint_offset, num_joints = source_mesh.get("target_joint_window", (0, num_skl_joints)) if real_bindings else (0, 1)
        geometry = Md6MeshGeom(
            name=force_mesh_name or source_mesh["name"].encode(),
            material=mesh_material,
            flag=1,
            num_texcoord_sets=1,
            joint_offset=joint_offset,
            num_joints=num_joints,
            checksum=0,
        )
        minimum = [1e30] * 3
        maximum = [-1e30] * 3
        packed_vertices = []
        for (
            position,
            uv,
            normal,
            tangent,
            tangent_weights,
            skeleton_indices,
            normal_weights,
        ) in source_mesh["verts"]:
            for axis in range(3):
                minimum[axis] = min(minimum[axis], position[axis])
                maximum[axis] = max(maximum[axis], position[axis])
            packed_vertices.append(
                pack_vertex(
                    position,
                    uv,
                    normal,
                    tangent,
                    tangent_w=(
                        tangent_weights
                        if real_bindings
                        else tangent_weights & 0x80
                    ),
                    color=(
                        skeleton_indices
                        if real_bindings
                        else b"\x00" * 4
                    ),
                    normal_w=normal_weights if real_bindings else 0,
                )
            )
        geometry.verts = b"".join(packed_vertices)
        geometry.indices = struct.pack(
            ">%dH" % len(source_mesh["idx"]), *source_mesh["idx"]
        )
        geometry.bounds = pack_bounds(minimum, maximum)
        for axis in range(3):
            global_minimum[axis] = min(global_minimum[axis], minimum[axis])
            global_maximum[axis] = max(global_maximum[axis], maximum[axis])
        result.meshes.append(geometry)
        result.material_records.append(
            (mesh_material, mesh_index, 0, geometry.num_verts - 1)
        )

    result.bounds_a = pack_bounds(global_minimum, global_maximum)
    result.bounds_b = pack_bounds(global_minimum, global_maximum)
    return result, (global_minimum, global_maximum)
