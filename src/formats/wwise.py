STEP_TABLE = (
    7, 8, 9, 10, 11, 12, 13, 14, 16, 17, 19, 21, 23, 25, 28, 31, 34, 37, 41, 45,
    50, 55, 60, 66, 73, 80, 88, 97, 107, 118, 130, 143, 157, 173, 190, 209, 230,
    253, 279, 307, 337, 371, 408, 449, 494, 544, 598, 658, 724, 796, 876, 963,
    1060, 1166, 1282, 1411, 1552, 1707, 1878, 2066, 2272, 2499, 2749, 3024, 3327,
    3660, 4026, 4428, 4871, 5358, 5894, 6484, 7132, 7845, 8630, 9493, 10442,
    11487, 12635, 13899, 15289, 16818, 18500, 20350, 22385, 24623, 27086, 29794,
    32767)
INDEX_TABLE = (-1, -1, -1, -1, 2, 4, 6, 8, -1, -1, -1, -1, 2, 4, 6, 8)
SAMPLES_PER_BLOCK = 64
CHANNEL_BLOCK = 36
CHANNEL_MASKS = {1: 0x4, 2: 0x3, 3: 0x7, 4: 0x33, 6: 0x3F}
_STEP = STEP_TABLE
_INDEX = INDEX_TABLE


# Reseed the predictor at each block boundary to limit error accumulation.
def encode_channel(pcm) -> bytes:
    """Store the first sample literally, then encode 63 differences in each 36-byte block."""
    out = bytearray()
    index = 0
    n = len(pcm)
    step_t = _STEP
    idx_t = _INDEX
    for base in range(0, n, SAMPLES_PER_BLOCK):
        predictor = pcm[base]
        out += struct.pack("<hBB", predictor, index, 0)
        nibs = [0] * SAMPLES_PER_BLOCK
        for k in range(1, SAMPLES_PER_BLOCK):
            s = pcm[base + k] if base + k < n else predictor
            step = step_t[index]
            diff = s - predictor
            neg = diff < 0
            ad = -diff if neg else diff
            m = (8 * ad // step) // 2
            if m > 7:
                m = 7
            best = m
            best_err = abs(ad - (((2 * m + 1) * step) >> 3))
            if m < 7:
                e = abs(ad - (((2 * m + 3) * step) >> 3))
                if e < best_err:
                    best, best_err = m + 1, e
            if m > 0:
                e = abs(ad - (((2 * m - 1) * step) >> 3))
                if e < best_err:
                    best, best_err = m - 1, e
            delta = ((2 * best + 1) * step) >> 3
            nib = best | 8 if neg else best
            predictor = predictor - delta if neg else predictor + delta
            if predictor > 32767:
                predictor = 32767
            elif predictor < -32768:
                predictor = -32768
            index += idx_t[nib]
            if index < 0:
                index = 0
            elif index > 88:
                index = 88
            nibs[k - 1] = nib
        out += bytes(nibs[i] | (nibs[i + 1] << 4) for i in range(0, SAMPLES_PER_BLOCK, 2))
    return bytes(out)


def decode_channel_block(block: bytes) -> list[int]:
    """Header predictor first, then 63 nibbles; delta ``((2m+1)*step) >> 3``."""
    predictor = struct.unpack_from("<h", block, 0)[0]
    index = block[2]
    out = [predictor]
    for k in range(4, CHANNEL_BLOCK):
        byte = block[k]
        for nib in (byte & 0x0F, byte >> 4):
            if len(out) == SAMPLES_PER_BLOCK:
                break
            step = _STEP[index]
            delta = (((nib & 7) * 2 + 1) * step) >> 3
            predictor = predictor - delta if nib & 8 else predictor + delta
            predictor = max(-32768, min(32767, predictor))
            index = max(0, min(88, index + _INDEX[nib]))
            out.append(predictor)
    return out


# Wwise stores one block per channel before advancing to the next interval.
def encode(pcm: "np.ndarray") -> bytes:
    """int16 array shaped (samples, channels) -> Wwise IMA data payload."""
    import numpy as np

    if pcm.ndim != 2 or pcm.dtype != np.int16:
        raise ValueError("pcm must be int16 (samples, channels)")
    channels = pcm.shape[1]
    streams = [encode_channel(pcm[:, c].tolist()) for c in range(channels)]
    blocks = len(streams[0]) // CHANNEL_BLOCK
    out = bytearray()
    for b in range(blocks):
        for c in range(channels):
            out += streams[c][b * CHANNEL_BLOCK:(b + 1) * CHANNEL_BLOCK]
    return bytes(out)


def decode(data: bytes, channels: int, samples: int | None = None) -> "np.ndarray":
    """Wwise IMA data payload -> int16 (samples, channels)."""
    import numpy as np

    align = CHANNEL_BLOCK * channels
    cols = [[] for _ in range(channels)]
    for base in range(0, len(data) - len(data) % align, align):
        for c in range(channels):
            cols[c].extend(decode_channel_block(data[base + c * CHANNEL_BLOCK: base + (c + 1) * CHANNEL_BLOCK]))
    arr = np.array(cols, dtype=np.int16).T.copy()
    return arr[:samples] if samples is not None else arr


def build_wem(pcm: "np.ndarray", sample_rate: int = 48000) -> bytes:
    """int16 (samples, channels) -> a RIFF .wem shaped as DOOM 2016 ships one."""
    channels = pcm.shape[1]
    if channels not in CHANNEL_MASKS:
        raise ValueError(f"unsupported channel count {channels}")
    return wem_container(encode(pcm), channels, sample_rate)


# Wrap the compressed blocks in RIFF and align the first audio byte to 16 bytes.
def wem_container(payload: bytes, channels: int, sample_rate: int) -> bytes:
    """A Wwise IMA data payload in the RIFF container DOOM 2016 ships (24-byte fmt,
    a JUNK pad that 16-aligns the data payload)."""
    if channels not in CHANNEL_MASKS:
        raise ValueError(f"unsupported channel count {channels}")
    align = CHANNEL_BLOCK * channels
    avg = sample_rate * align // SAMPLES_PER_BLOCK
    fmt = struct.pack("<HHIIHHH", 0x0002, channels, sample_rate, avg, align, 4, 6)
    fmt += struct.pack("<HI", 0, CHANNEL_MASKS[channels])
    fixed = 12 + 8 + len(fmt)
    junk_len = 0
    while (fixed + 8 + junk_len + 8) % 16:
        junk_len += 1
    body = (b"WAVE" + b"fmt " + struct.pack("<I", len(fmt)) + fmt
            + b"JUNK" + struct.pack("<I", junk_len) + bytes(junk_len)
            + b"data" + struct.pack("<I", len(payload)) + payload)
    return b"RIFF" + struct.pack("<I", len(body)) + body


def parse_wem(wem: bytes) -> dict:
    """fmt fields and the data payload of a Wwise IMA .wem."""
    if wem[:4] != b"RIFF" or wem[8:12] != b"WAVE":
        raise ValueError("not a RIFF/WAVE wem")
    q = 12
    chunks = {}
    while q + 8 <= len(wem):
        tag = wem[q:q + 4]
        n = struct.unpack_from("<I", wem, q + 4)[0]
        chunks[tag] = wem[q + 8:q + 8 + n]
        q += 8 + n + (n & 1)
    codec, channels, rate, avg, align, bits = struct.unpack_from("<HHIIHH", chunks[b"fmt "], 0)
    return dict(codec=codec, channels=channels, rate=rate, avg=avg, align=align, bits=bits,
                fmt=chunks[b"fmt "], data=chunks.get(b"data", b""))
