from bisect import bisect_left
from typing import Any, Mapping, Sequence
import dataclasses
# ---
def configure():
    p = scene_options(arguments("Convert a skeletal Blender import or sampled JSON to a DOOM 2016 clip."))
    p.add_argument("--rig", help="target skeleton stem, e.g. robots/arm, defaults to source stem")
    p.add_argument("--skeleton", type=Path, help="target .bmd6skl, optional for scene input")
    p.add_argument("--action", help="Blender action name")
    p.add_argument("--start", type=int, help="first input frame, inclusive")
    p.add_argument("--end", type=int, help="last input frame, inclusive")
    p.add_argument("--fps", type=int, help="sample rate for scene input")
    return p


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
        prof = profile_from_bmd6skl(args.skeleton.read_bytes(), skeleton_path(args))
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
    return prof, frames, fps, dict(bounds=bounds, **tracks)


def scene_tracks(args):
    scene = load_scene(args)
    import bpy
    # FBX import may connect coincident joints, suppressing keyed translations.
    # Unlock the imported joints while retaining their parent and rest transforms.
    for obj in scene.objects:
        if obj.type == "ARMATURE" and any(b.use_connect for b in obj.data.bones):
            bpy.context.view_layer.objects.active = obj
            bpy.ops.object.mode_set(mode="EDIT")
            for bone in obj.data.edit_bones:
                bone.use_connect = False
            bpy.ops.object.mode_set(mode="OBJECT")
    rig_data = get_rig(scene)
    rig = rig_data[0]
    if not rig or not rig.animation_data:
        raise ValueError("Expected one animated armature. Export baked bone animation.")
    data = rig.animation_data
    available = [a.name for a in bpy.data.actions]
    print("Imported actions:", available)
    if args.action:
        if args.action not in available:
            raise ValueError(f"Unknown action. Choose from {available}")
        data.action = bpy.data.actions[args.action]
    if not data.action:
        raise ValueError(f"Choose --action from {available}")
    # Sample one action without mixing in the other imported animation strips.
    data.use_nla = False
    start, end = data.action.frame_range
    start = args.start if args.start is not None else start
    end = args.end if args.end is not None else end
    rate = scene.render.fps / scene.render.fps_base
    fps = args.fps if args.fps is not None else round(rate)
    frames = 1 + round((end - start) * fps / rate)
    if not (2 <= frames <= 4096 and 1 <= fps <= 240):
        raise ValueError("Use a range giving 2 to 4096 samples at 1 to 240 fps")
    scene.frame_set(math.floor(start), subframe=start % 1)
    skeleton = cook_skeleton(rig_data, args.scale)
    if args.skeleton:
        target = args.skeleton.read_bytes()
        if joint_table(target) != joint_table(skeleton):
            raise ValueError("Target joint names or parents differ. Export mesh and clip from the same scene.")
        for (qa, ta), (qb, tb) in zip(bind_pose(target), bind_pose(skeleton)):
            if abs(sum(a*b for a, b in zip(qa, qb))) < .99999 or math.dist(ta, tb) > .001:
                raise ValueError("Different bind pose. Match the scene and --scale of the mesh export.")
        skeleton = target
    prof = profile_from_bmd6skl(skeleton, skeleton_path(args))
    rotations, translations = {}, {}
    lo, hi = [math.inf]*3, [-math.inf]*3
    for i in range(frames):
        # Sample both endpoints. Blender evaluates bone constraints at the requested subframe.
        t = start + (end-start) * i / (frames-1)
        scene.frame_set(math.floor(t), subframe=t % 1)
        world, r, tr = pose_matrices(rig_data, args.scale, animated=True)
        for j, matrix in enumerate(world):
            rotations.setdefault(j, []).append(r[j])
            translations.setdefault(j, []).append(tr[j])
            for axis, value in enumerate(matrix.translation):
                lo[axis] = min(lo[axis], value)
                hi[axis] = max(hi[axis], value)
        from mathutils import Vector
        for obj in scene.objects:
            if obj.type == "MESH":
                for corner in obj.bound_box:
                    for axis, value in enumerate(obj.matrix_world @ Vector(corner)):
                        lo[axis] = min(lo[axis], value * args.scale)
                        hi[axis] = max(hi[axis], value * args.scale)
    tracks = {}
    # Store a single sample for joints that stay still, leaving room for the moving tracks.
    for name, group in (("rotations", rotations), ("translations", translations)):
        tracks[name], tracks["const_" + name] = {}, {}
        for j, values in group.items():
            if all(v == values[0] for v in values):
                tracks["const_" + name][j] = values[0]
            else:
                tracks[name][j] = values
    bounds = [math.floor(v)-1 for v in lo] + [math.ceil(v)+1 for v in hi]
    print(f"{data.action.name}: source frames {start} to {end}")
    return prof, frames, fps, dict(bounds=bounds, **tracks)


def convert(args):
    if args.source.suffix.lower() == ".json":
        if args.skeleton and not args.rig:
            args.rig = args.skeleton.stem.lower()
        profile, frames, fps, tracks = json_tracks(args)
    else:
        args.rig = args.rig or args.source.stem.lower()
        profile, frames, fps, tracks = scene_tracks(args)
    require_playback_joints(profile.joint_count, "Target")
    if tracks["bounds"] and any(not -32768 <= v <= 32767 for v in tracks["bounds"]):
        raise ValueError("Bounds exceed signed 16-bit units. Recenter or rescale the scene.")
    raw = build_player_clip(profile, frames, fps=fps, **tracks)
    info = verify_player_clip(raw, profile)
    print(f"{info['skel']}: {frames} frames at {fps} fps, {info['num_frame_sets']} frame sets")
    return {f"animations/{args.name}.bmd6anim": raw}
