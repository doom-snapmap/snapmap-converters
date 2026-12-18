# ---
def packed_basis(direction, extra):
    return bytes(np.rint((direction + 1) * 127.5).clip(0, 255).astype("u1")) + bytes([int(extra)])
