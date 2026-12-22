# DOOM 2016 sound BSP converter

**Quick command**

```powershell
py sbsp.py compile room.bmodel --portals four_way
```

Install Python 3.12 and NumPy. For OBJ, FBX, GLB or glTF, also install `assimp-py==1.2.0`. Use `py sbsp.py help` for the full guide. A mesh or BCM8 supplies the exterior bounds. The default is a single air volume. A floor-only input gets 256 units of headroom. Use `--bounds=-512,-512,0,512,512,256` to set the shell explicitly. Scene imports default to Y-up and meters. Use `--z-up --scale 1` for Z-up game coordinates. BMODEL and BCM8 already use game coordinates.

## An elbow with two environments

Save this as `elbow.json`. Each row describes occupied air in min XYZ, max XYZ order.

```json
{
  "zones": [
    {"bounds": [-512,-256,0,0,256,256], "slot": 1},
    {"bounds": [0,0,0,256,256,256], "slot": 2}
  ],
  "portals": [
    {"front": 2, "back": 1, "vertices": [[0,0,0],[0,0,256],[0,256,256],[0,256,0]]}
  ]
}
```

```powershell
py sbsp.py elbow.json
py sbsp.py room.obj --zones elbow.json --scale 1 --z-up
py sbsp.py --validate out/elbow.sbsp
```

Boxes must have disjoint interiors. Omit the internal `portals` list to open each shared face in full. Use an empty list for sealed connections. Each internal quad names two 1-based zones. The compiler checks winding, signed incidence and both sides of its center. Assign a shared slot for one environment. Actual reverb settings and speakers live in the module.

External `--portals none`, `four_way` or a doorway JSON file describe the module sockets. Repeat `--portal east,0,0` for individual exits. The tool simulates a matching room at each socket and reports the two area IDs sampled 0.1 units on either side. Use explicit zones for nonconvex rooms or interior walls. A shell by itself cannot represent those barriers.

Write to a folder with `--out`, set the stem with `--name` and use `--force` to replace an output. See [Mod folder examples](https://github.com/doom-snapmap/snapmap-converters/blob/main/docs/mod-assembly.md).
