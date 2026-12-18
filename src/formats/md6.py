MD6MESH_MAGIC = b"\x2b\x02\x4d\x4d"   # on-disk bytes; "MM" v0x022b


class Md6Error(ValueError):
    pass


VERT_SIZE = 0x30


class _Reader:
    def __init__(self, buf: bytes):
        self.b = buf
        self.p = 0

    def raw(self, n: int) -> bytes:
        v = self.b[self.p:self.p + n]
        if len(v) != n:
            raise Md6Error("truncated read: want %d at 0x%x, have %d" % (n, self.p, len(v)))
        self.p += n
        return v

    def u8(self) -> int:
        return self.raw(1)[0]

    def u16be(self) -> int:
        return struct.unpack(">H", self.raw(2))[0]

    def u32be(self) -> int:
        return struct.unpack(">I", self.raw(4))[0]

    def idstr(self) -> bytes:
        ln = struct.unpack("<I", self.raw(4))[0]   # Strings use little-endian lengths.
        if ln > 0x10000:
            raise Md6Error("implausible idStr length %d at 0x%x" % (ln, self.p - 4))
        return self.raw(ln)


def _w_idstr(out: bytearray, s: bytes) -> None:
    out += struct.pack("<I", len(s))
    out += s


@dataclass
class Md6MeshGeom:
    """One mesh entry of a cooked md6mesh (geometry + its per-mesh header fields)."""
    name: bytes
    material: bytes
    flag: int = 1
    num_texcoord_sets: int = 1
    bounds: bytes = b"\x00" * 24          # 6 BE f32 (min,max)
    verts: bytes = b""                    # numVerts * 0x30 idDrawVert
    indices: bytes = b""                  # numTris * 3 BE u16
    joint_offset: int = 0
    num_joints: int = 0
    checksum: int = 0                     # stored-not-validated in retail
    has_morph_normals: int = 0
    morph_wide: int = 0
    morph_data: bytes = b""
    num_blend_shapes: int = 0
    blend_shape_data: bytes = b""

    @property
    def num_verts(self) -> int:
        return len(self.verts) // VERT_SIZE

    @property
    def num_tris(self) -> int:
        return len(self.indices) // 6


@dataclass
class Md6MeshFile:
    """Whole cooked md6mesh file. serialize_mesh(parse_mesh(buf)) == buf on shipped samples."""
    timestamp_model: bytes = b"\x00\x00\x00\x00"
    timestamp_skel: bytes = b"\x00\x00\x00\x00"
    skeleton_name: bytes = b""
    bounds_a: bytes = b"\x00" * 24        # min/max @+0x140/+0x14c (6 BE f32)
    remap_flag: int = 1
    aux_name: bytes = b""
    joint_remap: bytes = b""
    bounds_b: bytes = b"\x00" * 24        # 6 BE f32 (content bounds)
    # Keep original shape records intact when rewriting the mesh.
    mid_block: bytes = b"\x00" * 40
    # This list is a view. Rebuild mid_block to change the stored names.
    mid_shape_names: List[bytes] = field(default_factory=list)
    meshes: List[Md6MeshGeom] = field(default_factory=list)
    material_records: List[tuple] = field(default_factory=list)   # (name, u32, u32, u32)


MID_TRAILER_SIZE = 36


def _read_mid_block(r: "_Reader") -> tuple:
    """Read named shapes and preserve their original bytes and 36-byte trailer."""
    start = r.p
    count = r.u32be()
    if count > 256:
        raise Md6Error("implausible mid-block shape count %d at 0x%x" % (count, start))
    names = [r.idstr() for _ in range(count)]
    r.raw(MID_TRAILER_SIZE)
    return r.b[start:r.p], names


# Read geometry and trailing material ranges in order. The closing magic detects truncation.
def parse_mesh(buf: bytes) -> Md6MeshFile:
    if buf[:4] != MD6MESH_MAGIC:
        raise Md6Error("bad md6mesh magic %r (want %r)" % (buf[:4], MD6MESH_MAGIC))
    r = _Reader(buf)
    r.raw(4)
    f = Md6MeshFile()
    f.timestamp_model = r.raw(4)
    f.timestamp_skel = r.raw(4)
    f.skeleton_name = r.idstr()
    f.bounds_a = r.raw(24)
    f.remap_flag = r.u8()
    f.aux_name = r.idstr()
    n_remap = r.u16be()
    f.joint_remap = r.raw(n_remap)
    f.bounds_b = r.raw(24)
    f.mid_block, f.mid_shape_names = _read_mid_block(r)
    n_meshes = r.u32be()
    for _ in range(n_meshes):
        m = Md6MeshGeom(name=r.idstr(), material=r.idstr())
        m.flag = r.u8()
        m.num_texcoord_sets = r.u32be()
        nv = r.u32be()
        nt = r.u32be()
        m.bounds = r.raw(24)
        m.verts = r.raw(nv * VERT_SIZE)
        m.indices = r.raw(nt * 6)
        m.joint_offset = r.u32be()
        m.num_joints = r.u32be()
        m.checksum = r.u32be()
        m.has_morph_normals = r.u8()
        if m.has_morph_normals:
            m.morph_wide = r.u8()
            m.morph_data = r.raw((8 if m.morph_wide else 4) * nv)
        m.num_blend_shapes = r.u32be()
        if m.num_blend_shapes and not m.has_morph_normals:
            m.blend_shape_data = r.raw(m.num_blend_shapes * nv * 8)
        f.meshes.append(m)
    n_mat = r.u32be()
    for _ in range(n_mat):
        name = r.idstr()
        a, b, c = r.u32be(), r.u32be(), r.u32be()
        f.material_records.append((name, a, b, c))
    footer = r.raw(4)
    if footer != MD6MESH_MAGIC:
        raise Md6Error("missing trailing magic footer (got %r)" % footer)
    if r.p != len(buf):
        raise Md6Error("%d unparsed trailing bytes at 0x%x" % (len(buf) - r.p, r.p))
    return f


# Write one binary with a skeleton path, joint remap, surfaces and material ranges.
def serialize_mesh(f: Md6MeshFile) -> bytes:
    out = bytearray()
    out += MD6MESH_MAGIC
    out += f.timestamp_model
    out += f.timestamp_skel
    _w_idstr(out, f.skeleton_name)
    out += f.bounds_a
    out.append(f.remap_flag)
    _w_idstr(out, f.aux_name)
    out += struct.pack(">H", len(f.joint_remap))
    out += f.joint_remap
    out += f.bounds_b
    out += f.mid_block
    out += struct.pack(">I", len(f.meshes))
    for m in f.meshes:
        _w_idstr(out, m.name)
        _w_idstr(out, m.material)
        out.append(m.flag)
        out += struct.pack(">III", m.num_texcoord_sets, m.num_verts, m.num_tris)
        out += m.bounds
        out += m.verts
        out += m.indices
        out += struct.pack(">III", m.joint_offset, m.num_joints, m.checksum)
        out.append(m.has_morph_normals)
        if m.has_morph_normals:
            out.append(m.morph_wide)
            out += m.morph_data
        out += struct.pack(">I", m.num_blend_shapes)
        if m.num_blend_shapes and not m.has_morph_normals:
            out += m.blend_shape_data
    out += struct.pack(">I", len(f.material_records))
    for name, a, b, c in f.material_records:
        _w_idstr(out, name)
        out += struct.pack(">III", a, b, c)
    out += MD6MESH_MAGIC
    return bytes(out)


def pack_vertex(pos, uv, normal, tangent, tangent_w: int = 0,
                color: bytes = b"\x00\x00\x00\x00", normal_w: int = 0) -> bytes:
    """Store joint indices in colour, weights in normal W and tangent W, and handedness in bit 7."""
    def pb(v):
        return bytes(max(0, min(255, int(round((c + 1.0) * 127.5)))) for c in v)
    return (struct.pack(">3f", *pos) + struct.pack(">2f", *uv)
            + pb(normal) + bytes([normal_w]) + pb(tangent) + bytes([tangent_w])
            + color + b"\x00" * 16)


# Write minimum XYZ followed by maximum XYZ, all as big-endian floats.
def pack_bounds(bmin, bmax) -> bytes:
    return struct.pack(">6f", *bmin, *bmax)
