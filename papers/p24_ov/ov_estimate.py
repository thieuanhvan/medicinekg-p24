# -*- coding: utf-8 -*-
"""P24 objective validation: estimators (protocol section 4.7 = wave-2 protocol section 5) and agreement statistics.

  weighted(cells)  W_h = N_h/N; V = sum W_h^2 (1 - n_h/N_h) p~_h (1 - p~_h) / n_h, p~_h = (x_h + 0.5)/(n_h + 1);
                   Wilson with n_eff (original formula 30/09 11:32: p^(1-p^)/V; corrected 30/09 11:40: p~(1-p~)/V capped at n)
                   and the weighted Wald interval. Same code as p24_fix/page_check_wave2_analysis.weighted().
  wilson(x, n)
  agree(a, b)      observed agreement, Cohen kappa, Gwet AC1, PABAK, 2x2 table (binary items)
  cluster_boot     bootstrap 2,000 resamples of clusters (pages or entries), seed 20261105 (section 4.7, 5.2)
  chapman          N^ = (n1 + 1)(n2 + 1)/(m + 1) - 1 (Amendment 1, S9)

DECISIONS:
  E1  Bootstrap percentile interval: sorted values, indices int(0.025 B) and int(0.975 B) - 1, as wave 2;
      resamples where the statistic is undefined (NaN) are dropped and their number is returned.
  E2  The pooled kappa of a group of binary fields is computed on the concatenated items (one item = one
      (unit, field) pair); the cluster for the bootstrap is the page of the item.
"""
from __future__ import annotations

import math
import random
from collections import Counter

Z = 1.959964
SEED = 20261105
NBOOT = 2000


def wilson(x: float, n: float, z: float = Z):
    if n <= 0:
        return (float("nan"),) * 3
    p = min(max(x / n, 0.0), 1.0)
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return p, max(0.0, c - h), min(1.0, c + h)


def weighted(cells):
    """cells: iterable of (N_h, n_h, x_h). Returns dict p, V, n, neff_goc, ci_goc, neff_sua, ci_sua, wald (or None)."""
    cells = [c for c in cells if c[1] > 0]
    Nt = sum(c[0] for c in cells)
    n = sum(c[1] for c in cells)
    if not Nt:
        return None
    p = sum(N / Nt * x / k for N, k, x in cells)
    V = sum((N / Nt) ** 2 * (1 - k / N) * ((x + .5) / (k + 1)) * (1 - (x + .5) / (k + 1)) / k for N, k, x in cells)
    pt = sum(N / Nt * (x + .5) / (k + 1) for N, k, x in cells)
    if V <= 0:
        return dict(p=p, V=0.0, n=n, neff_goc=float("inf"), ci_goc=(p, p), neff_sua=float("inf"), ci_sua=(p, p), wald=(p, p))
    neff_goc = p * (1 - p) / V
    neff_sua = min(pt * (1 - pt) / V, n)
    ci = lambda ne: wilson(p * ne, ne)[1:] if ne > 0 else (0.0, 1.0)
    se = math.sqrt(V)
    return dict(p=p, V=V, n=n, neff_goc=neff_goc, ci_goc=ci(neff_goc), neff_sua=neff_sua, ci_sua=ci(neff_sua),
                wald=(max(0.0, p - Z * se), min(1.0, p + Z * se)))


def agree(a, b):
    n = len(a)
    if not n:
        return None
    t = Counter(zip(a, b))
    po = (t[(1, 1)] + t[(0, 0)]) / n
    pa, pb = sum(a) / n, sum(b) / n
    pe = pa * pb + (1 - pa) * (1 - pb)
    kappa = (po - pe) / (1 - pe) if pe < 1 else float("nan")
    pi = (pa + pb) / 2
    pe1 = 2 * pi * (1 - pi)
    ac1 = (po - pe1) / (1 - pe1) if pe1 < 1 else float("nan")
    return dict(n=n, po=po, kappa=kappa, ac1=ac1, pabak=2 * po - 1, t=t)


def cluster_boot(items, stat, seed: int = SEED, nboot: int = NBOOT):
    """items: list of (cluster_id, payload). stat(list_of_payloads) -> float. Returns (lo, hi, n_dropped)."""
    clusters = {}
    for c, x in items:
        clusters.setdefault(c, []).append(x)
    keys = sorted(clusters, key=str)
    if not keys:
        return float("nan"), float("nan"), 0
    rng = random.Random(seed)
    vals, dropped = [], 0
    for _ in range(nboot):
        pick = [keys[rng.randrange(len(keys))] for _ in keys]
        sample = [x for k in pick for x in clusters[k]]
        v = stat(sample)
        if v is None or v != v:
            dropped += 1
            continue
        vals.append(v)
    if not vals:
        return float("nan"), float("nan"), dropped
    vals.sort()
    return vals[int(.025 * len(vals))], vals[max(int(.975 * len(vals)) - 1, 0)], dropped


def _agree_table(n11, n10, n01, n00):
    n = n11 + n10 + n01 + n00
    if not n:
        return None
    po = (n11 + n00) / n
    pa, pb = (n11 + n10) / n, (n11 + n01) / n
    pe = pa * pb + (1 - pa) * (1 - pb)
    pi = (pa + pb) / 2
    pe1 = 2 * pi * (1 - pi)
    return {"po": po, "kappa": (po - pe) / (1 - pe) if pe < 1 else float("nan"),
            "ac1": (po - pe1) / (1 - pe1) if pe1 < 1 else float("nan"), "pabak": 2 * po - 1}


def agree_boot_all(items, keys=("kappa", "ac1", "pabak", "po"), seed: int = SEED, nboot: int = NBOOT):
    """items: list of (cluster, (a, b)). Page-cluster bootstrap of agree() indices; the same resamples as
    cluster_boot() (same rng calls), computed from per-cluster 2x2 counts. Returns {key: (lo, hi, n_dropped)}."""
    cl = {}
    for c, (a, b) in items:
        t = cl.setdefault(c, [0, 0, 0, 0])
        t[(0 if a else 2) + (0 if b else 1)] += 1
    ks = sorted(cl, key=str)
    if not ks:
        return {k: (float("nan"), float("nan"), 0) for k in keys}
    rng = random.Random(seed)
    vals = {k: [] for k in keys}
    drop = Counter()
    for _ in range(nboot):
        s = [0, 0, 0, 0]
        for _k in ks:
            t = cl[ks[rng.randrange(len(ks))]]
            s[0] += t[0]; s[1] += t[1]; s[2] += t[2]; s[3] += t[3]
        g = _agree_table(*s)
        for k in keys:
            v = g[k] if g else None
            if v is None or v != v:
                drop[k] += 1
            else:
                vals[k].append(v)
    out = {}
    for k in keys:
        v = sorted(vals[k])
        out[k] = (v[int(.025 * len(v))], v[max(int(.975 * len(v)) - 1, 0)], drop[k]) if v else (float("nan"), float("nan"), drop[k])
    return out


def agree_boot(items, key: str, seed: int = SEED, nboot: int = NBOOT):
    """items: list of (cluster, (a, b)). Bootstrap CI of agree()[key] by cluster."""
    return agree_boot_all(items, (key,), seed, nboot)[key]


def chapman(n1: int, n2: int, m: int) -> float:
    return (n1 + 1) * (n2 + 1) / (m + 1) - 1
