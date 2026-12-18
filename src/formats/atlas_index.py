# Index a single atlas square. Each mip cell points to a page ID and then a file range.
class MegaMember:
    def __init__(self, path):
        self.path = path
        self.size = path.stat().st_size
        with path.open("rb") as stream:
            header = stream.read(0x170)
            if struct.unpack_from("<II", header) != (0xa63fbb21, 2):
                raise ValueError("invalid mega2 header: " + path.name)
            table, index_offset = struct.unpack_from("<QQ", header, 0x38)
            pages, cells = struct.unpack_from("<II", header, 0x48)
            if table + pages * 16 > self.size or index_offset + cells * 4 > self.size:
                raise ValueError("mega2 tables out of bounds")
            stream.seek(index_offset)
            index_data = stream.read(cells * 4)
            stream.seek(table)
            self.page_table = stream.read(pages * 16)
        self.index = struct.unpack("<%dI" % cells, index_data)
        self.pages = pages
        self.levels = [struct.unpack_from("<6I", header, 0x50 + 24 * level) for level in range(12)]

    def locate(self, level, x, y):
        lx, ly, width, height, first, count = self.levels[level]
        if not lx <= x < lx + width or not ly <= y < ly + height:
            return None
        cell = first + (y - ly) * width + x - lx
        if cell >= len(self.index):
            return None
        page = self.index[cell]
        if page == 0xffffffff or page >= self.pages:
            return None
        offset, size = struct.unpack_from("<QQ", self.page_table, page * 16)
        if size < 16 or offset + size > self.size:
            return None
        return {"member": self.path.name, "page_id": page, "offset": offset, "bytes": size}
