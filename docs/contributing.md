# Contributing to Snapmap Converters

The build combines each command with the shared binary writers adapted from Doomforge. It produces standalone ZIPs so that people can use one converter at a time. If you just want to convert an asset, [pick a converter](../README.md#pick-a-converter) and use its download.

Run the commands below from the repository root with Python 3.12. The packager uses the standard library. You can build the ZIPs without a running game, a private repository or an installed copy of Snapmap+.

## Build a single converter

To try a command without extracting a ZIP, run `py build.py help module` or `py build.py run module room.bmodel --out my-mod`. This assembles and runs the same script in memory.

```powershell
py -3.12 build.py --help
py -3.12 build.py texture
Expand-Archive .\dist\individual\doom2016-texture.zip .\dist\try
py -3.12 -m pip install "numpy>=1.26" "Pillow>=10"
py -3.12 .\dist\try\doom2016-texture\texture.py help
```

This creates `dist/individual/doom2016-texture.zip`. You can also name several converters, for example `py -3.12 build.py bmodel texture`. Use `--out` for another directory. Keep partial builds separate from the full suite so its checksums stay valid. Only `vmtr` and the full suite need the C++ compiler.

## Build the suite

On Windows x64, install Visual Studio 2022 Build Tools with **Desktop development with C++** and a Windows SDK. The native build uses `vswhere` to find the x64 compiler or reuses an x64 Developer PowerShell. It compiles the decoder from the included source in a temporary directory.

```powershell
py -3.12 build.py
py -3.12 -m pip install "numpy>=1.26" "Pillow>=10" assimp-py==1.2.0
py -3.12 tests\verify.py dist
```

The build produces 17 ZIPs, `SHA256SUMS.txt`, an offline README, the mod assembly guide and `doom2016-community-converters.zip` under `dist`. The SHA-256 list covers the individual packages. To check a ZIP, compare `Get-FileHash .\dist\doom2016-texture.zip -Algorithm SHA256` with its entry.

The default test loads all 17 commands from extracted archives, checks the bundle and its examples, loads the native decoder on Windows and exercises 16 converters with synthetic inputs. The room checks in `tests/rooms.py` compare `--room` with existing folder-based commands and the complete module writer. They cover collision, signed sound connections, layered navigation, doorway rotations and ambient samples. The rig checks compare printed joint names, action names, sampled rates and cue ranges with the cooked skeleton and clip. Tests also exercise conflicting identities and `--dry-run` overwrite previews.

## Optional integration checks

Set `$env:DOOM_INSTALL` to your DOOM 2016 installation or its `base` folder to round-trip stock module files in memory from the PC resource indexes. This checks the original binary layouts independently of the stricter rules for new authored files. The suite skips this step when the variable is absent.

The default test creates an OBJ cube and a two-bone animated rig in GLB and glTF using only Python and NumPy. It checks dimensions, winding, material paths, joint order, weights, skeleton compatibility, sampled motion, breakable geometry and particle counts.

For additional checks, point `--vt` at your installed PC game's `virtualtextures` directory.

```powershell
py -3.12 tests\verify.py dist --vt "D:\Games\DOOM\virtualtextures"
```

To repeat the tests with independent exports including FBX, add `--samples path\to\folder`. This replaces the synthetic inputs with `cube.obj`, `cube.mtl`, `arm.fbx`, `arm.gltf`, `arm.bin` and `arm.glb`. Use a one-meter cube with flat faces and a material named Paint. For the rigged versions, give every vertex 25% stand and 75% lever weight, with lever parented to stand. Over 71 frames at 30 fps, move lever along local X by 0, 0.6 and -0.25 meters at frames 1, 36 and 71. Rotate it by the same values in radians around local Z. Bake the motion into each export.

The atlas test reads four installed surfaces at mip 2 by default and checks the dimensions and pixel data. The game installation is read-only. All samples and converted files stay in a temporary directory. The tests do not verify rendering or gameplay.

## Make a change

- Edit `converters/<name>/command.py` for options and conversion logic. Update the adjacent `README.md` for authors.
- Edit `src/` for shared input, output and scene handling. Edit `src/formats/` for the binary layouts and codecs. The `TOOLS` table in `build.py` lists the dependencies in assembly order.
- Keep private naming and mod identity in `src/namespace.py`. Use the target descriptor or `--mod` for binary names and mod-relative paths in declarations. Only the complete module converter creates an ID in a new destination. Keep `zzstock0` reserved for stock assets.
- In commands and helpers, keep imports above `# ---` and Python definitions below it. Format files use the imports provided by the command and helpers. The assembled script contains the complete implementation.
- Keep Python comments and function or class docstrings to one or two lines. The module header can be longer. Explain the reason for an operation when the file layout or math would be hard to infer.
- Put a small synthetic regression case in `tests/verify.py`. Keep game files, personal mods, compiled binaries and downloads out of `main`. Preserve the license in `native/idjxr`.

## Update the downloads

Edit the converter source and its guide on `main`. Keep the converter list and examples in the root `README.md`. The build uses it for the offline README too. Edit [the mod assembly guide](mod-assembly.md) in `docs/` to update the instructions in the bundle.

After a push to `main`, the Windows workflow builds and tests the ZIPs. A separate job updates the `downloads` branch with the tested packages, bundle, checksums and guides. The links in the README always point to that branch. Pull requests only run the build and tests.

If a build fails, the previous downloads stay available. Check the [workflow log](https://github.com/doom-snapmap/snapmap-converters/actions/workflows/ci.yml), fix the source and push the change to `main`. Leave the generated branch to the workflow.
