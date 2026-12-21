# DOOM 2016 particle mesh converter

Convert a small mesh into a native static particle model. Supply the appearance and movement separately through a mesh particle stage.

**Quick command**

```powershell
py particle.py shard.obj
```

## Setup

Use 64-bit Python 3.12. In PowerShell, install the reader once and run the command above in the extracted folder.

```powershell
py -m pip install numpy assimp-py==1.2.0
```

Start with an exported file. The reader works directly from disk without a 3D editor. Keep the external `.bin` buffers beside a `.gltf` file. Use GLB to keep the mesh and tracks in one file. If you have several Python versions, use `py -3.12` in place of `py` throughout.

The output is Z-up. The default scale is 52.4934383 DOOM units per meter. Confirm scale and orientation with a model of known size.

## Example

```powershell
py particle.py shard.obj out --name fx/shard
```

Copy `meshes/fx/shard.pmodel` to your mod. Use it in a particle mesh slot. The particle material belongs to the stage. Keep the imported geometry under one material.

A particle quad stores four corners. Adjacent triangles with a matching shared edge can share a quad. A lone triangle repeats one vertex. This tool uses Doomforge's stock-size budget of 34 quads or 136 output vertices. If it reports excess geometry, use a simpler LOD. It never decimates your mesh silently.

## Preparing geometry

Use OBJ, binary FBX, GLB or glTF. The reader triangulates faces, applies world transforms, keeps split normals and the first UV set, flips texture V and writes clockwise fronts. Use Y-up exports. Snapmap+ GLB exports use meters, while Snapmap+ OBJ (and older game-unit GLB) exports keep game units automatically. After re-exporting a game-unit model from a 3D editor, pass `--scale 1`. Check the pivot in the source file. It becomes the scene origin. Export mesh objects only, apply modifiers first and check that all intended objects are included. Cameras and lights are ignored.

Put the UVs you need in the first set. Missing UVs produce a warning and constant coordinates. Bake procedural materials separately. Each draw supports up to 65,535 vertices after splitting at seams and hard edges. Divide very large surfaces into objects. With negative object scales, verify normals in your modeling software before export.

## Files and troubleshooting

Run from the extracted folder. The first path is the input. The optional second path is the destination folder. It defaults to `out/`. Quote paths containing spaces. Use `--name props/chair` for a nested asset. Use lowercase ASCII letters, digits, underscores and hyphens, with forward slashes between folders. Leave off the extension. By default, spaces and punctuation in the input stem become underscores and letters become lowercase.

The script creates directories automatically. It checks all destination names before replacing any files. If you repeat a conversion, choose a fresh folder or add `--force` to replace the named outputs. Keep source and output separate. Check the printed paths and file sizes. Run `py particle.py help` (or `--help`) in place of the input arguments to print its uses, examples and options.

The tool runs locally. It leaves your game and mod descriptor alone. For Snapmap+, merge the indicated output folders into your own mod beside `mod.json` and press **Refresh** in Mods. See [Mod folder examples](https://github.com/doom-snapmap/snapmap-converters/blob/main/docs/mod-assembly.md) for complete layouts. Keep paths intact. A conversion supplies assets. A usable mod still needs its own placement or other references. Keep backups of declarations you edit by hand.

## Reading the code

Start with `convert()` and follow the calls into the format routines below it. The binary writers come from Doomforge. `write_files()` stages completed bytes beside each destination. Test changes on a copy, then check both the editor and Play. Only share content you have permission to distribute.

Find new versions on [GitHub](https://github.com/doom-snapmap/snapmap-converters) and ask questions on [Discord](https://discord.gg/QEcFfxSF24).
