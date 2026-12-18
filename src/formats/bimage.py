BIMAGE_MAGIC = 0x074D4942
TEXTURE_TYPE_CUBIC = 2
CUBE_FACES = ("px", "nx", "py", "ny", "pz", "nz")
FMT_RGBA8 = 3
FMT_ALPHA = 5
FMT_L8A8 = 6
FMT_BC1 = 10
FMT_BC3 = 11
FMT_BC7 = 23
_BLOCK_BYTES = {FMT_BC1: 8, FMT_BC3: 16, FMT_BC7: 16}


class BimageError(ValueError):
    """Malformed or unsupported cooked-image data."""


# A record contains one image level and face. For flat textures the face index is zero.
@dataclass
class BimageMip:
    level: int
    dest_z: int
    width: int
    height: int
    data: bytes


# BIM v7 stores a 42-byte header followed by level records and their compressed pixels.
@dataclass
class Bimage:
    source_file_time: int = 0
    texture_type: int = 0
    width: int = 0
    height: int = 0
    unk14: int = 0
    unk1c: int = 0
    fmt_block: bytes = (
        b"\x0b\x00\x00\x00\x05\x00\x00\x00\x00\x00"
    )
    mips: List[BimageMip] = field(default_factory=list)

    @property
    def fmt(self) -> int:
        return self.fmt_block[0]

    @property
    def tex_filter(self) -> int:
        return self.fmt_block[4]

    @property
    def repeat(self) -> int:
        return self.fmt_block[8]


def parse(buffer: bytes) -> Bimage:
    if len(buffer) < 0x2A:
        raise BimageError("truncated header (%d bytes)" % len(buffer))
    source_file_time, magic = struct.unpack_from(">II", buffer, 0)
    if magic != BIMAGE_MAGIC:
        raise BimageError(
            "bad magic 0x%08x (want 0x%08x)"
            % (magic, BIMAGE_MAGIC)
        )
    (
        texture_type,
        width,
        height,
        unknown_14,
        mip_count,
        unknown_1c,
    ) = struct.unpack_from(">6I", buffer, 8)
    image = Bimage(
        source_file_time=source_file_time,
        texture_type=texture_type,
        width=width,
        height=height,
        unk14=unknown_14,
        unk1c=unknown_1c,
        fmt_block=bytes(buffer[0x20:0x2A]),
    )
    position = 0x2A
    # BIM v7 counts levels, then stores six records per cube level.
    faces = len(CUBE_FACES) if texture_type == TEXTURE_TYPE_CUBIC else 1
    for mip_index in range(mip_count * faces):
        if position + 20 > len(buffer):
            raise BimageError(
                "mip %d record truncated at 0x%x"
                % (mip_index, position)
            )
        level, dest_z, mip_width, mip_height, data_size = (
            struct.unpack_from(">5I", buffer, position)
        )
        position += 20
        data = buffer[position:position + data_size]
        if len(data) != data_size:
            raise BimageError(
                "mip %d data truncated: have %d want %d"
                % (mip_index, len(data), data_size)
            )
        position += data_size
        image.mips.append(
            BimageMip(
                level=level,
                dest_z=dest_z,
                width=mip_width,
                height=mip_height,
                data=data,
            )
        )
    if position != len(buffer):
        raise BimageError(
            "trailing bytes: parsed 0x%x of 0x%x"
            % (position, len(buffer))
        )
    if faces == 6:
        _cube_levels(image)
    return image


# Cube headers count levels. Each level must contain all six faces in axis order.
def _cube_levels(image: Bimage) -> int:
    if not image.mips or len(image.mips) % 6 or image.width != image.height or not image.width:
        raise BimageError("a cubemap needs six square faces per level")
    for i, mip in enumerate(image.mips):
        level, face = divmod(i, 6)
        side = max(1, image.width >> level)
        if (mip.level, mip.dest_z, mip.width, mip.height) != (level, face, side, side):
            raise BimageError(f"invalid cubemap record at level {level}, face {CUBE_FACES[face]}")
        if image.fmt in _BLOCK_BYTES and len(mip.data) != ((side + 3) // 4)**2 * _BLOCK_BYTES[image.fmt]:
            raise BimageError(f"invalid cubemap payload at level {level}, face {CUBE_FACES[face]}")
    return len(image.mips) // 6


def serialize(image: Bimage) -> bytes:
    if len(image.fmt_block) != 10:
        raise BimageError("fmt_block must be 10 bytes")
    output = bytearray()
    output += struct.pack(
        ">II", image.source_file_time, BIMAGE_MAGIC
    )
    output += struct.pack(
        ">6I",
        image.texture_type,
        image.width,
        image.height,
        image.unk14,
        _cube_levels(image) if image.texture_type == TEXTURE_TYPE_CUBIC else len(image.mips),
        image.unk1c,
    )
    output += image.fmt_block
    for mip in image.mips:
        output += struct.pack(
            ">5I",
            mip.level,
            mip.dest_z,
            mip.width,
            mip.height,
            len(mip.data),
        )
        output += mip.data
    return bytes(output)
