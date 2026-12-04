"""Exact factorial variance decomposition of a complete, equally weighted grid (M3.1, standard library only).

The grid is a declared design, not a sample and not a distribution of the world. Every grid point has weight
1/N. The decomposition is the classical ANOVA / Hoeffding identity for a balanced full factorial:

    y(x) = sum over subsets S of effect_S(x_S),        effect_S = sum over T subset of S of (-1)^(|S|-|T|) m_T,
    m_T(x_T) = mean of y over the axes outside T,      m_empty = grand mean,
    V_S = mean over the axes in S of effect_S^2,       sum over nonempty S of V_S = Var(y)  (exact).

Shares V_S / Var(y) describe the declared grid; they are not probabilities and not uncertainty in the world.
Missing values are never imputed: a grid with a missing point is reported as undefined.
"""
import math
from itertools import combinations, product


def _check(values, shape):
    expected = 1
    for n in shape:
        if type(n) is not int or n < 1:
            raise ValueError("Every axis needs a positive integer number of levels")
        expected *= n
    if len(values) != expected:
        raise ValueError("A complete grid is required: no point may be missing")
    for index in product(*(range(n) for n in shape)):
        v = values.get(index)
        if v is None or type(v) not in (int, float, bool) or not math.isfinite(v):
            raise ValueError("Grid values must be finite numbers (missing values are not imputed)")


def decompose(values, shape):
    """values: {index tuple: number}, complete over the product of range(n) for n in shape.

    Returns dict(mean, variance, terms={axes tuple: variance}, marginal_means=[[per level] per axis],
    identity_gap). `terms` holds every nonempty subset of axes (2^k - 1 entries). The exact identity
    sum(terms) == variance holds up to floating-point rounding; `identity_gap` is their difference.
    """
    _check(values, shape)
    k = len(shape)
    points = list(values)
    n = len(points)
    mean = math.fsum(float(values[p]) for p in points) / n
    variance = math.fsum((float(values[p]) - mean) ** 2 for p in points) / n
    marginals = {(): {(): mean}}
    for size in range(1, k + 1):
        for axes in combinations(range(k), size):
            sums, counts = {}, {}
            for p in points:
                key = tuple(p[a] for a in axes)
                sums[key] = sums.get(key, 0.) + float(values[p])
                counts[key] = counts.get(key, 0) + 1
            marginals[axes] = {key: sums[key] / counts[key] for key in sums}
    terms = {}
    for size in range(1, k + 1):
        for axes in combinations(range(k), size):
            total = 0.
            for key in marginals[axes]:
                effect = 0.
                for r in range(size + 1):
                    for sub in combinations(range(size), r):
                        sub_axes = tuple(axes[i] for i in sub)
                        sub_key = tuple(key[i] for i in sub)
                        effect += (-1) ** (size - r) * marginals[sub_axes][sub_key]
                total += effect * effect
            terms[axes] = total / len(marginals[axes])
    gap = variance - math.fsum(terms.values())
    return dict(mean=mean, variance=variance, terms=terms, identity_gap=gap,
                marginal_means=[[marginals[(a,)][(i,)] for i in range(shape[a])] for a in range(k)])


def split_main_effect(level_means, mean, groups):
    """Exact split of one factor's main-effect variance into between-group and within-group parts.

    level_means: marginal mean per level; groups: group label per level. With e_l = m_l - mean and equal level
    weights, V = between + sum(within_g), where between = mean over levels of (group mean of e)^2 and
    within_g = (1/L) * sum over the levels in g of (e_l - group mean)^2.
    """
    if len(level_means) != len(groups):
        raise ValueError("One group label per level")
    levels = len(level_means)
    effects = [m - mean for m in level_means]
    by_group = {}
    for effect, group in zip(effects, groups):
        by_group.setdefault(group, []).append(effect)
    group_mean = {g: math.fsum(v) / len(v) for g, v in by_group.items()}
    between = math.fsum(len(v) * group_mean[g] ** 2 for g, v in by_group.items()) / levels
    within = {g: math.fsum((e - group_mean[g]) ** 2 for e in v) / levels for g, v in by_group.items()}
    return dict(between=between, within=within, total=math.fsum(e * e for e in effects) / levels)
