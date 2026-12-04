"""Unscrambled Sobol low-discrepancy sequence (Antonov-Saleev Gray-code form), standard library only.

Direction numbers: Joe and Kuo (2008), "Constructing Sobol sequences with better two-dimensional projections",
file new-joe-kuo-6.21201 (https://web.maths.unsw.edu.au/~fkuo/sobol/new-joe-kuo-6.21201, dimensions 2-12 verified
against the file on 2026-12-04). Dimension 1 is the van der Corput sequence. No scrambling and no random
numbers: the sequence is a fixed function of (index, dimension). Point 0 is the origin (all coordinates 0).

The sequence is a space-filling design for scenario discovery. It is not a sample from any distribution and
supports no probability statement; a share of points is a share of the swept box under the uniform design measure.
"""
BITS = 32
# dimension -> (s, a, [m_1..m_s]) from new-joe-kuo-6.21201
JOE_KUO = {
    2: (1, 0, [1]), 3: (2, 1, [1, 3]), 4: (3, 1, [1, 3, 1]), 5: (3, 2, [1, 1, 1]), 6: (4, 1, [1, 1, 3, 3]),
    7: (4, 4, [1, 3, 5, 13]), 8: (5, 2, [1, 1, 5, 5, 17]), 9: (5, 4, [1, 1, 5, 5, 5]),
    10: (5, 7, [1, 1, 7, 11, 19]), 11: (5, 11, [1, 1, 5, 1, 1]), 12: (5, 13, [1, 1, 1, 3, 11]),
}
MAX_DIMENSIONS = 12


def _directions(dim):
    v = [0] * (BITS + 1)
    if dim == 1:
        for i in range(1, BITS + 1):
            v[i] = 1 << (BITS - i)
        return v
    s, a, m = JOE_KUO[dim]
    for i in range(1, s + 1):
        v[i] = m[i - 1] << (BITS - i)
    for i in range(s + 1, BITS + 1):
        value = v[i - s] ^ (v[i - s] >> s)
        for k in range(1, s):
            if (a >> (s - 1 - k)) & 1:
                value ^= v[i - k]
        v[i] = value
    return v


def sobol(count, dimensions):
    """First `count` points of the unscrambled Sobol sequence as tuples in [0, 1). Gray-code order."""
    if type(count) is not int or count < 1 or count > 1 << BITS:
        raise ValueError("count must be a positive integer below 2^32")
    if type(dimensions) is not int or not 1 <= dimensions <= MAX_DIMENSIONS:
        raise ValueError(f"dimensions must be an integer in 1..{MAX_DIMENSIONS}")
    v = [_directions(d) for d in range(1, dimensions + 1)]
    x = [0] * dimensions
    scale = float(1 << BITS)
    points = [tuple(0. for _ in range(dimensions))]
    for i in range(1, count):
        c, previous = 1, i - 1
        while previous & 1:  # 1-based index of the lowest zero bit of i - 1
            previous >>= 1
            c += 1
        for d in range(dimensions):
            x[d] ^= v[d][c]
        points.append(tuple(value / scale for value in x))
    return points
