# DOOM 2016 decal converter

Bake straight-alpha artwork into a projected decal material and its BC7 atlas and image files.

**Quick command**

```powershell
py decal.py mark.png
```

## Setup

Use 64-bit Python 3.12. Open PowerShell in the extracted folder and run

```powershell
py -m pip install "Pillow>=10" "numpy>=1.26"
py decal.py help
```

Use an 8-bit PNG, TGA, BMP, JPEG, WebP or single-frame TIFF. Pillow can also read supported DDS variants, which get decoded and recompressed. For alpha, use straight RGBA. Export HDR or high-bit-depth sources to 8-bit first. The script applies EXIF orientation, preserves the supplied channel values without ICC conversion, and builds mipmaps in stored color space.

A DOOM material refers to `images/name.tga` while the actual cooked file is `images/name.bimage`. Do not rename the output to TGA.

## Examples

```powershell
py decal.py mark.png out --name scratch
py decal.py paint.png out --name stripe --normal paint_n.png --specular paint_s.png
```

The first image supplies color and opacity. Include `--normal` for a tangent-space RGB normal map in engine orientation. Its alpha is replaced by the diffuse opacity. Include `--specular` for a separate specular map. Match every image's dimensions. Both edges must be at least four pixels. The chain stops before either edge would drop below four.

For `scratch`, copy all three paths into your mod.

- `materials/decals/scratch.decl` binds the projection maps.
- `atlases/decals/decals/scratch.bimage` serves the atlas request.
- `images/decals/scratch.bimage` serves the ordinary image dependency.

The repeated `decals` in the atlas path preserves the same logical name under both roots. Extra maps get `_n` and `_s` suffixes. Choose `materials/decals/scratch` as the decal material. Use a decal projector or effect to set position and size. If the whole rectangle shows up, check the diffuse alpha.

## Files and troubleshooting

Run from the extracted folder. The first path is the input. The optional second path is the destination folder. It defaults to `out/`. Quote paths containing spaces. Use `--name props/chair` for a nested asset. Use lowercase ASCII letters, digits, underscores and hyphens, with forward slashes between folders. Leave off the extension. By default, spaces and punctuation in the input stem become underscores and letters become lowercase.

The script creates directories automatically. It checks all destination names before replacing any files. If you repeat a conversion, choose a fresh folder or add `--force` to replace the named outputs. Keep source and output separate. Check the printed paths and file sizes. Run `py decal.py help` (or `--help`) in place of the input arguments to print its uses, examples and options.

The tool runs locally. It leaves your game and mod descriptor alone. For Snapmap+, merge the indicated output folders into your own mod beside `mod.json` and press **Refresh** in Mods. See [Mod folder examples](https://github.com/doom-snapmap/snapmap-converters/blob/main/docs/mod-assembly.md) for complete layouts. Keep paths intact. A conversion supplies assets. A usable mod still needs its own placement or other references. Keep backups of declarations you edit by hand.

## Reading the code

Start with `convert()` and follow the calls into the format routines below it. The binary writers come from Doomforge. `write_files()` stages completed bytes beside each destination. Test changes on a copy, then check both the editor and Play. Only share content you have permission to distribute.

Find new versions on [GitHub](https://github.com/doom-snapmap/snapmap-converters) and ask questions on [Discord](https://discord.gg/QEcFfxSF24).
