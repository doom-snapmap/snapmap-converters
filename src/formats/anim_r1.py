MAGIC = b"\x26\x02\x41\x4d"
FS_FIELDS = [
    "firstR",
    "firstS",
    "firstT",
    "firstU",
    "rangeR",
    "rangeS",
    "rangeT",
    "rangeU",
    "RBits",
    "SBits",
    "TBits",
    "UBits",
    "nextR",
    "nextS",
    "nextT",
    "nextU",
    "totalSize",
    "frameStart",
    "frameRange",
]
HDR_U16 = [
    "size",
    "flags",
    "numFrames",
    "frameRate",
    "numFrameSets",
    "frameSetTblOffset",
    "frameSetOffsetTblOffset",
    "constROffset",
    "constSOffset",
    "constTOffset",
    "constUOffset",
    "nextSize",
    "jointWeightsOffset",
]


class R:
    """Small endian-aware primitive reader/writer used by the segment codec."""

    def __init__(self, endian):
        self.e = endian

    def u16(self, buffer, offset):
        return struct.unpack_from(self.e + "H", buffer, offset)[0]

    def u32(self, buffer, offset):
        return struct.unpack_from(self.e + "I", buffer, offset)[0]

    def u16a(self, buffer, offset, count):
        if not count:
            return []
        return list(
            struct.unpack_from(
                self.e + "%dH" % count, buffer, offset
            )
        )

    def f32a(self, buffer, offset, count):
        if not count:
            return []
        return list(
            struct.unpack_from(
                self.e + "%df" % count, buffer, offset
            )
        )

    def pk(self, kind, values):
        if kind == "raw":
            return bytes(values)
        code = {"u16": "H", "u32": "I", "f32": "f"}[kind]
        return struct.pack(
            self.e + "%d" % len(values) + code, *values
        )


def parse_container(buffer):
    """Parse a DOOM 2016 big-endian md6anim container."""

    assert buffer[:4] == MAGIC
    offset = 4
    timestamp_anim = struct.unpack_from(">I", buffer, offset)[0]
    offset += 4
    timestamp_skel = struct.unpack_from(">I", buffer, offset)[0]
    offset += 4
    name_length = struct.unpack_from("<I", buffer, offset)[0]
    offset += 4
    skeleton = buffer[offset:offset + name_length]
    offset += name_length
    translation_bounds = struct.unpack_from(
        ">6h", buffer, offset
    )
    offset += 12
    normalized_bounds = struct.unpack_from(
        ">6h", buffer, offset
    )
    offset += 12
    total = struct.unpack_from(">I", buffer, offset)[0]
    offset += 4
    return {
        "ts_anim": timestamp_anim,
        "ts_skel": timestamp_skel,
        "skel": skeleton,
        "tb": translation_bounds,
        "nb": normalized_bounds,
        "total": total,
        "blob": buffer[offset:offset + total],
        "trailing": buffer[offset + total:],
    }


# The outer container pairs the motion block with its target skeleton and two bounds.
def serialize_2016(
    ts_anim,
    ts_skel,
    skel,
    tb,
    nb,
    blob,
    trailing=b"\x00\x00",
):
    output = bytearray(MAGIC)
    output += struct.pack(">I", ts_anim)
    output += struct.pack(">I", ts_skel)
    output += struct.pack("<I", len(skel)) + skel
    output += struct.pack(">6h", *tb)
    output += struct.pack(">6h", *nb)
    output += struct.pack(">I", len(blob)) + blob
    output += trailing
    return bytes(output)
