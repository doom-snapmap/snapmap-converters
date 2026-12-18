import binascii
# ---
def configure():
    return model_options("Convert a scene to a static DOOM 2016 BMODEL.")


def convert(args):
    # Static geometry uses opaque white vertex colours so it does not tint the material.
    surfaces = []
    for draw in read_draws(load_scene(args), args):
        verts = [make_vertex(p, uv, packed_basis(n, 0), packed_basis(t, sign), color=b"\xff" * 4)
                 for p, uv, n, t, sign in zip(draw.positions, draw.uvs, draw.normals, draw.tangents, draw.signs)]
        surfaces.append(DrawSurface(draw.material.encode(), verts, draw.faces.ravel().tolist(),
                                    draw.positions.min(axis=0), draw.positions.max(axis=0)))
    # Reading the result also checks that the range table points inside each surface.
    body = emit_surfaces(EDITOR_HEADER, surfaces)
    parse_surfaces(body)
    return {f"meshes/{args.name}.bmodel": body}
