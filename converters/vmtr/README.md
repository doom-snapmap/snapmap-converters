# DOOM 2016 virtual material converter

Read one named retail material from your installed PC atlas and bake it as a new, independent lit material. Use this when you deliberately want loose maps for a mod. A model already referencing a stock material by its correct name normally needs no duplicate.

**Quick command**

```powershell
py vmtr.py "D:\Games\DOOM\virtualtextures" models/mapobjects/prop/arcademachine --mip 2
```

## Setup

Use 64-bit Python 3.12 on Windows x64. Keep `native` beside the script. Install dependencies from the extracted folder.

```powershell
py -m pip install "Pillow>=10" "numpy>=1.26"
py vmtr.py help
```

## Examples

Point `$vt` at the `virtualtextures` directory next to the game's `base` directory. Start with mip 2 for a smaller test. The material name follows the input and optional output folders. Copy the complete name from Assets without a file extension.

```powershell
$vt = 'D:\Games\DOOM\virtualtextures'
py vmtr.py $vt out textures/exterior/walls/ind_panels_exterior_wc --name props/panel --mip 2
py vmtr.py $vt out textures/mp/mp_graphite/ca_mp_graphite_hangar_trim_y --name props/trim
py vmtr.py $vt out models/mapobjects/doors/industrial/industrial_airlock_sm_frame_org --name props/airlock
py vmtr.py $vt out models/mapobjects/prop/arcademachine --name props/arcade --surface surftype_plastic
```

Use a different `--name` for each conversion. The default is the last part of the material name, such as `arcademachine`. After the test, omit `--mip` and add `--force` to rebuild at full resolution. Mip 1 halves both edges. Mip 2 quarters them. The chosen level must divide the atlas rectangle into integral texels. Working images are limited to 8192 pixels per edge. Large surfaces can use substantial memory.

## How it recovers the maps

The script looks up the material in the installed `_vmtr*.vmtr` tables. It reads page locations from `_vmtr_sq*.mega2`, decodes three HD Photo planes, removes the duplicated border and assembles the rectangle. It reconstructs normal Z from the two stored components and uses the coverage mask as opacity. It rebuilds lower mips from the selected image.

Only ordinary three-plane surfaces are covered. Reconstruction can differ from the renderer's integer transforms. Unique map `.pages`, lightmaps, packed skin specular, colored emission, animated and layered shader behavior are outside this recipe. Missing cells or unsupported page formats stop conversion. For a missing row, check spelling and the installation path. A local material alias or a loose image has no stock atlas rectangle.

## Output and use

For `--name props/panel` the script writes `materials/props/panel.decl` and four images named `images/props/panel_<role>.bimage`. The role names are `albedo`, `normal`, `specular` and `smoothness`. All four include mipmaps down to 1 x 1. BC3 is the default. Choose `--format rgba8` to avoid additional block compression at about four times the image storage cost.

The declaration uses DOOM's `outsidenonvmtr` program with depth and shadow passes. Diffuse alpha below 0.3 cuts out the surface. The normal sampler reads X from alpha, Y from green and Z from blue. Specular uses RGB. Smoothness uses red. `--surface` defaults to `surftype_metal`. Choose a stock surface type such as `surftype_plastic` for another physical response.

Copy both folders to the target mod. In a mod declaration use `renderModelInfo.customMaterial` with the value `materials/props/panel`. In a cooked mesh use its resolved name. The static model converter accepts `--mod .\my-mod\mod.json --material materials/props/panel` to do this for you. Use **Refresh** and test on a lit static prop with UVs. For a black result, check the light, the reference spelling and the material's image files. This recipe targets ordinary static surfaces. Skin, glass, multilayer, wound and special effect programs have different sampler layouts.

## Native decoder

`native/hdp.dll` is a local x64 build of the supplied HD Photo variant. It reads trusted installed game data. No game executable, game assets, or injection are needed. The decoder's source and license are under `native`. To rebuild it, open an x64 Visual Studio 2022 Developer PowerShell with the C++ tools, close any running copies of this script and run `.\native\build.ps1`. Retain `native/idjxr/LICENSE` with copies. The archive contains the tool only. Do not bundle game assets with it.

## Files and troubleshooting

Run from the extracted folder. The first path is the input. The optional second path is the destination folder. It defaults to `out/`. Quote paths containing spaces. Use `--name props/chair` for a nested asset. Use lowercase ASCII letters, digits, underscores and hyphens, with forward slashes between folders. Leave off the extension. By default, spaces and punctuation in the input stem become underscores and letters become lowercase.

The script creates directories automatically. It checks all destination names before replacing any files. If you repeat a conversion, choose a fresh folder or add `--force` to replace the named outputs. Keep source and output separate. Check the printed paths and file sizes. Run `py vmtr.py help` (or `--help`) in place of the input arguments to print its uses, examples and options.

The tool runs locally. It leaves your game and mod descriptor alone. For Snapmap+, merge the indicated output folders into your own mod beside `mod.json` and press **Refresh** in Mods. See [Mod folder examples](https://github.com/doom-snapmap/snapmap-converters/blob/main/docs/mod-assembly.md) for complete layouts. Keep paths intact. A conversion supplies assets. A usable mod still needs its own placement or other references. Keep backups of declarations you edit by hand.

## Reading the code

Start with `convert()` and follow the calls into the format routines below it. The binary writers come from Doomforge. `write_files()` stages completed bytes beside each destination. Test changes on a copy, then check both the editor and Play. Only share content you have permission to distribute.

Find new versions on [GitHub](https://github.com/doom-snapmap/snapmap-converters) and ask questions on [Discord](https://discord.gg/QEcFfxSF24).
