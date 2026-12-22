# snapmap-converters

Convert models, animation, artwork and sound effects into DOOM (2016) assets for SnapMap mods. Each download contains one Python script, its own guide and the source you need to understand or modify it. You can run a converter with the game closed.

**[Project on GitHub](https://github.com/doom-snapmap/snapmap-converters)** &middot; [SHA-256 checksums](SHA256SUMS.txt) &middot; [Discord](https://discord.gg/QEcFfxSF24)

## Start here

1. Pick a ZIP below. If you downloaded the bundle, extract it and then extract the ZIP for the converter you want.
2. Open the included `README.md` for setup, examples, supported options and limits. Use 64-bit Python 3.12. No Blender installation is required. Only `vmtr` includes a Windows x64 helper.
3. Run the script from the extracted folder, for example `py bmodel.py chair.obj`, or run `py bmodel.py help` to print its uses, examples and options. Output goes to `out/` unless you give a second path.

### Convert a finished asset

Install the dependencies once in PowerShell. For models and clips use `py -m pip install numpy assimp-py==1.2.0`. For images use `py -m pip install numpy Pillow`. The [Assimp reader](https://github.com/ranjian0/assimp_py) reads exported geometry, weights and baked actions directly. If you have multiple Python versions, replace `py` with `py -3.12` throughout.

```powershell
py md6.py help
py bmodel.py chair.obj
py md6.py robot.fbx --clip idle=idle
py animation.py robot.fbx --name idle
py texture.py sign.png --material
```

Each example assumes the matching script is in the current folder. Run `py <tool>.py help` (or `--help`) to see its uses, examples and options. Finish the geometry, rigging and motion in your authoring software before export. If the model references assets in your mod, use the mod folder as the destination or pass `--mod` so the converter can read its ID.

## Pick a converter

| Guide | ZIP | Input | Output |
|---|---|---|---|
| [Static model](https://github.com/doom-snapmap/snapmap-converters/blob/main/converters/bmodel/README.md) | [bmodel](doom2016-bmodel.zip) | OBJ, FBX, GLB or glTF | .bmodel with UVs and material names |
| [MD6 mesh and skeleton](https://github.com/doom-snapmap/snapmap-converters/blob/main/converters/md6/README.md) | [md6](doom2016-md6.zip) | Rigged FBX, GLB or glTF, or rigid geometry including OBJ | .bmd6model, .bmd6skl and .md6.decl |
| [Animation](https://github.com/doom-snapmap/snapmap-converters/blob/main/converters/animation/README.md) | [animation](doom2016-animation.zip) | One baked armature action or JSON tracks | .bmd6anim |
| [Material references](https://github.com/doom-snapmap/snapmap-converters/blob/main/converters/rebind/README.md) | [rebind](doom2016-rebind.zip) | Static inline .bmodel | Printed names or a corrected copy |
| [Breakable](https://github.com/doom-snapmap/snapmap-converters/blob/main/converters/breakable/README.md) | [breakable](doom2016-breakable.zip) | Pre-fractured mesh objects | .dmodel and breakable declaration |
| [Particle mesh](https://github.com/doom-snapmap/snapmap-converters/blob/main/converters/particle/README.md) | [particle](doom2016-particle.zip) | Low-poly geometry | .pmodel |
| [Collision](https://github.com/doom-snapmap/snapmap-converters/blob/main/converters/collision/README.md) | [collision](doom2016-collision.zip) | Capsule or sphere JSON, scene or BMODEL | .bcm, module collision and flight boxes |
| [Sound BSP](https://github.com/doom-snapmap/snapmap-converters/blob/main/converters/sbsp/README.md) | [sbsp](doom2016-sbsp.zip) | Mesh, BCM8 or acoustic zones | .sbsp |
| [Monster navigation](https://github.com/doom-snapmap/snapmap-converters/blob/main/converters/nav/README.md) | [nav](doom2016-nav.zip) | Scene, BMODEL or BCM8 | Three .baas_monster files |
| [SnapMap module](https://github.com/doom-snapmap/snapmap-converters/blob/main/converters/module/README.md) | [module](doom2016-module.zip) | Room mesh and optional doors | Mod folder with room, Blueprint card, collision, sound, navigation and lighting |
| [2D texture](https://github.com/doom-snapmap/snapmap-converters/blob/main/converters/texture/README.md) | [texture](doom2016-texture.zip) | One image | BC1, BC3, BC7 or RGBA8 .bimage and optional unlit or emissive material |
| [Lit static material](https://github.com/doom-snapmap/snapmap-converters/blob/main/converters/material/README.md) | [material](doom2016-material.zip) | Albedo, normal, specular, gloss or metal and roughness maps | Four .bimage files and a lit material |
| [Virtual material](https://github.com/doom-snapmap/snapmap-converters/blob/main/converters/vmtr/README.md) | [vmtr](doom2016-vmtr.zip) | Installed PC .vmtr and .mega2 surface | Four loose maps and a lit material |
| [Cubemap](https://github.com/doom-snapmap/snapmap-converters/blob/main/converters/cubemap/README.md) | [cubemap](doom2016-cubemap.zip) | Six square faces | Cube .bimage and optional sky material |
| [Decal](https://github.com/doom-snapmap/snapmap-converters/blob/main/converters/decal/README.md) | [decal](doom2016-decal.zip) | Diffuse and optional normal and specular | BC7 atlas, companion images and material |
| [Toybox icon](https://github.com/doom-snapmap/snapmap-converters/blob/main/converters/icon/README.md) | [icon](doom2016-icon.zip) | Transparent artwork | 256 x 256 BC3 .bimage and GUI material |
| [Sound effect](https://github.com/doom-snapmap/snapmap-converters/blob/main/converters/wem/README.md) | [wem](doom2016-wem.zip) | PCM16 WAV | Wwise IMA .wem media for a bank workflow |

## Build a room

Use a room with its faces pointing into the playable space. For a Z-up OBJ measured in DOOM units, run these commands from the extracted module folder.

```powershell
py -m pip install numpy assimp-py==1.2.0 Pillow
py module.py room.obj --z-up --scale 1 --name hall --title "Main Hall" --out my-mod
py module.py --validate my-mod --name hall
```

The default is a standalone room. Add `--portals four_way` for a centered standard opening on each wall. Use the [module guide](https://github.com/doom-snapmap/snapmap-converters/blob/main/converters/module/README.md) for custom apertures and lighting, or work on collision, sound and navigation separately with the tools above.

## Try a texture

Open PowerShell in the extracted `doom2016-texture` folder. Put your own `sign.png` there and run

```powershell
py texture.py sign.png out --name props/sign --material
```

This creates `out/images/props/sign.bimage` and `out/materials/props/sign.decl`. Use `materials/props/sign` to reference the material in your mod. For a lit prop with a normal map, see the [material guide](https://github.com/doom-snapmap/snapmap-converters/blob/main/converters/material/README.md).

## Reuse an installed material

An isolated campaign prop can keep its stock material if the mesh carries the correct name and UVs. For example, the arcade cabinet uses `models/mapobjects/prop/arcademachine`. With a valid mod descriptor and that name embedded in the mesh, Snapmap+ can request the stock material directly. Use [rebind](https://github.com/doom-snapmap/snapmap-converters/blob/main/converters/rebind/README.md) to inspect the mesh before copying files. Map-specific pages, baked lighting and unusual shaders may need extra work.

## Convert an animated model

Use [MD6](https://github.com/doom-snapmap/snapmap-converters/blob/main/converters/md6/README.md) for the mesh and skeleton, then [animation](https://github.com/doom-snapmap/snapmap-converters/blob/main/converters/animation/README.md) for each action from the same rig. Keep the scale, mod descriptor and skeleton path consistent. Use a material suitable for skinned geometry. An OBJ has no skeletal tracks. Playing a clip requires a game-side animation request.

## Contributing

See the [contributor guide](https://github.com/doom-snapmap/snapmap-converters/blob/main/docs/contributing.md) to change a converter, build its ZIP or run the tests. Questions and feedback are welcome on [Discord](https://discord.gg/QEcFfxSF24).

The binary writers are adapted from Doomforge. The project is [MIT licensed](https://github.com/doom-snapmap/snapmap-converters/blob/main/LICENSE). The modified JPEG XR library in `native/idjxr` retains its [BSD 2-Clause license](https://github.com/doom-snapmap/snapmap-converters/blob/main/native/idjxr/LICENSE). No game assets are included.

## Assemble your mod

The **[Snapmap+ mod assembly guide](docs/mod-assembly.md)** shows where each output goes, how to connect a model to a stock or custom material, and how to pair an MD6 model with an animation. Follow the Wall Panel example to create a Toybox tab, tile, icon and labels using `entities/panel.decl`, `editor/toybox.json` and `editor/strings.json`.
