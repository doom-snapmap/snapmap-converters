# DOOM 2016 cubemap converter

Pack six oriented square images into one BC3 cube texture. Optionally create a Snapmap+ sky material.

**Quick command**

```powershell
py cubemap.py sky
```

## Setup

Use 64-bit Python 3.12. Open PowerShell in the extracted folder and run

```powershell
py -m pip install "Pillow>=10" "numpy>=1.26"
py cubemap.py help
```

Use an 8-bit PNG, TGA, BMP, JPEG, WebP or single-frame TIFF. Pillow can also read supported DDS variants, which get decoded and recompressed. For alpha, use straight RGBA. Export HDR or high-bit-depth sources to 8-bit first. The script applies EXIF orientation, preserves the supplied channel values without ICC conversion, and builds mipmaps in stored color space.

A DOOM material refers to `images/name.tga` while the actual cooked file is `images/name.bimage`. Do not rename the output to TGA.

## Prepare the faces

Create a directory named `sky`. Place exactly one file for each stem in it. Use `px.png`, `nx.png`, `py.png`, `ny.png`, `pz.png` and `nz.png` for positive X, negative X, positive Y, negative Y, positive Z and negative Z. Each face must be the same power-of-two square, at least 4 x 4. Supply faces in native orientation. The tool applies no rotations or panorama projection.

```powershell
py cubemap.py sky out --name skies/dusk --sky
```

The result is `images/skies/dusk.bimage`. Each mip contains six face records in the order above, ending at 4 x 4. With `--sky`, copy `materials/skies/dusk.decl` as well. Use `materials/skies/dusk` on a sky opening. Test with labeled faces if the horizon runs backward. Each face is filtered independently, so match the edges before export.

## Files and troubleshooting

Run from the extracted folder. The first path is the input. The optional second path is the destination folder. It defaults to `out/`. Quote paths containing spaces. Use `--name props/chair` for a nested asset. Use lowercase ASCII letters, digits, underscores and hyphens, with forward slashes between folders. Leave off the extension. By default, spaces and punctuation in the input stem become underscores and letters become lowercase.

The script creates directories automatically. It checks all destination names before replacing any files. If you repeat a conversion, choose a fresh folder or add `--force` to replace the named outputs. Keep source and output separate. Check the printed paths and file sizes. Run `py cubemap.py help` (or `--help`) in place of the input arguments to print its uses, examples and options.

The tool runs locally. It leaves your game and mod descriptor alone. For Snapmap+, merge the indicated output folders into your own mod beside `mod.json` and press **Refresh** in Mods. See [Mod folder examples](https://github.com/doom-snapmap/snapmap-converters/blob/main/docs/mod-assembly.md) for complete layouts. Keep paths intact. A conversion supplies assets. A usable mod still needs its own placement or other references. Keep backups of declarations you edit by hand.

## Reading the code

Start with `convert()` and follow the calls into the format routines below it. The binary writers come from Doomforge. `write_files()` stages completed bytes beside each destination. Test changes on a copy, then check both the editor and Play. Only share content you have permission to distribute.

Find new versions on [GitHub](https://github.com/doom-snapmap/snapmap-converters) and ask questions on [Discord](https://discord.gg/QEcFfxSF24).
