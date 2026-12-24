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

The output is Z-up. The default scale is 52.4934383 DOOM units per meter. Confirm scale and orientation with a model of known size. Press **Refresh** in Mods once to assign the mod ID. The converter reads it from the destination or from `--mod` with the target folder or descriptor. Keep the assigned ID in `mod.json` and use ordinary mod-relative paths in your text files.

## Animated model example

Export a single rig and its meshes as `robot.fbx` or `robot.glb`. For this example your mod already has an assigned ID. Run

```powershell
py md6.py robot.fbx .\my-mod --name actors/robot --material materials/robot/body --clip idle=robot/idle
```

The material in this example is an existing skinned material in your mod. Replace it with one appropriate for your model. The command writes

- `meshes/actors/robot.bmd6model` with skin weights, surface materials and a skeleton reference.
- `meshes/actors/robot.bmd6skl` with the hierarchy, local bind transforms, inverse matrices and compatibility word.
- `meshes/actors/robot.md6.decl` with the mesh reference and optional animation aliases.

Each `--clip alias=stem` references a clip you create separately. Repeat for additional actions. Omit it for a bind-pose-only model. To convert the example clip with the separate animation ZIP, adjust the script path and run

```powershell
py animation.py robot.fbx .\my-mod --name robot/idle --rig actors/robot --skeleton .\my-mod\meshes\actors\robot.bmd6skl
```

Refer to `meshes/actors/robot.md6` in its entity. Playing a clip requires an animation request, state or script. Outside Snapmap+, omitting `--mod` uses the logical prefix `md6/`. For Snapmap+, use the mod folder as the destination or pass `--mod` so embedded names resolve.

## Read the rig report

The command prints joint names in cooked order, then lists the exact exported actions with key counts, duration and timing when available. For multiple actions add `--action "Idle"` to the animation command, matching the printed spelling and case. An inferred source key rate describes the exported keys. Use the animation converter's cooked frame count for frame cues.

In `entities/robot.decl`, a `type enemy` with `model "meshes/actors/robot.md6"` and `toybox yes` creates a placeable actor. Use the exact printed joint name for `head_joint`. If the head joint is missing, check your skin and export settings or omit the headshot fields.

For a `type weapon`, set the model inside `viewmodel { ... }`. Reference an idle clip as `clip idle { animation "animations/robot/idle.md6anim" loop yes }` when it matches the hands rig. A separate weapon track goes in `view_animation`. Supply the attachment joints and frame cues in that declaration. Refresh builds the rig without extra lists in `mod.json`.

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

Run with `--dry-run` to inspect the output paths and conflicts. Keep a copy of any hand edits before using `--force` to replace the named files. Run `py md6.py help` (or `--help`) in place of the input arguments to print its uses, examples and options.

Use the folder containing `mod.json` as the destination for direct output. To stage in `out/`, copy its contents beside `mod.json`. Press **Refresh** in Mods. See [Mod folder examples](https://github.com/doom-snapmap/snapmap-converters/blob/main/docs/mod-assembly.md) for complete layouts. Keep `.build/` out of uploads. Refresh recreates it.

## Reading the code

Start with `convert()` and follow the calls into the format routines below it. The binary writers come from Doomforge. `write_files()` stages completed bytes beside each destination. Test changes on a copy, then check both the editor and Play. Only share content you have permission to distribute.

Find new versions on [GitHub](https://github.com/doom-snapmap/snapmap-converters) and ask questions on [Discord](https://discord.gg/QEcFfxSF24).
