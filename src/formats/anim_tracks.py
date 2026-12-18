MAP_KEYS = ("constR", "constS", "constT", "constU", "animR", "animS", "animT", "animU")
ALIGN = 16


class AnimTrackError(ValueError):
    """The clip cannot take the requested tracks."""


# A unit quaternion has three independent components. Recover the omitted largest one on decode.
def quant3(q: Sequence[float]) -> tuple[int, int, int]:
    """The three 16-bit words of a smallest-three quaternion (x, y, z, w)."""
    n = math.sqrt(sum(c * c for c in q)) or 1.0
    q = [c / n for c in q]
    drop = max(range(4), key=lambda i: abs(q[i]))
    if q[drop] < 0:
        q = [-c for c in q]
    index = (3 - drop) & 3
    words = []
    for k in range(3):
        c = q[(k - index) & 3]
        words.append(max(0, min(0x7FFF, int(round((c + QO) / QS)))))
    words[0] |= (index & 1) << 15
    words[1] |= (index >> 1) << 15
    return words[0], words[1], words[2]


def _rle(joints: Sequence[int]) -> bytes:
    """Split consecutive joint indices into runs of at most 127. The top bit is reserved."""
    if len(joints) > 255 or any(j > 255 for j in joints):
        raise AnimTrackError("a joint map holds at most 255 joints with indices below 256")
    out = bytearray([len(joints)])
    i = 0
    while i < len(joints):
        j = i
        while j + 1 < len(joints) and joints[j + 1] == joints[j] + 1 and (j - i + 1) < 127:
            j += 1
        out += bytes([j - i + 1, joints[i]])
        i = j + 1
    return bytes(out)


def _pad(data: bytes) -> bytes:
    return data + b"\x00" * (-len(data) % ALIGN)


def _keys(values: Sequence, start: int, frame_range: int, last: bool) -> list[int]:
    """Keep a frame whenever its value differs from either neighbour."""
    keep = []
    for p in range(1, frame_range):
        here, before = values[start + p], values[start + p - 1]
        if p + 1 < frame_range or not last:
            after = values[start + p + 1]
        else:
            after = here                                   # the last frame holds
        if here != before or here != after:
            keep.append(p)
    return keep


WIDTH = {"R": 6, "S": 12, "T": 12, "U": 4}
