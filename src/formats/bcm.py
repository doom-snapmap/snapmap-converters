BCM_MAGIC = b"BCM8"
BCM_STRIDES = (16, 2, 16, 16, 2, 4, 16, 16, 16)
BCM_SOLID = 1
BCM_TRIGGER = 0x4000
BCM_WALK_MASK = BCM_SOLID | 0x10 | 0x4000000  # MONSTERCLIP and AAS_SOLID
BCM_POLY = np.dtype([("bounds", ">i2", 6), ("material", "u1"), ("size", "u1"), ("start", ">u2")]) if np is not None else None


def _scratch(counts):
    # The four bit sets share one 16-byte clear, immediately before four pointers.
    return (sum((counts[i] + 7) // 8 for i in (3, 5, 6, 7)) + 15) & ~15


def _records(minimum, maximum, size, indices=0):
    records = np.zeros(len(minimum), BCM_POLY)
    records["bounds"][:, :3] = np.floor(minimum).clip(-32768, 32767)
    records["bounds"][:, 3:] = np.ceil(maximum).clip(-32768, 32767)
    records["material"] = indices
    records["size"] = size
    records["start"] = np.arange(len(records)) * size
    return records.tobytes()


def _leaf(points, edges, faces, directed, *, planes=(), materials=None):
    """One terminal inner tree. All directory offsets start at body byte zero."""
    if materials is None:
        materials = [(BCM_TRIGGER, 0, 0, 0xffffff00)]
    mask = _bcm_mask(materials)
    bounds = bounds_of(points)
    brushes = _records(points.min(0, keepdims=True), points.max(0, keepdims=True), len(planes)) if len(planes) else b""
    count = len(faces) // 16
    vertices = np.zeros((len(points), 4), ">f4")
    vertices[:, :3] = points
    # Like the stock box, repeat the last directed edge through the vector read pad.
    tables = (
        struct.pack(">hHf4H", -1, 0, 0, 0, 0, count, int(bool(brushes))),
        np.arange(count, dtype=">u2").tobytes() + (b"\0\0" if brushes else b""),
        pack_rows("4I", materials),
        faces,
        np.pad(directed, (0, 4), mode="edge").astype(">u2").tobytes(),
        np.asarray(edges, ">u2").tobytes(),
        vertices.tobytes(),
        brushes,
        np.asarray(planes, ">f4").tobytes(),
    )
    counts = [len(t) // s for t, s in zip(tables, BCM_STRIDES, strict=True)]
    if _scratch(counts) > 0x3a0 or counts[5] > 0x4000:
        raise ValueError("BCM8 leaf exceeds trace scratch or edge range")
    body = bytearray(112)
    for index, (table, stride) in enumerate(zip(tables, BCM_STRIDES, strict=True)):
        body.extend(bytes(-len(body) % stride))
        struct.pack_into(">II", body, 36 + 8 * index, counts[index], len(body))
        body.extend(table)
    struct.pack_into(">II6f", body, 0, len(body), len(body), *bounds)
    struct.pack_into(">I", body, 108, mask)
    return struct.pack(">II6f", len(body), 32, *bounds) + body


def _model(bounds, nodes, leaves, mask):
    return b"".join((
        struct.pack(">4sII3fB6fI4BI", BCM_MAGIC, 0, 0, 1, 1, 1, int(mask == BCM_TRIGGER),
                    *bounds, mask, 0, 0, 0, 0, len(nodes)),
        *(struct.pack(">ifii", *node) for node in nodes),
        struct.pack(">I", len(leaves)), *leaves, BCM_MAGIC,
    ))


def flight_box(bounds) -> bytes:
    """Encode the closed six-plane clip used by volume/flight entities."""
    bounds = np.asarray(bounds, np.float32)
    if bounds.shape != (6,) or not np.isfinite(bounds).all() or np.any(bounds[3:] <= bounds[:3]):
        raise ValueError("Flight volume requires finite bounds and positive extents")
    _warn_short(bounds)
    low, high = bounds.reshape(2, 3)
    points = np.where(np.arange(8)[:, None] & (1, 2, 4), high, low)
    edges = {}
    directed = []
    rings = []
    planes = []
    for axis in range(3):
        u, v = 1 << ((axis + 1) % 3), 1 << ((axis + 2) % 3)
        for side in (0, 1):
            x = side << axis
            ring = [x, x | u, x | u | v, x | v]
            if not side:
                ring.reverse()
            rings.append(points[ring])
            for a, b in zip(ring, ring[1:] + ring[:1]):
                if (b, a) in edges:
                    directed.append(0x8000 | edges[b, a])
                else:
                    directed.append(edges.setdefault((a, b), len(edges)))
            normal = np.eye(3)[axis] * (1 if side else -1)
            planes.append((*normal, low[axis] if not side else -high[axis]))
    faces = _records(np.min(rings, axis=1), np.max(rings, axis=1), 4)
    return _model(bounds, [], [_leaf(points, list(edges), faces, directed, planes=planes)], BCM_TRIGGER)


def _resolved(tris):
    """Discard fragments thinner than one vertex ULP after clipping to float32."""
    a, b, c = tris.astype(np.float64).transpose(1, 0, 2)
    normal = np.cross(b - a, c - a)
    length2 = np.maximum.reduce([np.einsum("ij,ij->i", d, d) for d in (b-a, c-b, a-c)])
    ulp = np.spacing(np.abs(tris).max(axis=(1, 2))).astype(np.float64)
    return np.einsum("ij,ij->i", normal, normal) > length2 * ulp**2


def _halves(tris, ids, axis, cut):
    side = tris[:, :, axis] - cut
    low, high = side.min(1), side.max(1)
    front = [(tris[low >= 0], ids[low >= 0])]
    below = (low < 0) & (high <= 0)
    back = [(tris[below], ids[below])]
    cut_mask = (low < 0) & (high > 0)
    crossing, source = tris[cut_mask], ids[cut_mask]
    # Rotate the isolated corner to A, always preserving the original winding.
    # One half keeps a triangle, the other the two triangles of the clipped quad.
    positive = crossing[:, :, axis] > cut
    for sign, near, far in ((True, front, back), (False, back, front)):
        select = (positive == sign).sum(1) == 1
        if not select.any():
            continue
        start = (positive[select] == sign).argmax(1)
        corners = (start[:, None] + (0, 1, 2)) % 3
        a, b, c = crossing[select][np.arange(len(corners))[:, None], corners].transpose(1, 0, 2).astype(np.float64)

        def intersection(end):
            delta = end - a
            p = a + delta * ((cut - a[:, axis]) / delta[:, axis])[:, None]
            p[:, axis] = cut
            p[end[:, axis] == cut] = end[end[:, axis] == cut]
            return p

        ab, ac = intersection(b), intersection(c)
        for group, corners in ((near, (a, ab, ac)), (far, (ab, b, c)), (far, (ab, c, ac))):
            pieces = np.stack(corners, axis=1).astype(np.float32)
            keep = _resolved(pieces)
            group.append((pieces[keep], source[select][keep]))
    return [tuple(np.concatenate(column) for column in zip(*parts)) for parts in (front, back)]


def _warn_short(bounds):
    if min(bounds) < -32768 or max(bounds) > 32767:
        print("Warning: BCM8 bounds saturated to signed 16 bits. Recenter the mesh before placement.")


def _bcm_mask(materials):
    mask = 0
    for contents, flags, kind, aux in materials:
        require(0 <= contents <= 0xffffffff and not contents & 0x9400,
                "BCM8 contents must exclude AI, CORPSE and PLAYER (0x9400)")
        require(0 <= flags <= 0xffffffff and 0 <= kind <= 41, "Invalid surface flags or surface type")
        mask |= int(contents)
    return mask


def encode_bcm(triangles, materials=None) -> bytes:
    """Encode CCW trace faces. Keep vertical stacks and openings intact."""
    tris = np.asarray(triangles, dtype=np.float32)
    if tris.ndim != 3 or tris.shape[1:] != (3, 3) or not np.isfinite(tris).all():
        raise ValueError("Expected finite BCM8 triangles shaped N x 3 x 3")
    if materials is None:
        materials = [(BCM_SOLID, 0, 0, 0xffffff00)] * len(tris)
    require(len(materials) == len(tris), "Provide one collision material per triangle")
    _bcm_mask(materials)
    ids = np.flatnonzero(_resolved(tris))
    tris = tris[ids]
    if not len(tris):
        raise ValueError("No nondegenerate trace faces")
    # Collapse cyclic copies only. Opposed faces intentionally block both sides.
    canonical = np.lexsort(tris.transpose(2, 0, 1)[::-1])[:, 0]
    ordered = tris[np.arange(len(tris))[:, None], (canonical[:, None] + (0, 1, 2)) % 3]
    ordered[ordered == 0] = 0
    keys = np.ascontiguousarray(ordered).reshape(-1, 9).view("V36").ravel()
    unique = np.sort(np.unique(keys, return_index=True)[1])
    tris, ids = tris[unique], ids[unique]
    mask = _bcm_mask(materials[i] for i in ids)
    bounds = bounds_of(tris.reshape(-1, 3))
    _warn_short(bounds)
    nodes, leaves = [], []

    def split(batch, ids, depth):
        n = len(batch)
        # One independent triangle consumes three vertices, three edges and one polygon.
        fits = _scratch((1, n, 1, n, 3*n + 4, 3*n, 3*n, 0, 0)) <= 0x3a0 and 3*n <= 0x4000
        pool = {}
        if fits:
            slots = [pool.setdefault(tuple(materials[i]), len(pool)) for i in ids]
        if fits and len(pool) <= 256:
            faces = _records(batch.min(1), batch.max(1), 3, slots)
            run = np.arange(n * 3)
            edges = np.column_stack((run, run + np.tile([1, 1, -2], n)))
            leaves.append(_leaf(batch.reshape(-1, 3), edges, faces, run, materials=pool))
            return -len(leaves)
        if depth >= 64:
            raise ValueError("BCM8 split exceeds 64 levels")
        low, high = np.reshape(bounds_of(batch.reshape(-1, 3)), (2, 3))
        for axis in np.argsort(low - high):
            cut = np.float32((float(low[axis]) + float(high[axis])) * 0.5)
            if not low[axis] < cut < high[axis]:
                continue
            # Snap a nearly coincident split to the nearest source vertex.
            values = batch[:, :, axis].ravel()
            closest = values[np.abs(values - cut).argmin()]
            if low[axis] < closest < high[axis] and abs(closest - cut) <= 4 * abs(np.spacing(cut)):
                cut = closest
            front, back = _halves(batch, ids, axis, cut)
            if 0 < min(len(front[0]), len(back[0])) and max(len(front[0]), len(back[0])) < n:
                index = len(nodes)
                nodes.append(None)
                nodes[index] = (axis, cut, split(*front, depth + 1), split(*back, depth + 1))
                return index
        raise ValueError(f"Cannot separate {n} overlapping BCM8 triangles at {low}..{high}, faces {ids[:5]}")

    split(tris, ids, 0)
    return _model(bounds, nodes, leaves, mask)


BCM_HEADER = "4sII3fB6fI4B"
BCM_TABLES = ("hHf4H", "H", "4I", "6hBBH", "H", "HH", "3f2H", "6hBBH", "4f")


@dataclass
class CollisionArea:
    header: tuple
    body: bytes
    tables: list
    mask: int

    def pack(self):
        # Overlay the decoded records on the original body to preserve opaque stock words and padding.
        body = bytearray(self.body)
        for i, (fmt, rows) in enumerate(zip(BCM_TABLES, self.tables)):
            count, start = struct.unpack_from(">II", body, 36+8*i)
            require(len(rows) == count, "Recompile collision after changing table lengths")
            body[start:start+count*BCM_STRIDES[i]] = pack_rows(fmt, rows)
        struct.pack_into(">I", body, 108, self.mask)
        return struct.pack(">II6f", *self.header) + body

    def rings(self):
        _, _, mats, polygons, directed, edges, vertices, _, _ = self.tables
        for *box, material, count, first in polygons:
            require(material < len(mats) and first + count <= len(directed), "Invalid BCM8 polygon span")
            pairs = []
            for (ref,) in directed[first:first + count]:
                require(ref & 0x3fff < len(edges), "Invalid BCM8 edge index")
                edge = edges[ref & 0x3fff]
                pairs.append(edge[::-1] if ref & 0x8000 else edge)
            require(all(pairs[j-1][1] == pair[0] for j, pair in enumerate(pairs)), "Open BCM8 polygon")
            yield [vertices[i][:3] for i, j in pairs], mats[material], box


@dataclass
class CollisionModel:
    header: tuple
    nodes: list
    areas: list

    def pack(self):
        return (struct.pack(">" + BCM_HEADER, *self.header) + pack_arrays(["ifii"], [self.nodes])
                + struct.pack(">I", len(self.areas))
                + b"".join(a.pack() for a in self.areas) + BCM_MAGIC)

    def triangles(self, contents=None):
        triangles = []
        for area in self.areas:
            for ring, mat, _ in area.rings():
                if contents is None or mat[0] & contents:
                    triangles.extend((ring[0], ring[j-1], ring[j]) for j in range(2, len(ring)))
        return np.asarray(triangles, dtype=float).reshape(-1, 3, 3)


def read_bcm(data):
    source = BinaryReader(data)
    header = source.read(BCM_HEADER)
    require(header[0] == BCM_MAGIC, "Expected BCM8 collision")
    nodes = source.array("ifii")
    count, = source.read("I")
    require(0 < count <= (len(data) - source.pos) // 144, "Invalid BCM8 area count")
    areas = []
    for _ in range(count):
        head = source.read("II6f")
        require(head[1] == 32 and head[0] >= 112, "Invalid BCM8 area header")
        body = bytes(source.take(head[0]))
        require(struct.unpack_from(">I", body)[0] == len(body), "Invalid BCM8 area size")
        tables, spans = [], []
        for i, (stride, fmt) in enumerate(zip(BCM_STRIDES, BCM_TABLES)):
            n, start = struct.unpack_from(">II", body, 36 + 8*i)
            end = start + n*stride
            require(end <= len(body) and (not n or start >= 112 and start % stride == 0),
                    f"Invalid BCM8 table {i} span or alignment")
            if n:
                spans.append((start, end))
            tables.append(list(struct.iter_unpack(">" + fmt, memoryview(body)[start:end])))
        spans.sort()
        require(all(a[1] <= b[0] for a, b in zip(spans, spans[1:])), "Overlapping BCM8 tables")
        areas.append(CollisionArea(head, body, tables, struct.unpack_from(">I", body, 108)[0]))
    require(source.take(4) == BCM_MAGIC, "Missing BCM8 trailer")
    source.finish()
    return CollisionModel(header, nodes, areas)


def _check_collision_area(area, strict):
    nodes, refs, mats, polys, directed, edges, verts, brushes, planes = area.tables
    require(nodes and mats and verts and len(mats) <= 256, "Missing BCM8 geometry or material")
    require(_scratch(list(map(len, area.tables))) <= 0x3a0 and len(edges) <= 0x4000,
            "BCM8 trace scratch or edge limit exceeded")
    require(all(i < len(verts) for pair in edges for i in pair), "Missing BCM8 vertex")
    children, seen_polys, seen_brushes = [], set(), set()
    for axis, first, value, a, b, npoly, nbrush in nodes:
        require(-1 <= axis <= 2 and math.isfinite(value), "Invalid inner BCM8 split")
        require(first + npoly + nbrush <= len(refs), "BCM8 reference span overflow")
        seen_polys.update(i for i, in refs[first:first+npoly])
        seen_brushes.update(i for i, in refs[first+npoly:first+npoly+nbrush])
        children.append([] if axis == -1 else [a, b])
    require(len(check_tree(children, 0, limit=128)) == len(nodes), "Unreachable BCM8 inner node")
    require(seen_polys == set(range(len(polys))) and seen_brushes == set(range(len(brushes))),
            "Missing or invalid BCM8 polygon or brush reference")
    xyz = np.asarray(verts)[:, :3]
    require(np.isfinite(xyz).all(), "Nonfinite BCM8 vertex")
    if strict:
        require(polys and len(directed) >= 4 and all(f[-1]+f[-2] <= len(directed)-4 for f in polys)
                and all(not i & 0x4000 for i, in directed), "Invalid BCM8 directed-edge padding or flags")
        require(struct.unpack_from(">I6f", area.body, 4) == (len(area.body), *area.header[2:])
                and bounds_of(xyz) == area.header[2:], "Inconsistent BCM8 leaf bounds or size")
    mask = 0
    for ring, material, box in area.rings():
        mask |= material[0]
        if strict:
            require(len(ring) >= 3 and len(set(ring)) == len(ring), "Degenerate BCM8 polygon")
            a, b, c = ring[:3]
            ab, ac = [tuple(q-p for p, q in zip(a, end)) for end in (b, c)]
            require(any(ab[i-1]*ac[i] != ac[i-1]*ab[i] for i in range(3)), "Zero-area BCM8 face")
            bounds = [max(-32768, min(32767, int(v))) for fn, op in ((min, math.floor), (max, math.ceil))
                      for v in (op(fn(axis)) for axis in zip(*ring))]
            require(bounds == box, "Incorrect BCM8 polygon bounds")
    for *box, material, n, first in brushes:
        require(n >= 4 and first+n <= len(planes) and material < len(mats), "Invalid BCM8 brush span")
        mask |= mats[material][0]
        hull = np.asarray(planes[first:first+n])
        require(np.isfinite(hull).all() and np.allclose(np.linalg.norm(hull[:, :3], axis=1), 1, atol=.001),
                "Invalid BCM8 brush planes")
        if strict and mats[material][0] == BCM_TRIGGER:
            distances = xyz @ hull[:, :3].T + hull[:, 3]
            wanted = np.clip([*np.floor(xyz.min(0)), *np.ceil(xyz.max(0))], -32768, 32767)
            require(n == 6 and len(verts) == 8 and len(edges) == 12 and len(polys) == 6 and len(brushes) == 1
                    and np.array_equal(wanted, box) and all(face[-2] == 4 for face in polys)
                    and np.allclose(distances.max(0), 0) and np.all((abs(distances) < .001).sum(1) == 3)
                    and len(set(map(tuple, hull[:, :3]))) == 6, "Invalid convex flight box")
    _bcm_mask(mats)
    require(mask == area.mask and not mask & 0x9400, "Incorrect or forbidden BCM8 leaf contents")
    return mask


def validate_bcm(data, *, strict=True):
    model = read_bcm(data)
    require(all(map(math.isfinite, model.header[3:13])), "Invalid BCM8 header coordinates")
    children, leaves = [], []
    for axis, value, a, b in model.nodes:
        require(0 <= axis <= 2 and math.isfinite(value), "Invalid BCM8 outer split")
        children.append([i for i in (a, b) if i >= 0])
        leaves.extend(~i for i in (a, b) if i < 0)
    if children:
        require(len(check_tree(children, 0, limit=128)) == len(children), "Unreachable BCM8 split")
    else:
        leaves.append(0)
    require(sorted(leaves) == list(range(len(model.areas))), "Bad BCM8 area references")
    mask = 0
    for area in model.areas:
        mask |= _check_collision_area(area, strict)
    require(mask == model.header[13] and not mask & 0x9400, "Incorrect or forbidden BCM8 model contents")
    if strict:
        boxes = np.array([area.header[2:] for area in model.areas])
        require((*boxes[:, :3].min(0), *boxes[:, 3:].max(0)) == model.header[7:13],
                "Inconsistent BCM8 model bounds")
        pending = [0] if model.nodes else []
        # Reconstruct each subtree envelope bottom up, independent of disk order.
        subtrees = {~i: box for i, box in enumerate(boxes)}
        while pending:
            i = pending[-1]
            axis, cut, front, back = model.nodes[i]
            missing = [k for k in (front, back) if k not in subtrees]
            if missing:
                pending.extend(missing)
                continue
            pending.pop()
            a, b = subtrees[front], subtrees[back]
            require(a[axis] >= cut >= b[axis+3], "BCM8 leaf crosses its outer split")
            subtrees[i] = (*np.minimum(a[:3], b[:3]), *np.maximum(a[3:], b[3:]))
    return model


def floor_supports(triangles, tagged=None):
    """Retain whole support triangles, including each level and the exact rims of holes."""
    tri = np.asarray(triangles, dtype=float)
    normals = np.cross(tri[:, 1]-tri[:, 0], tri[:, 2]-tri[:, 0])
    lengths = np.linalg.norm(normals, axis=1)
    keep = normals[:, 2] >= .7 * lengths
    if tagged is not None:
        keep |= np.asarray(tagged, dtype=bool) & (normals[:, 2] != 0)
    keep &= lengths > 0
    require(keep.any(), "No upward floor supports. Check winding, up axis or --floor-slot.")
    floor = tri[keep].copy()
    reverse = normals[keep, 2] < 0
    floor[reverse] = floor[reverse, ::-1]
    return floor
