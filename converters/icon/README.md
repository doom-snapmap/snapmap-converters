# DOOM 2016 Toybox icon converter

Create a single-level 256 x 256 BC3 tile and its `guiblend` material from finished art. This performs the offline part of the icon workflow.

**Quick command**

```powershell
py icon.py portrait.png
```

## Setup

Use 64-bit Python 3.12. Open PowerShell in the extracted folder and run

```powershell
py -m pip install "Pillow>=10" "numpy>=1.26"
py icon.py help
```

Use an 8-bit PNG, TGA, BMP, JPEG, WebP or single-frame TIFF. Pillow can also read supported DDS variants, which get decoded and recompressed. For alpha, use straight RGBA. Export HDR or high-bit-depth sources to 8-bit first. The script applies EXIF orientation, preserves the supplied channel values without ICC conversion, and builds mipmaps in stored color space.

A DOOM material refers to `images/name.tga` while the actual cooked file is `images/name.bimage`. Do not rename the output to TGA.

## Examples

```powershell
py icon.py portrait.png out --name robot
py icon.py symbol.png out --name switch --fraction 0.74
py icon.py framed.png out --name hatch --canvas
```

Start with a transparent PNG. The script trims fully transparent margins, scales the visible rectangle to 92% of the canvas along its longest edge and centers it. Small images are enlarged. Use `--fraction` between 0 and 1 to change framing. A white symbol on transparent pixels often benefits from the smaller 0.74 setting. Use `--canvas` for an already framed 256 x 256 tile. It bypasses cropping and resizing. Fully transparent art is rejected.

For the first command copy `images/icons/robot.bimage` and `materials/icons/robot.decl` to your mod. Add `icon "materials/icons/robot"` to the `type prop` or `type enemy` file in `entities/`. Use `toybox yes` on a placeable enemy. Refresh and inspect the tile. If you see a solid square, check the source alpha. The script does not remove a photographed background or capture a game object.

## Files and troubleshooting

Run from the extracted folder. The first path is the input. The optional second path is the destination folder. It defaults to `out/`. Quote paths containing spaces. Use `--name props/chair` for a nested asset. Use lowercase ASCII letters, digits, underscores and hyphens, with forward slashes between folders. Leave off the extension. By default, spaces and punctuation in the input stem become underscores and letters become lowercase.

Run with `--dry-run` to inspect the output paths and conflicts. Keep a copy of any hand edits before using `--force` to replace the named files. Run `py icon.py help` (or `--help`) in place of the input arguments to print its uses, examples and options.

Use the folder containing `mod.json` as the destination for direct output. To stage in `out/`, copy its contents beside `mod.json`. Press **Refresh** in Mods. See [Mod folder examples](https://github.com/doom-snapmap/snapmap-converters/blob/main/docs/mod-assembly.md) for complete layouts. Keep `.build/` out of uploads. Refresh recreates it.

## Reading the code

Start with `convert()` and follow the calls into the format routines below it. The binary writers come from Doomforge. `write_files()` stages completed bytes beside each destination. Test changes on a copy, then check both the editor and Play. Only share content you have permission to distribute.

Find new versions on [GitHub](https://github.com/doom-snapmap/snapmap-converters) and ask questions on [Discord](https://discord.gg/QEcFfxSF24).
