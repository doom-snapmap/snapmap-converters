SND_MAGIC = b"SND\x0b"
SND_FORMATS = ("4f", "3f", "i", "HHHhh3h", "i", "4H", "Ihh")
SND_LIMITS = (65536, 65536, 65536, 32769, 65536, 4096, 32768)


@dataclass
class SoundBSP:
    planes: list
    vertices: list
    indices: list
    faces: list
    incidence: list
    areas: list
    nodes: list
    environments: int
    doors: int

    def tables(self):
        return self.planes, self.vertices, self.indices, self.faces, self.incidence, self.areas, self.nodes

    def pack(self):
        return (SND_MAGIC + pack_arrays(SND_FORMATS, self.tables())
                + struct.pack(">II4s", self.environments, self.doors, SND_MAGIC))

    def at(self, point):
        return _sound_at(self.planes, self.nodes, point)


def _sound_at(planes, nodes, point):
    i = 1
    for _ in range(len(nodes)):
        if i <= 0:
            return -i
        plane, front, back = nodes[i]
        p = planes[plane]
        i = front if sum(a*b for a, b in zip(p[:3], point)) + p[3] >= 0 else back
    raise ValueError("Cyclic sound tree")


def _sound_tree(nodes, planes, area_count, *, dummies=()):
    children, leaves = [[]], set()
    for plane, a, b in nodes[1:]:
        require(plane < len(planes) and -area_count < min(a, b) <= max(a, b) < len(nodes),
                "Invalid sound split reference")
        children.append([j for j in (a, b) if j > 0])
        leaves.update(-j for j in (a, b) if j < 0)
    visited = check_tree(children, 1, shared=bool(dummies))
    require(set(visited) == set(range(1, len(nodes))) - {n for n, a in dummies}
            and leaves == set(range(1, area_count)) - {a for n, a in dummies},
            "Unreachable sound node or area")


def _sound_air(snd):
    """Find a nonempty air interval for every leaf of an authored box partition."""
    stack = [(1, [-math.inf]*3, [math.inf]*3)]
    seen = set()
    while stack:
        i, lo, hi = stack.pop()
        if i < 0:
            seen.add(-i)
            continue
        plane, a, b = snd.nodes[i]
        p = snd.planes[plane]
        axis = max(range(3), key=lambda k: abs(p[k]))
        if abs(p[axis]) != 1:
            # Arbitrary convex cuts are witnessed at their portal centroids.
            return
        if p[axis] < 0:
            a, b = b, a
        cut = -p[3]/p[axis]
        if a and cut < hi[axis]:
            low = lo.copy()
            low[axis] = max(lo[axis], cut)
            stack.append((a, low, hi))
        if b and cut > lo[axis]:
            high = hi.copy()
            high[axis] = min(hi[axis], cut)
            stack.append((b, lo, high))
    require(len(seen) == len(snd.areas)-1, "SND area has no occupied air")


def read_sbsp(data):
    source = BinaryReader(data)
    require(len(data) <= 16 << 20 and source.take(4) == SND_MAGIC, "Expected SND v11")
    tables = [source.array(fmt, limit=n) for fmt, n in zip(SND_FORMATS, SND_LIMITS)]
    env, doors, magic = source.read("II4s")
    require(magic == SND_MAGIC, "Missing SND trailer")
    source.finish()
    return SoundBSP(*tables, env, doors)


def validate_sbsp(data, *, strict=True):
    snd = read_sbsp(data)
    p, v, indices, faces, links, areas, nodes = snd.tables()
    require(p and v and faces and len(areas) >= 2 and len(nodes) >= 2, "Empty SND table")
    require(not any(v[0]+faces[0]+areas[0]+nodes[0]), "Invalid SND dummy records")
    require(1 <= snd.environments <= 65535 and (not strict or snd.doors == 0), "Invalid SND slot counts")
    require(all(math.isfinite(x) for row in p+v for x in row), "Nonfinite SND geometry")
    require(all(abs(sum(x*x for x in plane[:3])-1) <= .0001 for plane in p), "Non-unit SND normal")
    _sound_tree(nodes, p, len(areas))
    if strict:
        _sound_air(snd)
    require(all(0 < i < len(v) for i, in indices), "Invalid SND vertex index")
    used_links, used_indices = set(), set()
    signs = set()
    for i, (degree, first, kind, slot) in enumerate(areas[1:], 1):
        require(degree <= 128 and first+degree <= len(links), "Invalid SND degree or incidence span")
        require(kind == 0 and slot < snd.environments or
                not strict and (kind == 1 or kind == 2 and slot < snd.doors), "Invalid SND area kind or slot")
        for j in range(first, first+degree):
            ref, = links[j]
            require(0 < abs(ref) < len(faces) and ref not in signs
                    and abs(faces[abs(ref)][3 + (ref < 0)]) == i, "Incorrect signed SND incidence")
            used_links.add(j)
            signs.add(ref)
    for i, (plane, count, first, front, back, *center) in enumerate(faces[1:], 1):
        require(i in signs and -i in signs and abs(front) != abs(back), "Missing paired SND incidence")
        require(plane < len(p) and first+count <= len(indices), "Bad SND portal span")
        if not strict:
            continue
        require(3 <= count <= 32 and min(front, back) > 0, "Invalid SND portal endpoints or size")
        ring = [v[k] for k, in indices[first:first+count]]
        used_indices.update(range(first, first+count))
        require(len(set(ring)) == count, "Duplicate SND portal vertex")
        points = np.array(ring)
        mean, normal = points.mean(0), np.array(p[plane][:3])
        require(list(map(int, mean)) == center and np.max(abs(points @ normal + p[plane][3])) <= .01,
                "Bad SND portal center or plane")
        for j, x in enumerate(points):
            other = np.roll(points, -j, axis=0)[2:]
            require(np.all(np.cross(points[(j+1)%count]-x, other-x) @ normal < -1e-6),
                    "SND ring must be strictly convex and clockwise")
        require((snd.at(mean+.1*normal), snd.at(mean-.1*normal)) == (front, back),
                f"SND portal {i} misses its two areas at +/-0.1")
    if strict:
        require(len(used_links) == len(links) == 2*(len(faces)-1) and
                len(used_indices) == len(indices) == sum(f[1] for f in faces), "Unused or aliased SND runs")
    return snd


def _shell(bounds):
    low, high = np.asarray(bounds, dtype=float).reshape(2, 3)
    if not np.isfinite(bounds).all() or (low >= high).any():
        raise ValueError("A sound shell needs nonempty finite bounds")
    for axis, unit in enumerate(np.eye(3)):
        yield (*unit, -low[axis]), 2 * axis + 2, 0
        yield (*-unit, high[axis]), 2 * axis + 3 if axis < 2 else -1, 0


def _unit(plane):
    length = math.hypot(*plane[:3])
    if length == 0 or len(plane) != 4 or not all(map(math.isfinite, plane)):
        raise ValueError(f"Invalid acoustic plane {plane}")
    return tuple(x / length for x in plane)


def encode_sbsp(bounds, nodes=(), portals=(), slots=(1,)) -> bytes:
    """Build SND v11 with negative area leaves, root 1, zero void and clockwise portal rings."""
    if not 1 <= len(slots) <= 4095 or not 0 <= min(slots) <= max(slots) < 65535:
        raise ValueError("Invalid acoustic area or environment count")
    if not nodes:
        if len(slots) != 1:
            raise ValueError("A multi-area sound field requires a partition tree")
        nodes = tuple(_shell(bounds))
    if len(nodes) > 32767:
        raise ValueError("Too many signed SND nodes")
    planes, vertices, indices = [], [(0, 0, 0)], []
    faces, incidence = [(0,) * 8], [[] for _ in slots]
    area_faces, areas, tree = [], [(0,) * 4], [(0,) * 3]
    for plane, front, back in nodes:
        if not -len(slots) <= min(front, back) <= max(front, back) <= len(nodes):
            raise ValueError(f"Invalid child in SND node {len(tree)}")
        tree.append((len(planes), front, back))
        # Classify against the actual float32 split, before writing the face.
        planes.append(tuple(np.asarray(_unit(plane), np.float32)))

    _sound_tree(tree, planes, len(slots)+1)

    for front, back, points in portals:
        ring = np.asarray(points, np.float32).astype(np.float64)
        if ring.ndim != 2 or not 3 <= len(ring) <= 32 or ring.shape[1] != 3 or not np.isfinite(ring).all():
            raise ValueError(f"Invalid acoustic portal {len(faces)} ring")
        center = ring.mean(axis=0)
        normal = np.cross(ring[2] - ring[0], ring[1] - ring[0])
        if not np.linalg.norm(normal):
            raise ValueError(f"Degenerate acoustic portal {len(faces)}")
        normal /= np.linalg.norm(normal)
        sides = _sound_at(planes, tree, center + normal * .1), _sound_at(planes, tree, center - normal * .1)
        if sides == (back, front):
            normal, ring = -normal, ring[::-1]
        elif sides != (front, back):
            raise ValueError(f"Acoustic portal {len(faces)} expects {front}/{back}, observed {sides}")
        if front == back or min(front, back) <= 0:
            raise ValueError("An acoustic portal must join two distinct air cells")
        if len(vertices) + len(ring) > 65536 or len(faces) > 32768:
            raise ValueError("Acoustic portal data exceeds SND index ranges")
        incidence[front - 1].append(len(faces))
        incidence[back - 1].append(-len(faces))
        faces.append((len(planes), len(ring), len(indices), front, back, *center.clip(-32768, 32767).astype(int)))
        planes.append((*normal, -normal @ center))
        indices.extend((len(vertices) + i,) for i in range(len(ring)))
        vertices.extend(ring)
    for neighbors, slot in zip(incidence, slots, strict=True):
        if len(neighbors) > 128:
            raise ValueError("Acoustic area exceeds sound route degree")
        areas.append((len(neighbors), len(area_faces), 0, slot))
        area_faces.extend((face,) for face in neighbors)

    snd = SoundBSP(planes, vertices, indices, faces, area_faces, areas, tree, max(slots)+1, 0)
    require(all(len(rows) <= n for rows, n in zip(snd.tables(), SND_LIMITS)), "SND table exceeds index range")
    data = snd.pack()
    validate_sbsp(data)
    return data


def _zone_tree(boxes):
    """Partition disjoint boxes. Clip straddlers when no full separating cut exists."""
    nodes = []

    def build(ids, lo, hi):
        if not ids:
            return 0
        rows = boxes[ids]
        if len(ids) == 1 and np.all(rows[0, :3] <= lo) and np.all(rows[0, 3:] >= hi):
            return -ids[0]-1
        best = None
        for i in range(3):
            coords = np.unique(rows[:, [i, i+3]])
            coords = coords[(coords > lo[i]) & (coords < hi[i])]
            if not len(coords):
                continue
            front = len(ids) - np.searchsorted(np.sort(rows[:, i+3]), coords, side="right")
            back = np.searchsorted(np.sort(rows[:, i]), coords)
            score = (front + back) * (len(ids)+1) + abs(front-back)
            j = score.argmin()
            best = min(best or (math.inf,), (score[j], i, coords[j]))
        require(best and len(nodes) < 32767, "Overlapping sound zones or excessive BSP complexity")
        _, i, cut = best
        idx = len(nodes)
        nodes.append(None)
        left, right = lo.copy(), hi.copy()
        left[i] = right[i] = cut
        a = build([j for j in ids if boxes[j, i+3] > cut], left, hi)
        b = build([j for j in ids if boxes[j, i] < cut], lo, right)
        nodes[idx] = ((*np.eye(3)[i], -cut), a, b)
        return idx+1

    build(list(range(len(boxes))), np.full(3, -np.inf), np.full(3, np.inf))
    return nodes


def _zone_faces(boxes):
    for i, a in enumerate(boxes):
        for j in range(i):
            b = boxes[j]
            lo, hi = np.maximum(a[:3], b[:3]), np.minimum(a[3:], b[3:])
            if (hi < lo).any() or (hi == lo).sum() != 1:
                continue
            u, v = np.eye(3)[hi > lo] * (hi-lo)
            yield i+1, j+1, [lo, lo+u, hi, lo+v]


def compile_sbsp(bounds, spec=None):
    if spec is None:
        return encode_sbsp(bounds)
    rows = spec["zones"] if isinstance(spec, dict) else spec
    require(1 <= len(rows) <= 4095, "Expected 1..4095 sound zones")
    slots = [row.get("slot", 1) if isinstance(row, dict) else 1 for row in rows]
    boxes = np.array([checked_box(row["bounds"] if isinstance(row, dict) else row) for row in rows])
    require(np.all(boxes[:, :3] >= bounds[:3]) and np.all(boxes[:, 3:] <= bounds[3:]),
            "Sound zones must fit in the room")
    if isinstance(spec, dict) and "portals" in spec:
        faces = [(f["front"], f["back"], f["vertices"]) for f in spec["portals"]]
    else:
        faces = _zone_faces(boxes)
    data = encode_sbsp(bounds, _zone_tree(boxes), faces, slots)
    snd = read_sbsp(data)
    for i, box in enumerate(boxes, 1):
        require(snd.at(box_center(box)) == i, f"Sound zone {i} has no air at its center")
    return data


def postmerge_sound(snd, door=None, mate=None, other=None):
    """Simulate the placement KD wrapper and signed list rebasing in the common doorway frame."""
    parts = [(snd, door, 1)]
    if door is not None:
        other = door if other is None else other
        a, b = (np.subtract(d.bounds[3:], d.bounds[:3]) for d in (door, other))
        require(max(a[:2]) == max(b[:2]) and a[2] == b[2], "Mismatched sound doorway")
        parts.append((snd if mate is None else mate, other, -1))
    out = SoundBSP([(1, 0, 0, 0)], [(0,)*3], [], [(0,)*8], [], [(0,)*4], [(0,)*3, None], 0, 0)
    dummies = []
    for source, socket, sign in parts:
        pb, vb, ib, fb, lb, ab, nb = map(len, out.tables())
        dummies.append((nb, ab))
        basis, origin = np.eye(3), np.zeros(3)
        if socket:
            basis[0] = socket.normal * sign
            basis[1] = np.cross(basis[2], basis[0])
            origin = socket.center

        def child(j):
            return j+nb if j > 0 else j-ab if j < 0 else 0

        for p in source.planes:
            out.planes.append((*(basis @ p[:3]), p[3] + origin @ p[:3]))
        out.nodes.append((0,)*3)
        out.nodes.extend((p+pb, child(a), child(b)) for p, a, b in source.nodes[1:])
        out.vertices.append((0,)*3)
        out.vertices.extend(tuple(basis @ (point-origin)) for point in source.vertices[1:])
        out.indices.extend((i+vb,) for i, in source.indices)
        out.faces.append((0,)*8)
        for p, n, first, a, b, *_ in source.faces[1:]:
            ring = [out.vertices[i] for i, in out.indices[ib+first:ib+first+n]]
            center = np.mean(ring, axis=0).clip(-32768, 32767).astype(int)
            out.faces.append((p+pb, n, first+ib, a+ab, b+ab, *center))
        out.incidence.extend((i+fb if i > 0 else i-fb,) for i, in source.incidence)
        out.areas.append((0,)*4)
        out.areas.extend((n, first+lb, kind, slot+out.environments) for n, first, kind, slot in source.areas[1:])
        out.environments += source.environments
    # A single placement deliberately has the same root on both sides.
    out.nodes[1] = (0, dummies[-1][0]+1, dummies[0][0]+1)
    _sound_tree(out.nodes, out.planes, len(out.areas), dummies=dummies)
    if door:
        back, front = out.at((-.1, 0, 0)), out.at((.1, 0, 0))
        require(back and front and back != front, f"Sound doorway {door.bounds} misses distinct air at +/-0.1")
        w = (door.bounds[4-door.axis]-door.bounds[1-door.axis])/2
        h = (door.bounds[5]-door.bounds[2])/2
        face = len(out.faces)
        out.faces.append((0, 4, len(out.indices), front, back, 0, 0, 0))
        for point in ((0, -w, -h), (0, -w, h), (0, w, h), (0, w, -h)):
            out.indices.append((len(out.vertices),))
            out.vertices.append(point)
        for area, ref in ((front, face), (back, -face)):
            n, first, kind, slot = out.areas[area]
            require(n < 128, "Merged sound degree exceeds 128")
            out.areas[area] = (n+1, len(out.incidence), kind, slot)
            out.incidence.extend([(ref,), *out.incidence[first:first+n]])
    require(all(len(rows) <= limit for rows, limit in zip(out.tables(), SND_LIMITS))
            and out.environments <= 65535, "Merged sound index overflow")
    return out


def check_sound_join(snd, door, mate=None, other=None):
    merged = postmerge_sound(snd, door, mate, other)
    return merged.faces[-1][4], merged.faces[-1][3]
