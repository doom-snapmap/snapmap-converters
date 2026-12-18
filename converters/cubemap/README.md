# DOOM 2016 cubemap converter

Pack six oriented square images into one BC3 cube texture. Optionally create a Snapmap+ sky material.

## Setup

Use 64-bit Python 3.12. Open PowerShell in the extracted folder and run

```powershell
py -3.12 -m pip install "Pillow>=10" "numpy>=1.26"
py -3.12 cubemap.py --help
```

Use an 8-bit PNG, TGA, BMP, JPEG, WebP or single-frame TIFF. Pillow can also read supported DDS variants, which get decoded and recompressed. For alpha, use straight RGBA. Export HDR or high-bit-depth sources to 8-bit first. The script applies EXIF orientation, preserves the supplied channel values without ICC conversion, and builds mipmaps in stored color space.

A DOOM material refers to `images/name.tga` while the actual cooked file is `images/name.bimage`. Do not rename the output to TGA.

## Prepare the faces

Create a directory named `sky`. Place exactly one file for each stem in it. Use `px.png`, `nx.png`, `py.png`, `ny.png`, `pz.png` and `nz.png` for positive X, negative X, positive Y, negative Y, positive Z and negative Z. Each face must be the same power-of-two square, at least 4 x 4. Supply faces in native orientation. The tool applies no rotations or panorama projection.

```powershell
py -3.12 cubemap.py sky out --name skies/dusk --sky
```

The result is `images/skies/dusk.bimage`. Each mip contains six face records in the order above, ending at 4 x 4. With `--sky`, copy `materials/skies/dusk.decl` as well. Use `materials/skies/dusk` on a sky opening. Test with labeled faces if the horizon runs backward. Each face is filtered independently, so match the edges before export.

## Files and troubleshooting

Run from the extracted folder. The first path is your input and the second is a staging directory. Quote paths containing spaces. Use `--name props/chair` for a nested asset. Use lowercase ASCII letters, digits, underscores and hyphens, with forward slashes between folders. Leave off the extension. The default is the lowercase input stem unless indicated above.

The script creates directories automatically. It checks all destination names before replacing any files. If you repeat a conversion, choose a fresh folder or add `--force` to replace the named outputs. Keep source and output separate. Check the printed paths and file sizes. For options, use `--help` in place of the input arguments.

The tool runs locally. It leaves your game and mod descriptor alone. For Snapmap+, merge the indicated output folders into your own mod beside `mod.json` and press **Refresh** in Mods. Keep paths intact. A conversion supplies assets. A usable mod still needs its own placement or other references. Keep backups of declarations you edit by hand.

## Reading the code

Start with `convert()` and follow the calls into the format routines below it. The binary writers come from Doomforge. `write_files()` stages completed bytes beside each destination. Test changes on a copy, then check both the editor and Play. Only share content you have permission to distribute.

Find new versions on [GitHub](https://github.com/doom-snapmap/snapmap-converters) and ask questions on [Discord](https://discord.gg/QEcFfxSF24).
