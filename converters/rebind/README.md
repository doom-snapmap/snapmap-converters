# DOOM 2016 static model material inspector and converter

Check which material a cooked static model actually requests. Replace an exact name in a new copy when the embedded name is wrong. Use Python 3.12 with no extra packages.

**Quick command**

```powershell
py rebind.py cabinet.bmodel
```

With no `--replace` the command prints names and writes nothing. If a correct campaign name such as `models/mapobjects/prop/arcademachine` is already present, try that mesh alone in a mod with a valid `mod.json`. Snapmap+ can resolve the stock declaration. Copying it into `materials/` creates a second, private name.

## Replace a confirmed bad name

```powershell
py rebind.py cabinet.bmodel out --replace textures/common/missing_material=models/mapobjects/prop/arcademachine
py rebind.py panel.bmodel .\my-mod --replace "c:/placeholder=materials/props/panel"
```

Only use the second example if inspection actually lists `c:/placeholder` and your mod provides the intended replacement. The destination supplies the permanent ID assigned after Refresh. When staging elsewhere, use `out --mod .\my-mod` instead of the mod folder. The script writes `meshes/panel.bmodel`. Use `model "meshes/panel.bmodel"` in the owning `type prop` file. A stock material uses its engine name without `.decl`.

Repeat `--replace` for different old names. Every exact occurrence in the surface and material range tables is updated. The writer recalculates the changed hash and checks that vertices and indices are unchanged. The output goes to `meshes/<name>.bmodel`. Compare it in the editor and Play before replacing your working copy.

This supports version 0x1B inline 48-byte static surfaces with no patch table. It rejects other layouts. It cannot recover UVs, create images, infer per-face assignments or alter a material override on a placed entity.

## Files and troubleshooting

Run from the extracted folder. The first path is the input. The optional second path is the destination folder. It defaults to `out/`. Quote paths containing spaces. Use `--name props/chair` for a nested asset. Use lowercase ASCII letters, digits, underscores and hyphens, with forward slashes between folders. Leave off the extension. By default, spaces and punctuation in the input stem become underscores and letters become lowercase.

Run with `--dry-run` to inspect the output paths and conflicts. Keep a copy of any hand edits before using `--force` to replace the named files. Run `py rebind.py help` (or `--help`) in place of the input arguments to print its uses, examples and options.

Use the folder containing `mod.json` as the destination for direct output. To stage in `out/`, copy its contents beside `mod.json`. Press **Refresh** in Mods. See [Mod folder examples](https://github.com/doom-snapmap/snapmap-converters/blob/main/docs/mod-assembly.md) for complete layouts. Keep `.build/` out of uploads. Refresh recreates it.

## Reading the code

Start with `convert()` and follow the calls into the format routines below it. The binary writers come from Doomforge. `write_files()` stages completed bytes beside each destination. Test changes on a copy, then check both the editor and Play. Only share content you have permission to distribute.

Find new versions on [GitHub](https://github.com/doom-snapmap/snapmap-converters) and ask questions on [Discord](https://discord.gg/QEcFfxSF24).
