_IDENTITY_Q = struct.pack(">4f", 0.0, 0.0, 0.0, 1.0)
_ONE_S = struct.pack(">3f", 1.0, 1.0, 1.0)
_ZERO_T = struct.pack(">3f", 0.0, 0.0, 0.0)
_IDENTITY_M = struct.pack(">12f", 1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0)


class SkeletonEditError(ValueError):
    """A cooked skeleton is not in the layout this module edits."""


# Read offsets before stepping through the padded arrays. Only the first nj joints are active.
def _parse(cooked: bytes) -> dict:
    if cooked[:4] != MD6SKL_MAGIC:
        raise SkeletonEditError("not a cooked md6skl")
    (size,) = struct.unpack_from(">I", cooked, 8)
    data = cooked[12:12 + size]
    _size, nj, nc, crc, base, inv, ptbl, htbl, utbl = struct.unpack_from(">9H", data, 0)
    pj, pc = (nj + 7) & ~7, (nc + 7) & ~7
    jw = list(struct.unpack_from(">8H", data, 18))
    uw = list(struct.unpack_from(">8H", data, 34))
    if base != 64 or ptbl != base + pj * 0x28 + pc * 4 or utbl != htbl + pj * 2 or len(data) != inv + pj * 48:
        raise SkeletonEditError("the skeleton's tables are not laid out as expected")
    extra = htbl - ptbl - pj * 2
    if extra not in (0, pj * 2):
        raise SkeletonEditError("an unknown table lies between the parent and the joint handle tables")
    user_start = utbl + pc * 2
    joint_tables = sorted({o for o in jw if o < uw[0]})
    ends = joint_tables[1:] + [uw[0]]
    if joint_tables and (joint_tables[0] != user_start or any(b - a != pj for a, b in zip(joint_tables, ends))):
        raise SkeletonEditError("the joint weight tables are not one byte per joint slot")
    if not joint_tables and uw[0] != user_start:
        raise SkeletonEditError("the user weight tables do not follow the handle tables")
    user_tables = sorted(set(uw))
    if pc and any(b - a != pc for a, b in zip(user_tables, user_tables[1:])):
        raise SkeletonEditError("the user weight tables are not one byte per channel slot")
    user_end = (user_tables[-1] + pc) if pc else uw[0]
    if user_end + (-user_end % 16) != inv:
        raise SkeletonEditError("the inverse base pose does not follow the weight tables")

    def rows(offset: int, width: int) -> list[bytes]:
        return [data[offset + i * width: offset + (i + 1) * width] for i in range(pj)]

    tail = cooked[12 + size:]
    names, at = [], 0
    for _ in range(pj + pc):
        (length,) = struct.unpack_from("<I", tail, at)
        names.append(tail[at + 4: at + 4 + length])
        at += 4 + length
    rest = tail[at:]
    if len(rest) != pc * 4 + 4 or rest[-4:] != MD6SKL_MAGIC:
        raise SkeletonEditError("the name table does not end with the channel values and the magic")
    return {
        "prefix": cooked[:8], "nj": nj, "nc": nc, "crc": crc, "pc": pc, "header_tail": data[50:64],
        "quat": rows(base, 16), "scale": rows(base + pj * 16, 12), "trans": rows(base + pj * 28, 12),
        "user_defaults": data[base + pj * 0x28: ptbl],
        "parent": rows(ptbl, 2), "extra": rows(ptbl + pj * 2, 2) if extra else None,
        "handle": rows(htbl, 2), "user_handles": data[utbl: user_start],
        "weights": {o: bytearray(data[o: o + pj]) for o in joint_tables}, "jw": jw,
        "user_weights": data[uw[0]: user_end], "uw": uw,
        "inverse": rows(inv, 48), "names": names[:pj], "channel_names": names[pj:], "rest": rest,
    }


# Recompute table offsets after padding the joint and channel counts to multiples of eight.
def _serialize(s: dict) -> bytes:
    nj, nc, pc = s["nj"], s["nc"], s["pc"]
    pj = (nj + 7) & ~7

    def fit(rows_: list, fill: bytes) -> bytes:
        return b"".join((list(rows_) + [fill] * pj)[:pj])

    base = 64
    ptbl = base + pj * 0x28 + pc * 4
    htbl = ptbl + pj * 2 + (pj * 2 if s["extra"] is not None else 0)
    utbl = htbl + pj * 2
    user_start = utbl + pc * 2
    old_tables = sorted(s["weights"])
    new_at = {o: user_start + i * pj for i, o in enumerate(old_tables)}
    users_at = user_start + len(old_tables) * pj
    jw = [new_at[o] if o in new_at else users_at + (o - s["uw"][0]) for o in s["jw"]]
    uw = [users_at + (o - s["uw"][0]) for o in s["uw"]]
    user_end = users_at + len(s["user_weights"])
    inv = user_end + (-user_end % 16)
    size = inv + pj * 48
    if size > 0xFFFF:
        raise SkeletonEditError("the skeleton grows past 65535 bytes")
    data = struct.pack(">9H", size, nj, nc, s["crc"], base, inv, ptbl, htbl, utbl) + struct.pack(">8H", *jw)
    data += struct.pack(">8H", *uw) + s["header_tail"]
    data += fit(s["quat"], _IDENTITY_Q) + fit(s["scale"], _ONE_S) + fit(s["trans"], _ZERO_T) + s["user_defaults"]
    data += fit(s["parent"], b"\xff\xff")
    if s["extra"] is not None:
        data += fit(s["extra"], b"\x00\x00")
    data += fit(s["handle"], b"\xff\xff") + s["user_handles"]
    for o in old_tables:
        data += (bytes(s["weights"][o]) + b"\x00" * pj)[:pj]
    data += s["user_weights"]
    data += b"\x00" * (inv - len(data))
    data += fit(s["inverse"], _IDENTITY_M)
    if len(data) != size:
        raise SkeletonEditError("internal: the rebuilt data block has the wrong size")
    out = bytearray(s["prefix"]) + struct.pack(">I", size) + data
    for name in (list(s["names"]) + [b""] * pj)[:pj] + list(s["channel_names"]):
        out += struct.pack("<I", len(name)) + name
    return bytes(out + s["rest"])


def joint_table(cooked: bytes) -> list[tuple[str, int]]:
    """(name, parent index) of every joint of a cooked 2016 skeleton."""
    s = _parse(cooked)
    return [(s["names"][i].decode("utf-8"), struct.unpack(">h", s["parent"][i])[0]) for i in range(s["nj"])]


def bind_pose(cooked: bytes) -> list[tuple[tuple[float, ...], tuple[float, ...]]]:
    """(local quaternion, local translation) of every joint's base pose."""
    s = _parse(cooked)
    return [(struct.unpack(">4f", s["quat"][i]), struct.unpack(">3f", s["trans"][i])) for i in range(s["nj"])]


def build(joint_names, parents, rotations, scales, translations, inverse_bind, compatibility_word, *,
          joint_groups=None, channel_names=(), channel_defaults=(), channel_values=()) -> bytes:
    """Write a 2016 skeleton from ordered local poses and model-space inverse bind matrices."""
    nj, nc = len(joint_names), len(channel_names)
    if not nj or any(len(rows) != nj for rows in (parents, rotations, scales, translations, inverse_bind)):
        raise SkeletonEditError("each joint needs its parent, local pose and inverse bind")
    if parents[0] != -1 or any(not 0 <= parent < i for i, parent in enumerate(parents[1:], 1)):
        raise SkeletonEditError("joint parents must precede their children")
    if nc != len(channel_defaults) or nc != len(channel_values):
        raise SkeletonEditError("each user channel needs a default and a value")
    pj, pc = (nj + 7) & ~7, (nc + 7) & ~7
    weights = {0: bytes([255]) * nj, **(joint_groups or {})}
    if any(i not in range(8) or len(row) != nj for i, row in weights.items()):
        raise SkeletonEditError("each 2016 weight group needs one byte per joint")
    # An unused group has the same offset as the next group in the table.
    jw = [next((k for k in sorted(weights) if k >= i), 8) for i in range(8)]
    return _serialize({
        "nj": nj, "nc": nc, "pc": pc, "crc": compatibility_word,
        "prefix": MD6SKL_MAGIC + struct.pack(">I", 0x5244B420), "header_tail": bytes(14),
        "quat": [struct.pack(">4f", *r) for r in rotations],
        "scale": [struct.pack(">3f", *s) for s in scales],
        "trans": [struct.pack(">3f", *t) for t in translations],
        "inverse": [struct.pack(">12f", *m) for m in inverse_bind],
        "parent": [struct.pack(">h", p) for p in parents], "extra": None, "handle": [b"\xff\xff"] * pj,
        "user_handles": b"\xff\xff" * pc,
        "user_defaults": struct.pack(f">{nc}f", *channel_defaults) + bytes(4 * (pc - nc)),
        "weights": weights, "jw": jw, "uw": [8 + i * pc for i in range(8)],
        "user_weights": bytes([255]) * nc + bytes(8 * pc - nc),
        "names": [n.encode("utf-8") for n in joint_names],
        "channel_names": [n.encode("utf-8") for n in channel_names] + [b""] * (pc - nc),
        "rest": struct.pack(f">{nc}I", *channel_values) + bytes(4 * (pc - nc)) + MD6SKL_MAGIC,
    })
