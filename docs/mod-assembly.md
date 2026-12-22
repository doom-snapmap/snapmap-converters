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

In Snapmap+, open **Mods** and press **Refresh** once. Snapmap+ adds a permanent ID in `snapmap-plus.salt`. Leave it in place. The converters read that ID when they need to write a reference inside a binary file. The module converter can also start a new folder with its own descriptor and permanent ID. It keeps existing descriptors intact.

Set the destination once in PowerShell. Use the folder name on disk, which can differ from the display name in `mod.json`.

```powershell
$mod = "$env:LOCALAPPDATA\snapmap-plus\mods\your-mod"
```

## 2. Convert your assets

### A room for Blueprint mode

Export a room with an upward floor and inward walls. For Z-up geometry in game units, run

```powershell
py module.py hall.obj --z-up --units game --title "Main Hall" --portals none --out $mod
py module.py --validate $mod --name hall
```

For a connected room use `--portals four_way` on a room with flat approaches and room for a centered 512 by 256 frame on each wall. For a single east opening use `--portal east,0,0`. The offsets and sill heights are in module coordinates. Use `--zones air.json` to describe occupied sound boxes in a nonconvex room. Use `--sky sky_faces` with six named cube faces to replace a horizontal roof.

```text
your-mod/
  mod.json
  decls/snapmoduleinfo/hall.decl
  map-modules/
    hall.decl
    palettes/mega_blessed/hall.bmodel
    hall/
      _combo/_world.bmodel
      _combo/world.bcm
      hall_floor_collision.bcm
      hall_walls_floor.bmodel
      hall_single_surface_walls.bmodel
      hall_wall_0.bmodel ... one per declared wall
      hall.sbsp
      hall.baas_monster48
      hall.baas_monster96
      hall.baas_monster128
      hall.ambientsh
```

Keep the entire tree and its descriptor together. Supply any custom materials the model references. Press **Refresh** in Mods, then place the module from Blueprint. A room with no sockets needs free placement. Set a player start on a supported floor and check the resulting map in Play. The offline checks cannot audition sound, verify stock material availability or test engine routing.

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

## 3. Add a prop to the Toybox

This example continues **A prop with your own unlit image** from step 2. Start with `meshes/panel.bmodel`, `materials/panel.decl` and `images/panel.bimage` in your mod. To follow along with the stock-material cabinet instead, change the model path in the entity to `meshes/cabinet.bmodel`. You can keep the tile ID and change the display text.

The Toybox tile points to an entity. The entity points to the mesh. The tile also has its own icon material and three text keys for the tab, name and description.

### Create the icon

Put a finished `panel_icon.png` in your working folder. From the same PowerShell session as step 2, run

```powershell
py icon.py panel_icon.png $mod --name panel
```

This writes `images/icons/panel.bimage` and `materials/icons/panel.decl`. The tile uses `materials/icons/panel`. The model still uses `materials/panel` for its surface.

### Create `entities/panel.decl`

Create the `entities` and `editor` folders beside `mod.json`. Save this text as `entities/panel.decl`. This file uses DOOM declaration syntax, including the semicolons.

```text
{
    class = "idProp_Coop";
    edit = {
        renderModelInfo = {
            model = "meshes/panel.bmodel";
        }
        clipModelInfo = {
            type = "CLIPMODEL_AUTO";
        }
    }
}
```

Use the path relative to your mod folder, including `.bmodel`. Snapmap+ supplies the mod ID during the build. This example requests automatic collision. Check that its shape fits your prop in Play.

### Create `editor/toybox.json`

This creates a tab and one tile. If you have existing `tabs` or `tiles` objects, merge the entries into them. Define each ID once.

```json
{
  "tabs": {
    "panel_props": { "title": "panel_tab" }
  },
  "tiles": {
    "wall_panel": {
      "entity": "entities/panel",
      "base": "prop/prop_base",
      "title": "panel_name",
      "description": "panel_description",
      "icon": "materials/icons/panel",
      "tab": "panel_props"
    }
  }
}
```

`wall_panel` is the tile ID. Keep that ID stable when renaming the visible tile. `base` inherits the stock prop's editor behavior. The `entity` and `icon` fields omit `.decl`. The `tab` field matches the ID under `tabs`.

### Create `editor/strings.json`

Put the visible text in this file. The keys must match the tab's `title` and the tile's `title` and `description` in `toybox.json`.

```json
{
  "panel_tab": "My Props",
  "panel_name": "Wall Panel",
  "panel_description": "A decorative panel for a wall."
}
```

If you already have an `editor/strings.json`, add the keys to the existing object. If your `mod.json` has a top-level `strings` object, move its entries into `editor/strings.json` and remove that object from `mod.json` before using the `editor/` folder. Preserve the mod ID. Older `editor/strings/en.json` files can supply missing keys, but `editor/strings.json` takes precedence.

### Check the finished folder

```text
your-mod/
  mod.json
  editor/
    toybox.json
    strings.json
  entities/
    panel.decl
  meshes/
    panel.bmodel
  materials/
    panel.decl
    icons/
      panel.decl
  images/
    panel.bimage
    icons/
      panel.bimage
```

## 4. Refresh and place

1. In **Mods**, press **Refresh** after saving all files. Resolve any reported errors.
2. Open the SnapMap editor and find **My Props** in the Toybox. Select **Wall Panel** and place it. Check the icon and description before placement, then verify scale, orientation, materials and collision in Object Mode and Play.
3. If the tile is missing, check the entity path and the tab ID. If labels are missing, compare the three keys with `editor/strings.json`. If only the icon is missing, check both files under `icons/`. A missing surface texture uses the model's own material path.

If you only want to swap the mesh on a placed prop, skip step 3. Open the mod's **Files**, select the mesh and copy **Model name** into that prop's model field. This leaves the Toybox unchanged.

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
