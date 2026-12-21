# DOOM 2016 breakable model converter

Turn pre-fractured geometry into a discrete animation model and a matching breakable declaration. Each imported mesh object becomes one independently moving piece.

**Quick command**

```powershell
py breakable.py shards.glb
```

## Setup

Use 64-bit Python 3.12. In PowerShell, install the reader once and run the command above in the extracted folder.

```powershell
py -m pip install numpy assimp-py==1.2.0
```

Start with an exported file. The reader works directly from disk without a 3D editor. Keep the external `.bin` buffers beside a `.gltf` file. Use GLB to keep the mesh and tracks in one file. If you have several Python versions, use `py -3.12` in place of `py` throughout.

The output is Z-up. The default scale is 52.4934383 DOOM units per meter. Confirm scale and orientation with a model of known size. A destination containing `mod.json` supplies its own mod ID. To stage elsewhere, pass `--mod` with your mod folder or descriptor.

## Example

```powershell
py breakable.py shards.glb out --name debris/panel --material textures/common/black
```

The outputs are `meshes/debris/panel.dmodel` and `decls/breakable/debris/panel.decl`. Keep both. The declaration uses the engine's logical `meshes/debris/panel.lwo` and numbered piece names. The binary holds the geometry, hulls, piece transforms and materials. Your breakable entity and activation logic still need to refer to the asset.

Export closed parts with volume and one material per object. Names are ordered alphabetically and printed alongside the piece IDs. Up to 255 pieces are accepted. Pieces sharing a material form contiguous draws with a 65,535-vertex limit each. Collision is a convex approximation per object. Split concave parts for a closer fit. Use `--collision-material` with an engine material name to change the default `textures/common/collision/collision_metal`.

## Preparing geometry

Use OBJ, binary FBX, GLB or glTF. The reader triangulates faces, applies world transforms, keeps split normals and the first UV set, flips texture V and writes clockwise fronts. Use Y-up exports. Snapmap+ GLB exports use meters, while Snapmap+ OBJ (and older game-unit GLB) exports keep game units automatically. After re-exporting a game-unit model from a 3D editor, pass `--scale 1`. Check the pivot in the source file. It becomes the scene origin. Export mesh objects only, apply modifiers first and check that all intended objects are included. Cameras and lights are ignored.

Put the UVs you need in the first set. Missing UVs produce a warning and constant coordinates. Bake procedural materials separately. Each draw supports up to 65,535 vertices after splitting at seams and hard edges. Divide very large surfaces into objects. With negative object scales, verify normals in your modeling software before export.

## Assigning materials

An imported slot starting with `textures/`, `models/`, `material/`, `materials/`, `colors/` or `mods/` keeps its path. This works offline even when the game is closed. No installation lookup proves the name exists. A plain label such as Paint or a missing slot gets a warning and `colors/white`. A drive path needs an explicit replacement.

Set `--material` to the full DOOM material name without `.decl` to override the default. For individual slots, repeat `--slot "Paint=materials/props/red" --slot "Steel=textures/common/black"`. Use the imported material names exactly. The converter prints the mapping and rejects unknown slots. For OBJ, the `usemtl` entries can preserve full engine paths even without an MTL file.

A stock path such as `models/mapobjects/prop/arcademachine` is embedded literally. A private `materials/...` path needs an existing mod destination or `--mod` and becomes `mods/<salt>/...` in the binary. If you move the mesh to a different mod, rebuild it with that mod's descriptor. Place the matching material and images in the mod as well. Avoid filesystem paths like `C:/placeholder`. They do not identify a DOOM material.

## Files and troubleshooting

Run from the extracted folder. The first path is the input. The optional second path is the destination folder. It defaults to `out/`. Quote paths containing spaces. Use `--name props/chair` for a nested asset. Use lowercase ASCII letters, digits, underscores and hyphens, with forward slashes between folders. Leave off the extension. By default, spaces and punctuation in the input stem become underscores and letters become lowercase.

The script creates directories automatically. It checks all destination names before replacing any files. If you repeat a conversion, choose a fresh folder or add `--force` to replace the named outputs. Keep source and output separate. Check the printed paths and file sizes. Run `py breakable.py help` (or `--help`) in place of the input arguments to print its uses, examples and options.

The tool runs locally. It leaves your game and mod descriptor alone. For Snapmap+, merge the indicated output folders into your own mod beside `mod.json` and press **Refresh** in Mods. See [Mod folder examples](https://github.com/doom-snapmap/snapmap-converters/blob/main/docs/mod-assembly.md) for complete layouts. Keep paths intact. A conversion supplies assets. A usable mod still needs its own placement or other references. Keep backups of declarations you edit by hand.

## Reading the code

Start with `convert()` and follow the calls into the format routines below it. The binary writers come from Doomforge. `write_files()` stages completed bytes beside each destination. Test changes on a copy, then check both the editor and Play. Only share content you have permission to distribute.

Find new versions on [GitHub](https://github.com/doom-snapmap/snapmap-converters) and ask questions on [Discord](https://discord.gg/QEcFfxSF24).
