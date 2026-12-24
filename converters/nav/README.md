# DOOM 2016 monster navigation converter

**Quick command**

```powershell
py -m pip install numpy assimp-py==1.2.0
py nav.py room.obj my-mod --room hall --z-up --scale 1 --portals four_way --check-join
py nav.py --validate my-mod/map-modules/hall --check-join
```

Use 64-bit Python 3.12. For an existing BMODEL or world BCM8, only NumPy is required. OBJ, GLB, glTF and FBX scenes use the model reader. It expects Y-up meters by default. Use `--scale 1` for game units and `--z-up` to keep Z vertical. Choose a folder with `--out` and overwrite existing outputs with `--force`. Run `py nav.py help` for all options.

Use `--room hall` with the mod root. It puts `hall.baas_monster48`, `hall.baas_monster96` and `hall.baas_monster128` in `map-modules/hall/`. For a nested ID such as `rooms/hall`, the files still start with `hall`. The equivalent folder-based form uses `my-mod/map-modules/hall --name hall`. Use `--dry-run` to review file conflicts first. The complete `module.py` converter already builds these companions.

## Pick the hulls

```powershell
py nav.py world.bcm out --name arena --classes 48,96
py nav.py --validate out/arena.baas_monster48
```

| Output suffix | Horizontal half-width | Height |
|---|---:|---:|
| .baas_monster48 | 24 | 96 |
| .baas_monster96 | 48 | 180 |
| .baas_monster128 | 64 | 180 |

All three are built by default. Use collision with an upward floor and actual blockers and ceilings. The compiler samples supports on an 8-unit grid, keeps separate vertical spans and insets the walkable union by the square footprint. Slopes become short steps. Details below grid resolution can change the walkable contour. Each clear adjacent span with at most 18 units of rise gets two-way WALK links. Separate decks stay in separate clusters until a route connects them. This walk-only profile omits cover and special traversal animations.

## Connect rooms

For a standalone graph leave `--portals none` and omit `--check-join`. A floor-only mesh gets 256 units of vertical space. Override with `--bounds=-512,-512,0,512,512,256`. Use `--portals four_way` for standard 512 by 256 frames. The clear width is 384. To place one custom opening use `--portal east,0,0,320,256` for facing, transverse center, sill, clear width and height. A doorway JSON file uses the same entries as the module tool.

The compiler reserves a strip from 32 units plus the hull radius inside the room to one radius outside. The join check rotates a matching copy, checks opposing inward links, coincident side endpoints and a unique bounds overlap at every yaw. Make identical openings in the actual visible and collision walls. Use the module converter to cut flat boundary faces and generate all companions in one run.

When using a compiled BCM8, cut the openings before building navigation. For example, run `py collision.py room.bmodel my-mod --room hall --portals four_way` followed by `py nav.py my-mod/map-modules/hall/_combo/world.bcm my-mod --room hall --portals four_way --check-join`. A blocked opening in that collision file will fail the check. Once the complete room is assembled, use `py module.py --validate my-mod --name hall`.

See [Mod folder examples](https://github.com/doom-snapmap/snapmap-converters/blob/main/docs/mod-assembly.md).
