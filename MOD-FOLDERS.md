# Assemble a Snapmap+ mod

Start with finished assets exported from the software you use. Keep your source files, converter scripts and ZIPs in a separate working folder. The examples below use PowerShell with the extracted scripts and your input files in that working folder.

## 1. Start with a mod folder

The examples use `your-mod` as the folder name. Replace it with your own mod's folder name throughout. If you already have a mod, keep its original `mod.json` and go straight to the PowerShell command below.

For a new mod, open `%LOCALAPPDATA%\snapmap-plus\mods` in File Explorer. Create your mod folder and save a plain UTF-8 file called `mod.json` inside it. Check the file extension if Windows hides it.

```json
{
  "name": "Your Mod",
  "description": "Props for my map",
  "author": "Your name"
}
```

In Snapmap+, open **Mods** and press **Refresh** once. Snapmap+ adds a permanent ID in `snapmap-plus.salt`. Leave it in place. The converters read that ID when they need to write a reference inside a binary file. They do not create the mod, change its descriptor or place entities.

Set the destination once in PowerShell. Use the folder name on disk, which can differ from the display name in `mod.json`.

```powershell
$mod = "$env:LOCALAPPDATA\snapmap-plus\mods\your-mod"
```

## 2. Choose the files your prop needs

### A prop that reuses a game material

If the OBJ's `usemtl` already gives the stock material name, run the first command. The second command lists the names stored in the result.

```powershell
py bmodel.py cabinet.obj $mod
py rebind.py "$mod\meshes\cabinet.bmodel"
```

If you need to assign a stock material explicitly, use this command instead of the first one.

```powershell
py bmodel.py cabinet.obj $mod --material models/mapobjects/prop/arcademachine
```

```text
your-mod/
  mod.json
  meshes/
    cabinet.bmodel
```

Snapmap+ can request that stock material by name. Your mesh must have usable UVs. A map-specific atlas, lightmap or custom shader can need extra work. Rebinding a name cannot reconstruct missing UVs. For an OBJ already measured in game units, use `--scale 1` if the original Snapmap+ export header is gone.

### A prop with your own unlit image

Use a UV-mapped `panel.obj` and your `panel.png`. Each command writes just its own output files.

```powershell
py texture.py panel.png $mod --material
py bmodel.py panel.obj $mod --material materials/panel
```

```text
your-mod/
  mod.json
  images/
    panel.bimage
  materials/
    panel.decl
  meshes/
    panel.bmodel
```

The texture command writes the image and an unlit material. The model command embeds a reference to that material. Use `materials/panel` without an extension. The declaration may say `images/panel.tga` even though the file is `images/panel.bimage`. Keep the cooked filename.

For a lit static prop, use `py material.py panel.png $mod --normal panel_n.png` in place of the texture command. For separate mesh slots use `--slot "Screen=materials/panel" --slot "Frame=colors/white"` in place of the model's `--material` argument.

### A rig and one animation

Use a finished, weighted `robot.glb` with one baked skeletal action and suitable material paths already assigned. Use the same export and scale for both commands.

```powershell
py md6.py robot.glb $mod --clip idle=idle
py animation.py robot.glb $mod --name idle --skeleton "$mod\meshes\robot.bmd6skl"
```

```text
your-mod/
  mod.json
  meshes/
    robot.bmd6model
    robot.bmd6skl
    robot.md6.decl
  animations/
    idle.bmd6anim
```

The model definition maps `idle` to the clip. Use `meshes/robot.md6` in a mod entity. Your entity or script still has to play the animation. A skinned mesh needs a suitable skinned material. The lit static converter targets rigid props.

## 3. Refresh and place

1. After writing or copying the outputs, press **Refresh** in **Mods**. Resolve any reported missing names.
2. For a static prop, open the mod's **Files**, select the mesh and copy **Model name** into the model field of a placed prop. In an entity declaration, use the relative path such as `meshes/panel.bmodel` in `renderModelInfo.model`.
3. Check scale, orientation, UVs and materials in Object Mode and Play. Creating a new Toybox entry is a separate authoring step.

## Other outputs

| Tool | What goes into the mod |
|---|---|
| Breakable | Keep both `meshes/*.dmodel` and `decls/breakable/*.decl`. |
| Particle mesh | Use `meshes/*.pmodel` from a mesh particle stage. The stage supplies the material. |
| Collision | Use the `collision/*.bcm` hull from an articulated figure. |
| Cubemap, icon, material, virtual material | Keep the generated `images/` and any `materials/` paths together. |
| Decal | Keep `atlases/decals/`, `images/` and `materials/` together. |
| WEM | Keep loose WEM files outside the mod. They are input to a bank workflow. Snapmap+ also supports plain WAV effects. |

## Staging, updates and sharing

Omit the destination to write into `out/`. For embedded mod-local names, pass `--mod $mod` even when staging. Merge the contents of `out/` into your mod so `meshes/` sits beside `mod.json`. An extra `out/` level breaks the paths.

Keep the same ID for updates. If you move a model to another mod with a different ID, reconvert assets with embedded references against the new destination. A pre-existing output is protected unless you supply `--force`.

When sharing, keep `mod.json` and the required asset folders together. Leave out `.build/`, source artwork, converter scripts, downloads and copied retail content. For more examples see [Snapmap+ mod authoring](https://github.com/doom-snapmap/snapmap-plus/blob/main/docs/authoring.md).
