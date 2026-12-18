# DOOM 2016 Wwise sound effect converter

Encode a PCM WAV effect as standalone Wwise IMA ADPCM media.

## Setup and example

Use Python 3.12 and NumPy. Export a nonempty, uncompressed, signed 16-bit PCM WAV. Use 48 kHz for a conventional game effect.

```powershell
py -3.12 -m pip install "numpy>=1.26"
py -3.12 wem.py door.wav out --name door_open
```

The output is `out/door_open.wem`. The converter preserves the sample rate and channel order. It accepts 1, 2, 3, 4 or 6 channels. Use a standard WAVE channel order matching the count. Convert float, 24-bit, compressed or unusual channel layouts to PCM16 first.

Each channel is encoded in 36-byte blocks of 64 samples. The predictor supplies the first sample, followed by 63 compressed differences. The final block may add up to 63 frames. The console shows the padding count. This compression is lossy. Loop metadata and cues are not transferred.

Use the WEM as media input for a compatible Wwise bank-building workflow. A loose WEM does not register a sound event or create a bank. For a simple Snapmap+ script sound, you can use its ordinary WAV support directly. Keep WEM files outside the mod until a bank workflow consumes them.

## Files and troubleshooting

Run from the extracted folder. The first path is your input and the second is a staging directory. Quote paths containing spaces. Use `--name props/chair` for a nested asset. Use lowercase ASCII letters, digits, underscores and hyphens, with forward slashes between folders. Leave off the extension. The default is the lowercase input stem unless indicated above.

The script creates directories automatically. It checks all destination names before replacing any files. If you repeat a conversion, choose a fresh folder or add `--force` to replace the named outputs. Keep source and output separate. Check the printed paths and file sizes. For options, use `--help` in place of the input arguments.

The tool runs locally. It leaves your game and mod descriptor alone. For Snapmap+, merge the indicated output folders into your own mod beside `mod.json` and press **Refresh** in Mods. Keep paths intact. A conversion supplies assets. A usable mod still needs its own placement or other references. Keep backups of declarations you edit by hand.

## Reading the code

Start with `convert()` and follow the calls into the format routines below it. The binary writers come from Doomforge. `write_files()` stages completed bytes beside each destination. Test changes on a copy, then check both the editor and Play. Only share content you have permission to distribute.

Find new versions on [GitHub](https://github.com/doom-snapmap/snapmap-converters) and ask questions on [Discord](https://discord.gg/QEcFfxSF24).
