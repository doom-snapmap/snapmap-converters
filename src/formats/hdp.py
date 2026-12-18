# Supply the fixed image header fields omitted by the game's HD Photo streams.
class Hdr(ctypes.Structure):
    _fields_ = [("subversion", ctypes.c_int), ("overlap", ctypes.c_int), ("rbswap", ctypes.c_int),
                ("alpha", ctypes.c_int), ("cf", ctypes.c_int), ("bd", ctypes.c_int), ("trimflex", ctypes.c_int)]


DECODE = dict(subversion=0, overlap=1, rbswap=0, alpha=1, cf=7, bd=1, trimflex=0)
BRGB = 1            # byte order R, G, B, A in memory = the engine's output order
SIZE = 128


def decode(stream, hdr=None, w=SIZE, h=SIZE, brgb=BRGB):
    """Reconstruct a four-channel image from one headerless HD Photo plane."""
    p = Hdr(**(hdr or DECODE))
    out = ctypes.create_string_buffer(w * h * 4)
    rc = dll().hdp_decode(bytes(stream), len(stream), ctypes.byref(p), w, h, brgb, out)
    if rc:
        raise ValueError("hdp_decode failed (%d)" % rc)
    return out.raw
