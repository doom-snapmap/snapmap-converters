from collections import defaultdict
from dataclasses import dataclass
# ---
def require(condition, message):
    if not condition:
        raise ValueError(message)


class BinaryReader:
    """Check spans before allocating any records in a counted big-endian file."""

    def __init__(self, data):
        self.data = memoryview(data)
        self.pos = 0

    def take(self, n):
        end = self.pos + n
        require(0 <= n and end <= len(self.data), f"Truncated binary at byte {self.pos}")
        block = self.data[self.pos:end]
        self.pos = end
        return block

    def read(self, fmt):
        record = struct.Struct(">" + fmt)
        return record.unpack(self.take(record.size))

    def array(self, fmt, count=None, limit=0x7fffffff):
        if count is None:
            count, = self.read("I")
        require(count <= limit, f"Too many records at byte {self.pos}")
        record = struct.Struct(">" + fmt)
        return list(record.iter_unpack(self.take(count * record.size)))

    def finish(self):
        require(self.pos == len(self.data), f"Trailing data at byte {self.pos}")


def pack_rows(fmt, rows):
    record = struct.Struct(">" + fmt)
    return b"".join(record.pack(*row) for row in rows)


def pack_arrays(formats, tables):
    return b"".join(struct.pack(">I", len(rows)) + pack_rows(fmt, rows)
                    for fmt, rows in zip(formats, tables, strict=True))


def check_tree(children, root, *, shared=False, limit=None):
    """Return the reachable nodes and depth, counting a completed shared subtree only once."""
    heights = {}
    stack = [(root, False)]
    while stack:
        i, done = stack.pop()
        if done:
            heights[i] = 1 + max((heights[j] for j in children[i]), default=0)
        elif i in heights:
            require(shared and heights[i], f"Cyclic or repeated node {i}")
        else:
            require(0 <= i < len(children), f"Invalid child node {i}")
            heights[i] = 0
            stack.append((i, True))
            stack.extend((j, False) for j in children[i])
    if limit is not None:
        require(heights[root] <= limit, f"Tree depth exceeds {limit}")
    return heights


def checked_box(values):
    box = np.asarray(values, dtype=float)
    require(box.shape == (6,) and np.isfinite(box).all() and np.all(box[:3] < box[3:]),
            "Expected finite xmin,ymin,zmin,xmax,ymax,zmax with positive extents")
    return tuple(box.tolist())


def box_center(box):
    return (np.array(box[:3]) + box[3:]) * .5


def bounds_of(points):
    return (*points.min(axis=0), *points.max(axis=0))


def require_numpy():
    if np is None:
        raise ValueError("Install NumPy with py -m pip install numpy")
