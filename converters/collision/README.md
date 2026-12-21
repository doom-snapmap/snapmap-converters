# DOOM 2016 capsule collision converter

Generate a native BCM8 collision shape from two measurements. This is a centered Z-axis capsule or a sphere, suitable for a custom collision model.

**Quick command**

```powershell
py collision.py body.json
```

## Setup and example

Install Python 3.12 and NumPy. Save the following as `body.json`.

```json
{"radius": 12, "height": 64}
```

```powershell
py -m pip install "numpy>=1.26"
py collision.py body.json out --name robot/body
```

Use DOOM units, about 52.4934 per meter. Height includes both rounded ends. A height of twice the radius creates a sphere. For a capsule, the cylindrical segment length is height minus twice the radius. Both numbers must be positive. Hull coordinates need to fit the engine's signed 16-bit quantized plane bounds.

The result is `collision/robot/body.bcm`. In an articulated figure, the corresponding custom shape name is `collision/robot/body.lwo`. Set the body's location and rotation in that figure. This file supplies the collision geometry only. It does not derive a hull from an arbitrary mesh.

The writer mirrors eight convex sections around the origin. It prints the volume and an estimate of the maximum surface error introduced by faceting. Check those values against your expected scale before use.

## Files and troubleshooting

Run from the extracted folder. The first path is the input. The optional second path is the destination folder. It defaults to `out/`. Quote paths containing spaces. Use `--name props/chair` for a nested asset. Use lowercase ASCII letters, digits, underscores and hyphens, with forward slashes between folders. Leave off the extension. By default, spaces and punctuation in the input stem become underscores and letters become lowercase.

The script creates directories automatically. It checks all destination names before replacing any files. If you repeat a conversion, choose a fresh folder or add `--force` to replace the named outputs. Keep source and output separate. Check the printed paths and file sizes. Run `py collision.py help` (or `--help`) in place of the input arguments to print its uses, examples and options.

The tool runs locally. It leaves your game and mod descriptor alone. For Snapmap+, merge the indicated output folders into your own mod beside `mod.json` and press **Refresh** in Mods. See [Mod folder examples](https://github.com/doom-snapmap/snapmap-converters/blob/main/docs/mod-assembly.md) for complete layouts. Keep paths intact. A conversion supplies assets. A usable mod still needs its own placement or other references. Keep backups of declarations you edit by hand.

## Reading the code

Start with `convert()` and follow the calls into the format routines below it. The binary writers come from Doomforge. `write_files()` stages completed bytes beside each destination. Test changes on a copy, then check both the editor and Play. Only share content you have permission to distribute.

Find new versions on [GitHub](https://github.com/doom-snapmap/snapmap-converters) and ask questions on [Discord](https://discord.gg/QEcFfxSF24).
