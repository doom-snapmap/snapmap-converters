# Assemble a Snapmap+ mod

Start with the Wall Panel to get a prop into the Toybox. For an animated model or Blueprint room, set up the same destination and skip to the corresponding recipe. Keep scripts, downloaded ZIPs, artwork and scene exports in a separate work folder. Run each PowerShell command where its script and inputs are available.

## Set the destination once

Open **Mods** in Snapmap+ and use **Open folder** for your mod. Set `$mod` to that folder. It contains `mod.json`.

```powershell
$mod = "$env:LOCALAPPDATA\snapmap-plus\mods\your-mod"
```

For a new mod made by hand, create the folder and save this listing as `mod.json`. Keep an existing descriptor intact.

```json
{
  "name": "Workshop Props",
  "description": "Panels and machinery for my map",
  "author": "Your name",
  "tags": ["props"]
}
```

Press **Refresh** in Mods. Snapmap+ adds a permanent eight-character ID in `snapmap-plus.salt`. Leave it in place. The converters read it from the destination or from `--mod $mod` when staging files elsewhere. Never type an ID into paths. Keep the same one for updates. If you move an asset with embedded references to a different mod, convert it again for that mod.

Keep content in its own files. Put props, weapons and enemies in `entities/`, player choices in `player/skins/`, `player/huds/` or `player/crosshairs/`, and intentional gameplay requirements in `gameplay/requirements.json`. Refresh recreates `.build/`, so keep it out of source control and uploads.

## Make a Wall Panel

Start with a UV-mapped `panel.obj`, an image for its surface and a transparent icon. Export scenes in Y-up meters or use `--scale 1` for models already measured in game units.

```powershell
py texture.py panel.png $mod --material
py bmodel.py panel.obj $mod --material materials/panel
py icon.py panel_icon.png $mod --name panel
```

The texture command writes `images/panel.bimage` and `materials/panel.decl`. A material can request `images/panel.tga` while the cooked file on disk stays `.bimage`. The model embeds the private name of that material. The icon gets its own material and image under `icons/`.

### Create `entities/panel.decl`

```text
{
    type prop
    name "Wall Panel"
    description "A decorative panel for a wall."
    category "Workshop Props"
    model "meshes/panel.bmodel"
    icon "materials/icons/panel"
    collision yes
}
```

That one declaration supplies the tile and its labels. The filename is the stable ID. Keep it when you change the title.

```text
your-mod/
  mod.json
  entities/panel.decl
  meshes/panel.bmodel
  materials/panel.decl
  materials/icons/panel.decl
  images/panel.bimage
  images/icons/panel.bimage
```

Press **Refresh**, resolve any errors and check **Enabled** for this mod. In the editor, place **Wall Panel** from the Toybox. Check the icon, scale, pivot and surface in the editor and try the collision in Play. Placement brings the panel and its dependencies into this map. To change just the model on an existing prop, copy **Model name** from **Files** into the prop's model field.

### Use a lit or stock surface

For a lit panel run `py material.py panel.png $mod --normal panel_n.png` in place of the texture command. Keep all four maps it generates. If your mesh has separate slots, use `--slot "Screen=materials/panel" --slot "Frame=colors/white"` in place of the model's `--material` option.

A stock name can stay embedded in the model. For a cabinet with compatible UVs, assign the stock material and inspect the result.

```powershell
py bmodel.py cabinet.obj $mod --material models/mapobjects/prop/arcademachine
py rebind.py "$mod\meshes\cabinet.bmodel"
```

Use the printed name exactly on the left of `--replace OLD=NEW` when making a corrected copy. Changing a material name cannot repair missing UVs. If you see a missing tile icon, check both files under `icons/`. If the panel itself is blank, inspect its embedded names and the material's images.

## Pair a rig with its clips

Use a weighted `guard.glb` with one armature, suitable skinned materials, a joint named `Head` and a baked action named `Idle`. Use the same scene, scale and mod for both commands.

```powershell
py md6.py guard.glb $mod --name actors/guard --clip idle=guard/idle
py animation.py guard.glb $mod --name guard/idle --action Idle --rig actors/guard --skeleton "$mod\meshes\actors\guard.bmd6skl"
```

The model command writes `meshes/actors/guard.bmd6model`, `.bmd6skl` and `.md6.decl`. The alias `idle` points to `animations/guard/idle.md6anim`. The second command checks the skeleton, selects the exact action and writes `animations/guard/idle.bmd6anim`. Repeat for each motion the actor will play. Match action names including case and spaces. Choose lowercase file stems separately.

Both commands list the cooked joints in order and summarize the exported action's key times. Uniform keys give an inferred rate. Sparse or uneven keys may hide the original timeline rate. A clock in ticks per second measures time. Use the **cooked** frame count and fps for playback. Scene clips default to 30 fps. `--fps` changes sampling, and `--start` and `--end` select inclusive samples starting at 1.

### Create `entities/guard.decl`

```text
{
    type enemy
    name "Guard"
    standin hellknight
    model "meshes/actors/guard.md6"
    toybox yes
    category "Guards"
    head_joint Head
    headshot_scale 2
}
```

Copy the head joint exactly from the cooked list. Omit both headshot fields if the joint is absent. An optional `icon "materials/icons/guard"` needs the corresponding icon conversion. Refresh checks the joint and builds the encounter and tile. Give the guard only attacks supported by its clips and behavior. An idle clip alone supplies no attack.

### Connect a weapon viewmodel

Suppose `rifle.glb` contains a viewmodel and an action `Fire` compatible with its skeleton and the weapon's hands track. For separate hands and weapon rigs, cook each track against its own skeleton.

```powershell
py md6.py rifle.glb $mod --name rifle/view
py animation.py rifle.glb $mod --action Fire --name rifle/fire --rig rifle/view --skeleton "$mod\meshes\rifle\view.bmd6skl" --fps 30
```

Put this block inside the `type weapon` declaration in `entities/rifle.decl`. The example assumes matching attachment names and at least three cooked frames. Keep the weapon's base, ammo, world model and other states appropriate to your weapon.

```text
viewmodel {
    model "meshes/rifle/view.md6"
    attach righthandattach
    muzzle tag_flash
    clip shoot {
        animation "animations/rifle/fire.md6anim"
        fps 30
        at 3 fire
    }
}
```

Use `hands` and `body` for compatible custom base models. When using a separate weapon track, set `animation` to the hands clip and `view_animation` to the weapon clip. Fire and reload cues follow the hands. Hide, show and FX cues follow the visual track. Cues count from 1 in the cooked clip, so a trim of samples 5 through 15 has frames 1 through 11. Refresh checks bounds and builds the rig and events. Leave registration lists out of `mod.json`.

## Build a Blueprint room

For an inward-facing, Z-up room measured in game units, run the complete converter first. The floor must support all three monster sizes.

```powershell
py module.py room.obj $mod --name hall --title "Main Hall" --z-up --scale 1
py module.py --validate $mod --name hall
```

A new destination can receive its descriptor and permanent ID from `module.py`. Existing descriptors are preserved. Keep the paired raw module and Blueprint card together with the palette and room directory.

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

The converter's validator expects that cooked pair. For a hand-authored `type module` file, use **Refresh** to build it. A stock reconstruction recipe, if supplied, belongs in `map-modules/hall.source.json`. A script for this room declares `api = 1` and `owns("map-modules/hall")`.

The default room has no sockets. For a connected room, add `--portals four_way` on a room with flat approaches and room for a centered 512 by 256 frame on each wall. Use `--portal east,0,0` for one east opening. Use `--zones air.json` for occupied sound boxes in a nonconvex room. Adding `--sky sky_faces` replaces a horizontal roof with a sky and removes that roof from collision.

### Rebuild a component

The complete converter already builds collision, navigation and sound. To work on one of those separately, use the same coordinates, bounds, doorways and geometry. Try a clean staging folder first.

```powershell
$stage = ".\stage"
py collision.py room.obj $stage --room hall --z-up --scale 1
py nav.py "$stage\map-modules\hall\_combo\world.bcm" $stage --room hall
py sbsp.py "$stage\map-modules\hall\_combo\world.bcm" $stage --room hall
```

The same commands accept `$mod` in place of `$stage`. For the existing folder-based forms, use `collision.py room.obj "$mod\map-modules" --module hall --z-up --scale 1` and point `nav.py` or `sbsp.py` at `"$mod\map-modules\hall" --name hall` as the output and stem. A cooked BCM already has its openings cut. Repeat the matching portal options and use `--check-join` on connected navigation.

Check the assembled folder with `py module.py --validate $mod --name hall`. Refresh and place the room in Blueprint. Use free placement for a standalone room. For connected rooms, try two rotated copies. Check the seam, add a player start on supported ground and test movement, navigation and sound in Play.

## Output reference

Paths below start at the mod root unless indicated. Keep related files together.

| Tool | Files or next use |
|---|---|
| `bmodel` | `meshes/<name>.bmodel` goes in a prop's `model` field. |
| `rebind` | Inspect the material list or write a corrected `meshes/<name>.bmodel`. |
| `md6` | Keep `meshes/<rig>.bmd6model`, `.bmd6skl` and `.md6.decl` together. |
| `animation` | Reference `animations/<clip>.bmd6anim` as `animations/<clip>.md6anim`. |
| `breakable` | Keep `meshes/<name>.dmodel` with `decls/breakable/<name>.decl`. Reference the declaration from its owning object. |
| `particle` | Use `meshes/<name>.pmodel` in a mesh stage under `particles/` and connect it to an effect under `effects/`. |
| `collision` | Standalone shapes go in `collision/<name>.bcm`. With `--room hall` use `map-modules/hall/_combo/world.bcm`, `hall_floor_collision.bcm` and optional `volume_flight_0.bcm` files. |
| `nav` | `--room hall` writes `map-modules/hall/hall.baas_monster48`, `96` and `128`. |
| `sbsp` | `--room hall` writes `map-modules/hall/hall.sbsp`. |
| `module` | Keep `map-modules/` and `decls/snapmoduleinfo/`, plus custom materials and images. |
| `texture` | `images/<name>.bimage` and optionally `materials/<name>.decl` for an unlit or emissive surface. |
| `material` | `materials/<name>.decl` and four maps in `images/` for lit static surfaces. |
| `vmtr` | `materials/<name>.decl` and four loose maps in `images/`. A correct stock material name often suffices. |
| `cubemap` | `images/<name>.bimage` and, with `--sky`, `materials/<name>.decl` using `type sky`. |
| `decal` | Keep `atlases/decals/decals/`, `images/decals/` and `materials/decals/` together. |
| `icon` | `images/icons/<name>.bimage` and `materials/icons/<name>.decl` supply the tile's `icon`. |
| `wem` | Stage `<name>.wem` outside the mod for bank assembly. For direct playback put a PCM WAV in `audio/` or `sounds/`. |

## Update and share

Omit the destination to stage in `out/`. For tools that embed mod references, include `--mod $mod`. Copy the contents beside `mod.json` without an extra `out/` level. Run with `--dry-run` to see every destination and conflict before writing. Preserve hand edits before using `--force`. Refresh and test the changed item in Play.

When sharing, include the descriptor and required asset folders. Leave out `.build/`, source artwork, converter scripts, downloads and copied retail content. See [Snapmap+ mod authoring](https://github.com/doom-snapmap/snapmap-plus/blob/main/docs/authoring.md) for more examples.
