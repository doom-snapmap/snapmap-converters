# DOOM 2016 skeletal animation converter

Convert one exported skeletal action from FBX, GLB or glTF into a cooked R1 .bmd6anim. Sampled JSON also works from ordinary Python. Use the same rig for the model and the clip. Retarget motion in your authoring software before export.

**Quick command**

```powershell
py animation.py robot.glb
```

## Setup

JSON input only needs Python. For FBX, GLB or glTF use 64-bit Python 3.12. In PowerShell, install the reader once and run the command above in the extracted folder.

```powershell
py -m pip install numpy assimp-py==1.2.0
```

Start with an exported file. The reader works directly from disk without a 3D editor. Keep the external `.bin` buffers beside a `.gltf` file. Use GLB to keep the mesh and tracks in one file. If you have several Python versions, use `py -3.12` in place of `py` throughout.

The output is Z-up. The default scale is 52.4934383 DOOM units per meter. Confirm scale and orientation with a model of known size. Press **Refresh** in Mods once to assign the mod ID. The converter reads it from the destination or from `--mod` with the target folder or descriptor. Keep the assigned ID in `mod.json` and use ordinary mod-relative paths in your text files.

## Convert an action

Use the same file, scale, mod and rig stem as the MD6 model conversion. Suppose the model was exported under `actors/robot`.

```powershell
py animation.py robot.fbx .\my-mod --name robot/idle --rig actors/robot --skeleton .\my-mod\meshes\actors\robot.bmd6skl
```

1. A single exported action is selected automatically. When there are several, the command lists their names. Add `--action "Idle"` using the exact name, including case, spaces and prefixes. Choose a lowercase output stem with `--name` independently.
2. The default output rate is 30 fps. Use `--fps 60` for another rate. Optional `--start 1 --end 61` selects inclusive output samples, counted from 1 at the first time with motion keys. The reader interpolates translations linearly and rotations on the shortest arc. Export baked keys for nonlinear curves.
3. The output is `animations/robot/idle.bmd6anim`. `--rig` names the target skeleton without the `meshes/` prefix or extension. It defaults to the skeleton filename stem when supplied, otherwise the scene filename stem. Set it explicitly for nested paths. Supplying `--skeleton` verifies names, parents and bind transforms against your cooked target. Omit it only if you know the source rig is the same. Outside a mod with no `--mod` argument, the embedded name starts at `md6/`.
4. For an actor that plays a clip by alias, supply `--clip idle=robot/idle` to the MD6 mesh converter. This creates the following entry under `aliases`.

```text
alias {
    name "idle"
    anim "animations/robot/idle.md6anim"
}
```

Use one armature with distinct bone names, a stationary armature object and baked local rotation and translation tracks. Keep the origin orientation fixed. Bake motion into bones. A synthetic motion root is added when the sole root is not named `origin`. Do not use OBJ, shape keys, changing scale, shear, NLA blends or physics caches for this workflow. Convert separate actions independently.

## Read the timing report

For a scene, check the printed joint list, action, number of distinct source key times and duration. The source clock can be 1000 ticks per second for a glTF file. The inferred key rate measures uniform spacing between keys. A sparse export can omit timeline samples and an irregular export has no single rate. Check the original project for its timeline fps. JSON tracks give their frame count and fps directly.

The last timing line shows the actual frame count and rate read back from the cooked clip. For a `type weapon` file, give the matching `viewmodel` clip `animation "animations/robot/idle.md6anim"`. Count cues from 1 in the output. A trim from sample 5 through 15 gives 11 frames, so `at 1` corresponds to the first retained sample. An optional `fps` in the declaration sets playback speed. Changing the converter's `--fps` resamples the scene. For a `type enemy`, copy the exact cooked joint spelling into `head_joint`.

## Sampled JSON with just Python

Use Python 3.12. Save the following as `nod.json` and run `py animation.py nod.json out --name gestures/nod`.

```json
{
  "profile": "mp_male",
  "num_frames": 3,
  "fps": 30,
  "rotations": {
    "head": [[0,0,0,1],[0.087156,0,0,0.996195],[0,0,0,1]]
  }
}
```

Choose `mp_male` or `tp_body` for the included stock player profiles. To target a custom rig, remove `profile` and use `--skeleton path\to\robot.bmd6skl --rig actors/robot --mod .\my-mod\mod.json`. Keys can be known joint names or decimal indices as strings. `rotations` uses normalized XYZW quaternions. `translations` uses XYZ in DOOM units. Each track has one local pose per frame. `const_rotations` and `const_translations` each take a single vector per joint. Values are absolute local transforms. JSON uses its own units and fps. Optional `bounds` holds six signed 16-bit integers, minimum XYZ followed by maximum XYZ. Supply it for nonplayer JSON clips to avoid the default player envelope.

Allow 2 to 4096 frames, 1 to 240 fps and up to 248 joints. Long, dense actions may require splitting to fit the frame-set directory. The writer checks the skeleton reference, compatibility word and boundary samples before saving.

## Files and troubleshooting

Run from the extracted folder. The first path is the input. The optional second path is the destination folder. It defaults to `out/`. Quote paths containing spaces. Use `--name props/chair` for a nested asset. Use lowercase ASCII letters, digits, underscores and hyphens, with forward slashes between folders. Leave off the extension. By default, spaces and punctuation in the input stem become underscores and letters become lowercase.

Run with `--dry-run` to inspect the output paths and conflicts. Keep a copy of any hand edits before using `--force` to replace the named files. Run `py animation.py help` (or `--help`) in place of the input arguments to print its uses, examples and options.

Use the folder containing `mod.json` as the destination for direct output. To stage in `out/`, copy its contents beside `mod.json`. Press **Refresh** in Mods. See [Mod folder examples](https://github.com/doom-snapmap/snapmap-converters/blob/main/docs/mod-assembly.md) for complete layouts. Keep `.build/` out of uploads. Refresh recreates it.

## Reading the code

Start with `convert()` and follow the calls into the format routines below it. The binary writers come from Doomforge. `write_files()` stages completed bytes beside each destination. Test changes on a copy, then check both the editor and Play. Only share content you have permission to distribute.

Find new versions on [GitHub](https://github.com/doom-snapmap/snapmap-converters) and ask questions on [Discord](https://discord.gg/QEcFfxSF24).
