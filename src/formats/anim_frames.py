QS = 2.0 * (1.0 / math.sqrt(2.0)) / 0x7FFF
QO = 1.0 / math.sqrt(2.0)
READINGS = frozenset({"msb_stored", "msb_reversed"})
LAYOUTS = frozenset({"contiguous", "interleaved"})


class AnimationFrameError(ValueError):
    """A 2016 R1 animation cannot be decoded under the maintained model."""

    def __init__(self, code: str, message: str) -> None:
        self.code = code
        super().__init__(f"{code}: {message}")


def _fail(code: str, message: str) -> AnimationFrameError:
    return AnimationFrameError(code, message)


def dequant3(v0: int, v1: int, v2: int) -> tuple[list[float], float]:
    """Decode one smallest-three quaternion and return it plus squared sum."""

    if any(type(value) is not int or not 0 <= value <= 0xFFFF for value in (
        v0,
        v1,
        v2,
    )):
        raise _fail(
            "animation_quaternion_invalid",
            "smallest-three values must be exact unsigned 16-bit integers",
        )
    index = ((v0 >> 1) | (v1 & 0x8000)) >> 14
    components = [
        (v0 & 0x7FFF) * QS - QO,
        (v1 & 0x7FFF) * QS - QO,
        (v2 & 0x7FFF) * QS - QO,
    ]
    squared_sum = sum(value * value for value in components)
    largest = math.sqrt(max(0.0, 1.0 - squared_sum))
    source = components + [largest]
    quaternion = [source[(index + offset) & 3] for offset in range(4)]
    norm = math.sqrt(sum(value * value for value in quaternion)) or 1.0
    return [value / norm for value in quaternion], squared_sum


def parse_rle(buffer: bytes, offset: int) -> list[int]:
    """Decode one joint-index run table from an R1 animation blob."""

    if type(buffer) is not bytes or type(offset) is not int or offset < 0:
        raise _fail(
            "animation_joint_map_invalid",
            "joint-map input must be exact bytes plus a nonnegative offset",
        )
    if offset >= len(buffer):
        raise _fail(
            "animation_joint_map_truncated",
            "joint-map count lies outside the animation blob",
        )
    total = buffer[offset]
    output: list[int] = []
    cursor = offset + 1
    while len(output) < total:
        if cursor + 2 > len(buffer):
            raise _fail(
                "animation_joint_map_truncated",
                "joint-map run lies outside the animation blob",
            )
        count = buffer[cursor]
        start = buffer[cursor + 1]
        cursor += 2
        if count == 0 or count > 127 or len(output) + count > total:
            raise _fail(
                "animation_joint_map_invalid",
                "joint-map run count is zero, sets the skip bit (> 127), or exceeds its declared total",
            )
        output.extend(range(start, start + count))
    if len(set(output)) != len(output):
        raise _fail(
            "animation_joint_map_invalid",
            "joint-map identities are duplicated",
        )
    return output


class AnimBlob:
    """Endian-aware access to one validated md6anim ``AnimData`` body."""

    def __init__(self, blob: bytes, endian: str) -> None:
        if type(blob) is not bytes or endian not in {"<", ">"}:
            raise _fail(
                "animation_blob_invalid",
                "AnimData must be exact bytes with '<' or '>' endianness",
            )
        if len(blob) < 0xA4:
            raise _fail(
                "animation_blob_truncated",
                "AnimData is shorter than its fixed tables",
            )
        self.b = blob
        self.e = endian
        reader = R(endian)
        try:
            self.h = dict(zip(HDR_U16, reader.u16a(blob, 0xC, 13)))
            remap_count = reader.u16(blob, 0x90)
            if remap_count != 1:
                raise _fail(
                    "animation_remap_count_unsupported",
                    "frame decoding requires exactly one joint remap table",
                )
            table = reader.u16a(blob, 0x92 + 2 * remap_count, 8)
            keys = (
                "constR",
                "constS",
                "constT",
                "constU",
                "animR",
                "animS",
                "animT",
                "animU",
            )
            self.maps = {
                key: parse_rle(blob, 0x90 + offset)
                for key, offset in zip(keys, table)
            }
            self.constR = reader.u16a(
                blob,
                self.h["constROffset"],
                len(self.maps["constR"]) * 3,
            )
            self.constT = reader.f32a(
                blob,
                self.h["constTOffset"],
                len(self.maps["constT"]) * 3,
            )
            entries = reader.u16a(
                blob,
                self.h["frameSetOffsetTblOffset"],
                self.h["numFrameSets"] + 1,
            )
            self.fs: list[dict[str, Any]] = []
            for index in range(self.h["numFrameSets"]):
                base = entries[index] * 0x10
                fields = dict(
                    zip(FS_FIELDS, reader.u16a(blob, base, len(FS_FIELDS)))
                )
                fields["base"] = base
                rotation_count = len(self.maps["animR"])
                fields["firstRv"] = reader.u16a(
                    blob,
                    base + fields["firstR"],
                    rotation_count * 3,
                )
                for channel, following in (("S", "T"), ("T", "U")):
                    fields["first" + channel + "v"] = reader.f32a(
                        blob, base + fields["first" + channel], len(self.maps["anim" + channel]) * 3)
                    fields["range" + channel + "v"] = reader.f32a(
                        blob, base + fields["range" + channel],
                        (fields["range" + following] - fields["range" + channel]) // 4)
                    fields[channel + "Bytes"] = blob[base + fields[channel + "Bits"]:base + fields[following + "Bits"]]
                fields["rangeRv"] = reader.u16a(
                    blob,
                    base + fields["rangeR"],
                    (fields["rangeS"] - fields["rangeR"]) // 2,
                )
                fields["RBytes"] = blob[
                    base + fields["RBits"] : base + fields["SBits"]
                ]
                self.fs.append(fields)
        except AnimationFrameError:
            raise
        except (IndexError, KeyError, TypeError, ValueError) as exc:
            raise _fail(
                "animation_blob_layout_invalid",
                "AnimData tables are truncated or inconsistent",
            ) from exc
        if not self.fs:
            raise _fail(
                "animation_frameset_missing",
                "AnimData contains no frame set",
            )
        self.boundaries = [fields["frameStart"] for fields in self.fs]
        if (
            self.boundaries != sorted(set(self.boundaries))
            or self.boundaries[0] != 0
        ):
            raise _fail(
                "animation_frameset_invalid",
                "frame-set starts must be unique, sorted, and begin at zero",
            )


def record_bits(record: bytes, reading: str) -> list[int]:
    """Return ascending set-bit positions for one frame-set channel record."""

    if type(record) is not bytes or reading not in READINGS:
        raise _fail(
            "animation_bit_record_invalid",
            "bit record must be exact bytes with a supported reading",
        )
    if reading == "msb_reversed":
        record = record[::-1]
    output = []
    for byte_index, byte in enumerate(record):
        for bit_index in range(8):
            if byte & (0x80 >> bit_index):
                output.append(byte_index * 8 + bit_index)
    return output


def channel_keys(
    frame_set: dict[str, Any],
    channel: str,
    reading: str,
    layout: str,
    animated_count: int,
) -> tuple[list[list[int]], list[list[int]], int]:
    """Map one frame-set channel's key positions to range-entry indexes."""

    if (
        type(frame_set) is not dict
        or channel not in {"R", "S", "T"}
        or reading not in READINGS
        or layout not in LAYOUTS
        or type(animated_count) is not int
        or animated_count < 0
    ):
        raise _fail(
            "animation_channel_invalid",
            "frame-set channel arguments are malformed",
        )
    frame_range = frame_set.get("frameRange")
    if type(frame_range) is not int or frame_range < 0:
        raise _fail(
            "animation_frameset_invalid",
            "frame set has no nonnegative frame range",
        )
    record_bytes = (frame_range + 7) >> 3
    raw = frame_set.get(channel + "Bytes")
    if type(raw) is not bytes or len(raw) != record_bytes * animated_count:
        raise _fail(
            "animation_bit_record_invalid",
            "channel bit records differ from frame range and joint count",
        )
    records = [
        raw[index * record_bytes : (index + 1) * record_bytes]
        for index in range(animated_count)
    ]
    positions = [
        [
            position
            for position in record_bits(record, reading)
            if 1 <= position < frame_range
        ]
        for record in records
    ]
    counts = [len(row) for row in positions]
    entries: list[list[int]] = []
    if layout == "contiguous":
        cursor = 0
        for count in counts:
            entries.append(list(range(cursor, cursor + count)))
            cursor += count
        total = cursor
    else:
        entries = [[] for _ in range(animated_count)]
        events = sorted(
            (position, joint)
            for joint, row in enumerate(positions)
            for position in row
        )
        for entry_index, (_position, joint) in enumerate(events):
            entries[joint].append(entry_index)
        total = len(events)
    return positions, entries, total


def decode_frame(
    animation: AnimBlob,
    frame: int,
    reading: str,
    layout: str,
) -> tuple[dict[int, list[float]], dict[int, list[float]]]:
    """Decode animated rotation and translation channels at one frame."""
    return _frame_channels(animation, frame, reading, layout, ("R", "T"))


# Find the surrounding keys within the current frame set, then interpolate toward the next.
def _frame_channels(animation, frame, reading, layout, channels):
    if type(animation) is not AnimBlob:
        raise _fail(
            "animation_blob_invalid",
            "decode_frame requires an exact AnimBlob",
        )
    if (
        type(frame) is not int
        or frame < 0
        or frame >= animation.h["numFrames"]
    ):
        raise _fail(
            "animation_frame_invalid",
            "frame lies outside the declared animation",
        )
    if reading not in READINGS or layout not in LAYOUTS:
        raise _fail(
            "animation_channel_invalid",
            "frame decode reading or layout is unsupported",
        )
    frame_set_index = max(
        index
        for index, start in enumerate(animation.boundaries)
        if start <= frame
    )
    frame_set = animation.fs[frame_set_index]
    relative_frame = frame - frame_set["frameStart"]
    next_frame_set = (
        animation.fs[frame_set_index + 1]
        if frame_set_index + 1 < len(animation.fs)
        else None
    )
    output = {channel: {} for channel in channels}
    for channel in channels:
        joint_map = animation.maps["anim" + channel]
        animated_count = len(joint_map)
        positions, entries, _total = channel_keys(
            frame_set,
            channel,
            reading,
            layout,
            animated_count,
        )
        region = frame_set["range" + channel + "v"]
        first = frame_set["first" + channel + "v"]
        for joint_ordinal in range(animated_count):
            keys: list[tuple[int, int | str | None]] = [(0, None)]
            keys.extend(zip(positions[joint_ordinal], entries[joint_ordinal]))
            closing = frame_set["frameRange"]
            if (
                not positions[joint_ordinal]
                or positions[joint_ordinal][-1] != closing
            ) and next_frame_set is not None:
                keys.append((closing, "next"))

            def value(tag: int | str | None) -> list[float]:
                if tag is None:
                    triple = first[
                        3 * joint_ordinal : 3 * joint_ordinal + 3
                    ]
                elif tag == "next":
                    source = next_frame_set["first" + channel + "v"]
                    triple = source[
                        3 * joint_ordinal : 3 * joint_ordinal + 3
                    ]
                else:
                    triple = region[3 * tag : 3 * tag + 3]
                if len(triple) != 3:
                    raise _fail(
                        "animation_range_truncated",
                        "channel range entry is truncated",
                    )
                if channel == "R":
                    return dequant3(*triple)[0]
                return list(triple)

            lower = max(
                (key for key in keys if key[0] <= relative_frame),
                key=lambda key: key[0],
            )
            upper_candidates = [
                key for key in keys if key[0] >= relative_frame
            ]
            if not upper_candidates:
                sampled = value(lower[1])
            else:
                upper = min(upper_candidates, key=lambda key: key[0])
                if upper[0] == lower[0]:
                    sampled = value(lower[1])
                else:
                    ratio = (
                        (relative_frame - lower[0])
                        / (upper[0] - lower[0])
                    )
                    first_value = value(lower[1])
                    second_value = value(upper[1])
                    if channel == "R":
                        if sum(
                            left * right
                            for left, right in zip(
                                first_value,
                                second_value,
                            )
                        ) < 0:
                            second_value = [
                                -value for value in second_value
                            ]
                        sampled = [
                            left + (right - left) * ratio
                            for left, right in zip(
                                first_value,
                                second_value,
                            )
                        ]
                        norm = (
                            math.sqrt(
                                sum(value * value for value in sampled)
                            )
                            or 1.0
                        )
                        sampled = [value / norm for value in sampled]
                    else:
                        sampled = [
                            left + (right - left) * ratio
                            for left, right in zip(
                                first_value,
                                second_value,
                            )
                        ]
            output[channel][joint_map[joint_ordinal]] = sampled
    return tuple(output[channel] for channel in channels)
