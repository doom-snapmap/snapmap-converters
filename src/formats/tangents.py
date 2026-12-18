def _normalize(rows):
    return rows / np.maximum(np.linalg.norm(rows, axis=1, keepdims=True), 1e-12)


def _tangents(positions, uv, normal, faces):
    """Recover a UV tangent basis per split corner, accumulating adjacent faces."""
    p = positions[faces]
    st = uv[faces]
    e1, e2 = p[:, 1] - p[:, 0], p[:, 2] - p[:, 0]
    d1, d2 = st[:, 1] - st[:, 0], st[:, 2] - st[:, 0]
    # The UV determinant gives the orientation and area of each textured triangle.
    det = d1[:, 0] * d2[:, 1] - d2[:, 0] * d1[:, 1]
    inv = np.divide(1., det, where=abs(det) > 1e-12, out=np.zeros_like(det))[:, None]
    s = (e1 * d2[:, 1:2] - e2 * d1[:, 1:2]) * inv
    t = (e2 * d1[:, 0:1] - e1 * d2[:, 0:1]) * inv
    ts, bs = np.zeros_like(normal), np.zeros_like(normal)
    for k in range(3):
        np.add.at(ts, faces[:, k], s)
        np.add.at(bs, faces[:, k], t)
    ts -= normal * (ts * normal).sum(axis=1, keepdims=True)
    # When the UVs collapse, choose a perpendicular direction to keep the basis finite.
    degenerate = np.linalg.norm(ts, axis=1) < 1e-8
    n = normal[degenerate]
    ts[degenerate] = np.cross(n, np.eye(3)[abs(n).argmin(axis=1)])
    ts = _normalize(ts)
    return ts, ((np.cross(normal, ts) * bs).sum(axis=1) >= 0).astype(np.uint8) * 128
