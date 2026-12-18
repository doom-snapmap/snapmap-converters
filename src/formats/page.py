HEADER = 16
FLAG_COVER_BITS = 0x08
FLAG_P3_LZ4 = 0x04
ABSENT_P0, ABSENT_P1, ABSENT_P2 = 0x01, 0x02, 0x04
ABSENT_EXTRA, ABSENT_COVER_CONST, ABSENT_P3, LIGHTMAP = 0x10, 0x20, 0x40, 0x80
STOCK_ABSENT = ABSENT_COVER_CONST | ABSENT_P3     # 0x60: 99 percent of stock pages
MAX_STREAM = 0xFFFF


def parse_page(page):
    """-> dict with q, flags, lengths, absent, cover byte, and the stream slices."""
    if len(page) < HEADER:
        raise ValueError("page shorter than its header")
    q = tuple(page[0:3])
    flags = page[3]
    l0, l1, l2, l3, lx = struct.unpack(">5H", page[4:14])
    absent, cover = page[14], page[15]
    pos = HEADER
    streams = {}
    for name, n in (("p0", l0), ("p1", l1), ("p2", l2), ("extra", lx), ("p3", l3)):
        streams[name] = page[pos:pos + n]
        pos += n
    if flags & FLAG_COVER_BITS and not absent & ABSENT_COVER_CONST:
        streams["cover"] = page[pos:pos + 0x800]
        pos += 0x800
    return {"q": q, "flags": flags, "lengths": (l0, l1, l2, l3, lx), "absent": absent,
            "cover_byte": cover, "streams": streams, "size": pos}
