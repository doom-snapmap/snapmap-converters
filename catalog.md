# DOOM 2016 community converters

Pick the ZIP for your asset. Extract it, open its README and run the script from the extracted folder. Each tool works independently. The scripts use the DOOM 2016 binary writers from Doomforge. For an animated asset, use both the MD6 and animation downloads.

| Download | Input | Output |
|---|---|---|
| [Static model](https://github.com/doom-snapmap/snapmap-converters/releases/latest/download/doom2016-bmodel.zip) | OBJ, FBX, GLB or glTF | .bmodel with UVs and material names |
| [MD6 mesh and skeleton](https://github.com/doom-snapmap/snapmap-converters/releases/latest/download/doom2016-md6.zip) | Rigged FBX, GLB or glTF, or rigid geometry including OBJ | .bmd6model, .bmd6skl and .md6.decl |
| [Animation](https://github.com/doom-snapmap/snapmap-converters/releases/latest/download/doom2016-animation.zip) | One baked armature action or JSON tracks | .bmd6anim |
| [Material references](https://github.com/doom-snapmap/snapmap-converters/releases/latest/download/doom2016-rebind.zip) | Static inline .bmodel | Printed names or a corrected copy |
| [Breakable](https://github.com/doom-snapmap/snapmap-converters/releases/latest/download/doom2016-breakable.zip) | Pre-fractured mesh objects | .dmodel and breakable declaration |
| [Particle mesh](https://github.com/doom-snapmap/snapmap-converters/releases/latest/download/doom2016-particle.zip) | Low-poly geometry | .pmodel |
| [Collision](https://github.com/doom-snapmap/snapmap-converters/releases/latest/download/doom2016-collision.zip) | JSON capsule or sphere dimensions | .bcm |
| [2D texture](https://github.com/doom-snapmap/snapmap-converters/releases/latest/download/doom2016-texture.zip) | One image | BC1, BC3, BC7 or RGBA8 .bimage and optional unlit or emissive material |
| [Lit static material](https://github.com/doom-snapmap/snapmap-converters/releases/latest/download/doom2016-material.zip) | Albedo, normal, specular, gloss or metal and roughness maps | Four .bimage files and a lit material |
| [Virtual material](https://github.com/doom-snapmap/snapmap-converters/releases/latest/download/doom2016-vmtr.zip) | Installed PC .vmtr and .mega2 surface | Four loose maps and a lit material |
| [Cubemap](https://github.com/doom-snapmap/snapmap-converters/releases/latest/download/doom2016-cubemap.zip) | Six square faces | Cube .bimage and optional sky material |
| [Decal](https://github.com/doom-snapmap/snapmap-converters/releases/latest/download/doom2016-decal.zip) | Diffuse and optional normal and specular | BC7 atlas, companion images and material |
| [Toybox icon](https://github.com/doom-snapmap/snapmap-converters/releases/latest/download/doom2016-icon.zip) | Transparent artwork | 256 x 256 BC3 .bimage and GUI material |
| [Sound effect](https://github.com/doom-snapmap/snapmap-converters/releases/latest/download/doom2016-wem.zip) | PCM16 WAV | Wwise IMA .wem media for a bank workflow |

## Choosing a texture workflow

**For a stock material**, use its complete logical name in a model's material slot or pass `--material` when cooking the model. A valid stock reference lets Snapmap+ request the shipped material. Use the inspector to check the embedded name. For example, a cabinet with the surface name `models/mapobjects/prop/arcademachine` and correct UVs can reuse the installed material. Copying a stock declaration to `materials/` creates a new mod-local identity. A map-specific lightmap, unique page or shader may still need extra work.

**For your own artwork**, choose Texture for one image, Material for a lit static prop, or a dedicated icon, decal or cube converter. Use the output paths in the README. To connect a mod-local material to a model pass the same `--mod` descriptor and write the material path without `.decl`.

**For an installed virtual material**, the virtual material converter reads your local atlas by name. Its output is an independent approximation for ordinary lit static surfaces. It cannot recover arbitrary map-specific pages or lighting. No game assets are included here.

## Animated model in two steps

Export a single rig, its skinned meshes and a baked action from your DCC tool. Use the MD6 script first with `--name actors/robot --clip idle=robot/idle`. Then convert that action with the Animation script using `--name robot/idle --rig actors/robot --skeleton out/meshes/actors/robot.bmd6skl`. Use the same input, `--scale` and `--mod` both times. See either README for complete commands.

Use a material suitable for skinned geometry. The static lit material converter targets rigid props. Your mod supplies the entity, gameplay behavior, animation state and map placement. Validate both Object Mode and Play.

## Requirements and checks

Use Python 3.12. Install model support with `py -m pip install numpy assimp-py==1.2.0` and image support with `py -m pip install numpy Pillow`. No Blender installation is required. Only the installed virtual texture reader needs a Windows x64 helper, included with source and license. Treat input files as trusted local files.

These packages were tested offline with synthetic meshes, motion and images, an installed PC game, and the Snapmap+ mod builder. In-game rendering and playback of the new samples have not been tested. Compare a download against [SHA256SUMS.txt](https://github.com/doom-snapmap/snapmap-converters/releases/latest/download/SHA256SUMS.txt) using `Get-FileHash .\doom2016-md6.zip -Algorithm SHA256`. Each converter runs independently while the game is closed.

Find new versions on [GitHub](https://github.com/doom-snapmap/snapmap-converters) and ask questions on [Discord](https://discord.gg/QEcFfxSF24).

## Assemble your mod

The **[Snapmap+ mod assembly guide](https://github.com/doom-snapmap/snapmap-converters/blob/main/MOD-FOLDERS.md)** shows where each output goes, how to connect a model to a stock or custom material, and how to pair an MD6 model with an animation. It includes complete folder layouts and the steps to refresh and place your assets in Snapmap+.
