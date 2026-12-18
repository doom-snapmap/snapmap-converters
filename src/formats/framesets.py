MAX_FRAMES = 62
WINDOW_BYTES = 16 * 1024
CHANNELS = "RSTU"
VALUE_FORMAT = {"R": ">3H", "S": ">3f", "T": ">3f", "U": ">f"}
RANGE_END = {"R": "rangeS", "S": "rangeT", "T": "rangeU", "U": "RBits"}


def _align(size):
    return (size + 15) & ~15


def _tracks(anim):
    tracks = [[([], []) for _ in anim.maps["anim" + k]] for k in CHANNELS]
    for fs in anim.fs:
        start, span, base = fs["frameStart"], fs["frameRange"], fs["base"]
        size = (span + 7) // 8
        for kind, group in zip(CHANNELS, tracks):
            width = WIDTH[kind]
            pos = base + fs["range" + kind]
            for i, (times, values) in enumerate(group):
                offset = base + fs["first" + kind] + i * width
                times.append(start)
                values.append(anim.b[offset:offset + width])
                offset = base + fs[kind + "Bits"] + i * size
                bits = anim.b[offset:offset + size]
                for t in range(1, span):
                    if bits[t // 8] & (128 >> (t % 8)):
                        times.append(start + t)
                        values.append(anim.b[pos:pos + width])
                        pos += width
            end = base + fs[RANGE_END[kind]]
            if _align(pos) != end:
                raise ValueError("R1 key masks do not cover the " + kind + " range array")
    return tracks


# Sample an exact key or interpolate across a cut between frame sets.
def _value(kind, times, values, frame):
    i = bisect_left(times, frame)
    if i == len(times):
        return values[-1]
    if times[i] == frame:
        return values[i]
    t = (frame - times[i - 1]) / (times[i] - times[i - 1])
    fmt = VALUE_FORMAT[kind]
    a, b = (struct.unpack(fmt, values[j]) for j in (i - 1, i))
    if kind == "R":
        a, b = dequant3(*a)[0], dequant3(*b)[0]
        if sum(x * y for x, y in zip(a, b)) < 0:
            b = [-x for x in b]
    result = [x + t * (y - x) for x, y in zip(a, b)]
    return struct.pack(fmt, *(quant3(result) if kind == "R" else result))


def _interior(times, start, end, rotation):
    left = bisect_left(times, start + 1)
    right = bisect_left(times, end)
    first, last = range(0), range(0)
    # A new boundary within a quaternion segment changes normalized linear interpolation.
    # Keep every original integer pose on both sides of the cut.
    if rotation and left < len(times) and times[left - 1] < start:
        first = range(start + 1, min(times[left], end))
    if rotation and right < len(times) and times[right] > end:
        last = range(max(start + 1, times[right - 1] + 1, first.stop), end)
    return first, left, right, last


def _window(tracks, start, span):
    """Budget the first and next poses, per-channel bit masks and all interior keys."""
    counts = []
    end = start + span
    for kind, group in zip(CHANNELS, tracks):
        count = 0
        for times, _ in group:
            first, left, right, last = _interior(times, start, end, kind == "R")
            count += len(first) + right - left + len(last)
        counts.append(count)
    poses = sum(_align(len(group) * WIDTH[k]) for k, group in zip(CHANNELS, tracks))
    keys = sum(_align(n * WIDTH[k]) for k, n in zip(CHANNELS, counts))
    masks = sum(_align(len(group) * ((span + 7) // 8)) for group in tracks)
    return 112 + 2 * poses + keys + masks


# Separate first poses, interior samples and presence masks for each channel type.
def _block(tracks, start, span):
    parts = [bytearray() for _ in range(12)]
    record = (span + 7) // 8
    for i, (kind, group) in enumerate(zip(CHANNELS, tracks)):
        for times, values in group:
            parts[i].extend(_value(kind, times, values, start))
            masks = bytearray(record)
            first, left, right, last = _interior(times, start, start + span, kind == "R")
            keys = [(t, _value(kind, times, values, t)) for t in first]
            keys.extend(zip(times[left:right], values[left:right]))
            keys.extend((t, _value(kind, times, values, t)) for t in last)
            for frame, value in keys:
                t = frame - start
                masks[t // 8] |= 128 >> (t % 8)
                parts[4 + i].extend(value)
            parts[8 + i].extend(masks)
    data = bytearray(48)
    positions = []
    for i, part in enumerate(parts):
        positions.append(len(data))
        data.extend(part)
        if i < 8:
            data.extend(bytes(-len(data) % 16))
    data.extend(bytes(_align(len(data) + 7) - len(data)))
    header = positions + positions[:4] + [len(data), start, span]
    struct.pack_into(">19H", data, 0, *header)
    data[38:48] = b"_FRAMESET_"
    return data


def partition_tracks(tracks, frames):
    """Split sampled motion into frame sets that fit the engine interpolation window."""
    edges = []
    start = 0
    while start < frames:
        maximum = min(MAX_FRAMES, frames - 1 - start) if start < frames - 1 else 1
        low, high = 1, maximum
        while low < high:
            mid = (low + high + 1) // 2
            if _window(tracks, start, mid) <= WINDOW_BYTES:
                low = mid
            else:
                high = mid - 1
        if _window(tracks, start, low) > WINDOW_BYTES:
            raise ValueError("One R1 pose exceeds the host interpolation window")
        edges.append((start, low))
        start += low
    if len(edges) > 256:
        raise ValueError("Motion exceeds the host's byte-sized frame-set directory")
    blocks = [_block(tracks, start, span) for start, span in edges]
    return edges, blocks
