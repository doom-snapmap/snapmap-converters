# Sort by weight. Store three smaller weights explicitly and infer the largest as the remainder.
def _skin(influences, base):
    weighted = sorted(((w, j + base) for j, w in influences if w > 0), reverse=True)
    if not weighted or len(weighted) > 4:
        raise ValueError("target skin needs one to four influences per vertex")
    weights, joints = map(list, zip(*weighted))
    joints.extend([joints[0]] * (4 - len(joints)))
    weights.extend([0.] * (4 - len(weights)))
    return joints, round(weights[1] * 254), (round(weights[2] * 45) << 4) | round(weights[3] * 60)
