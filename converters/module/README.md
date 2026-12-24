# DOOM 2016 SnapMap module converter

**Quick command**

```powershell
py -m pip install numpy assimp-py==1.2.0 Pillow
py module.py room.obj my-mod --name hall --title "Main Hall" --z-up --scale 1
py module.py --validate my-mod --name hall
```

Use 64-bit Python 3.12. Run `py module.py help` for options. The command creates a descriptor with a permanent ID in a new folder. If the folder already has a `mod.json`, keep it and let Snapmap+ assign its salt on Refresh before converting. Use `--mod` to stage assets for an existing mod elsewhere. Keep its ID with the files. Use `--force` only when you want to replace the named outputs.

The destination is the mod root. Keep listing details in `mod.json` and let the tools manage the permanent ID. Add `--dry-run` to review destinations and conflicts before replacing any files. The existing `--out my-mod` form also works.

## Prepare the mesh

Export the finished interior as OBJ, FBX, GLB or glTF with front faces pointing into playable space. Scenes default to Y-up meters. Use `--z-up` or `--units game` as needed. Inline static BMODEL uses Z-up game units. Use `--flip` for an outside-facing box. Match material names to game paths or supply `--slot Paint=materials/walls/paint` or `--material colors/white`. Include any referenced private materials and images in the same mod. Use separate geometry for trim that must stay outside door openings.

The floor must support all three monster sizes. An upward normal Z of at least 0.7 selects placement triangles. Use `--floor-slot` for additional placement surfaces. A flat floor by itself gets 256 units of headroom. Use `--bounds=-512,-512,0,512,512,256` to override the envelope. A floor by itself will still need walls for a closed room. Keep geometry and door overhangs inside signed-short coordinates.

## Doors and acoustics

The default `--portals none` builds a standalone graph with occupied sound space. For a rectangular room, try

```powershell
py module.py room.bmodel my-mod --name hub --portals four_way --theme industrial
py module.py room.bmodel my-mod --name wing --portal east,0,0 --portal north,0,0
```

Each opening uses an outward facing, transverse center and sill Z. Optional clear width and height follow, as in `--portal west,128,0,320,256`. For `--portals doors.json` use a JSON array such as

```json
[
  {"facing":"east","offset":0,"sill":0},
  {"bounds":[-256,512,0,256,512,256],"width":384}
]
```

Coordinates are local game units. The standard frame spans 512 by 256 with 384 clear. Match the opposite room's frame and aperture exactly. Native ordering keeps the first socket and sorts the others around the origin. Flat wall faces on the module boundary are cut in both render and collision. Model deeper openings yourself, including a level sill, an unobstructed approach and headroom. All sockets use the industrial frame and cap defaults. Custom widths need compatible dressing in play.

Sound defaults to a single bounding shell. For an L-shaped floor or internal partitions pass `--zones air.json` with disjoint occupied boxes, for example `{"zones":[[-512,-256,0,0,256,256],[0,0,0,256,256,256]]}`. Shared faces open automatically. Specify internal portal quads as in the sound BSP guide for partially open walls.

## Lighting and flight

Set `--ambient 0.04,0.04,0.05` for constant linear RGB fill or pass a lighting JSON file like this one.

```json
{
  "ambient": 0.035,
  "lights": [
    {"type":"point","position":[0,0,160],"radius":384,"color":[0.1,0.06,0.02]},
    {"type":"sun","direction":[1,0,1],"color":[0.03,0.03,0.02]},
    {"type":"sky","color":[0.01,0.02,0.04]}
  ]
}
```

The baker samples at walkable eye heights. Its order-two diffuse approximation includes point falloff and directional terms. It does not trace shadows or spawn dynamic lights. Set `--environment` to a known environment declaration. For visible sky, `--sky` takes a material path or a directory of square px, nx, py, ny, pz, nz images. It replaces the top horizontal cap, or adds a sky over an open roof. Pillow is needed only when cooking images.

Repeat `--flight=-128,-128,16,128,128,224` to add convex flight volumes. Supply minimum XYZ and maximum XYZ in free space. Each volume gets a centered collision model and a matching flight entity.

## Check the result

The converter writes the module and its palette, Blueprint models and card, world and placement collision, sound BSP, three walk meshes and ambient lighting. It re-reads the files and checks matching doorway joins at four yaws before writing. The walk compiler uses 8-unit cells and approximates ramps with steps. Inspect narrow passages in Play. The preset uses a stock blank-room preview. External material, frame and environment references need to exist in the game or your mod.

Keep `map-modules/hall.decl` paired with `decls/snapmoduleinfo/hall.decl`. Its palette is `map-modules/palettes/mega_blessed/hall.bmodel`. The companions go in `map-modules/hall/`. Use `collision.py`, `nav.py` or `sbsp.py` with `my-mod --room hall` only for individual component work. Match geometry, scale, bounds and doorways. A sky replacing the roof also removes that horizontal cap from collision.

The validator reads a cooked room and its card. For a handwritten `type module` declaration, use **Refresh** to compile it. A reconstruction recipe for a stock room, if needed, belongs in `map-modules/hall.source.json`. Room scripts declare `api = 1` and `owns("map-modules/hall")`.

Press **Refresh** in Mods, check **Enabled** and use Blueprint to place the room. Add a player start. See [Mod folder examples](https://github.com/doom-snapmap/snapmap-converters/blob/main/docs/mod-assembly.md).
