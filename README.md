# snapmap-converters

Convert models, animation, artwork and sound effects into DOOM (2016) assets for SnapMap mods. Each download contains one Python script, its own guide and the source you need to understand or modify it. You can run a converter with the game closed.

**[Download all 14 converters](https://github.com/doom-snapmap/snapmap-converters/releases/latest/download/doom2016-community-converters.zip)** &middot; [Browse releases](https://github.com/doom-snapmap/snapmap-converters/releases) &middot; [SHA-256 checksums](https://github.com/doom-snapmap/snapmap-converters/releases/latest/download/SHA256SUMS.txt) &middot; [Discord](https://discord.gg/QEcFfxSF24)

## Start here

1. Pick a ZIP below. If you downloaded the bundle, extract it and then extract the ZIP for the converter you want.
2. Open the included `README.md` for setup, examples, supported options and limits. Use 64-bit Python 3.12. No Blender installation is required. Only `vmtr` includes a Windows x64 helper.
3. Run the script from the extracted folder, for example `py bmodel.py chair.obj`. Output goes to `out/` unless you give a second path. See **[Assemble a Snapmap+ mod](MOD-FOLDERS.md)** for complete examples with a stock prop, a custom texture and an animated model.

### Convert a finished asset

Install the dependencies once in PowerShell. For models and clips use `py -m pip install numpy assimp-py==1.2.0`. For images use `py -m pip install numpy Pillow`. The [Assimp reader](https://github.com/ranjian0/assimp_py) reads exported geometry, weights and baked actions directly. If you have multiple Python versions, replace `py` with `py -3.12` throughout.

```powershell
py bmodel.py chair.obj
py md6.py robot.fbx --clip idle=idle
py animation.py robot.fbx --name idle
py texture.py sign.png --material
```

Each example assumes the matching script is in the current folder. Use `--help` to see its options. For Snapmap+ models with embedded mod references, read the [folder guide](MOD-FOLDERS.md) before converting. Finish the geometry, rigging and motion in your authoring software before export. Each command converts the asset you give it.

## Pick a converter

| Guide | ZIP | Input | Output |
|---|---|---|---|
| [Static model](converters/bmodel/README.md) | [bmodel](https://github.com/doom-snapmap/snapmap-converters/releases/latest/download/doom2016-bmodel.zip) | OBJ, FBX, GLB or glTF | .bmodel with UVs and material names |
| [MD6 mesh and skeleton](converters/md6/README.md) | [md6](https://github.com/doom-snapmap/snapmap-converters/releases/latest/download/doom2016-md6.zip) | Rigged FBX, GLB or glTF, or rigid geometry including OBJ | .bmd6model, .bmd6skl and .md6.decl |
| [Animation](converters/animation/README.md) | [animation](https://github.com/doom-snapmap/snapmap-converters/releases/latest/download/doom2016-animation.zip) | One baked armature action or JSON tracks | .bmd6anim |
| [Material references](converters/rebind/README.md) | [rebind](https://github.com/doom-snapmap/snapmap-converters/releases/latest/download/doom2016-rebind.zip) | Static inline .bmodel | Printed names or a corrected copy |
| [Breakable](converters/breakable/README.md) | [breakable](https://github.com/doom-snapmap/snapmap-converters/releases/latest/download/doom2016-breakable.zip) | Pre-fractured mesh objects | .dmodel and breakable declaration |
| [Particle mesh](converters/particle/README.md) | [particle](https://github.com/doom-snapmap/snapmap-converters/releases/latest/download/doom2016-particle.zip) | Low-poly geometry | .pmodel |
| [Collision](converters/collision/README.md) | [collision](https://github.com/doom-snapmap/snapmap-converters/releases/latest/download/doom2016-collision.zip) | JSON capsule or sphere dimensions | .bcm |
| [2D texture](converters/texture/README.md) | [texture](https://github.com/doom-snapmap/snapmap-converters/releases/latest/download/doom2016-texture.zip) | One image | BC1, BC3, BC7 or RGBA8 .bimage and optional unlit or emissive material |
| [Lit static material](converters/material/README.md) | [material](https://github.com/doom-snapmap/snapmap-converters/releases/latest/download/doom2016-material.zip) | Albedo, normal, specular, gloss or metal and roughness maps | Four .bimage files and a lit material |
| [Virtual material](converters/vmtr/README.md) | [vmtr](https://github.com/doom-snapmap/snapmap-converters/releases/latest/download/doom2016-vmtr.zip) | Installed PC .vmtr and .mega2 surface | Four loose maps and a lit material |
| [Cubemap](converters/cubemap/README.md) | [cubemap](https://github.com/doom-snapmap/snapmap-converters/releases/latest/download/doom2016-cubemap.zip) | Six square faces | Cube .bimage and optional sky material |
| [Decal](converters/decal/README.md) | [decal](https://github.com/doom-snapmap/snapmap-converters/releases/latest/download/doom2016-decal.zip) | Diffuse and optional normal and specular | BC7 atlas, companion images and material |
| [Toybox icon](converters/icon/README.md) | [icon](https://github.com/doom-snapmap/snapmap-converters/releases/latest/download/doom2016-icon.zip) | Transparent artwork | 256 x 256 BC3 .bimage and GUI material |
| [Sound effect](converters/wem/README.md) | [wem](https://github.com/doom-snapmap/snapmap-converters/releases/latest/download/doom2016-wem.zip) | PCM16 WAV | Wwise IMA .wem media for a bank workflow |

## Try a texture

Open PowerShell in the extracted `doom2016-texture` folder. Put your own `sign.png` there and run

```powershell
py texture.py sign.png out --name props/sign --material
```

This creates `out/images/props/sign.bimage` and `out/materials/props/sign.decl`. Use `materials/props/sign` to reference the material in your mod. For a lit prop with a normal map, see the [material guide](converters/material/README.md).

## Reuse an installed material

An isolated campaign prop can keep its stock material if the mesh carries the correct name and UVs. For example, the arcade cabinet uses `models/mapobjects/prop/arcademachine`. With a valid mod descriptor and that name embedded in the mesh, Snapmap+ can request the stock material directly. Use [rebind](converters/rebind/README.md) to inspect the mesh before copying files. Map-specific pages, baked lighting and unusual shaders may need extra work.

## Convert an animated model

Use [MD6](converters/md6/README.md) for the mesh and skeleton, then [animation](converters/animation/README.md) for each action from the same rig. Keep the scale, mod descriptor and skeleton path consistent. Use a material suitable for skinned geometry. An OBJ has no skeletal tracks. Playing a clip requires a game-side animation request.

## Work on the tools

This repository contains the source used to assemble the ZIPs. To build one converter, run `py -3.12 build.py texture` at the repository root and extract `dist/individual/doom2016-texture.zip`. See [Building and testing](BUILDING.md) for the full suite, tests and native build. The binary writers are adapted from Doomforge and run independently.

Tests cover synthetic scenes, motion, images and sound effects. Local checks also exercise an installed PC texture atlas and the Snapmap+ mod builder. In-game rendering and playback still need verification in Object Mode and Play. Use trusted inputs and keep backups.

Questions and feedback are welcome on [Discord](https://discord.gg/QEcFfxSF24). The project is [MIT licensed](LICENSE). The modified JPEG XR library in `native/idjxr` retains its [BSD 2-Clause license](native/idjxr/LICENSE). No game assets are included.
