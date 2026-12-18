class StaticModelError(ValueError):
    pass


PMODEL_MAGIC = b"\x01LMP"
PMODEL_STAMP = 0x11111111
PMODEL_TAIL = b"\xff\xff\x00\x00\x00\x00\x00\x00"
STOCK_MAX_PARTICLE_VERTICES = 136


def particle_model(body: bytes) -> tuple[bytes, dict]:
    """Encode a stream of 48-byte idTech particle vertices for the 2016 renderer."""

    if body[:4] != PMODEL_MAGIC or len(body) < 8:
        raise StaticModelError("not a cooked particle mesh")
    count = struct.unpack_from(">I", body, 4)[0]
    if len(body) != 8 + 48 * count or not count or count % 4:
        raise StaticModelError(f"particle mesh: {len(body)} bytes for {count} vertices (whole quads of 48 byte vertices expected)")
    if count > STOCK_MAX_PARTICLE_VERTICES:
        raise StaticModelError("static particle geometry exceeds the stock asset range and requires a render model")
    out = bytearray(PMODEL_MAGIC + struct.pack(">Ii", PMODEL_STAMP, count))
    lo, hi = [1e30] * 3, [-1e30] * 3
    for i in range(count):
        v = body[8 + 48 * i:56 + 48 * i]
        if v[12:20] != bytes(8) or v[40:48] != bytes(8):
            raise StaticModelError("particle mesh: a vertex carries data where every known member has zeros")
        pos = [x * UNITS_PER_METRE for x in struct.unpack(">3f", v[0:12])]
        for a in range(3):
            lo[a], hi[a] = min(lo[a], pos[a]), max(hi[a], pos[a])
        out += struct.pack(">3f", *pos) + v[32:40] + v[20:32] + bytes(8) + PMODEL_TAIL
    return bytes(out), {"vertices": count, "quads": count // 4, "bytes": len(out),
                        "bounds": [[round(x, 3) for x in lo], [round(x, 3) for x in hi]]}
