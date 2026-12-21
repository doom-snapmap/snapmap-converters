# DOOM 2016 Wwise sound effect converter

Encode a PCM WAV effect as standalone Wwise IMA ADPCM media.

**Quick command**

```powershell
py wem.py door.wav
```

## Setup and example

Use Python 3.12 and NumPy. Export a nonempty, uncompressed, signed 16-bit PCM WAV. Use 48 kHz for a conventional game effect.

```powershell
py -m pip install "numpy>=1.26"
py wem.py door.wav out --name door_open
```

The output is `out/door_open.wem`. The converter preserves the sample rate and channel order. It accepts 1, 2, 3, 4 or 6 channels. Use a standard WAVE channel order matching the count. Convert float, 24-bit, compressed or unusual channel layouts to PCM16 first.

Each channel is encoded in 36-byte blocks of 64 samples. The predictor supplies the first sample, followed by 63 compressed differences. The final block may add up to 63 frames. The console shows the padding count. This compression is lossy. Loop metadata and cues are not transferred.

Use the WEM as media input for a compatible Wwise bank-building workflow. A loose WEM does not register a sound event or create a bank. For a simple Snapmap+ script sound, you can use its ordinary WAV support directly. Keep WEM files outside the mod until a bank workflow consumes them.

## Files and troubleshooting

Run from the extracted folder. The first path is the input. The optional second path is the destination folder. It defaults to `out/`. Quote paths containing spaces. Use `--name props/chair` for a nested asset. Use lowercase ASCII letters, digits, underscores and hyphens, with forward slashes between folders. Leave off the extension. By default, spaces and punctuation in the input stem become underscores and letters become lowercase.

The script creates directories automatically. It checks all destination names before replacing any files. If you repeat a conversion, choose a fresh folder or add `--force` to replace the named outputs. Keep source and output separate. Check the printed paths and file sizes. Run `py wem.py help` (or `--help`) in place of the input arguments to print its uses, examples and options.

Keep the converted WEM with your sound bank project. The [mod folder guide](https://github.com/doom-snapmap/snapmap-converters/blob/main/docs/mod-assembly.md) covers the files Snapmap+ accepts.

## Reading the code

Start with `convert()` and follow the calls into the format routines below it. The binary writers come from Doomforge. `write_files()` stages completed bytes beside each destination. Test changes on a copy, then check both the editor and Play. Only share content you have permission to distribute.

Find new versions on [GitHub](https://github.com/doom-snapmap/snapmap-converters) and ask questions on [Discord](https://discord.gg/QEcFfxSF24).
