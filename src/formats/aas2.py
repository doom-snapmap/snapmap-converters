AAS_LUMPS = {
    "planes": "4f", "vertices": "3f", "edges": "3i", "edgeIndex": "i",
    "reachabilities": "I4H6h8s2i", "areas": "IHHIHHIiiI6H", "nodes": "4i",
    "portals": "6H", "portalIndex": "i", "clusters": "4i", "obstaclePVS": "B",
    "reachNames": "132s", "traversalAnimNames": "128s", "dependencyNames": "128s",
    "interactionEntityNames": "128s", "cover": "7f4H5I", "areaCoverIndex": "i",
    "touchingCoverIndex": "i", "traversalPoints": "6f8HI2HI4H", "hintNodes": "3f2H4BI",
    "trees": "3f3i", "areaBounds": "6h",
}


class AASFile:
    def __init__(self, header):
        self.header = header
        self.size = int(struct.unpack_from(">f", header, 250)[0] * 2)
        for name in AAS_LUMPS:
            setattr(self, name, [])

    def pack(self):
        return self.header + pack_arrays(AAS_LUMPS.values(), [getattr(self, name) for name in AAS_LUMPS])

    def at(self, point):
        i = self.trees[0][3]
        for _ in range(129):
            if i <= 0:
                return -i
            plane, _, a, b = self.nodes[i]
            x, y, z, d = self.planes[plane]
            i = a if x*point[0]+y*point[1]+z*point[2]+d > 0 else b
        raise ValueError("Excessive AAS tree depth")

    def ring(self, i):
        count, first = self.areas[i][2:4]
        require(count >= 3 and first + count <= len(self.edgeIndex), "Bad AAS edge run")
        pairs, indices = [], []
        for ref, in self.edgeIndex[first:first+count]:
            require(0 < abs(ref) < len(self.edges), "Missing AAS edge")
            u, v, flags = self.edges[abs(ref)]
            require(0 <= min(u, v) <= max(u, v) < len(self.vertices) and u != v, "Bad AAS vertex")
            pairs.append((u, v) if ref > 0 else (v, u))
            indices.append(ref)
        require(all(pairs[j-1][1] == pair[0] for j, pair in enumerate(pairs)), "Open AAS edge ring")
        return [self.vertices[u] for u, v in pairs], indices

    def pvs(self, area):
        """Decode one obstacle row to an integer bit mask, starting at a byte offset."""
        pos, bits, mask = self.areas[area][6], 0, 0
        while bits < len(self.areas):
            require(pos < len(self.obstaclePVS), "Truncated obstacle PVS")
            token, = self.obstaclePVS[pos]
            pos += 1
            if token & 128:
                bits += 1 + (token & 63)
                if token & 64:
                    require(pos < len(self.obstaclePVS), "Missing extended PVS run")
                    bits += self.obstaclePVS[pos][0] << 6
                    pos += 1
            else:
                mask |= token << bits
                bits += 7
        return mask


def read_aas2(data):
    source = BinaryReader(data)
    require(len(data) <= 16 << 20, "AAS exceeds 16 MiB")
    header = bytes(source.take(394))
    require(header[:6] == b"2SAA\x03\x1d" and struct.unpack_from(">i", header, 30)[0] == 1,
            "Expected idAAS2File 3.29 with type 1 settings")
    require(all(map(math.isfinite, struct.unpack_from(">6f2i27f4i", header, 238))), "Invalid AAS settings")
    nav = AASFile(header)
    require(nav.size in (48, 96, 128), "Unknown monster hull")
    for n, expected in enumerate((f"aas_monster{nav.size}", "aas", f"aas{nav.size}")):
        length, name = struct.unpack_from(">I64s", header, 34 + 68*n)
        require(length == 64 and name.split(b"\0", 1)[0] == expected.encode(), "Mismatched AAS settings")
    for name, fmt in AAS_LUMPS.items():
        setattr(nav, name, source.array(fmt))
    source.finish()
    return nav


def _check_aas_tree(nav):
    area_ids, children = set(), [[]]
    for plane, flags, a, b in nav.nodes[1:]:
        require(0 <= plane < len(nav.planes) and flags == int(nav.planes[plane][2] != 0), "Invalid AAS split")
        children.append([j for j in (a, b) if j > 0])
        area_ids.update(-j for j in (a, b) if j < 0)
    require(nav.trees == [(0, 0, 1, 1, 1, len(nav.areas))], "Expected a single AAS tree")
    heights = check_tree(children, 1, limit=128)
    require(len(heights) == len(children)-1 and area_ids == set(range(1, len(nav.areas))),
            "Unreachable AAS nodes or areas")


def _check_walks(nav):
    visited = [set(), set()]
    links = set()
    neighbors = defaultdict(set)
    for i, area in enumerate(nav.areas[1:], 1):
        for col in (0, 1):
            j = area[7+col]
            while j != -1:
                require(0 <= j < len(nav.reachabilities) and j not in visited[col], "Broken AAS reach chain")
                visited[col].add(j)
                r = nav.reachabilities[j]
                require(r[2+col] == i, "Wrong AAS reach owner")
                j = r[12+col]
    require(all(len(v) == len(nav.reachabilities) for v in visited), "Unlinked AAS reach")
    for r in nav.reachabilities:
        a, b = r[2:4]
        require(r[0] == 32 and r[1] == 5 and a != b and nav.areas[a][4] == nav.areas[b][4],
                "Invalid WALK or cluster")
        start, end = r[5:8], r[8:11]
        require(abs(start[2]-end[2]) <= _STEP, "Unwalkable step")
        for i, (x, y, z) in ((a, start), (b, end)):
            require(nav.at((x, y, z+2)) == i and nav.areaBounds[i][2] == z, "WALK misses its floor")
        links.add((a, b, start, end))
        neighbors[a].add(b)
    require(all((b, a, end, start) in links for a, b, start, end in links), "Missing reverse WALK")
    seen = set()
    for i in range(1, len(nav.areas)):
        if i in seen:
            continue
        pending, count = [i], 0
        while pending:
            j = pending.pop()
            if j not in seen:
                seen.add(j)
                count += 1
                pending.extend(neighbors[j])
        require(count == nav.clusters[nav.areas[i][4]][0], "Disconnected AAS cluster")


def validate_aas2(data, size=None):
    """Check the authored single-tree, walk-only profile after float32 and short quantization."""
    nav = read_aas2(data)
    require(size is None or size == nav.size, "Wrong AAS monster class")
    profile = _profile(nav.size)
    require(nav.header[14:] == profile.header[14:], "Unexpected AAS class settings")
    require(1 < len(nav.areas) == len(nav.areaBounds) <= 65536, "Missing AAS area bounds")
    for key in ("areas", "areaBounds", "edges", "nodes", "clusters", "portals", "cover", "traversalPoints", "hintNodes"):
        rows = getattr(nav, key)
        require(rows and list(rows[0]) == getattr(profile, key)[0], f"Bad AAS {key} sentinel")
        if key in ("portals", "cover", "traversalPoints", "hintNodes"):
            require(len(rows) == 1, f"Non-walk AAS {key} data")
    require(not any(getattr(nav, k) for k in ("portalIndex", "reachNames", "traversalAnimNames", "dependencyNames",
                                             "interactionEntityNames", "areaCoverIndex", "touchingCoverIndex")),
            "Unexpected optional AAS data")
    require(all(math.isfinite(v) for rows in (nav.planes, nav.vertices) for row in rows for v in row)
            and all(abs(math.hypot(*p[:3])-1) < .0001 for p in nav.planes), "Invalid AAS geometry")
    _check_aas_tree(nav)
    clusters, used = defaultdict(list), set()
    for i, area in enumerate(nav.areas[1:], 1):
        require(area[:2] == (8, 10) and 0 < area[4] < min(32768, len(nav.clusters)) and not any(area[9:]),
                "Bad AAS area flags, cluster or optional spans")
        clusters[area[4]].append(area[5])
        points, indices = nav.ring(i)
        require(len(set(points)) == len(points) and not used.intersection(indices), "Repeated AAS edge or corner")
        used.update(indices)
        ring = np.array(points)
        delta = np.roll(ring, -1, 0)-ring
        turns = np.cross(delta, np.roll(delta, -1, 0))[:, 2]
        require(turns.min() < 0 and turns.max() <= 0, "AAS floor must be convex and clockwise")
        require(bounds_of(ring) == nav.areaBounds[i] and nav.at(ring.mean(0)+(0, 0, 2)) == i,
                "AAS area bounds or floor probe mismatch")
        mask = nav.pvs(i)
        require(mask & (1 << i) and mask.bit_length() <= len(nav.areas), "Invalid AAS obstacle row")
    require(len(used) == len(nav.edgeIndex) and {abs(i) for i in used} == set(range(1, len(nav.edges))),
            "Unreferenced AAS edge or index")
    for i, (a, b, flags) in enumerate(nav.edges[1:], 1):
        require(flags in (0xc00, 0xc01, 0xc02) and (flags == 0xc00) == (i in used and -i in used),
                "Incorrect AAS boundary or shared edge flags")
    for i, row in enumerate(nav.clusters[1:], 1):
        n = len(clusters[i])
        require(n and row == (n, n, 0, 0) and sorted(clusters[i]) == list(range(n)), "Invalid AAS cluster ordinals")
    _check_walks(nav)
    return nav


_PITCH = 8  # All three radii are exact multiples. A .7 slope rises less than one step per cell.
_STEP = 18
_COLUMN = 65536  # packed (column number, signed-short height + bias)
_ROW = _COLUMN // _PITCH + 2


@dataclass(frozen=True)
class _Cell:
    x: int
    y: int
    z: int
    right: int
    top: int
    ledge: int = -1  # clockwise edge number, 0 is -X


def _profile(size):
    r, h = size // 2, 96 if size == 48 else 180
    words = [-r, -r, 0, r, r, h, 0, 0, 0, 0, -1, 1066, _STEP, 0, 0, 0, .7,
             80, 260, 150, 50, 0, 0, 1024, 32, 64, 1024, 64, 8, 64, 32, 80,
             0, 8, 256, 100, 100, 100, 200]
    strings = (f"aas_monster{size}", "aas", f"aas{size}")
    header = struct.pack(">4sBBII4ii", b"2SAA", 3, 29, 0, 0, 0, 0, 0, 0, 1)
    header += b"".join(struct.pack(">I64s", 64, s.encode()) for s in strings)
    out = AASFile(header + struct.pack(">6f2i27f4i", *words))
    out.edges.append([0, 0, 0])
    out.nodes.append([0, 0, 0, 0])
    out.areas.append([0, 0, 0, 0, 0, 0, 0, -1, -1, 0, 0, 0, 0, 0, 0, 0])
    out.areaBounds.append([1, 1, 1, -1, -1, -1])
    out.clusters.append([0, 0, 0, 0])
    out.portals.append([0, 0, 0, 0, 0, 65535])
    out.cover.append([*([0] * 7), 65535, 0, 0, 0, 0, 0, 0, 16383, 0])
    out.traversalPoints.append([*([0] * 12), 65535, 0, 0, 65535, 65535, 0, 0, 0, 128, 0])
    out.hintNodes.append([0] * 10)
    return out


def _raster(triangles, *, floor, radius=0):
    """Test centers for supports and project the full square onto each obstacle edge normal."""
    if not len(triangles):
        return
    t = np.asarray(triangles, dtype=np.float64)
    if t.ndim != 3 or t.shape[1:] != (3, 3) or not np.all(np.isfinite(t)):
        raise ValueError("AAS needs finite triangles in game units")
    if t.min() < -32768 or t.max() > 32767:
        raise ValueError("Recenter navigation geometry within signed-short bounds")
    normals = np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0])
    length = np.linalg.norm(normals, axis=1)
    keep = length > 1e-8
    if floor:
        keep &= normals[:, 2] >= .7 * length
    t, normals = t[keep], normals[keep]
    lo, hi = t.min(axis=1), t.max(axis=1)
    # Project the swept square onto each separating axis. Walkable slopes already
    # participate in support erosion, so they only need the local height test.
    spread = np.where(normals[:, 2] < .7 * length[keep], radius, 0)
    start = np.floor((lo[:, :2]-spread[:, None]) / _PITCH).astype(np.int64)
    shape = np.floor((hi[:, :2]+spread[:, None]) / _PITCH).astype(np.int64) - start + 1
    ends = np.cumsum(shape[:, 0] * shape[:, 1])
    for first in range(0, int(ends[-1]) if len(ends) else 0, 200_000):
        seq = np.arange(first, min(first + 200_000, ends[-1]), dtype=np.int64)
        i = np.searchsorted(ends, seq, side="right")
        offset = seq - ends[i] + shape[i, 0] * shape[i, 1]
        col = start[i, 0] + offset % shape[i, 0]
        row = start[i, 1] + offset // shape[i, 0]
        x, y = (col + .5) * _PITCH, (row + .5) * _PITCH
        extent = np.zeros(len(i)) if floor else spread[i] + _PITCH/2 - 1.e-6
        valid = ((x <= hi[i, 0] + extent) & (x >= lo[i, 0] - extent) &
                 (y <= hi[i, 1] + extent) & (y >= lo[i, 1] - extent))
        forward = np.where(normals[i, 2] >= 0, 1, -1)
        for j in range(3):
            a, b = t[i, j - 1], t[i, j]
            dx, dy = (b[:, :2] - a[:, :2]).T
            side = (x - a[:, 0]) * dy - (y - a[:, 1]) * dx
            valid &= side * forward <= (abs(dx) + abs(dy)) * extent + 1e-6
        i = i[valid]
        nx, ny, nz = normals[i].T
        px, py, pz = t[i, 0].T
        with np.errstate(divide="ignore", invalid="ignore"):
            z = pz - ((x[valid] - px) * nx + (y[valid] - py) * ny) / nz
            dz = extent[valid] * (abs(nx) + abs(ny)) / abs(nz)
            low = np.where(nz == 0, lo[i, 2], np.maximum(lo[i, 2], z - dz))
            high = np.where(nz == 0, hi[i, 2], np.minimum(hi[i, 2], z + dz))
        key = ((row[valid] * _ROW + col[valid]) * _COLUMN)
        yield key, low, high


def _supports(bounds, floor, solids, radius, height):
    samples = [key + np.rint(z).astype(np.int64) for key, z, _ in _raster(floor, floor=True)]
    if not samples or not any(map(len, samples)):
        return []
    keys = np.unique(np.concatenate(samples))
    # A support on the next column is a separate layer, even at the short limits.
    heights = (keys + 32768) // _COLUMN
    keys = keys[(np.diff(heights, append=heights[-1]+1) != 0) | (np.diff(keys, append=keys[-1]) >= height)]

    # Erode *the union* of compatible spans. Require a reachable support in
    # every neighboring column at each dilation, retaining stacked floors.
    for _ in range(math.ceil(radius / _PITCH)):
        if not len(keys):
            return []
        keep = np.ones(len(keys), dtype=bool)
        for delta in (1, _ROW - 1, _ROW, _ROW + 1):
            for sign in (-1, 1):
                target = keys + sign * delta * _COLUMN
                index = np.searchsorted(keys, target - _STEP)
                keep &= keys[np.minimum(index, len(keys) - 1)] <= target + _STEP
                keep &= index < len(keys)
        keys = keys[keep]

    # Block after erosion so a wall on a grid line gets the exact inset on both sides.
    for columns, low, high in _raster(solids, floor=False, radius=radius):
        if not len(columns):
            continue
        lows = columns + np.floor(low).astype(np.int64)
        highs = columns + np.ceil(high).astype(np.int64)
        order = lows.argsort()
        stop = np.searchsorted(lows[order], keys + height)
        highest = np.maximum.accumulate(highs[order])[np.maximum(0, stop - 1)]
        keys = keys[(stop == 0) | (highest <= keys + _STEP)]

    cols, z = np.divmod(keys + 32768, _COLUMN)
    y, x = np.divmod(cols + _ROW // 2, _ROW)
    x = (x - _ROW // 2) * _PITCH
    y *= _PITCH
    z -= 32768
    inside = ((x >= bounds[0] + radius) & (x + _PITCH <= bounds[3] - radius) &
              (y >= bounds[1] + radius) & (y + _PITCH <= bounds[4] - radius) &
              (z >= bounds[2]) & (z + height <= bounds[5]))
    return sorted(zip(z[inside].tolist(), y[inside].tolist(), x[inside].tolist()))


def _rectangles(samples):
    """Coalesce horizontal runs of equal height, then equal runs across rows."""
    cells = []
    previous = {}
    for (z, y), points in groupby(samples, key=lambda p: p[:2]):
        runs = {}
        for _, run in groupby(enumerate(points), key=lambda p: p[1][2] - p[0] * _PITCH):
            xs = [pt[2] for _, pt in run]
            lo, hi = xs[0], xs[-1] + _PITCH
            key = (lo, hi, z)
            old = previous.get(key)
            if old is None or cells[old].top != y:
                old = len(cells)
                cells.append(_Cell(lo, y, z, hi, y + _PITCH))
            else:
                cells[old] = _Cell(lo, cells[old].y, z, hi, y + _PITCH)
            runs[key] = old
        previous = runs
    return cells


def _check_sill(floor, door, depth):
    """Require real support under the full doorway return, before adding the overhang."""
    axis, side = door.axis, 1-door.axis
    z = door.bounds[2]
    # Test the sill and the last in-room cross-section, with samples between them.
    distance = np.linspace(0, depth, 1+math.ceil(depth/_PITCH))
    across = np.linspace(-door.width/2, door.width/2, 1+math.ceil(door.width/_PITCH))
    x, y = np.meshgrid(door.center[axis] - door.normal[axis]*distance, door.center[side] + across)
    covered = np.zeros(x.shape, bool)
    lo, hi = floor.min(1), floor.max(1)
    possible = ((lo[:, axis] <= x.max()) & (hi[:, axis] >= x.min()) &
                (lo[:, side] <= y.max()) & (hi[:, side] >= y.min()) &
                (lo[:, 2] <= z+.01) & (hi[:, 2] >= z-.01))
    for tri in floor[possible]:
        a, b, c = tri[:, [axis, side, 2]]
        u, v = b-a, c-a
        det = u[0]*v[1]-u[1]*v[0]
        if not det:
            continue
        s = ((x-a[0])*v[1]-(y-a[1])*v[0])/det
        t = ((y-a[1])*u[0]-(x-a[0])*u[1])/det
        covered |= ((s >= -1e-6) & (t >= -1e-6) & (s+t <= 1.000001) &
                    (abs(a[2]+s*u[2]+t*v[2]-z) < .01))
        if covered.all():
            return
    raise ValueError(f"Missing level floor under door {door.bounds}")


def _approaches(bounds, doors, floor, solids, radius, height):
    """The standard frame is wider than its 384 clear width and 32 return."""
    strips = []
    triangles = np.asarray(solids).reshape(-1, 3, 3)
    mins, maxs = triangles.min(axis=1), triangles.max(axis=1)
    inward = 32 + radius
    lo = [math.ceil(bounds[i] + inward) for i in (0, 1)]
    hi = [math.floor(bounds[i+3] - inward) for i in (0, 1)]
    for portal in doors:
        door = portal.bounds
        clear = portal.width / 2
        if clear <= radius or int(clear) != clear:
            raise ValueError(f"Door width must be even and exceed {2*radius}")
        if len(door) != 6 or any(int(x) != x for x in door):
            raise ValueError("AAS door coordinates must be integral")
        axis = 0 if door[0] == door[3] else 1
        side = 1 - axis
        if (door[axis] != door[axis+3]
                or door[5] - door[2] < height):
            raise ValueError("Expected a doorway with headroom")
        z = int(door[2])
        mid = int(portal.center[side])
        require(mid == portal.center[side], "Door center must be integral")
        half = int(clear) - radius
        start, end = [0, 0], [0, 0]
        start[side], end[side] = mid - half, mid + half
        face = int(door[axis])
        if face == bounds[axis]:
            start[axis], end[axis] = face - radius, face + inward
            ledge = 3 if axis else 0
        elif face == bounds[axis + 3]:
            start[axis], end[axis] = face - inward, face + radius
            ledge = 1 if axis else 2
        else:
            raise ValueError("AAS doorway plane must be on a wall of the module")
        if start[side] < lo[side] or end[side] > hi[side]:
            raise ValueError("Doorway too close to the corner for a standard approach")
        opening = ((maxs[:, side] > mid - clear) & (mins[:, side] < mid + clear) &
                   (maxs[:, axis] > start[axis] - radius) & (mins[:, axis] < end[axis] + radius) &
                   (maxs[:, 2] > z + _STEP) & (mins[:, 2] < z + height))
        if opening.any():
            raise ValueError("Blocked AAS door approach")
        _check_sill(floor, portal, inward)
        strips.append(_Cell(*start, z, *end, ledge))
    # The exact inside edge already accounts for the return and hull radius.
    interior = ((maxs[:, 0] > lo[0] - radius) & (mins[:, 0] < hi[0] + radius) &
                (maxs[:, 1] > lo[1] - radius) & (mins[:, 1] < hi[1] + radius))
    return lo, hi, strips, triangles[interior]


def _cells(bounds, doors, floor, solids, radius, height):
    if doors:
        lo, hi, strips, solids = _approaches(bounds, doors, np.asarray(floor), solids, radius, height)
    cells = _rectangles(_supports(bounds, floor, solids, radius, height))
    if doors:
        # Trim the sampled floor at the exact inside edge, preserving holes
        # and blocked space. No part except a strip may touch the next room.
        cells = [_Cell(max(c.x, lo[0]), max(c.y, lo[1]), c.z,
                       min(c.right, hi[0]), min(c.top, hi[1])) for c in cells]
        cells = [c for c in cells if c.right - c.x >= 3 and c.top - c.y >= 3]
        cells.extend(strips)
    if any(c.x < -32768 or c.y < -32768 or c.right > 32767 or c.top > 32767 for c in cells):
        raise ValueError("Recenter the module to accommodate the AAS door overhang")
    if not cells or len(cells) > 65535:
        raise ValueError(f"AAS has {len(cells)} clear areas for a {2 * radius} unit hull")
    return cells


def _sides(c):
    # axis, constant coordinate, transverse start and end, across-edge sign
    yield 0, c.x, c.y, c.top, -1
    yield 1, c.top, c.x, c.right, 1
    yield 0, c.right, c.y, c.top, 1
    yield 1, c.y, c.x, c.right, -1


def _point(axis, along, across, z):
    return (along, across, z) if axis == 0 else (across, along, z)


def _walk(out, a, b, axis, pos, lo, hi, za, zb):
    """Both directions, one unit inside each floor. Match the table's 5u inset."""
    mid = int((lo + hi) / 2)
    offsets = {mid}
    if hi - lo > 10:
        length = hi - lo - 10
        parts = max(1, math.ceil(length / 576))
        offsets.update(int(lo + 5 + k * length / parts) for k in range(parts + 1))
    for t in sorted(offsets):
        p = _point(axis, pos - 1, t, za)
        q = _point(axis, pos + 1, t, zb)
        for u, v, s, e in ((a, b, p, q), (b, a, q, p)):
            out.reachabilities.append([32, 5, u, v, 0, *s, *e, bytes(8), -1, -1])


def _topology(out, cells):
    """Split T junctions, share coplanar edges and add reaches across clear steps."""
    sides = defaultdict(list)
    for i, cell in enumerate(cells, 1):
        for axis, pos, lo, hi, sign in _sides(cell):
            sides[axis, pos, sign].append((lo, hi, cell.z, i))
    vertices, edges = {}, {}
    neighbors = [set() for _ in range(len(cells) + 1)]

    def vertex(point):
        if point not in vertices:
            vertices[point] = len(out.vertices)
            out.vertices.append(point)
        return vertices[point]

    for i, cell in enumerate(cells, 1):
        first = len(out.edgeIndex)
        for k, (axis, pos, lo, hi, sign) in enumerate(_sides(cell)):
            split = {lo, hi}
            for start, end, z, j in sides[axis, pos, -sign]:
                left, right = max(lo, start), min(hi, end)
                if right <= left or abs(cell.z - z) > _STEP:
                    continue
                split.update((left, right))
                if sign == 1 and right - left >= 3:
                    _walk(out, i, j, axis, pos, left, right, cell.z, z)
                    neighbors[i].add(j)
                    neighbors[j].add(i)
            ids = [vertex(_point(axis, pos, t, cell.z)) for t in sorted(split, reverse=k >= 2)]
            for a, b in zip(ids, ids[1:]):
                if (b, a) in edges:
                    idx = -edges[b, a]
                    out.edges[-idx][2] = 0xc00
                else:
                    idx = edges[a, b] = len(out.edges)
                    out.edges.append([a, b, 0xc02 if k == cell.ledge else 0xc01])
                out.edgeIndex.append((idx,))
        out.areas.append([8, 10, len(out.edgeIndex) - first, first, 0, 0, 0, -1, -1,
                                  0, 0, 0, 0, 0, 0, 0])
        out.areaBounds.append([cell.x, cell.y, cell.z, cell.right, cell.top, cell.z])
    for i, reach in enumerate(out.reachabilities):
        for col in (0, 1):
            area = out.areas[reach[2+col]]
            reach[12+col], area[7+col] = area[7+col], i

    # Each connected component is one cluster. An isolated ledge does not
    # become reachable by inventing a reverse jump or falling link.
    for i in range(1, len(out.areas)):
        if out.areas[i][4]:
            continue
        cluster = len(out.clusters)
        if cluster >= 32768:
            raise ValueError("AAS cluster index exceeds signed 16 bits")
        stack, count = [i], 0
        while stack:
            j = stack.pop()
            area = out.areas[j]
            if not area[4]:
                area[4], area[5] = cluster, count
                count += 1
                stack.extend(sorted(neighbors[j]))
        out.clusters.append([count, count, 0, 0])

    exits = [i for i, c in enumerate(cells, 1) if c.ledge >= 0]
    if (any(not neighbors[i] for i in exits)
            or len({out.areas[i][4] for i in exits}) > 1):
        raise ValueError("AAS door approaches do not share a traversable floor")


def _aas_tree(out, cells, height):
    """Median XY cuts over rectangles, then the vertical intervals of a column."""
    lookup = {}

    def reserve(axis, value):
        normal = [0, 0, 0]
        normal[axis] = 1
        key = (*normal, -value)
        if key not in lookup:
            lookup[key] = len(out.planes)
            out.planes.append(key)
        node = [lookup[key], int(axis == 2), 0, 0]
        out.nodes.append(node)
        return node

    def build(indices, depth):
        if depth > 120:
            raise ValueError("AAS tree leaves no depth for placement")
        base = len(out.nodes)
        if len(indices) == 1:
            i = indices[0]
            cell = cells[i - 1]
            for axis, sign, value in ((0, 1, cell.x), (0, -1, cell.right),
                                      (1, 1, cell.y), (1, -1, cell.top),
                                      (2, 1, cell.z - 9.6), (2, -1, cell.z + height)):
                # On a shared edge the branch with lower coordinates owns equality.
                node = reserve(axis, value)
                if sign > 0:
                    node[2] = len(out.nodes)
                else:
                    node[3] = len(out.nodes)
            out.nodes[-1][3] = -i
            return base
        best = None
        coords = [boxes[i] for i in indices]
        for axis in (0, 1, 2):
            # A straddling rectangle can appear in both children.
            faces = sorted({p[axis] for p in coords} | {p[axis+3] for p in coords})
            if len(faces) < 3:
                continue
            for value in dict.fromkeys((faces[len(faces) // 2], faces[1], faces[-2])):
                pos = [i for i in indices if boxes[i][axis+3] > value]
                neg = [i for i in indices if boxes[i][axis] < value]
                large = max(len(pos), len(neg))
                if large == len(indices):
                    continue
                score = large + len(pos) + len(neg)
                if best is None or score < best[0]:
                    best = score, axis, value, pos, neg
        if best is None:
            raise ValueError("Overlapping floor slabs in AAS")
        _, axis, value, pos, neg = best
        node = reserve(axis, value)
        node[2] = build(pos, depth + 1)
        node[3] = build(neg, depth + 1)
        return base

    boxes = [None] + [(c.x, c.y, c.z - 9.6, c.right, c.top, c.z + height - 9.6) for c in cells]
    build(list(range(1, len(boxes))), 1)
    out.trees.append([0, 0, 1, 1, 1, len(boxes)])


def _pvs(out):
    """Union tiles within the 1024-unit influence radius. Encode 7-bit literals and 6/14-bit skips."""
    def tiles(box, pad=0):
        for x in range((box[0]-pad)//256, (box[3]+pad)//256 + 1):
            for y in range((box[1]-pad)//256, (box[4]+pad)//256 + 1):
                yield x, y

    def zeros(match):
        bits = len(match[0])*7
        encoded = bytearray()
        while bits:
            n = min(16384, bits) - 1
            if n < 64:
                encoded.append(128 | n)
            else:
                encoded.extend((192 | (n & 63), n >> 6))
            bits -= n + 1
        return bytes(encoded)

    masks = defaultdict(int)
    for i, box in enumerate(out.areaBounds[1:], 1):
        bit = 1 << (i + i//7)
        for key in tiles(box):
            masks[key] |= bit
    radius = 1024
    tokens = [(i,) for i in range(256)]
    width = (len(out.areas) + 6)//7
    for area, box in zip(out.areas[1:], out.areaBounds[1:], strict=True):
        area[6] = len(out.obstaclePVS)
        mask = 0
        for key in tiles(box, radius):
            mask |= masks.get(key, 0)
        row = mask.to_bytes(width, "little")
        # The final literal may contain padding bits, so never skip it.
        encoded = re.sub(rb"\x00{3,}", zeros, row[:-1]) + row[-1:]
        out.obstaclePVS.extend(tokens[b] for b in encoded)


def encode_aas2(size, bounds, doors, floor, solids) -> bytes:
    """Build one class of static walk navigation from upward supports and solids."""
    if size not in (48, 96, 128):
        raise ValueError(f"Unknown monster hull {size}")
    if len(bounds) != 6 or any(not -32768 <= x <= 32767 for x in bounds):
        raise ValueError("AAS requires finite signed-short module bounds")
    out = _profile(size)
    radius = size // 2
    height = 96 if size == 48 else 180
    cells = _cells(bounds, doors, floor, solids, radius, height)
    _topology(out, cells)
    _aas_tree(out, cells, height)
    _pvs(out)
    data = out.pack()
    result = validate_aas2(data, size)
    for door in doors:
        _seam(result, door, 0)
    return data



def _turn(xy, yaw):
    x, y = xy
    for _ in range(yaw % 4):
        x, y = -y, x
    return x, y


def _seam(nav, door, yaw):
    r = nav.size // 2
    origin = (*door.center[:2], door.bounds[2])
    normal = _turn(door.normal[:2], yaw)
    inward = tuple(-c for c in normal)
    axis = 0 if normal[0] else 1
    side = 1-axis

    def place(point):
        return (*_turn((point[0]-origin[0], point[1]-origin[1]), yaw), point[2]-origin[2])

    i = nav.at((origin[0], origin[1], origin[2]+2))
    require(i and nav.areas[i][4], "No positive-cluster AAS strip at door")
    points, indices = nav.ring(i)
    ring = [place(q) for q in points]
    walks = [reach for reach in nav.reachabilities if reach[2] == i]
    dx, dy = _turn((sum(q[8]-q[5] for q in walks), sum(q[9]-q[6] for q in walks)), yaw)
    direction = (np.sign(dx), 0) if abs(dx) > abs(dy) else (0, np.sign(dy))
    require(direction == inward, "Door strip lacks inward WALKs")
    inside, flanks, ledges = [], [], []
    for j, a in enumerate(ring):
        b = ring[(j+1) % len(ring)]
        require(a[2] == 0, "Door strip is off the sill")
        if a[axis] == b[axis]:
            if a[axis]*inward[axis] > 0:
                inside.append((a[side], b[side]))
            else:
                require(nav.edges[abs(indices[j])][2] & 2, "Missing AAS doorway ledge")
                ledges.append(a[axis]*normal[axis])
        else:
            require(a[side] == b[side], "Skewed AAS door flank")
            flanks.append(a[side])
    half = door.width/2-r
    require(sorted(flanks) == [-half, half] and ledges == [r] and inside
            and sum(abs(a-b) for a, b in inside) == 2*half
            and {v[axis]*normal[axis] for v in ring} == {-32-r, r}, "Invalid AAS approach strip")
    require(all(nav.edges[abs(ref)][2] == 0xc00 for j, ref in enumerate(indices)
                if ring[j][axis] == ring[(j+1) % len(ring)][axis] == inward[axis]*(32+r)),
            "Door is only partly attached to the walk surface")
    boxes = []
    for box in nav.areaBounds[1:]:
        boxes.append(bounds_of(np.array([place(box[:3]), place(box[3:])])))
    return i-1, inward, sorted(flanks), boxes


def check_nav_join(nav, door, mate=None, other=None):
    """Align two serialized approaches and check inclusive merge candidates at all four cardinal yaws."""
    mate = nav if mate is None else mate
    other = door if other is None else other
    require(nav.size == mate.size and len(nav.areas)+len(mate.areas)+1 <= 65536
            and len(nav.clusters)+len(mate.clusters)+1 <= 32768, "Mismatched hulls or merged AAS limits")
    for yaw in range(4):
        a, u, left, boxes = _seam(nav, door, yaw)
        b, v, right, targets = _seam(mate, other, yaw + door.direction - other.direction + 2)
        require(sum(x*y for x, y in zip(u, v)) == -1 and left == right, "Misaligned AAS seam")
        axis = 0 if u[0] else 1
        for j, box in enumerate(boxes):
            if min(box[axis]*u[axis], box[axis+3]*u[axis]) > nav.size//2:
                continue
            hits = [k for k, dst in enumerate(targets)
                    if all(box[t] <= dst[t+3] and box[t+3] >= dst[t] for t in range(3))]
            require(hits == ([b] if j == a else []), f"Ambiguous or missing AAS join at yaw {yaw*90}")
    return 4


def nav_doors(nav):
    """Recover clear openings from outer ledge edges for a standalone --check-join."""
    for i, box in enumerate(nav.areaBounds[1:], 1):
        ring, refs = nav.ring(i)
        for j, ref in enumerate(refs):
            if nav.edges[abs(ref)][2] != 0xc02:
                continue
            a, b = ring[j], ring[(j+1) % len(ring)]
            axis = 0 if a[0] == b[0] else 1
            sign = 1 if a[axis] == box[axis+3] else -1
            lo, hi = list(box[:3]), list(box[3:])
            lo[axis] = hi[axis] = a[axis] - sign*nav.size//2
            lo[1-axis] -= nav.size//2
            hi[1-axis] += nav.size//2
            hi[2] += 256
            yield Door(tuple(lo+hi), axis if sign > 0 else axis+2, hi[1-axis]-lo[1-axis])
