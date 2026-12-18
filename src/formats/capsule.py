def _bounds(points):
    return (*points.min(axis=0), *points.max(axis=0))


# Construct one eighth of the capsule. Mirror it later to keep the sections symmetric.
def _octant(radius, length):
    points = [[0, 0, 0]]
    rings = []
    levels = [(0, 0)] if length > 0 else []
    levels += [(length, math.radians(angle)) for angle in (0, 30, 60)]
    for base, lat in levels:
        rings.append(list(range(len(points), len(points)+4)))
        horizontal = radius*math.cos(lat)
        for x, y in ((1,0), (math.sqrt(3)/2,.5), (.5,math.sqrt(3)/2), (0,1)):
            points.append([horizontal*x, horizontal*y, base + radius*math.sin(lat)])
    pole = len(points)
    points.append([0, 0, length+radius])
    faces = [[0, *rings[0]], [0, *(r[0] for r in rings), pole], [0, *(r[-1] for r in rings), pole]]
    for row, upper in zip(rings, rings[1:]):
        faces.extend([[row[i], row[i+1], upper[i+1], upper[i]] for i in range(3)])
    faces.extend([[rings[-1][i], rings[-1][i+1], pole] for i in range(3)])
    return np.asarray(points), faces


# Compare face normals with the direction away from the centre before writing the winding.
def _outward(points, faces):
    centre = points.mean(axis=0)
    result = []
    for indices in faces:
        face = points[indices]
        normal = np.cross(face[1]-face[0], face[2]-face[0])
        if normal @ (face.mean(axis=0)-centre) < 0:
            indices = indices[::-1]
        result.append(indices)
    return result


# Balance the inward error on flat faces against the outward error at corners.
@cache
def _radius_scale():
    points, faces = _octant(1., 0.)
    distances = []
    for loop in faces[3:]:
        a,b,c = points[loop[:3]]
        normal = np.cross(b-a,c-a)
        distances.append(abs(normal @ a) / np.linalg.norm(normal))
    return 2 / (1 + min(distances))


# Serialize the hull as aligned arrays. A high edge bit indicates reverse traversal.
def _octant_blob(points, faces):
    edges, loops, polys, uses = {}, [], bytearray(), {}
    for face in _outward(points, faces):
        box = _bounds(points[face])
        quantized = [*map(math.floor, box[:3]), *map(math.ceil, box[3:])]
        polys.extend(struct.pack(">6h2BH", *quantized, 0, len(face), len(loops)))
        for a, b in zip(face, [*face[1:], face[0]]):
            if (b,a) in edges:
                loops.append(edges[b,a] | 0x8000)
            else:
                index = edges.setdefault((a,b), len(edges))
                loops.append(index)
            key = tuple(sorted((a,b)))
            uses[key] = uses.get(key, 0) + 1
    if max(len(points),len(edges)) > 32 or len(faces)>16 or set(uses.values()) != {2}:
        raise ValueError("Capsule octant exceeds the closed native hull limits")
    facets = len(faces)
    node = struct.pack(">hHf4H", -1, 0, 0, 0, 0, facets, 0)
    material = struct.pack(">4I", 1, 0, 0, 0xffffff00)
    loops += [0]*4
    tables = [(1,node),(facets,struct.pack(f">{facets}H",*range(facets))), (1,material),
              (facets,polys), (len(loops),struct.pack(f">{len(loops)}H",*loops)),
              (len(edges),b"".join(struct.pack(">2H",a,b) for a,b in edges)),
              (len(points),b"".join(struct.pack(">4f",*p,0) for p in points)), (0,b""), (0,b"")]
    blob = bytearray(112)
    for i, ((count, table), align) in enumerate(zip(tables, (16,2,16,16,2,4,16,16,16))):
        blob.extend(bytes(-len(blob)%align))
        struct.pack_into(">2I", blob, 36+8*i, count, len(blob))
        blob.extend(table)
    struct.pack_into(">2I6f",blob,0,len(blob),len(blob),*_bounds(points))
    struct.pack_into(">I",blob,108,1)
    return struct.pack(">2I6f",len(blob),32,*_bounds(points)) + blob


@dataclass
class Capsule:
    bcm: bytes
    volume: float
    covariance: np.ndarray
    error_bound: float


def build(radius, half_segment):
    scale = _radius_scale()
    octant, faces = _octant(radius*scale, half_segment)
    points = np.asarray(octant, dtype=np.float32).astype(float)
    # Mirroring cancels all off-diagonal moments and leaves the centre at the origin.
    volume, second = 0., np.zeros(3)
    for face in faces:
        for j in range(1,len(face)-1):
            triangle = points[[face[0], face[j], face[j+1]]]
            tetra = abs(np.linalg.det(triangle))/6
            volume += tetra
            second += tetra*((triangle*triangle).sum(axis=0) + triangle.sum(axis=0)**2)/20
    bounds = (*-points.max(axis=0), *points.max(axis=0))
    header = b"BCM8" + struct.pack(">2I3fB6fI4x",0,0,1,1,1,0,*bounds,1)
    # At each split the positive octant comes first. Negative links encode ~submodel.
    nodes = [(0,1,4), (1,2,3), (2,~0,~1), (2,~2,~3),
             (1,5,6), (2,~4,~5), (2,~6,~7)]
    tree = b"".join(struct.pack(">ifii",axis,0,front,back) for axis,front,back in nodes)
    octants = [_octant_blob(points * signs, faces) for signs in product((1,-1),repeat=3)]
    bcm = header + struct.pack(">I",len(nodes)) + tree + struct.pack(">I",len(octants)) + b"".join(octants) + b"BCM8"
    rounding = np.linalg.norm(np.spacing(np.float32(points.max(axis=0))))
    return Capsule(bcm, 8*volume, np.diag(second/volume), radius*(scale-1) + rounding)
