from bisect import bisect_left
from typing import Any, Mapping, Sequence
import dataclasses
# ---
def configure():
    p = scene_options(arguments("Convert an exported skeletal action or sampled JSON to a DOOM 2016 clip."))
    p.add_argument("--rig", help="skeleton stem including subfolders, defaults to skeleton filename stem or source stem")
    p.add_argument("--skeleton", type=Path, help="target .bmd6skl, optional for scene input")
    p.add_argument("--action", help="exact exported name including case, required for multiple actions")
    p.add_argument("--start", type=int, help="first output sample, inclusive, counted from 1")
    p.add_argument("--end", type=int, help="last output sample, inclusive, counted from 1")
    p.add_argument("--fps", type=int, help="output samples per second (default 30)")
    return describe(
        p,
        "FBX, GLB or glTF with a baked armature action, or sampled JSON tracks",
        "animations/<name>.bmd6anim for animation \"animations/<name>.md6anim\" in a weapon viewmodel",
        r'py animation.py robot.glb my-mod --action Idle --name robot/idle --rig actors/robot --skeleton my-mod\meshes\actors\robot.bmd6skl',
        "py animation.py robot.glb --name robot/idle",
        r"py animation.py robot.fbx out --mod .\my-mod\mod.json --name robot/idle --rig actors/robot --skeleton out\meshes\actors\robot.bmd6skl",
        "py animation.py nod.json out --name gestures/nod",
    )


def json_tracks(args):
    # Validate the entire clip before quantizing. Duplicate or misspelled joint names lose motion.
    if any(v is not None for v in (args.action, args.start, args.end, args.fps)):
        raise ValueError("Specify the sample count and fps in the JSON file")
    spec = json.loads(args.source.read_text(encoding="utf-8-sig"))
    keys = {"profile", "num_frames", "fps", "rotations", "translations", "const_rotations", "const_translations", "bounds"}
    if not isinstance(spec, dict) or spec.keys() - keys:
        raise ValueError(f"Use only these JSON keys: {sorted(keys)}")
    if args.skeleton:
        if "profile" in spec:
            raise ValueError("Choose a JSON profile or --skeleton, not both")
        skeleton = args.skeleton.read_bytes()
        prof = profile_from_bmd6skl(skeleton, skeleton_path(args))
        report_joints(skeleton)
    else:
        if args.mod or args.rig:
            raise ValueError("For a custom rig pass --skeleton with --mod or --rig")
        prof = PROFILES.get(spec.get("profile"))
        if not prof:
            raise ValueError("Specify profile mp_male or tp_body, or pass --skeleton")
    frames = spec.get("num_frames")
    fps = spec.get("fps", 30)
    if type(frames) is not int or type(fps) is not int:
        raise ValueError("num_frames and fps must be integers")
    tracks = {}
    for key in ("rotations", "translations", "const_rotations", "const_translations"):
        group = spec.get(key, {})
        if not isinstance(group, dict):
            raise ValueError(f"{key} must map joints to values")
        tracks[key] = {}
        for joint, values in group.items():
            index = prof.resolve_joint(int(joint) if joint.isdecimal() else joint)
            if index in tracks[key] or (key.startswith("const_") and index in tracks[key[6:]]):
                raise ValueError(f"Duplicate {key} track for {joint}")
            rows = [values] if key.startswith("const_") else values
            size = 4 if key.endswith("rotations") else 3
            if not isinstance(rows, list) or len(rows) != (1 if key.startswith("const_") else frames):
                raise ValueError(f"{key} for {joint} has the wrong sample count")
            for row in rows:
                if not isinstance(row, list) or len(row) != size or not all(
                        type(v) in (int, float) and math.isfinite(v) for v in row) or (size == 4 and not any(row)):
                    raise ValueError(f"Invalid vector or quaternion in {key} for {joint}")
            tracks[key][index] = values
    if not any(tracks.values()):
        raise ValueError("Supply at least one track")
    bounds = spec.get("bounds")
    if bounds is not None and (not isinstance(bounds, list) or len(bounds) != 6 or
                               not all(type(v) is int for v in bounds) or
                               any(a > b for a, b in zip(bounds[:3], bounds[3:]))):
        raise ValueError("Use six integer bounds, minimum XYZ followed by maximum XYZ")
    print(f"JSON tracks: {frames} source frames at {fps} fps" + ("" if "fps" in spec else " (default)"))
    return prof, frames, fps, dict(bounds=bounds, **tracks)


def source_keys(channel, kind, width):
    count = getattr(channel, f"num_{kind}_keys")
    if not count:
        return None
    times = np.asarray(getattr(channel, kind + "_key_times"), dtype=float)
    values = np.asarray(getattr(channel, kind + "_key_values"), dtype=float).reshape(count, width)
    if not np.isfinite(values).all() or not np.isfinite(times).all() or np.any(np.diff(times) < 0):
        raise ValueError(f"{channel.node_name}: invalid {kind} keys")
    if kind == "rotation":
        lengths = np.linalg.norm(values, axis=1)
        if min(lengths) < 1e-8:
            raise ValueError(f"{channel.node_name}: invalid rotation quaternion")
        values = values / lengths[:, None]
    if kind == "scaling" and not np.allclose(values, values[0], atol=1e-5):
        raise ValueError(f"{channel.node_name}: animated scale is unsupported. Export rotation and translation only.")
    return times, values


def sample_keys(keys, tick, fallback, rotation=False):
    if keys is None:
        return fallback
    times, values = keys
    i = bisect_left(times, tick)
    if i == 0 or i == len(times):
        return values[0 if not i else -1]
    a, b = values[i-1], values[i]
    t = (tick - times[i-1]) / (times[i] - times[i-1])
    if rotation:
        # Shortest-arc spherical interpolation avoids flips when adjacent quaternions differ in sign.
        dot = float(a @ b)
        if dot < 0:
            b, dot = -b, -dot
        if dot < .9995:
            angle = math.acos(dot)
            return (a * math.sin((1-t)*angle) + b * math.sin(t*angle)) / math.sin(angle)
        return _norm_quat(a + (b-a)*t)
    return a + (b-a)*t


def animated_matrix(keys, tick, local):
    position, rotation, scaling = keys
    size = np.linalg.norm(local[:3, :3], axis=0)
    if min(size) <= 0:
        raise ValueError("A joint has zero scale. Apply scale before export.")
    matrix = np.eye(4)
    matrix[:3, 3] = sample_keys(position, tick, local[:3, 3])
    if rotation is None:
        basis = local[:3, :3] / size
    else:
        x, y, z, w = sample_keys(rotation, tick, None, rotation=True)
        basis = np.array([[1-2*(y*y+z*z), 2*(x*y-z*w), 2*(x*z+y*w)],
                          [2*(x*y+z*w), 1-2*(x*x+z*z), 2*(y*z-x*w)],
                          [2*(x*z-y*w), 2*(y*z+x*w), 1-2*(x*x+y*y)]])
    matrix[:3, :3] = basis * sample_keys(scaling, tick, size)
    return matrix


def mesh_bounds(scene, rig):
    # A weighted vertex stays inside the combined bounds of its contributing joint positions.
    boxes = []
    for i, node in enumerate(scene.nodes):
        for mesh in node.meshes:
            vertices = np.asarray(mesh.vertices, dtype=float).reshape(-1, 3)
            if not len(vertices):
                continue
            for bone in mesh.bones or [None]:
                points, index = vertices, i
                if bone is not None:
                    if not bone.num_weights:
                        continue
                    index = rig.nodes[rig.names.index(bone.node_name or bone.name)]
                    offset = np.array(bone.offset_matrix)
                    points = vertices[np.asarray(bone.weight_vertex_ids, dtype=int)]
                    if not len(points):
                        continue
                    points = points @ offset[:3, :3].T + offset[:3, 3]
                lo, hi = points.min(axis=0), points.max(axis=0)
                boxes.append((index, (lo+hi)/2, (hi-lo)/2))
    return boxes


def scene_tracks(args):
    if args.source.suffix.lower() == ".obj":
        raise ValueError("OBJ has no skeletal motion. Use FBX, GLB, glTF or JSON tracks.")
    scene = load_scene(args)
    target = args.skeleton.read_bytes() if args.skeleton else None
    rig = get_rig(scene, target)
    if rig.nodes == [-1]:
        raise ValueError("No skin found. Export the rig with its skinned mesh or pass --skeleton.")
    clips = scene.data.animations
    if not clips:
        raise ValueError("No animation tracks found. Export a baked action with the rig.")
    matches = [clip for clip in clips if args.action is None or clip.name == args.action]
    if len(matches) != 1:
        raise ValueError(f"Select one clip with --action. Available names: {[clip.name for clip in clips]}")
    clip = matches[0]
    rig_nodes = {name: idx for name, idx in zip(rig.names, rig.nodes) if idx >= 0}
    used = set(rig_nodes.values()) | {i for i, n in enumerate(scene.nodes) if n.meshes}
    for idx in list(used):
        cur = scene.nodes[idx].parent
        while cur >= 0 and cur not in used:
            used.add(cur)
            cur = scene.nodes[cur].parent
    channels, seen = {}, set()
    for channel in clip.channels:
        name = channel.node_name
        if name in seen:
            raise ValueError(f"Ambiguous or missing node {name!r}. Use distinct node names.")
        seen.add(name)
        if name in rig_nodes:
            hits = [rig_nodes[name]]
        else:
            hits = [i for i, n in enumerate(scene.nodes) if n.name == name]
            if len(hits) > 1:
                narrow = [i for i in hits if i in used]
                if narrow:
                    hits = narrow
            if len(hits) > 1 and not any(i in used for i in hits):
                continue
        if len(hits) != 1:
            raise ValueError(f"Ambiguous or missing node {name!r}. Use distinct node names.")
        channels[hits[0]] = tuple(source_keys(channel, k, w) for k, w in
                                  (("position", 3), ("rotation", 4), ("scaling", 3)))
    # FBX uses ticks per second and glTF typically uses milliseconds. Ignore leading time offsets.
    times = [track[0] for group in channels.values() for track in group if track is not None and len(track[0]) > 1]
    if not times:
        raise ValueError("Export a clip with at least two distinct sample times.")
    begin, finish = min(t[0] for t in times), max(t[-1] for t in times)
    rate = clip.ticks_per_second or 30
    fps = 30 if args.fps is None else args.fps
    if not 1 <= fps <= 240 or not math.isfinite(rate) or rate <= 0 or finish <= begin:
        raise ValueError("Use a nonempty clip and 1 to 240 fps.")
    report_action(clip, times)
    if not clip.ticks_per_second:
        print("Using 30 ticks/s for sampling because the source clock is missing.")
    length = 1 + round((finish-begin) * fps / rate)
    first = 1 if args.start is None else args.start
    last = length if args.end is None else args.end
    if not 1 <= first < last <= length or last-first >= 4096:
        raise ValueError(f"Choose 2 to 4096 samples inside frames 1 through {length}.")
    frames = last-first+1
    skeleton = cook_skeleton(rig, args.scale)
    if target:
        if joint_table(target) != joint_table(skeleton):
            raise ValueError("Target joints differ. Use the same rig as the MD6 export.")
        for (qa, ta), (qb, tb) in zip(bind_pose(target), bind_pose(skeleton)):
            if abs(sum(a*b for a, b in zip(qa, qb))) < .99999 or math.dist(ta, tb) > .001:
                raise ValueError("Different bind pose. Match the file and --scale of the mesh export.")
        skeleton = target
    prof = profile_from_bmd6skl(skeleton, skeleton_path(args))
    rotations, translations = {}, {}
    lo, hi = np.full(3, np.inf), np.full(3, -np.inf)
    boxes = mesh_bounds(scene, rig)
    for frame in range(first, last+1):
        tick = begin + (finish-begin)*(frame-1)/(length-1)
        matrices = []
        for i, node in enumerate(scene.nodes):
            keys = channels.get(i)
            local = animated_matrix(keys, tick, node.local) if keys else node.local
            parent = matrices[node.parent] if node.parent >= 0 else scene.basis
            matrices.append(parent @ local)
        world, r, tr = pose_matrices(rig, args.scale, matrices)
        for j, matrix in enumerate(world):
            rotations.setdefault(j, []).append(r[j])
            translations.setdefault(j, []).append(tr[j])
            lo = np.minimum(lo, matrix[:3, 3])
            hi = np.maximum(hi, matrix[:3, 3])
        for index, center, extent in boxes:
            matrix = matrices[index]
            middle = matrix[:3, :3] @ center + matrix[:3, 3]
            radius = np.abs(matrix[:3, :3]) @ extent
            lo = np.minimum(lo, (middle-radius)*args.scale)
            hi = np.maximum(hi, (middle+radius)*args.scale)
    tracks = {}
    # Store a single pose for a stationary joint, leaving space for moving tracks.
    for name, group in (("rotations", rotations), ("translations", translations)):
        tracks[name], tracks["const_" + name] = {}, {}
        for j, values in group.items():
            if all(v == values[0] for v in values):
                tracks["const_" + name][j] = values[0]
            else:
                tracks[name][j] = values
    bounds = [math.floor(v)-1 for v in lo] + [math.ceil(v)+1 for v in hi]
    print(f"{display_names(clip.name, plain=True)}: frames {first} to {last}")
    return prof, frames, fps, dict(bounds=bounds, **tracks)


def convert(args):
    if args.source.suffix.lower() == ".json":
        if args.skeleton and not args.rig:
            args.rig = normalized_name(args.skeleton.stem)
        profile, frames, fps, tracks = json_tracks(args)
    else:
        args.rig = args.rig or normalized_name(args.skeleton.stem if args.skeleton else args.source.stem)
        profile, frames, fps, tracks = scene_tracks(args)
    require_playback_joints(profile.joint_count, "Target")
    if tracks["bounds"] and any(not -32768 <= v <= 32767 for v in tracks["bounds"]):
        raise ValueError("Bounds exceed signed 16-bit units. Recenter or rescale the scene.")
    raw = build_player_clip(profile, frames, fps=fps, **tracks)
    info = verify_player_clip(raw, profile)
    if (info["num_frames"], info["frame_rate"]) != (frames, fps):
        raise ValueError("Cooked animation timing differs from the requested frames or fps")
    print(f"{info['skel']}: {frames} frames at {fps} fps, {info['num_frame_sets']} frame sets")
    args.next_step = (f'Use animation "animations/{args.name}.md6anim" on the matching rig. '
                      f'Weapon viewmodel cues use cooked frames 1 through {frames}.')
    if not args.mod and args.rig:
        args.next_step += " For Snapmap+, rebuild this custom clip with the target mod folder or --mod."
    return {f"animations/{args.name}.bmd6anim": raw}
