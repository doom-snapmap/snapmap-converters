import wave
import numpy as np
# ---
def configure():
    p = arguments("Encode a signed 16-bit PCM WAV sound effect as Wwise IMA media.",
                  destination="bank staging folder outside the mod")
    return describe(
        p,
        "Uncompressed 16-bit PCM WAV (1, 2, 3, 4 or 6 channels)",
        "<name>.wem for Wwise bank assembly outside your mod",
        "py wem.py roar.wav out --name monster_roar",
    )


def convert(args):
    if np is None:
        raise ValueError("Install NumPy with py -m pip install numpy")
    try:
        with wave.open(str(args.source), "rb") as src:
            channels, width, rate, count, compression, _ = src.getparams()
            if width != 2 or compression != "NONE" or not count or not rate or channels not in CHANNEL_MASKS:
                raise ValueError("Use nonempty 16-bit PCM WAV with 1, 2, 3, 4 or 6 channels")
            raw = src.readframes(count)
    except (wave.Error, EOFError) as exc:
        raise ValueError("Expected an uncompressed 16-bit PCM WAV file") from exc
    if len(raw) != count * channels * 2:
        raise ValueError("WAV sample data is incomplete")
    # WAV stores interleaved little-endian samples. Reshape without swapping left and right.
    pcm = np.frombuffer(raw, dtype="<i2").astype(np.int16, copy=False).reshape(count, channels)
    result = build_wem(pcm, rate)
    info = parse_wem(result)
    # A partial final block still occupies one full 36-byte record per channel.
    blocks = (count + SAMPLES_PER_BLOCK - 1) // SAMPLES_PER_BLOCK
    if len(info["data"]) != blocks * channels * CHANNEL_BLOCK:
        raise ValueError("Unexpected WEM payload size")
    print(f"{rate} Hz, {channels} channels, {count} frames, {blocks * SAMPLES_PER_BLOCK - count} padding frames")
    args.next_step = "Keep loose WEMs with the bank project. For direct playback use the PCM WAV in audio/ or sounds/."
    return {f"{args.name}.wem": result}
