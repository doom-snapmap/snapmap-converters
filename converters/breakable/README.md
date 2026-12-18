# DOOM 2016 breakable model converter

Turn pre-fractured geometry into a discrete animation model and a matching breakable declaration. Each imported mesh object becomes one independently moving piece.

## Blender setup

Install Blender 5.3 with its built-in importers. These commands use Blender's bundled Python and NumPy. No add-on or game process is needed. Extract this ZIP, open PowerShell in the folder containing the script, then set the executable path if Blender is not on PATH.

```powershell
$blender = 'blender.exe'
& $blender --background --factory-startup --disable-autoexec --python-exit-code 1 --python breakable.py -- --help
```

Replace `blender.exe` with your full path when needed. Keep the second `--` before the converter arguments. The converter clears the new background scene before importing. Do not run the script from an open editing session. Keep external buffers and textures beside `.gltf` sources.

Positions are Z-up after import. `--scale` is DOOM units per imported Blender unit. The default assumes meters (52.4934383 units per meter). Use `--scale 1` for geometry already measured in DOOM units. Confirm dimensions after import. For a mod, `--mod` reads the `snapmap-plus.salt` written by Snapmap+ into the destination `mod.json` after Refresh. The script never changes that file.

## Example

```powershell
& $blender --background --factory-startup --disable-autoexec --python-exit-code 1 --python breakable.py -- shards.glb out --name debris/panel --material textures/common/black
```

The outputs are `meshes/debris/panel.dmodel` and `decls/breakable/debris/panel.decl`. Keep both. The declaration uses the engine's logical `meshes/debris/panel.lwo` and numbered piece names. The binary holds the geometry, hulls, piece transforms and materials. Your breakable entity and activation logic still need to refer to the asset.

Export closed parts with volume and one material per object. Names are ordered alphabetically and printed alongside the piece IDs. Up to 255 pieces are accepted. Pieces sharing a material form contiguous draws with a 65,535-vertex limit each. Collision is a convex approximation per object. Split concave parts for a closer fit. Use `--collision-material` with an engine material name to change the default `textures/common/collision/collision_metal`.

## Preparing geometry

Use OBJ, binary FBX, GLB or glTF. Blender triangulates the mesh. The converter bakes world transforms into positions, keeps split normals and the active UV layer, flips texture V, and writes clockwise fronts. Check the pivot in the source file. It becomes the scene origin. Export mesh objects only, apply modifiers first and check that all intended objects are included. Cameras and lights are ignored.

The first UV set you want to use must be active. Missing UVs produce a warning and constant coordinates. Bake procedural materials separately. Each draw supports up to 65,535 vertices after splitting at seams and hard edges. Divide very large surfaces into objects. With negative object scales, verify normals in Blender before export.

## Assigning materials

An imported slot starting with `textures/`, `models/`, `material/`, `materials/`, `colors/` or `mods/` keeps its path. This works offline even when the game is closed. No installation lookup proves the name exists. A plain label such as Paint or a missing slot gets a warning and `colors/white`. A drive path needs an explicit replacement.

Set `--material` to the full DOOM material name without `.decl` to override the default. For individual slots, repeat `--slot "Paint=materials/props/red" --slot "Steel=textures/common/black"`. Use the imported material names exactly. The converter prints the mapping and rejects unknown slots. OBJ coordinates can live in the OBJ while the slot names come from its `usemtl` entries and companion MTL.

A stock path such as `models/mapobjects/prop/arcademachine` is embedded literally. A private `materials/...` path needs `--mod` and becomes `mods/<salt>/...` in the binary. If you move the mesh to a different mod, rebuild it with that mod's descriptor. Place the matching material and images in the mod as well. Avoid filesystem paths like `C:/placeholder`. They do not identify a DOOM material.

## Files and troubleshooting

Run from the extracted folder. The first path is your input and the second is a staging directory. Quote paths containing spaces. Use `--name props/chair` for a nested asset. Use lowercase ASCII letters, digits, underscores and hyphens, with forward slashes between folders. Leave off the extension. The default is the lowercase input stem unless indicated above.

The script creates directories automatically. It checks all destination names before replacing any files. If you repeat a conversion, choose a fresh folder or add `--force` to replace the named outputs. Keep source and output separate. Check the printed paths and file sizes. For options, use `--help` in place of the input arguments.

The tool runs locally. It leaves your game and mod descriptor alone. For Snapmap+, merge the indicated output folders into your own mod beside `mod.json` and press **Refresh** in Mods. Keep paths intact. A conversion supplies assets. A usable mod still needs its own placement or other references. Keep backups of declarations you edit by hand.

## Reading the code

Start with `convert()` and follow the calls into the format routines below it. The binary writers come from Doomforge. `write_files()` stages completed bytes beside each destination. Test changes on a copy, then check both the editor and Play. Only share content you have permission to distribute.

Find new versions on [GitHub](https://github.com/doom-snapmap/snapmap-converters) and ask questions on [Discord](https://discord.gg/QEcFfxSF24).
