# DOOM 2016 MD6 mesh and skeleton converter

Cook one rigged character, articulated prop or rigid mesh. The script writes a matched binary mesh, skeleton and text model definition. Use the animation converter to bake the action data.

**Quick command**

```powershell
py md6.py robot.glb
```

## Setup

Use 64-bit Python 3.12. In PowerShell, install the reader once and run the command above in the extracted folder.

```powershell
py -m pip install numpy assimp-py==1.2.0
```

Start with an exported file. The reader works directly from disk without a 3D editor. Keep the external `.bin` buffers beside a `.gltf` file. Use GLB to keep the mesh and tracks in one file. If you have several Python versions, use `py -3.12` in place of `py` throughout.

The output is Z-up. The default scale is 52.4934383 DOOM units per meter. Confirm scale and orientation with a model of known size. A destination containing `mod.json` supplies its own mod ID. To stage elsewhere, pass `--mod` with your mod folder or descriptor.

## Animated model example

Export a single rig and its meshes as `robot.fbx` or `robot.glb`. For this example your mod already has an assigned ID. Run

```powershell
py md6.py robot.fbx out --mod .\my-mod\mod.json --name actors/robot --material materials/robot/body --clip idle=robot/idle
```

The material in this example is an existing skinned material in your mod. Replace it with one appropriate for your model. The command writes

- `meshes/actors/robot.bmd6model` with skin weights, surface materials and a skeleton reference.
- `meshes/actors/robot.bmd6skl` with the hierarchy, local bind transforms, inverse matrices and compatibility word.
- `meshes/actors/robot.md6.decl` with the mesh reference and optional animation aliases.

Each `--clip alias=stem` references a clip you create separately. Repeat for additional actions. Omit it for a bind-pose-only model. To convert the example clip with the separate animation ZIP, adjust the script path and run

```powershell
py animation.py robot.fbx out --mod .\my-mod\mod.json --name robot/idle --rig actors/robot --skeleton out\meshes\actors\robot.bmd6skl
```

Merge both output folders into the mod. Refer to `meshes/actors/robot.md6` in its entity. Playing a clip still requires an animation request, state or script. The converter supplies no AI, events or animation web. Outside Snapmap+, omitting `--mod` uses the logical prefix `md6/`. For Snapmap+, use the mod folder as the destination or pass `--mod` so embedded names resolve.

## Rig rules

Use one skin with a stable bind pose and unique bone names ignoring case. A sole root named `origin` remains joint zero. Otherwise a new identity root is inserted. An unrigged OBJ gets just this one rigid joint. A rig can have up to 248 joints including that root. Skin joints and their intermediate parents form the skeleton. Unused helper bones may be absent. Unbound objects attach to joint zero. Bone-parented attachments follow their parent.

Every vertex on a skinned object needs positive weights. Use up to four bone influences. With `--limit-weights` the strongest four survive and are renormalized. The writer quantizes them to the MD6 vertex layout. Apply nonuniform armature scales and remove shear. Shape keys, cloth, shader graphs and vertex colors are outside this conversion.

## Preparing geometry

Use OBJ, binary FBX, GLB or glTF. The reader triangulates faces, applies world transforms, keeps split normals and the first UV set, flips texture V and writes clockwise fronts. Use Y-up exports. Snapmap+ GLB exports use meters, while Snapmap+ OBJ (and older game-unit GLB) exports keep game units automatically. After re-exporting a game-unit model from a 3D editor, pass `--scale 1`. Check the pivot in the source file. It becomes the scene origin. Export mesh objects only, apply modifiers first and check that all intended objects are included. Cameras and lights are ignored.

Put the UVs you need in the first set. Missing UVs produce a warning and constant coordinates. Bake procedural materials separately. Each draw supports up to 65,535 vertices after splitting at seams and hard edges. Divide very large surfaces into objects. With negative object scales, verify normals in your modeling software before export.

## Assigning materials

An imported slot starting with `textures/`, `models/`, `material/`, `materials/`, `colors/` or `mods/` keeps its path. This works offline even when the game is closed. No installation lookup proves the name exists. A plain label such as Paint or a missing slot gets a warning and `colors/white`. A drive path needs an explicit replacement.

Set `--material` to the full DOOM material name without `.decl` to override the default. For individual slots, repeat `--slot "Paint=materials/props/red" --slot "Steel=textures/common/black"`. Use the imported material names exactly. The converter prints the mapping and rejects unknown slots. For OBJ, the `usemtl` entries can preserve full engine paths even without an MTL file.

A stock path such as `models/mapobjects/prop/arcademachine` is embedded literally. A private `materials/...` path needs an existing mod destination or `--mod` and becomes `mods/<salt>/...` in the binary. If you move the mesh to a different mod, rebuild it with that mod's descriptor. Place the matching material and images in the mod as well. Avoid filesystem paths like `C:/placeholder`. They do not identify a DOOM material.

## Files and troubleshooting

Run from the extracted folder. The first path is the input. The optional second path is the destination folder. It defaults to `out/`. Quote paths containing spaces. Use `--name props/chair` for a nested asset. Use lowercase ASCII letters, digits, underscores and hyphens, with forward slashes between folders. Leave off the extension. By default, spaces and punctuation in the input stem become underscores and letters become lowercase.

The script creates directories automatically. It checks all destination names before replacing any files. If you repeat a conversion, choose a fresh folder or add `--force` to replace the named outputs. Keep source and output separate. Check the printed paths and file sizes. Run `py md6.py help` (or `--help`) in place of the input arguments to print its uses, examples and options.

The tool runs locally. It leaves your game and mod descriptor alone. For Snapmap+, merge the indicated output folders into your own mod beside `mod.json` and press **Refresh** in Mods. See [Mod folder examples](https://github.com/doom-snapmap/snapmap-converters/blob/main/docs/mod-assembly.md) for complete layouts. Keep paths intact. A conversion supplies assets. A usable mod still needs its own placement or other references. Keep backups of declarations you edit by hand.

## Reading the code

Start with `convert()` and follow the calls into the format routines below it. The binary writers come from Doomforge. `write_files()` stages completed bytes beside each destination. Test changes on a copy, then check both the editor and Play. Only share content you have permission to distribute.

Find new versions on [GitHub](https://github.com/doom-snapmap/snapmap-converters) and ask questions on [Discord](https://discord.gg/QEcFfxSF24).
