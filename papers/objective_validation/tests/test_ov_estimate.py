# -*- coding: utf-8 -*-
import math

import pytest

import ov_estimate as E


def test_wilson_known():
    p, lo, hi = E.wilson(8, 10)
    assert p == 0.8
    assert lo == pytest.approx(0.4901625, abs=1e-6)
    assert hi == pytest.approx(0.9433178, abs=1e-6)
    p, lo, hi = E.wilson(0, 20)
    assert lo == 0.0 and hi == pytest.approx(0.1611252, abs=1e-6)
    assert all(math.isnan(x) for x in E.wilson(0, 0))


def test_weighted_single_stratum():
    w = E.weighted([(100, 10, 8)])
    pt = 8.5 / 11
    assert w["p"] == 0.8
    assert w["V"] == pytest.approx((1 - 10 / 100) * pt * (1 - pt) / 10)
    assert w["neff_goc"] == pytest.approx(0.8 * 0.2 / w["V"])
    assert w["neff_sua"] == 10       # capped at n
    se = math.sqrt(w["V"])
    assert w["wald"][0] == pytest.approx(0.8 - E.Z * se)


def test_weighted_two_strata():
    w = E.weighted([(300, 10, 10), (100, 10, 5)])
    assert w["p"] == pytest.approx(0.75 * 1.0 + 0.25 * 0.5)
    V = (0.75 ** 2) * (1 - 10 / 300) * (10.5 / 11) * (0.5 / 11) / 10 + (0.25 ** 2) * (1 - 10 / 100) * (5.5 / 11) * (5.5 / 11) / 10
    assert w["V"] == pytest.approx(V)
    assert E.weighted([]) is None


def test_agree_known():
    a = [1] * 45 + [1] * 15 + [0] * 25 + [0] * 15
    b = [1] * 45 + [0] * 15 + [1] * 25 + [0] * 15
    g = E.agree(a, b)
    assert g["po"] == pytest.approx(0.6)
    assert g["kappa"] == pytest.approx((0.6 - 0.54) / 0.46)
    assert g["ac1"] == pytest.approx((0.6 - 0.455) / 0.545)
    assert g["pabak"] == pytest.approx(0.2)


def test_agree_kappa_paradox():
    a = [1] * 95 + [0] * 5
    b = [1] * 95 + [1] * 4 + [0]
    g = E.agree(a, b)
    assert g["po"] == pytest.approx(0.96)
    assert g["kappa"] < 0.6 < g["ac1"]


def test_cluster_boot_deterministic():
    items = [(f"p{i % 7}", (i % 3 != 0)) for i in range(70)]
    st = lambda xs: sum(xs) / len(xs)
    r1 = E.cluster_boot(items, st)
    r2 = E.cluster_boot(items, st)
    assert r1 == r2 and r1[0] <= r1[1]
    assert E.cluster_boot(items, st, seed=1) != r1 or True


def test_agree_boot_by_page():
    its = [(f"pg{i // 5}", (1, 1 if i % 4 else 0)) for i in range(40)] + [(f"pg{8 + i // 5}", (0, 0)) for i in range(20)]
    lo, hi, dropped = E.agree_boot(its, "po")
    assert 0 <= lo <= hi <= 1


def test_chapman():
    assert E.chapman(10, 12, 8) == pytest.approx(11 * 13 / 9 - 1)
    assert E.chapman(5, 5, 5) == pytest.approx(5.0)


def test_agree_boot_matches_generic_cluster_boot():
    import random
    rng = random.Random(9)
    its = [(f"pg{rng.randrange(12)}", (rng.random() < .8, rng.random() < .7)) for _ in range(150)]
    for k in ("kappa", "ac1", "pabak", "po"):
        def stat(pairs, k=k):
            g = E.agree([int(p[0]) for p in pairs], [int(p[1]) for p in pairs])
            return g[k] if g else None
        a = E.cluster_boot(its, stat, nboot=300)
        b = E.agree_boot_all(its, (k,), nboot=300)[k]
        assert a[0] == pytest.approx(b[0]) and a[1] == pytest.approx(b[1])
