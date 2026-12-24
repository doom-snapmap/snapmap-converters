DEFAULT_ANIM_FLAGS = 0x041E  # 1054: matches stock mp_male clips


@dataclasses.dataclass(frozen=True)
class SkeletonProfile:
    """Target DOOM 2016 player skeleton identity and core humanoid joint indices."""

    name: str
    skel_path: bytes
    joint_count: int
    crc: int
    md6_def_path: str
    joint_indices: Mapping[str, int]

    def resolve_joint(self, joint: int | str) -> int:
        if isinstance(joint, int):
            if joint < 0 or joint >= self.joint_count:
                raise ValueError(f"joint index {joint} out of range for {self.name} (0..{self.joint_count - 1})")
            return joint
        if joint in self.joint_indices:
            return self.joint_indices[joint]
        key = joint.strip().lower()
        matches = [i for name, i in self.joint_indices.items() if name.strip().lower() == key]
        if not matches:
            raise ValueError(f"unknown joint name {joint!r} for skeleton profile {self.name}")
        if len(matches) != 1:
            raise ValueError(f"ambiguous joint name {joint!r}. Use its exact spelling or index.")
        return matches[0]


MP_MALE_PROFILE = SkeletonProfile(
    name="mp_male",
    skel_path=b"md6/characters/humans/male/base/assets/mesh/base.md6skl",
    joint_count=140,
    crc=0x9AF9,
    md6_def_path="zion/characters/humans/mp_male/mp_uac_striker.md6",
    joint_indices={
        "origin": 0,
        "hips": 8,
        "leftupleg": 9,
        "leftleg": 10,
        "leftfoot": 11,
        "spine": 13,
        "spine1": 14,
        "spine2": 15,
        "spine3": 16,
        "neck": 17,
        "head": 18,
        "leftshoulder": 84,
        "leftarm": 85,
        "leftforearm": 87,
        "lefthand": 89,
        "rightshoulder": 106,
        "rightarm": 107,
        "rightforearm": 109,
        "righthand": 111,
        "rightupleg": 128,
        "rightleg": 129,
        "rightfoot": 130,
    },
)
TP_BODY_PROFILE = SkeletonProfile(
    name="tp_body",
    skel_path=b"md6/player/human/base/assets/mesh/mp.md6skl",
    joint_count=91,
    crc=0x1F9A,
    md6_def_path="zion/player/human/base/tp_body_praetor.md6",
    joint_indices={
        "origin": 0,
        "righthand": 3,
        "rightforearm": 28,
        "rightarm": 29,
        "lefthand": 31,
        "leftforearm": 56,
        "leftarm": 57,
        "camera": 58,
        "align": 59,
        "melee_impact": 60,
        "hips": 61,
        "leftupleg": 62,
        "leftleg": 63,
        "leftfoot": 64,
        "rightupleg": 66,
        "rightleg": 67,
        "rightfoot": 68,
        "spine": 70,
        "spine1": 71,
        "spine2": 72,
        "leftshoulder": 73,
        "rightshoulder": 75,
        "neck": 77,
        "head": 78,
    },
)


PROFILES: dict[str, SkeletonProfile] = {
    MP_MALE_PROFILE.name: MP_MALE_PROFILE,
    TP_BODY_PROFILE.name: TP_BODY_PROFILE,
}


def profile_from_bmd6skl(skl_bytes: bytes, skel_path: bytes, md6_def_path: str = "", name: str = "custom") -> SkeletonProfile:
    """Build a :class:`SkeletonProfile` directly from cooked DOOM 2016 ``.bmd6skl`` bytes."""

    parsed = _parse(skl_bytes)
    nj = int(parsed["nj"])
    crc = int(parsed["crc"])
    jmap = {
        raw.decode("utf-8"): i
        for i, raw in enumerate(parsed["names"][:nj])
    }
    return SkeletonProfile(
        name=name,
        skel_path=skel_path,
        joint_count=nj,
        crc=crc,
        md6_def_path=md6_def_path,
        joint_indices=jmap,
    )


# Normalize XYZW samples before compression to avoid accumulated scale errors.
def _norm_quat(q: Sequence[float]) -> tuple[float, float, float, float]:
    if len(q) != 4:
        raise ValueError("quaternion must have 4 components (x, y, z, w)")
    x, y, z, w = (float(c) for c in q)
    n = math.sqrt(x * x + y * y + z * z + w * w) or 1.0
    return (x / n, y / n, z / n, w / n)


def build_player_clip(
    profile: SkeletonProfile,
    num_frames: int,
    *,
    fps: int = 30,
    rotations: Mapping[int | str, Sequence[Sequence[float]]] = (),
    translations: Mapping[int | str, Sequence[Sequence[float]]] = (),
    const_rotations: Mapping[int | str, Sequence[float]] = (),
    const_translations: Mapping[int | str, Sequence[float]] = (),
    flags: int = DEFAULT_ANIM_FLAGS,
    bounds: tuple[int, int, int, int, int, int] | None = None,
) -> bytes:
    """Pack constant and animated local poses into a big-endian R1 clip bound to the skeleton."""
    if num_frames < 2 or num_frames > 4096:
        raise ValueError(f"num_frames must be in 2..4096 (got {num_frames})")
    if fps < 1 or fps > 240:
        raise ValueError(f"fps must be in 1..240 (got {fps})")

    rot_map: dict[int, list[tuple[int, int, int]]] = {}
    for j, samples in dict(rotations).items():
        ji = profile.resolve_joint(j)
        if len(samples) != num_frames:
            raise ValueError(f"rotation track for joint {j!r} has {len(samples)} frames, expected {num_frames}")
        rot_map[ji] = [quant3(_norm_quat(q)) for q in samples]

    trans_map: dict[int, list[tuple[float, float, float]]] = {}
    for j, samples in dict(translations).items():
        ji = profile.resolve_joint(j)
        if len(samples) != num_frames:
            raise ValueError(f"translation track for joint {j!r} has {len(samples)} frames, expected {num_frames}")
        trans_map[ji] = [(float(v[0]), float(v[1]), float(v[2])) for v in samples]

    c_rot: dict[int, tuple[int, int, int]] = {}
    for j, q in dict(const_rotations).items():
        ji = profile.resolve_joint(j)
        if ji not in rot_map:
            c_rot[ji] = quant3(_norm_quat(q))

    c_trans: dict[int, tuple[float, float, float]] = {}
    for j, v in dict(const_translations).items():
        ji = profile.resolve_joint(j)
        if ji not in trans_map:
            c_trans[ji] = (float(v[0]), float(v[1]), float(v[2]))

    # Ensure joint 0 (origin) is always present so DOOM 2016's root-motion reader has a valid track.
    if 0 not in rot_map and 0 not in c_rot:
        c_rot[0] = quant3((0.0, 0.0, 0.0, 1.0))
    if 0 not in trans_map and 0 not in c_trans:
        c_trans[0] = (0.0, 0.0, 0.0)

    # Compute startDelta / endDelta from origin (joint 0) translation track.
    if 0 in trans_map:
        sx, sy, sz = trans_map[0][0]
        ex, ey, ez = trans_map[0][-1]
    else:
        sx, sy, sz = c_trans[0]
        ex, ey, ez = sx, sy, sz

    start_delta = struct.pack(">12f", 0.0, 0.0, 0.0, 1.0, 1.0, 1.0, 1.0, 1.0, sx, sy, sz, 0.0)
    end_delta = struct.pack(">12f", 0.0, 0.0, 0.0, 1.0, 1.0, 1.0, 1.0, 1.0, ex - sx, ey - sy, ez - sz, 0.0)

    # Joint maps in exact MAP_KEYS order.
    map_lists = {
        "constR": sorted(c_rot),
        "constS": [],
        "constT": sorted(c_trans),
        "constU": [],
        "animR": sorted(rot_map),
        "animS": [],
        "animT": sorted(trans_map),
        "animU": [],
    }
    remap = bytearray(struct.pack(">2H", 1, profile.crc))
    offset = 4 + 16
    tables = b""
    for k in MAP_KEYS:
        remap += struct.pack(">H", offset + len(tables))
        tables += _rle(map_lists[k])
    remap_padded = _pad(b"\x00" * 0x90 + bytes(remap) + tables)[0x90:]

    const_r_bytes = _pad(b"".join(struct.pack(">3H", *c_rot[j]) for j in map_lists["constR"]))
    const_s_bytes = b""
    const_t_bytes = _pad(b"".join(struct.pack(">3f", *c_trans[j]) for j in map_lists["constT"]))
    const_u_bytes = b""

    const_r = 0x90 + len(remap_padded)
    const_s = const_r + len(const_r_bytes)
    const_t = const_s + len(const_s_bytes)
    const_u = const_t + len(const_t_bytes)

    # Split long clips into 16 KiB windows so key data and masks fit the playback buffer.

    r_tracks = []
    for j in map_lists["animR"]:
        keep = [0, *_keys(rot_map[j], 0, num_frames, True)]
        r_tracks.append((keep, [struct.pack(">3H", *rot_map[j][t]) for t in keep]))
    t_tracks = []
    for j in map_lists["animT"]:
        keep = [0, *_keys(trans_map[j], 0, num_frames, True)]
        t_tracks.append((keep, [struct.pack(">3f", *trans_map[j][t]) for t in keep]))
    edges, blocks = partition_tracks([r_tracks, [], t_tracks, []], num_frames)

    frame_set_tbl = _pad(b"".join(bytes([i]) * span for i, (_, span) in enumerate(edges)))
    set_table = const_u + len(const_u_bytes)
    offset_table = set_table + len(frame_set_tbl)
    table_end = offset_table + 2 * (len(blocks) + 1)
    first_block = table_end + (-table_end % ALIGN)

    entries = [first_block // ALIGN]
    for i, block in enumerate(blocks):
        if i + 1 < len(blocks):
            first = struct.unpack_from(">4H", blocks[i + 1])
            struct.pack_into(">4H", block, 24, *(len(block) + p for p in first))
        entries.append(entries[-1] + len(block) // ALIGN)
    if entries[-1] > 0xFFFF or first_block > 0xFFFF:
        raise ValueError("Motion exceeds the host's frame-set address range")
    hdr_values = {
        "size": first_block,
        "flags": flags,
        "numFrames": num_frames,
        "frameRate": int(round(fps)),
        "numFrameSets": len(blocks),
        "frameSetTblOffset": set_table,
        "frameSetOffsetTblOffset": offset_table,
        "constROffset": const_r,
        "constSOffset": const_s,
        "constTOffset": const_t,
        "constUOffset": const_u,
        "nextSize": struct.unpack_from(">H", blocks[0], 8)[0],
        "jointWeightsOffset": 0,
    }
    head = (
        b"\x00" * 8
        + b"\x00" * 4
        + struct.pack(">13H", *(hdr_values[k] for k in HDR_U16))
        + b"\x00\x00"
        + start_delta
        + end_delta
        + b"\x00" * 8
        + remap_padded
        + const_r_bytes
        + const_s_bytes
        + const_t_bytes
        + const_u_bytes
        + frame_set_tbl
        + struct.pack(f">{len(entries)}H", *entries)
    )
    head += b"\x00" * (first_block - len(head))
    blob = bytearray(b"".join((head, *blocks)))
    struct.pack_into(">I", blob, 8, len(blob))

    if bounds is None:
        min_x = int(math.floor(min(sx, ex) - 32))
        max_x = int(math.ceil(max(sx, ex) + 32))
        min_y = int(math.floor(min(sy, ey) - 32))
        max_y = int(math.ceil(max(sy, ey) + 32))
        min_z = int(math.floor(min(sz, ez) - 2))
        max_z = int(math.ceil(max(sz, ez) + 92))
        bounds = (min_x, min_y, min_z, max_x, max_y, max_z)

    return serialize_2016(0, 0, profile.skel_path, bounds, bounds, bytes(blob), b"")


def verify_player_clip(raw: bytes, expected_profile: SkeletonProfile | None = None) -> dict[str, object]:
    """Parse and decode ``raw`` back through DOOM 2016's R1 container & AnimBlob reader."""
    c = parse_container(raw)
    anim = AnimBlob(c["blob"], ">")
    crc = struct.unpack_from(">H", c["blob"], 0x92)[0]
    if expected_profile is not None:
        if c["skel"] != expected_profile.skel_path:
            raise ValueError(f"skeleton path mismatch: {c['skel']!r} != {expected_profile.skel_path!r}")
        if crc != expected_profile.crc:
            raise ValueError(f"skeleton CRC mismatch: 0x{crc:04x} != 0x{expected_profile.crc:04x}")
    # Check both endpoints. The integration test also samples the intermediate frames.
    nframes = anim.h["numFrames"]
    decode_frame(anim, 0, "msb_stored", "contiguous")
    decode_frame(anim, nframes - 1, "msb_stored", "contiguous")
    return {
        "skel": c["skel"].decode("ascii", "replace"),
        "crc": crc,
        "num_frames": nframes,
        "frame_rate": anim.h["frameRate"],
        "num_frame_sets": anim.h["numFrameSets"],
        "animR": list(anim.maps["animR"]),
        "animT": list(anim.maps["animT"]),
        "bytes": len(raw),
    }
