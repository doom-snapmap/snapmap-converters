MAGIC4 = bytes.fromhex("1b4c4d42")
DESCRIPTOR = bytes.fromhex("0001801f")
HEADER_FLOATS = (1.0, 1.0, 1.0, 0.0, 0.0, 0.0, 1.0, 1.0, 0.0, 0.0)
FOOTER_MARK = MAGIC4
VERTEX_SIZE = 48
MAX_SURFACE_VERTICES = 65535
EDITOR_HEADER = bytes.fromhex("1b4c4d4250e5bc05")
DEFAULT_VERTEX_TAIL = bytes.fromhex("0000000000000000ffff000000000000")
DEFAULT_VERTEX_COLOR = b"\xc7\xc7\xc7\xff"


class BModelCodecError(ValueError):
    """A BMODEL body is malformed, or emit inputs are invalid."""

    def __init__(self, code: str, message: str) -> None:
        self.code = code
        super().__init__(f"{code}: {message}")


def _fail(code: str, message: str) -> BModelCodecError:
    return BModelCodecError(code, message)


def _beu(data, offset):
    return struct.unpack_from(">I", data, offset)[0]


def _leu(data, offset):
    return struct.unpack_from("<I", data, offset)[0]


# Advance by declared byte counts so material text is never confused with packed geometry.
def _read_surface(data, offset, *, geometry=True, version=0x1b):
    try:
        material_length = _leu(data, offset)
        offset += 4
        if offset + material_length + 16 + 8 + 4 + 40 > len(data):
            raise _fail(
                "bmodel_truncated",
                "surface header does not fit the source body",
            )
        material = data[offset:offset + material_length]
        offset += material_length
        hash_size = 4 if version == 0x1b else 0
        mat_hash = data[offset:offset + hash_size]
        offset += hash_size
        minus1 = data[offset:offset + 4]
        offset += 4
        zeros8 = data[offset:offset + 8]
        offset += 8
        # Stock virtual-texture draws can name a list of patches before the geometry header.
        patches = _beu(zeros8, 4)
        if geometry and patches:
            raise _fail("bmodel_layout_unsupported", "full geometry decoding does not support draw patches")
        for _ in range(patches):
            offset += 4 + _leu(data, offset)
        num_verts = _beu(data, offset)
        num_indices = _beu(data, offset + 4)
        offset += 8
        descriptor = data[offset:offset + 4]
        offset += 4
        header_floats = struct.unpack_from(">10f", data, offset)
        offset += 40
        vertex_start = offset
        vertex_end = vertex_start + num_verts * VERTEX_SIZE
        index_end = vertex_end + num_indices * 2
        if index_end > len(data):
            raise _fail(
                "bmodel_truncated",
                "declared vertex/index/footer regions do not fit the source body",
            )
        if not geometry:
            return dict(material=material, nv=num_verts, ni=num_indices, vertex_start=vertex_start,
                        desc=descriptor, patches=patches), index_end
        verts = [
            data[vertex_start + i * VERTEX_SIZE:
                 vertex_start + (i + 1) * VERTEX_SIZE]
            for i in range(num_verts)
        ]
        indices = list(struct.unpack_from(">%dH" % num_indices, data, vertex_end))
    except struct.error as exc:
        raise _fail("bmodel_truncated", "surface ends mid-field") from exc
    return dict(material=material, matHash=mat_hash, minus1=minus1, zeros8=zeros8,
                nv=num_verts, ni=num_indices, desc=descriptor, hfloats=header_floats,
                verts=verts, indices=indices), index_end


def parse_surfaces(data):
    """Read the inline draw surfaces, model bounds and material ranges of a static model."""
    if not isinstance(data, bytes) or len(data) < 12 or data[:4] != MAGIC4:
        raise _fail("bmodel_magic_invalid", "expected a cooked static model")
    count = _beu(data, 8)
    surfaces = []
    offset = 12
    for _ in range(count):
        surface, offset = _read_surface(data, offset)
        if surface["desc"] != DESCRIPTOR or surface["zeros8"][4:] != bytes(4):
            raise _fail("bmodel_layout_unsupported", "expected inline 48-byte vertices without draw patches")
        if offset + 32 > len(data) or data[offset + 28:offset + 32] != FOOTER_MARK:
            raise _fail("bmodel_footer_invalid", "expected inline surface bounds")
        surface["bmin"] = struct.unpack_from(">3f", data, offset)
        surface["bmax"] = struct.unpack_from(">3f", data, offset + 12)
        surfaces.append(surface)
        offset += 32
    if not surfaces or offset + 4 > len(data):
        raise _fail("bmodel_footer_invalid", "expected material range table")
    # Each range binds a material to an inclusive span of vertex indices on a draw.
    range_count = _beu(data, offset)
    offset += 4
    ranges = []
    for _ in range(range_count):
        if offset + 4 > len(data):
            raise _fail("bmodel_truncated", "missing material range")
        length = _leu(data, offset)
        start = offset + 4
        end = start + length
        if end + 12 > len(data):
            raise _fail("bmodel_truncated", "incomplete material range")
        surface, first, last = struct.unpack_from(">3I", data, end)
        if surface >= count or not first <= last < surfaces[surface]["nv"]:
            raise _fail("bmodel_range_invalid", "material range lies outside its surface")
        ranges.append((data[start:end], surface, first, last))
        offset = end + 12
    if offset != len(data):
        raise _fail("bmodel_footer_invalid", "unexpected bytes after material ranges")
    return dict(magic8=data[:8], surfaces=surfaces, ranges=ranges)


# Each draw has a material, a vertex buffer, local triangle indices and its own bounds.
@dataclass
class DrawSurface:
    material: bytes
    vertices: list[bytes]
    indices: list[int]
    bmin: tuple
    bmax: tuple
    material_hash: bytes | None = None


def emit_surfaces(magic8, surfaces):
    """Write a model with one material range per independently indexed surface."""
    if type(magic8) is not bytes or len(magic8) != 8 or magic8[:4] != MAGIC4:
        raise _fail(
            "bmodel_magic_invalid",
            "magic8 must be 8 bytes beginning with %s" % MAGIC4.hex(),
        )
    if not surfaces:
        raise _fail("bmodel_geometry_empty", "at least one draw surface is required")
    out = bytearray(magic8)
    out += struct.pack(">I", len(surfaces))
    for surface in surfaces:
        _write_surface(out, surface)
        out += struct.pack(">6f", *surface.bmin, *surface.bmax) + bytes(4) + FOOTER_MARK
    out += struct.pack(">I", len(surfaces))
    for index, surface in enumerate(surfaces):
        out += struct.pack("<I", len(surface.material)) + surface.material
        out += struct.pack(">3I", index, 0, len(surface.vertices) - 1)
    return bytes(out)


# Check index ranges before packing the independent draw into the output stream.
def _write_surface(out, surface):
    material, verts, indices, mat_hash = surface.material, surface.vertices, surface.indices, surface.material_hash
    if type(material) is not bytes or not material:
        raise _fail(
            "bmodel_material_invalid",
            "material must be nonempty exact bytes",
        )
    if not verts:
        raise _fail("bmodel_geometry_empty", "at least one vertex is required")
    if mat_hash is None:
        mat_hash = struct.pack(">I", binascii.crc32(material) & 0xffffffff)
    if type(mat_hash) is not bytes or len(mat_hash) != 4:
        raise _fail("bmodel_mat_hash_invalid", "mat_hash must be exactly 4 bytes")
    num_verts, num_indices = len(verts), len(indices)
    if num_verts > MAX_SURFACE_VERTICES:
        raise _fail("bmodel_vertex_count_invalid", f"each draw supports at most {MAX_SURFACE_VERTICES} vertices")
    out += struct.pack("<I", len(material)) + material
    out += mat_hash
    out += b"\xff\xff\xff\xff"
    out += b"\x00" * 8
    out += struct.pack(">I", num_verts) + struct.pack(">I", num_indices)
    out += DESCRIPTOR
    out += struct.pack(">10f", *HEADER_FLOATS)
    for vertex in verts:
        if type(vertex) is not bytes or len(vertex) != VERTEX_SIZE:
            raise _fail(
                "bmodel_vertex_invalid",
                "every vertex must be exactly %d bytes" % VERTEX_SIZE,
            )
        out += vertex
    for index in indices:
        if type(index) is not int or not 0 <= index < num_verts:
            raise _fail(
                "bmodel_index_invalid",
                "an index must address a vertex in this surface",
            )
    out += struct.pack(">%dH" % num_indices, *indices)


def make_vertex(pos, uv, normal_u8, tangent_u8,
                color=DEFAULT_VERTEX_COLOR, tail=DEFAULT_VERTEX_TAIL):
    """Pack position, UV, basis, colour and padding into a 48-byte vertex."""
    vertex = bytearray()
    vertex += struct.pack(">3f", *pos)
    vertex += struct.pack(">2f", *uv)
    vertex += bytes(normal_u8[:4])
    vertex += bytes(tangent_u8[:4])
    vertex += color
    vertex += tail
    if len(vertex) != VERTEX_SIZE:
        raise _fail(
            "bmodel_vertex_invalid",
            "vertex fields did not pack to %d bytes" % VERTEX_SIZE,
        )
    return bytes(vertex)
