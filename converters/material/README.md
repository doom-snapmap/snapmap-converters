# DOOM 2016 lit texture set converter

Turn base color and optional surface maps into a ready-to-reference material for a static prop. The input is the albedo image. Export or bake procedural textures first.

**Quick command**

```powershell
py material.py panel.png
```

## Setup

Use 64-bit Python 3.12. Open PowerShell in the extracted folder and run

```powershell
py -m pip install "Pillow>=10" "numpy>=1.26"
py material.py help
```

Use an 8-bit PNG, TGA, BMP, JPEG, WebP or single-frame TIFF. Pillow can also read supported DDS variants, which get decoded and recompressed. For alpha, use straight RGBA. Export HDR or high-bit-depth sources to 8-bit first. The script applies EXIF orientation, preserves the supplied channel values without ICC conversion, and builds mipmaps in stored color space.

A DOOM material refers to `images/name.tga` while the actual cooked file is `images/name.bimage`. Do not rename the output to TGA.

## Examples

```powershell
py material.py paint.png out --name props/panel --normal paint_n.png --specular paint_s.png --roughness paint_r.png
py material.py steel.png out --name props/steel --normal steel_n.png --flip-green --orm steel_orm.png
py material.py paint.png out --name props/matte --surface surftype_plastic
```

- Supply a tangent-space RGB normal with `--normal`. This expects Y in the direction of increasing image V. Use `--flip-green` for positive-up normals, including Studio OBJ exports. Missing normals use a flat normal.
- Supply RGB reflectance with `--specular`, or use `--metallic` for a linear metalness mask in red. With neither, specular defaults to black.
- Use `--smoothness` for an already encoded power map in red, or `--roughness` for a linear red channel. Roughness becomes one minus roughness followed by sRGB encoding. The default is zero smoothness.
- `--orm` reads roughness from green and metalness from blue. Red occlusion is unused. It replaces the individual reflection and gloss options.
- Metallic and ORM images must match base color dimensions. Other inputs can have their own resolution. The metalness approximation mixes 4% dielectric reflectance with the base color in linear space and reduces diffuse by the metal fraction. Use explicit specular for closer control.

## Output and use

For `--name props/panel` the script writes `materials/props/panel.decl` and four images named `images/props/panel_<role>.bimage`. The role names are `albedo`, `normal`, `specular` and `smoothness`. All four include mipmaps down to 1 x 1. BC3 is the default. Choose `--format rgba8` to avoid additional block compression at about four times the image storage cost.

The declaration uses DOOM's `outsidenonvmtr` program with depth and shadow passes. Diffuse alpha below 0.3 cuts out the surface. The normal sampler reads X from alpha, Y from green and Z from blue. Specular uses RGB. Smoothness uses red. `--surface` defaults to `surftype_metal`. Choose a stock surface type such as `surftype_plastic` for another physical response.

Keep both folders together. To bind the surface, run `py bmodel.py panel.obj .\my-mod --material materials/props/panel` against the refreshed mod folder. This embeds the correct private name. For a manual override, use `materials/props/panel` in `renderModelInfo.customMaterial`. Use **Refresh** and test on a lit static prop with UVs. For a black result, check the light, the reference spelling and the material's image files. This recipe targets ordinary static surfaces. Skin, glass, multilayer, wound and special effect programs have different sampler layouts.

## Files and troubleshooting

Run from the extracted folder. The first path is the input. The optional second path is the destination folder. It defaults to `out/`. Quote paths containing spaces. Use `--name props/chair` for a nested asset. Use lowercase ASCII letters, digits, underscores and hyphens, with forward slashes between folders. Leave off the extension. By default, spaces and punctuation in the input stem become underscores and letters become lowercase.

Run with `--dry-run` to inspect the output paths and conflicts. Keep a copy of any hand edits before using `--force` to replace the named files. Run `py material.py help` (or `--help`) in place of the input arguments to print its uses, examples and options.

Use the folder containing `mod.json` as the destination for direct output. To stage in `out/`, copy its contents beside `mod.json`. Press **Refresh** in Mods. See [Mod folder examples](https://github.com/doom-snapmap/snapmap-converters/blob/main/docs/mod-assembly.md) for complete layouts. Keep `.build/` out of uploads. Refresh recreates it.

## Reading the code

Start with `convert()` and follow the calls into the format routines below it. The binary writers come from Doomforge. `write_files()` stages completed bytes beside each destination. Test changes on a copy, then check both the editor and Play. Only share content you have permission to distribute.

Find new versions on [GitHub](https://github.com/doom-snapmap/snapmap-converters) and ask questions on [Discord](https://discord.gg/QEcFfxSF24).
