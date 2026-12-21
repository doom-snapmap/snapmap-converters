# DOOM 2016 texture converter

Cook one 2D image into a BIM v7 texture. This is the general tool for artwork, transparency, masks and individual texture channels.

**Quick command**

```powershell
py texture.py sign.png
```

## Setup

Use 64-bit Python 3.12. Open PowerShell in the extracted folder and run

```powershell
py -m pip install "Pillow>=10" "numpy>=1.26"
py texture.py help
```

Use an 8-bit PNG, TGA, BMP, JPEG, WebP or single-frame TIFF. Pillow can also read supported DDS variants, which get decoded and recompressed. For alpha, use straight RGBA. Export HDR or high-bit-depth sources to 8-bit first. The script applies EXIF orientation, preserves the supplied channel values without ICC conversion, and builds mipmaps in stored color space.

A DOOM material refers to `images/name.tga` while the actual cooked file is `images/name.bimage`. Do not rename the output to TGA.

## Examples

```powershell
py texture.py sign.png out --name props/sign --material
py texture.py brick.jpg out --format bc1
py texture.py panel.tga out --format bc7
py texture.py mask.png out --format rgba8 --single
py texture.py neon.png out --emissive 2.5
```

| Option | When to use it |
|---|---|
| `--format bc1` | Opaque colors, 8 bytes per 4 x 4 block. Transparent input is refused. |
| `--format bc3` | Default. Color with a separate alpha channel, 16 bytes per block. |
| `--format bc7` | Mode 6 color and alpha, 16 bytes per block. |
| `--format rgba8` | Exact source RGBA at the base level, 4 bytes per pixel. Useful for data masks. |
| `--single` | Omit smaller levels. Otherwise each dimension halves down to a minimum of one, stopping when the longest edge fits a block or one RGBA8 pixel. |
| `--material` | Also write a simple unlit `textureonly` material. |
| `--emissive N` | Also write a `basicemissive` material with a positive intensity. Choose one material mode. |

The first command writes `images/props/sign.bimage` and `materials/props/sign.decl`. Refer to the latter as `materials/props/sign` in your mod. The mesh supplies the UVs. Use the separate **material** converter for a complete lit set, including normal packing and specular response. A single BIMAGE provides pixels and cannot repair a missing material name.

## Files and troubleshooting

Run from the extracted folder. The first path is the input. The optional second path is the destination folder. It defaults to `out/`. Quote paths containing spaces. Use `--name props/chair` for a nested asset. Use lowercase ASCII letters, digits, underscores and hyphens, with forward slashes between folders. Leave off the extension. By default, spaces and punctuation in the input stem become underscores and letters become lowercase.

The script creates directories automatically. It checks all destination names before replacing any files. If you repeat a conversion, choose a fresh folder or add `--force` to replace the named outputs. Keep source and output separate. Check the printed paths and file sizes. Run `py texture.py help` (or `--help`) in place of the input arguments to print its uses, examples and options.

The tool runs locally. It leaves your game and mod descriptor alone. For Snapmap+, merge the indicated output folders into your own mod beside `mod.json` and press **Refresh** in Mods. See [Mod folder examples](https://github.com/doom-snapmap/snapmap-converters/blob/main/docs/mod-assembly.md) for complete layouts. Keep paths intact. A conversion supplies assets. A usable mod still needs its own placement or other references. Keep backups of declarations you edit by hand.

## Reading the code

Start with `convert()` and follow the calls into the format routines below it. The binary writers come from Doomforge. `write_files()` stages completed bytes beside each destination. Test changes on a copy, then check both the editor and Play. Only share content you have permission to distribute.

Find new versions on [GitHub](https://github.com/doom-snapmap/snapmap-converters) and ask questions on [Discord](https://discord.gg/QEcFfxSF24).
