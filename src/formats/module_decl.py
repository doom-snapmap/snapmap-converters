def _record(fields, depth=0):
    indent = "\t"*depth
    lines = ["{"]
    for key, value in fields.items():
        if isinstance(value, dict):
            rhs = _record(value, depth+1)
        elif isinstance(value, (int, float, np.number)) and not isinstance(value, bool):
            if not math.isfinite(value):
                raise ValueError(f"Invalid {key}")
            rhs = format(value, ".10g")+";"
        else:
            rhs = ("NULL" if value is None else json.dumps(value))+";"
        lines.append(indent+"\t"+key+" = "+rhs)
    lines.append(indent+"}")
    return "\n".join(lines)


def _list(rows):
    rows = list(rows)
    return {"num": len(rows), **{f"item[{i}]": row for i, row in enumerate(rows)}}


def _v(point, keys="xyz"):
    return dict(zip(keys, point, strict=True))


def _decl_bounds(b):
    return {"b": {"b[0]": _v(b[:3]), "b[1]": _v(b[3:])}}


def _parse_record(text):
    """Re-read the native brace grammar, including escaped entity records."""
    decoder = json.JSONDecoder()
    pos = 0

    def token(pattern):
        nonlocal pos
        match = re.compile(r"\s*(" + pattern + r")\s*").match(text, pos)
        require(match, f"Invalid declaration near {text[pos:pos+40]!r}")
        pos = match.end()
        return match[1]

    def record():
        nonlocal pos
        token(r"\{")
        fields = {}
        while text[pos:pos+1] != "}":
            key = token(r"\w+(?:\[\d+\])?")
            require(key not in fields, f"Duplicate declaration field {key}")
            token("=")
            if text[pos:pos+1] == "{":
                fields[key] = record()
            else:
                if text.startswith("NULL", pos):
                    pos += 4
                    value = None
                else:
                    value, pos = decoder.raw_decode(text, pos)
                fields[key] = value
                token(";")
        token(r"\}")
        return fields

    result = record()
    require(pos == len(text), "Unexpected declaration trailer")
    return result


def _items(row):
    require(row["num"] == len(row)-1, "Incorrect declaration list count")
    return [row[f"item[{i}]"] for i in range(row["num"])]


def _read_bounds(row):
    return tuple(row["b"][f"b[{i}]"][axis] for i in (0, 1) for axis in "xyz")


def _module_entities(prefix, flights):
    entities = []

    def add(name, parent, **edit):
        entities.append(dict(name=name, text=_record(dict(inherit=parent, edit=edit)),
                             displayName="", customIcon=None, layerMask=1, restrictionMask=0,
                             uniqueId=len(entities)+1, pinned=False, isMegaModel=False))

    add("world", "worldspawn")
    for i, box in enumerate(flights):
        name = f"volume_flight_{i}"
        add(name, "volume/flight", spawnPosition=_v(box_center(box)), renderModelInfo=dict(model=prefix+name),
            clipModelInfo=dict(clipModelName=prefix+name))
    return _list(entities)


def _module_model(surfaces):
    """Keep original per-corner attributes and split draws before a local vertex index overflows."""
    draws = []
    for surface in surfaces:
        for start in range(0, len(surface.triangles), MAX_SURFACE_VERTICES//3):
            section = slice(start, start + MAX_SURFACE_VERTICES//3)
            points = surface.triangles[section]
            if surface.corners is None:
                raw = np.zeros((*points.shape[:2], 48), "u1")
                a, b, c = points.transpose(1, 0, 2)
                n = _normalize(np.cross(b-a, c-a))
                t = _normalize(b-a)
                raw[:, :, 20:23] = np.rint((1+n[:, None, :])*127.5)
                raw[:, :, 24:27] = np.rint((1+t[:, None, :])*127.5)
                raw[:, :, 28:32] = 255
                raw[:, :, 32:] = np.frombuffer(DEFAULT_VERTEX_TAIL, "u1")
            else:
                raw = surface.corners[section].copy()
            raw[:, :, :12] = np.ascontiguousarray(points, dtype=">f4").view("u1")
            # Collision faces are CCW. Reverse to the renderer's clockwise front once.
            verts, ids = np.unique(raw[:, [0, 2, 1]].copy().view("V48").ravel(), return_inverse=True)
            low, high = points.min((0, 1)), points.max((0, 1))
            draws.append(DrawSurface(surface.material.encode(), verts.tolist(), ids.ravel().tolist(), low, high))
    return emit_surfaces(EDITOR_HEADER, draws)


def _plan_edges(floor):
    # Opposite oriented edges cancel inside a deck. Join collinear boundary segments.
    edges = {}
    for triangle in floor:
        a, b, c = map(tuple, triangle.tolist())
        for u, v in ((a, b), (b, c), (c, a)):
            if (v, u) in edges:
                del edges[v, u]
            else:
                edges[u, v] = True
    starts, ends = defaultdict(list), defaultdict(list)
    for a, b in edges:
        starts[a].append(b)
        ends[b].append(a)

    def next_edge(a, b):
        if len(starts[b]) != 1 or len(ends[b]) != 1:
            return None
        c = starts[b][0]
        u, v = np.subtract(b, a), np.subtract(c, b)
        if np.allclose(np.cross(u, v), 0) and u @ v > 0:
            return b, c
        return None

    successors = {e: next_edge(*e) for e in edges}
    middle = set(successors.values())
    for edge in sorted(edges):
        if edge in middle:
            continue
        a = edge[0]
        while successors[edge]:
            edge = successors[edge]
        yield a, edge[1]


def _outline(files, base, prefix, stem, bounds, floor):
    floor_name = stem + "_walls_floor.bmodel"
    walls_name = stem + "_single_surface_walls.bmodel"
    files[base+floor_name] = _module_model([RoomSurface("", "_default", floor)])
    floors = []
    # Split horizontal decks for the plan view. Preserve ramps in the combined floor.
    levels = sorted(set(float(t[0, 2]) for t in floor if np.ptp(t[:, 2]) == 0))
    if len(levels) < 2:
        floors.append(dict(floorModel=prefix+floor_name, floorHeight=float(floor[:, :, 2].min())))
    else:
        for i, z in enumerate(levels):
            name = f"{stem}_floor_{i}.bmodel"
            layer = floor[floor[:, :, 2].min(1) == z]
            files[base+name] = _module_model([RoomSurface("", "_default", layer)])
            floors.append(dict(floorModel=prefix+name, floorHeight=z))
    walls, parts = [], []
    for a, b in _plan_edges(floor):
        normal = np.array([a[1]-b[1], b[0]-a[0], 0.])
        if not np.linalg.norm(normal) or max(a[2], b[2]) >= bounds[5]:
            continue
        normal /= np.linalg.norm(normal)
        top_a, top_b = (*a[:2], bounds[5]), (*b[:2], bounds[5])
        tris = np.array([[a, top_b, b], [a, top_a, top_b]])
        wall = RoomSurface("", "_default", tris)
        files[base+f"{stem}_wall_{len(walls)}.bmodel"] = _module_model([wall])
        parts.append(tris)
        edge = {f"vert{j}": _v((*point, bounds[5]-point[2]), "xyzw") for j, point in enumerate((a, b))}
        walls.append(dict(edge=edge, normal=_v(normal)))
    require(walls, "No exposed floor boundary for the Blueprint outline")
    files[base+walls_name] = _module_model([RoomSurface("", "_default", np.concatenate(parts))])
    return dict(floor=prefix+floor_name, singleSurfaceWalls=prefix+walls_name,
                floors=_list(floors), walls=_list(walls))


def module_decls(args, files, bounds, floor, doors, flights):
    key, stem = args.name, args.name.split("/")[-1]
    logical = namespace(args) + key
    prefix, base = f"maps/modules/{logical}/", f"map-modules/{key}/"
    module = dict(name=f"modules/{logical}.map", bounds=_decl_bounds(bounds), comments="",
                  portals=_list(dict(bounds=_decl_bounds(p.bounds), dir="PORTAL_DIR_POS_X") for p in doors),
                  layerMask=1, restrictionMask=0, entities=_module_entities(prefix, flights),
                  floorDiff=0, environment=args.environment, navClipPolytopes=_list([]), navModelInfo=_list([]))
    files[f"map-modules/{key}.decl"] = _record(dict(edit=dict(module=module)))+"\n"
    outline = _outline(files, base, prefix, stem, bounds, floor)
    memory = dict(renderMemoryKB=math.ceil(len(files[base+"_combo/_world.bmodel"])/1024),
                  collisionMemoryKB=math.ceil(len(files[base+"_combo/world.bcm"])/1024))
    card = dict(moduleType="MODULE_TYPE_C", previewImage="textures/guis/snapmaps/module_icons/hell/ind_totally_blank_room_4x",
                displayName=args.title, displayDescriptionTag=args.title,
                theme="#str_snap_module_theme_"+args.theme, function="#str_snap_module_category_function_arena",
                sizeCategory="#str_snap_module_category_size_large", motif="#str_snap_module_category_motif_none",
                moduleStatus="MODULE_STATUS_BETA", deliverableCategory="industrial CC",
                memoryLimitsInfo=memory, **outline)
    if doors:
        card["portalInfoDefault"] = dict(frameDecl="doors/industrial_frame",
                                         minimalFrameDecl="doors/industrial_frame_nodoor", allowedCaps="industrial")
    files[f"decls/snapmoduleinfo/{key}.decl"] = _record(dict(edit=card))+"\n"


def validate_module(key, namespace, read, expected_doors=None):
    """Resolve the card, declarations and baked files under the same logical name."""
    stem = key.split("/")[-1]
    base, logical = f"map-modules/{key}/", namespace+key
    prefix = f"maps/modules/{logical}/"
    module = _parse_record(read(f"map-modules/{key}.decl").decode())["edit"]["module"]
    card = _parse_record(read(f"decls/snapmoduleinfo/{key}.decl").decode())["edit"]
    require(module["name"] == f"modules/{logical}.map" and card["displayName"], "Mismatched module name or card")
    bounds = checked_box(_read_bounds(module["bounds"]))
    rows = [_read_bounds(p["bounds"]) for p in _items(module["portals"])]
    require(bool(rows) == ("portalInfoDefault" in card), "Incorrect portal defaults")
    if rows:
        require(all(card["portalInfoDefault"][k] for k in ("frameDecl", "minimalFrameDecl", "allowedCaps")),
                "Missing cap or frame")
    entities = _items(module["entities"])
    require(entities and len(set(e["uniqueId"] for e in entities)) == len(entities), "Invalid entity identifiers")
    for i, entry in enumerate(entities):
        entity = _parse_record(entry["text"])
        if i == 0:
            require(entity["inherit"] == "worldspawn", "Missing worldspawn")
        else:
            name = f"volume_flight_{i-1}"
            require(entry["name"] == name and entity["inherit"] == "volume/flight"
                    and entity["edit"]["clipModelInfo"]["clipModelName"] == prefix+name
                    and entity["edit"]["renderModelInfo"]["model"] == prefix+name, "Incorrect flight reference")
            model = validate_bcm(read(base+name+".bcm"))
            require(model.header[13] == BCM_TRIGGER and len(model.areas[0].tables[7]) == 1, "Missing flight brush")

    def check_model(data):
        model = parse_surfaces(data)
        for draw in model["surfaces"]:
            require(draw["material"] and draw["indices"] and not draw["ni"] % 3
                    and max(draw["indices"]) < draw["nv"], "Bad render mesh indices or material")
            xyz = np.frombuffer(b"".join(draw["verts"]), ">f4").reshape(-1, 12)[:, :5]
            require(np.isfinite(xyz).all() and bounds_of(xyz[:, :3]) == draw["bmin"]+draw["bmax"],
                    "Bad model coordinates or bounds")
        return model

    world = read(base+"_combo/_world.bmodel")
    draws = check_model(world)["surfaces"]
    require(world == read(f"map-modules/palettes/mega_blessed/{key}.bmodel"), "Palette and world disagree")
    if (namespace+key+"/sky").encode() in {d["material"] for d in draws}:
        sky = read(f"materials/{key}/sky.decl").decode()
        require("type sky" in sky and f"images/{key}/sky.tga" in sky, "Incorrect sky reference")
        image = parse(read(f"images/{key}/sky.bimage"))
        require(image.texture_type == TEXTURE_TYPE_CUBIC and image.fmt == FMT_BC3, "Expected BC3 sky cube")
    floors, walls = _items(card["floors"]), _items(card["walls"])
    require(floors and walls and card["floor"] == prefix+stem+"_walls_floor.bmodel"
            and card["singleSurfaceWalls"] == prefix+stem+"_single_surface_walls.bmodel", "Missing schematic")
    for path in {card["floor"], card["singleSurfaceWalls"], *(row["floorModel"] for row in floors)}:
        require(path.startswith(prefix+stem+"_") and re.fullmatch(r"[a-z0-9_-]+\.bmodel", path[len(prefix):]),
                "Invalid Blueprint model reference")
        check_model(read(base + path[len(prefix):]))
    for i in range(len(walls)):
        check_model(read(base+f"{stem}_wall_{i}.bmodel"))
    collision = validate_bcm(read(base+"_combo/world.bcm"))
    floor = validate_bcm(read(base+stem+"_floor_collision.bcm"))
    supports = floor.triangles()
    normals = np.cross(supports[:, 1]-supports[:, 0], supports[:, 2]-supports[:, 0])
    require(floor.header[13] == 1 and len(supports) and np.all(normals[:, 2] > 0), "Invalid placement floor")
    snd = validate_sbsp(read(base+stem+".sbsp"))
    if not rows:
        postmerge_sound(snd)
    field = validate_ambientsh(read(base+stem+".ambientsh"))
    require(any(any(row[:27]) for row in field.samples), "Black module ambient field")
    apertures = None
    for size in (48, 96, 128):
        nav = validate_aas2(read(base+stem+f".baas_monster{size}"), size)
        doors = list(nav_doors(nav))
        require(len(doors) == len(rows), "Portal and approach counts differ")
        if size == 128 and doors:
            _approaches(bounds, doors, supports, collision.triangles(BCM_WALK_MASK), 64, 180)
        profile = []
        for j, (box, door) in enumerate(zip(rows, doors)):
            axis = door.axis
            require(box[axis] == box[axis+3] == door.bounds[axis] == bounds[axis+(3 if door.direction < 2 else 0)]
                    and box[2] == door.bounds[2] and box[5]-box[2] >= 180
                    and box_center(box)[1-axis] == door.center[1-axis] and box[4-axis]-box[1-axis] >= door.width,
                    "AAS strip misses declared opening")
            profile.append((door.direction, door.width))
            if expected_doors is not None:
                require(expected_doors[j] == Door(box, door.direction, door.width), "Changed portal geometry")
            check_nav_join(nav, door)
            if size == 48:
                check_sound_join(snd, Door(box, door.direction, door.width))
        require(apertures is None or profile == apertures, "Monster classes disagree on doorways")
        apertures = profile
    print(f"Verified {key}, {len(walls)} walls, {len(rows)} doors, three monster classes"
          + (" at four yaws" if rows else " in a closed room"))
