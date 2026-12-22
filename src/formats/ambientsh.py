_TAG = 1 << 30
_CORNERS = (np.arange(8)[:, None] >> np.arange(3)) & 1 if np is not None else None


def _nearest(corners, samples):
    # Squared distance via dot products. Chunk corner rows to bound the working set.
    # argmin keeps the lower input sample ID at an exact bisector.
    norm = np.einsum("ij,ij->i", samples, samples)
    limit = max(1, (1 << 20) // len(samples))
    ids = np.empty(len(corners), dtype=np.int64)
    for start in range(0, len(corners), limit):
        batch = corners[start:start + limit]
        score = (-2 * batch) @ samples.T
        score += norm
        ids[start:start + len(batch)] = score.argmin(1)
    delta = samples[ids] - corners
    return ids, np.einsum("ij,ij->i", delta, delta)


def _tree(positions):
    # Evaluate shared corners once per level. Keep the final DFS numbering
    # independent of the order in which the vectorized distance jobs run.
    levels = []
    side = 65536
    cells = np.full((1, 3), -32768, np.int64)
    while len(cells):
        xyz = cells[:, None, :] + _CORNERS * side
        keys = (xyz + 32768) @ np.array([1, 1 << 17, 1 << 34], np.int64)
        _, first, indices = np.unique(keys.ravel(), return_index=True, return_inverse=True)
        ids, distances = _nearest(xyz.reshape(-1, 3)[first], positions)
        lookup = indices.reshape(-1, 8)
        nearest = ids[lookup]
        split = ((side > 64) & (distances[lookup].min(1) < side * side)
                 & (nearest.max(1) != nearest.min(1)))
        levels.append((nearest | _TAG, split))
        side //= 2
        cells = (cells[split, None, :] + _CORNERS * side).reshape(-1, 3)

    nodes, terminal = [], {}
    cursors = [0] * len(levels)

    def visit(depth):
        row = cursors[depth]
        cursors[depth] += 1
        nearest, split = levels[depth]
        if split[row]:
            index = len(nodes)
            nodes.append(None)
            nodes[index] = tuple(visit(depth + 1) for _ in range(8))
            return index
        ids = sorted(set(nearest[row]))
        if len(ids) == 1:
            return ids[0]
        key = tuple(ids + [ids[-1]] * (8 - len(ids)))
        if key not in terminal:
            terminal[key] = len(nodes)
            nodes.append(key)
        return terminal[key]

    root = visit(0)
    if root & _TAG:
        nodes.append((root,) * 8)
    return nodes


def encode_ambientsh(positions, coefficients) -> bytes:
    """Write one positioned RGB triplet per real SH basis in band order."""
    xyz, rgb = np.asarray(positions), np.asarray(coefficients, np.float64)
    if xyz.ndim != 2 or xyz.shape[1] != 3 or not 0 < len(xyz) < _TAG or rgb.shape != (len(xyz), 27):
        raise ValueError("Expected N integer XYZ positions and N rows of 27 SH coefficients")
    if (not np.isfinite(xyz).all() or xyz.min() < -32768 or xyz.max() > 32767
            or np.any(xyz != np.rint(xyz)) or len(np.unique(xyz, axis=0)) != len(xyz)):
        raise ValueError("Ambient positions must be unique signed shorts")
    if not np.isfinite(rgb).all() or np.abs(rgb).max() > 65504:
        raise ValueError("Ambient coefficients must be finite binary16 values")
    nodes = _tree(xyz.astype(np.int64))
    samples = np.empty(len(xyz), dtype=[("rgb", ">f2", 27), ("xyz", ">i2", 3)])
    samples["rgb"], samples["xyz"] = rgb, xyz
    return (struct.pack(">III", 0x21155702, len(nodes), len(samples))
            + np.asarray(nodes, ">u4").tobytes() + samples.tobytes())

def _basis(direction):
    x,y,z = np.moveaxis(direction,-1,0)
    return np.stack((np.full_like(x,.282095), .488603*y, .488603*z, .488603*x,
                     1.092548*x*y,1.092548*y*z,.315392*(3*z*z-1),1.092548*x*z,
                     .546274*(x*x-y*y)),axis=-1)


@dataclass
class AmbientSH:
    nodes: list
    samples: list

    def pack(self):
        return (struct.pack(">III", 0x21155702, len(self.nodes), len(self.samples))
                + pack_rows("8I", self.nodes) + pack_rows("27e3h", self.samples))


def read_ambientsh(data):
    source = BinaryReader(data)
    magic, n, count = source.read("III")
    require(magic == 0x21155702 and n and count and 12+32*n+60*count == len(data) <= 16 << 20,
            "Invalid ambient SH header, counts or length")
    return AmbientSH(source.array("8I", n), source.array("27e3h", count))


def validate_ambientsh(data, *, strict=True):
    sh = read_ambientsh(data)
    require(all(math.isfinite(x) for row in sh.samples for x in row[:27]), "Nonfinite ambient coefficient")
    children, samples = [], set()
    for row in sh.nodes:
        require(all(ref < 1 << 31 for ref in row), "Reserved ambient child bit")
        samples.update(ref ^ _TAG for ref in row if ref & _TAG)
        children.append([ref for ref in row if not ref & _TAG])
    heights = check_tree(children, 0, shared=True, limit=11)
    require(len(heights) == len(sh.nodes) and samples and max(samples) < len(sh.samples),
            "Invalid ambient sample or unreachable node")
    cost = {}
    for i in sorted(heights, key=heights.get):
        cost[i] = 1 + sum(cost[j] for j in children[i])
        require(cost[i] <= 2**21, "Ambient DAG expansion exceeds 64 MiB")
    if strict:
        require(len(samples) == len(sh.samples) == len({s[-3:] for s in sh.samples}),
                "Duplicate or unreachable ambient sample")
    return sh


def _ambient_rgb(value):
    color = np.broadcast_to(np.asarray(value, dtype=float), (3,))
    require(np.isfinite(color).all() and color.min() >= 0, "Expected nonnegative ambient RGB")
    return color


def bake_ambientsh(nav, spec):
    """Project diffuse light onto nine real basis functions at walkable eye positions."""
    if not isinstance(spec, dict):
        spec = {"ambient": spec}
    lights = spec.get("lights", [])
    samples = set()
    for b in nav.areaBounds[1:]:
        center = box_center(b)
        # A 64-unit lattice makes every chosen sample an exact octree corner.
        for x in range(math.ceil(b[0]/128)*128, b[3]+1, 128):
            for y in range(math.ceil(b[1]/128)*128, b[4]+1, 128):
                z = round((center[2]+64)/64)*64
                if nav.at((x, y, z)):
                    samples.add((x, y, z))
    if not samples:
        samples.add(tuple(np.rint(box_center(nav.areaBounds[1]) + [0, 0, 64]).astype(int)))
    xyz = np.array(sorted(samples))
    sh = np.zeros((len(xyz), 9, 3))
    sh[:, 0] = _ambient_rgb(spec.get("ambient", .035))
    for light in lights:
        kind = light["type"]
        rgb = _ambient_rgb(light["color"])
        if kind == "ambient":
            sh[:, 0] += rgb
            continue
        if kind == "sky":
            sh[:, 0] += rgb * .5
            sh[:, 2] += rgb * math.sqrt(3)/4
            continue
        require(kind in ("point", "sun"), f"Unknown light type {kind}")
        if kind == "point":
            vectors = np.asarray(light["position"], dtype=float) - xyz
            radius = positive(light["radius"])
            gain = (1 + np.sum((vectors/radius)**2, axis=1))**-2
        else:
            vectors = np.broadcast_to(light["direction"], xyz.shape).astype(float)
            require(np.linalg.norm(vectors[0]) > 0, "Sun needs a direction toward the light")
            gain = np.ones(len(xyz))
        basis = _basis(_normalize(vectors))
        basis[:, 1:4] *= 2/3
        basis[:, 4:] *= .25
        sh += (basis*gain[:, None])[:, :, None] * rgb
    data = encode_ambientsh(xyz, sh.reshape(-1, 27))
    field = validate_ambientsh(data)
    require(any(any(row[:27]) for row in field.samples), "Ambient field is black. Increase the fill.")
    return data
