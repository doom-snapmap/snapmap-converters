from collections import defaultdict
# ---
def configure():
    p = model_options("Convert low-poly geometry to a static DOOM 2016 particle mesh.", materials=False)
    return describe(
        p,
        "Low-poly OBJ, FBX, GLB or glTF (up to 34 quads, single material)",
        "meshes/<name>.pmodel",
        r"py particle.py shard.obj .\my-mod --name fx/shard",
    )


def convert(args):
    records = bytearray()
    draws = read_draws(load_scene(args), args)
    if len({d.slot for d in draws}) > 1:
        raise ValueError("Combine the mesh under one particle material before export")
    count = 0
    for d in draws:
        # Pair triangles only where all shared vertex attributes agree, including UVs.
        for quad in quad_indices(d.faces):
            count += 4
            if count > STOCK_MAX_PARTICLE_VERTICES:
                raise ValueError("More than 34 particle quads. Simplify the mesh or split it across stages.")
            for i in quad:
                # The particle writer takes metres and applies the engine scale itself.
                records.extend(struct.pack(">3f", *(d.positions[i] / UNITS_PER_METRE)) + bytes(8)
                               + packed_basis(d.normals[i], 0) + packed_basis(d.tangents[i], d.signs[i])
                               + b"\xff" * 4 + struct.pack(">2f", *d.uvs[i]) + bytes(8))
    body, info = particle_model(PMODEL_MAGIC + struct.pack(">I", count) + records)
    print(f"{info['quads']} quads, {info['vertices']} vertices")
    args.next_step = (f"Use meshes/{args.name}.pmodel in a mesh stage under particles/. "
                      "Set the stage material, then test its effect in Play.")
    return {f"meshes/{args.name}.pmodel": body}
