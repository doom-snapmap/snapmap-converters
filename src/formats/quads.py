def quad_indices(indices):
    """The native quad uses (0,1,3) and (0,3,2). Share only identical source indices."""
    faces = np.asarray(indices).reshape(-1, 3).tolist()
    # Index directed edges. Only the opposite winding can form the other half of a quad.
    edges = defaultdict(list)
    for i, (a, b, c) in enumerate(faces):
        for u, v, w in ((a, b, c), (b, c, a), (c, a, b)):
            edges[u, v].append((i, w))
    used = set()
    for i, (a, b, c) in enumerate(faces):
        if i in used:
            continue
        used.add(i)
        for u, v, w in ((a, b, c), (b, c, a), (c, a, b)):
            match = next(((j, d) for j, d in edges[u, w] if j not in used), None)
            if match:
                j, d = match
                used.add(j)
                yield u, v, d, w
                break
        else:
            yield a, b, c, c
