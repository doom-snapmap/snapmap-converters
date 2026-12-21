from dataclasses import dataclass
from itertools import product
from functools import cache
import numpy as np
# ---
def configure():
    p = arguments("Convert capsule or sphere dimensions in a JSON file to a BCM8 collision model.")
    return describe(
        p,
        'JSON file with {"radius": <units>, "height": <units>} in DOOM units',
        "collision/<name>.bcm",
        r"py collision.py capsule.json .\my-mod --name actors/robot",
    )


def convert(args):
    if np is None:
        raise ValueError("Install NumPy with py -m pip install numpy")
    data = json.loads(args.source.read_text(encoding="utf-8-sig"))
    if not isinstance(data, dict) or set(data) != {"radius", "height"}:
        raise ValueError("Provide exactly radius and total height in DOOM units")
    r, h = positive(data["radius"]), positive(data["height"])
    if h < 2 * r:
        raise ValueError("Total height must include both end caps (height >= 2 * radius)")
    # The writer measures from the centre to the start of a cap, excluding its radius.
    shape = build(r, h * 0.5 - r)
    print(f"Volume {shape.volume:.4g} cubic units, surface error bound {shape.error_bound:.4g} units")
    return {f"collision/{args.name}.bcm": shape.bcm}
