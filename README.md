# snapmap-converters

Convert models, animation, artwork and sound effects into DOOM (2016) assets for SnapMap mods. Each download contains one Python script, its own guide and the source you need to understand or modify it. You can run a converter with the game closed.

**[Download all 17 converters](https://raw.githubusercontent.com/doom-snapmap/snapmap-converters/downloads/doom2016-community-converters.zip)** &middot; [SHA-256 checksums](https://raw.githubusercontent.com/doom-snapmap/snapmap-converters/downloads/SHA256SUMS.txt) &middot; [Discord](https://discord.gg/QEcFfxSF24)

## Start here

1. Pick a ZIP below. If you downloaded the bundle, extract it and then extract the ZIP for the converter you want.
2. Open the included `README.md` for setup, examples, supported options and limits. Use 64-bit Python 3.12. No Blender installation is required. Only `vmtr` includes a Windows x64 helper.
3. In the extracted folder, run `py bmodel.py help` to see options or `py bmodel.py chair.obj` to stage a mesh in `out/`. Add `--dry-run` to preview every output and see which files already exist.

### Convert a finished asset

Install the dependencies once in PowerShell. For models and clips use `py -m pip install numpy assimp-py==1.2.0`. For images use `py -m pip install numpy Pillow`. The [Assimp reader](https://github.com/ranjian0/assimp_py) reads exported geometry, weights and baked actions directly. If you have multiple Python versions, replace `py` with `py -3.12` throughout.

Start in **Mods** with a mod you own. Use **Refresh** once so Snapmap+ can give it a permanent ID. Set `$mod` to the folder containing `mod.json`. The listing you write there needs only metadata such as name, description, author and tags. Keep the ID Snapmap+ adds. You never need to type it.

```powershell
$mod = "$env:LOCALAPPDATA\snapmap-plus\mods\my-mod"
py md6.py help
py bmodel.py chair.obj $mod
py md6.py robot.fbx $mod --clip idle=idle
py animation.py robot.fbx $mod --name idle --skeleton "$mod\meshes\robot.bmd6skl"
py texture.py sign.png $mod --material
```

Run each example from its script folder with the corresponding export. The robot example assumes one baked action. For a separate staging folder use `--mod $mod` on tools that embed private references. Merge staged files beside `mod.json`. Keep bank projects and loose WEM files outside the mod.

## Pick a converter

| Guide | ZIP | Input | Output |
|---|---|---|---|
| [Static model](converters/bmodel/README.md) | [bmodel](https://raw.githubusercontent.com/doom-snapmap/snapmap-converters/downloads/doom2016-bmodel.zip) | OBJ, FBX, GLB or glTF | .bmodel with UVs and material names |
| [MD6 mesh and skeleton](converters/md6/README.md) | [md6](https://raw.githubusercontent.com/doom-snapmap/snapmap-converters/downloads/doom2016-md6.zip) | Rigged FBX, GLB or glTF, or rigid geometry including OBJ | .bmd6model, .bmd6skl and .md6.decl |
| [Animation](converters/animation/README.md) | [animation](https://raw.githubusercontent.com/doom-snapmap/snapmap-converters/downloads/doom2016-animation.zip) | One baked armature action or JSON tracks | .bmd6anim |
| [Material references](converters/rebind/README.md) | [rebind](https://raw.githubusercontent.com/doom-snapmap/snapmap-converters/downloads/doom2016-rebind.zip) | Static inline .bmodel | Printed names or a corrected copy |
| [Breakable](converters/breakable/README.md) | [breakable](https://raw.githubusercontent.com/doom-snapmap/snapmap-converters/downloads/doom2016-breakable.zip) | Pre-fractured mesh objects | .dmodel and breakable declaration |
| [Particle mesh](converters/particle/README.md) | [particle](https://raw.githubusercontent.com/doom-snapmap/snapmap-converters/downloads/doom2016-particle.zip) | Low-poly geometry | .pmodel |
| [Collision](converters/collision/README.md) | [collision](https://raw.githubusercontent.com/doom-snapmap/snapmap-converters/downloads/doom2016-collision.zip) | Capsule or sphere JSON, scene or BMODEL | .bcm, module collision and flight boxes |
| [Sound BSP](converters/sbsp/README.md) | [sbsp](https://raw.githubusercontent.com/doom-snapmap/snapmap-converters/downloads/doom2016-sbsp.zip) | Mesh, BCM8 or acoustic zones | .sbsp |
| [Monster navigation](converters/nav/README.md) | [nav](https://raw.githubusercontent.com/doom-snapmap/snapmap-converters/downloads/doom2016-nav.zip) | Scene, BMODEL or BCM8 | Three .baas_monster files |
| [SnapMap module](converters/module/README.md) | [module](https://raw.githubusercontent.com/doom-snapmap/snapmap-converters/downloads/doom2016-module.zip) | Room mesh and optional doors | Mod folder with room, Blueprint card, collision, sound, navigation and lighting |
| [2D texture](converters/texture/README.md) | [texture](https://raw.githubusercontent.com/doom-snapmap/snapmap-converters/downloads/doom2016-texture.zip) | One image | BC1, BC3, BC7 or RGBA8 .bimage and optional unlit or emissive material |
| [Lit static material](converters/material/README.md) | [material](https://raw.githubusercontent.com/doom-snapmap/snapmap-converters/downloads/doom2016-material.zip) | Albedo, normal, specular, gloss or metal and roughness maps | Four .bimage files and a lit material |
| [Virtual material](converters/vmtr/README.md) | [vmtr](https://raw.githubusercontent.com/doom-snapmap/snapmap-converters/downloads/doom2016-vmtr.zip) | Installed PC .vmtr and .mega2 surface | Four loose maps and a lit material |
| [Cubemap](converters/cubemap/README.md) | [cubemap](https://raw.githubusercontent.com/doom-snapmap/snapmap-converters/downloads/doom2016-cubemap.zip) | Six square faces | Cube .bimage and optional sky material |
| [Decal](converters/decal/README.md) | [decal](https://raw.githubusercontent.com/doom-snapmap/snapmap-converters/downloads/doom2016-decal.zip) | Diffuse and optional normal and specular | BC7 atlas, companion images and material |
| [Toybox icon](converters/icon/README.md) | [icon](https://raw.githubusercontent.com/doom-snapmap/snapmap-converters/downloads/doom2016-icon.zip) | Transparent artwork | 256 x 256 BC3 .bimage and GUI material |
| [Sound effect](converters/wem/README.md) | [wem](https://raw.githubusercontent.com/doom-snapmap/snapmap-converters/downloads/doom2016-wem.zip) | PCM16 WAV | Wwise IMA .wem media for a bank workflow |

## Build a room

Use a room with its faces pointing into the playable space. For a Z-up OBJ measured in DOOM units, run these commands from the extracted module folder.

```powershell
py -m pip install numpy assimp-py==1.2.0 Pillow
py module.py room.obj $mod --z-up --scale 1 --name hall --title "Main Hall"
py module.py --validate $mod --name hall
```

The default is a standalone room. Add `--portals four_way` for a centered standard opening on each wall. The [module guide](converters/module/README.md) covers apertures and lighting. For individual components, `collision.py`, `nav.py` and `sbsp.py` accept `room.obj $mod --room hall --z-up --scale 1`. They write into `map-modules/hall/`. The complete converter already builds all three.

## Try a texture

Open PowerShell in the extracted `doom2016-texture` folder. Put your own `sign.png` there and run

```powershell
py texture.py sign.png $mod --name props/sign --material
```

This creates `images/props/sign.bimage` and `materials/props/sign.decl` under the mod root. Use `materials/props/sign` to reference the material. For a lit prop with a normal map, see the [material guide](converters/material/README.md).

## Reuse an installed material

An isolated campaign prop can keep its stock material if the mesh carries the correct name and UVs. For example, the arcade cabinet uses `models/mapobjects/prop/arcademachine`. With a valid mod descriptor and that name embedded in the mesh, Snapmap+ can request the stock material directly. Use [rebind](converters/rebind/README.md) to inspect the mesh before copying files. Map-specific pages, baked lighting and unusual shaders may need extra work.

## Convert an animated model

Use [MD6](converters/md6/README.md) for the mesh and skeleton, then [animation](converters/animation/README.md) for each action. Match the scale, rig, bind pose and mod on both runs. The commands show the cooked joint names and source key timing. Copy the exact head joint into a `type enemy` file or use the clip's cooked frame numbers for `type weapon` viewmodel cues.

## Contributing

See the [contributor guide](docs/contributing.md) to change a converter, build its ZIP or run the tests. Questions and feedback are welcome on [Discord](https://discord.gg/QEcFfxSF24).

The binary writers are adapted from Doomforge. The project is [MIT licensed](LICENSE). The modified JPEG XR library in `native/idjxr` retains its [BSD 2-Clause license](native/idjxr/LICENSE). No game assets are included.

## Assemble your mod

The **[Snapmap+ mod assembly guide](docs/mod-assembly.md)** maps all 17 outputs to mod folders. Follow the Wall Panel example to make a Toybox prop with one `entities/panel.decl`, then try a placeable demon, weapon rig or Blueprint room.
