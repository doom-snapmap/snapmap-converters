# DOOM 2016 collision converter

Generate a native BCM8 collision model from a mesh or from the measurements of a centered Z-axis capsule or sphere.

**Quick command**

```powershell
py collision.py body.json
```

## Setup and example

Install Python 3.12 and NumPy. Save the following as `body.json`.

```json
{"radius": 12, "height": 64}
```

```powershell
py -m pip install "numpy>=1.26"
py collision.py body.json out --name robot/body
```

Use DOOM units, about 52.4934 per meter. Height includes both rounded ends. A height of twice the radius creates a sphere. For a capsule, the cylindrical segment length is height minus twice the radius. Both numbers must be positive. Hull coordinates need to fit the engine's signed 16-bit quantized plane bounds.

The result is `collision/robot/body.bcm`. In an articulated figure, the corresponding custom shape name is `collision/robot/body.lwo`. Set the body's location and rotation in that figure.

The writer mirrors eight convex sections around the origin. It prints the volume and an estimate of the maximum surface error introduced by faceting. Check those values against your expected scale before use.

## Mesh and module collision

```powershell
py -m pip install numpy assimp-py==1.2.0
py collision.py rail.bmodel my-mod
py collision.py room.obj my-mod --z-up --scale 1 --room hall --flight=-256,-256,16,256,256,224
py collision.py --validate my-mod/map-modules/hall
```

For a room named `hall`, `--room hall` takes the mod root as its output folder. The equivalent folder-based command is `py collision.py room.obj my-mod/map-modules --module hall --z-up --scale 1`. The `--module` option adds the stem directly under the supplied folder. Choose one form. The full `module.py` converter already builds the room's collision.

Use `--portals four_way` or repeat `--portal east,0,0` with either form for the same openings as the module and navigation commands. Flat boundary faces are cut at the specified sockets. For deeper frames, model the recess in your source mesh.

Import OBJ, FBX, GLB or glTF in meters, Y-up by default, or an inline BMODEL in game units, Z-up by default. Use `--units game` or `--scale 1` for a game-unit scene. Keep faces pointed toward playable air. Use `--flip` to correct reversed winding.

Single meshes write `collision/<name>.bcm`. Inside `map-modules/hall/` the room command writes `_combo/world.bcm`, `hall_floor_collision.bcm` and a centered `volume_flight_0.bcm` for each repeated `--flight` box, numbered from zero. Coordinates are minimum XYZ followed by maximum XYZ. Register each flight shape at its box center with a flight entity. The module converter does this automatically. The placement floor keeps upward triangles with normal Z at least 0.7, including holes and stacked levels. Repeat `--floor-slot NAME` to include an explicitly marked slope or reversed floor.

Set `--contents`, `--surface-flags` and `--surface-type` globally or pass a JSON file with `--surfaces`. For example, `{"Steel":[1,0,1],"Grate":[24,16640,2]}` uses solid metal and an actor clip. Slots match the exported names. Mask bits `0x9400` are forbidden. Keep surface types within 0 through 41. Recenter the scene if the converter warns of signed-short saturation. Splitting into smaller areas preserves float positions but cannot fix out-of-range bounds. Use `--validate` with one compiled file or a folder.

## Files and troubleshooting

Run from the extracted folder. The first path is the input. The optional second path is the destination folder. It defaults to `out/`. Quote paths containing spaces. Use `--name props/chair` for a nested asset. Use lowercase ASCII letters, digits, underscores and hyphens, with forward slashes between folders. Leave off the extension. By default, spaces and punctuation in the input stem become underscores and letters become lowercase.

Run with `--dry-run` to inspect the output paths and conflicts. Keep a copy of any hand edits before using `--force` to replace the named files. Run `py collision.py help` (or `--help`) in place of the input arguments to print its uses, examples and options.

Use the folder containing `mod.json` as the destination for direct output. To stage in `out/`, copy its contents beside `mod.json`. Press **Refresh** in Mods. See [Mod folder examples](https://github.com/doom-snapmap/snapmap-converters/blob/main/docs/mod-assembly.md) for complete layouts. Keep `.build/` out of uploads. Refresh recreates it.

## Reading the code

Start with `convert()` and follow the calls into the format routines below it. The binary writers come from Doomforge. `write_files()` stages completed bytes beside each destination. Test changes on a copy, then check both the editor and Play. Only share content you have permission to distribute.

Find new versions on [GitHub](https://github.com/doom-snapmap/snapmap-converters) and ask questions on [Discord](https://discord.gg/QEcFfxSF24).
