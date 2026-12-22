# ---
def portal_options(p):
    p.add_argument("--portals", default="none", metavar="SPEC", help="choose none, four_way or a doorway JSON file")
    p.add_argument("--portal", action="append", default=[], metavar="DOOR",
                   help="add facing,offset,sill[,width,height] facing east, north, west or south")
    return p


@dataclass(frozen=True)
class Door:
    bounds: tuple
    direction: int
    width: float

    @property
    def axis(self):
        return self.direction % 2

    @property
    def normal(self):
        return np.eye(3)[self.axis] * (1 if self.direction < 2 else -1)

    @property
    def center(self):
        return box_center(self.bounds)


def room_doors(args, bounds):
    directions = ("east", "north", "west", "south")
    if args.portals == "four_way":
        rows = [dict(facing=f) for f in directions]
    elif args.portals == "none":
        rows = []
    else:
        spec = json.loads(args.portals) if args.portals.lstrip().startswith(("[", "{")) else load_json(args.portals)
        rows = spec["portals"] if isinstance(spec, dict) else spec
        require(isinstance(rows, list), "Expected an array of portal boxes")
    for text in args.portal:
        face, *values = text.split(",")
        require(len(values) in (2, 4), "Expected facing,offset,sill[,width,height]")
        rows.append(dict(facing=face, **dict(zip(("offset", "sill", "width", "height"), map(float, values)))))
    doors = []
    for entry in rows:
        row = entry if isinstance(entry, dict) else {"bounds": entry}
        require(not set(row) - {"bounds", "facing", "id", "at", "width", "frame", "offset", "sill", "height"},
                "Unknown portal property")
        if "bounds" in row:
            box = tuple(map(float, row["bounds"]))
            require(len(box) == 6 and all(map(math.isfinite, box)), "Invalid portal bounds")
            axis = 0 if box[0] == box[3] else 1
            span = box[4-axis] - box[1-axis]
            width = float(row.get("width", 384 if span == 512 else span))
        else:
            d = directions.index(row["facing"])
            axis = d % 2
            at = row.get("at")
            width = float(row.get("width", 384))
            span = float(row.get("frame", 512 if width == 384 else width))
            b = [0.] * 6
            b[axis] = b[3+axis] = bounds[axis + (3 if d < 2 else 0)]
            if at is not None:
                require(len(at) == 3 and at[axis] == b[axis], "Portal origin must lie on its wall")
            offset = float(at[1-axis] if at is not None else row.get("offset", box_center(bounds)[1-axis]))
            b[1-axis], b[4-axis] = offset-span/2, offset+span/2
            b[2] = float(at[2] if at is not None else row.get("sill", bounds[2]))
            b[5] = b[2] + float(row.get("height", 256))
            box = tuple(b)
        require(box[axis] == box[axis+3] and box[axis] in (bounds[axis], bounds[axis+3])
                and 0 < width <= span and box[2] < box[5]
                and all(bounds[i] <= box[i] <= box[i+3] <= bounds[i+3] for i in range(3)),
                f"Door must fit on a room boundary, got {box} in {bounds}")
        direction = axis + (2 if box[axis] == bounds[axis] else 0)
        for other in doors:
            if other.direction == direction:
                require(any(box[j+3] <= other.bounds[j] or other.bounds[j+3] <= box[j]
                            for j in (1-axis, 2)), "Overlapping portal boxes")
        doors.append(Door(box, direction, width))
    if len(doors) > 2:
        # Native ordering fixes the first socket, then sweeps around the module origin.
        x, y = doors[0].center[:2]
        require(x or y, "The first portal needs a nonzero XY ray from the module origin")

        def angle(door):
            u, v = door.center[:2]
            require(u or v, "Zero portal ray")
            return math.atan2(x*v-y*u, x*u+y*v) % math.tau
        doors[1:] = sorted(doors[1:], key=angle)
    return doors


def read_room_triangles(args):
    if args.source.suffix.lower() == ".bcm":
        model = validate_bcm(args.source.read_bytes(), strict=False)
        tri = model.triangles(BCM_WALK_MASK)
        require(len(tri), "No solid or monster-clip faces in BCM8")
        return tri, None
    tri, _, tagged = room_geometry(args, room_surfaces(args))
    return tri, tagged


def _clip_ring(points, axis, value, sign):
    result = []
    for a, b in zip(points[-1:] + points[:-1], points):
        sa, sb = sign*(a[axis]-value), sign*(b[axis]-value)
        if sa * sb < 0:
            p = a + (b-a)*(sa/(sa-sb))
            p[axis] = value
            result.append(p)
        if sb >= 0:
            result.append(b)
    return result


def cut_doorways(surfaces, doors):
    """Subtract the clear aperture from wall faces, interpolating corner UVs and packed attributes."""
    for door in doors:
        axis, side = door.axis, 1-door.axis
        x, y = door.center[axis], door.center[side]
        cuts = [(side, y-door.width/2, 1), (side, y+door.width/2, -1),
                (2, door.bounds[2], 1), (2, door.bounds[5], -1)]
        for s in surfaces:
            tri = s.triangles
            hits = (np.abs(tri[:, :, axis] - x) < .001).all(1)
            for k, limit, sign in cuts:
                hits &= ((tri[:, :, k] - limit)*sign > 0).any(1)
            if not hits.any():
                continue
            parts = []
            for index in np.flatnonzero(hits):
                points = tri[index].astype(float)
                if s.corners is not None:
                    raw = s.corners[index]
                    points = np.column_stack((points, raw[:, 12:20].view(">f4"), raw[:, 20:]))
                ring = list(points)
                for k, limit, sign in cuts:
                    outside = _clip_ring(ring, k, limit, -sign)
                    for j in range(2, len(outside)):
                        parts.append([outside[0], outside[j-1], outside[j]])
                    ring = _clip_ring(ring, k, limit, sign)
                    if not ring:
                        break
            s.triangles = tri[~hits]
            if s.corners is not None:
                s.corners = s.corners[~hits]
            if parts:
                values = np.array(parts)
                s.triangles = np.concatenate((s.triangles, values[:, :, :3].astype(np.float32)))
                if s.corners is not None:
                    raw = np.concatenate((values[:, :, :5].astype(">f4").view("u1"),
                                          np.rint(values[:, :, 5:]).astype("u1")), axis=2)
                    s.corners = np.concatenate((s.corners, raw))
