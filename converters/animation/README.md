# DOOM 2016 skeletal animation converter

Bake one armature action from FBX, GLB or glTF into a cooked R1 .bmd6anim. Sampled JSON also works from ordinary Python. This tool writes a clip for the same skeleton. It does no retargeting.

## Blender setup

Install Blender 5.3 with its built-in importers. These commands use Blender's bundled Python and NumPy. No add-on or game process is needed. Extract this ZIP, open PowerShell in the folder containing the script, then set the executable path if Blender is not on PATH.

```powershell
$blender = 'blender.exe'
& $blender --background --factory-startup --disable-autoexec --python-exit-code 1 --python animation.py -- --help
```

Replace `blender.exe` with your full path when needed. Keep the second `--` before the converter arguments. The converter clears the new background scene before importing. Do not run the script from an open editing session. Keep external buffers and textures beside `.gltf` sources.

Positions are Z-up after import. `--scale` is DOOM units per imported Blender unit. The default assumes meters (52.4934383 units per meter). Use `--scale 1` for geometry already measured in DOOM units. Confirm dimensions after import. For a mod, `--mod` reads the `snapmap-plus.salt` written by Snapmap+ into the destination `mod.json` after Refresh. The script never changes that file.

## Bake an action

Use the same file, scale, mod and rig stem as the MD6 model conversion. Suppose the model was exported under `actors/robot`.

```powershell
& $blender --background --factory-startup --disable-autoexec --python-exit-code 1 --python animation.py -- robot.fbx out --mod .\my-mod\mod.json --name robot/idle --rig actors/robot --skeleton out\meshes\actors\robot.bmd6skl
```

1. The converter prints imported action names. It uses the current action by default. To select another one, add `--action "Open"` using the exact imported name. When Blender assigns actions to multiple slots, export a single baked armature action per file for predictable playback.
2. Optional `--start 1 --end 61 --fps 30` chooses inclusive input frames and output samples per second. Default timing uses the action range and the rounded Blender scene frame rate. Endpoint sampling may round the duration to the nearest interval.
3. The output is `animations/robot/idle.bmd6anim`. `--rig` names the target skeleton without the `meshes/` prefix or extension. It defaults to the input stem for scene files. Supplying `--skeleton` verifies names, parents and bind transforms against your cooked target. Omit it only if you know the source rig is the same. Without `--mod` the embedded name starts at `md6/`.
4. In your model's `aliases` section add the following entry, or supply `--clip idle=robot/idle` to the MD6 mesh converter. Use a game-side animation request to play it.

```text
alias {
    name "idle"
    anim "animations/robot/idle.md6anim"
}
```

Use one armature with distinct bone names, a stationary armature object and baked local rotation and translation tracks. Keep the origin orientation fixed. Bake motion into bones. A synthetic motion root is added when the sole root is not named `origin`. Do not use OBJ, shape keys, changing scale, shear, NLA blends or physics caches for this workflow. Convert separate actions independently. No event timing, state machine or gameplay behavior is inferred.

## Sampled JSON without Blender

Use Python 3.12. Save the following as `nod.json` and run `py -3.12 animation.py nod.json out --name gestures/nod`.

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

Run from the extracted folder. The first path is your input and the second is a staging directory. Quote paths containing spaces. Use `--name props/chair` for a nested asset. Use lowercase ASCII letters, digits, underscores and hyphens, with forward slashes between folders. Leave off the extension. The default is the lowercase input stem unless indicated above.

The script creates directories automatically. It checks all destination names before replacing any files. If you repeat a conversion, choose a fresh folder or add `--force` to replace the named outputs. Keep source and output separate. Check the printed paths and file sizes. For options, use `--help` in place of the input arguments.

The tool runs locally. It leaves your game and mod descriptor alone. For Snapmap+, merge the indicated output folders into your own mod beside `mod.json` and press **Refresh** in Mods. Keep paths intact. A conversion supplies assets. A usable mod still needs its own placement or other references. Keep backups of declarations you edit by hand.

## Reading the code

Start with `convert()` and follow the calls into the format routines below it. The binary writers come from Doomforge. `write_files()` stages completed bytes beside each destination. Test changes on a copy, then check both the editor and Play. Only share content you have permission to distribute.

Find new versions on [GitHub](https://github.com/doom-snapmap/snapmap-converters) and ask questions on [Discord](https://discord.gg/QEcFfxSF24).
