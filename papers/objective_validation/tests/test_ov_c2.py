# -*- coding: utf-8 -*-
import importlib
import random
import sys

import pytest

import ov_c2 as C2
import ov_match
import ov_norm as N
from conftest import FIXDIR
from ov_c1 import Text


class StubCH:
    def __init__(self, rm, syn=None):
        self.rm, self.syn = rm, syn or {}

    def _k(self, t):
        k = self.rm.ma(t)
        return {"S:" + self.syn.get(k, k)}

    def nguoi(self, loai, text):
        return self._k(text)

    def do_thi(self, loai, node_id, name):
        return self._k(name)


@pytest.fixture(scope="module")
def rm():
    sys.path.insert(0, str(FIXDIR))
    return importlib.import_module("recall_match")


@pytest.fixture()
def M(rm):
    return ov_match.Matcher(rm, StubCH(rm, {"CAM_THAO": "KV_CT", "QUOC_LAO": "KV_CT"}))


def F(s, g, o, **kw):
    return {"chu_the": s, "doi_tuong": o, "group": g, "quan_he": g, **kw}


def test_support_concept_and_subject(M):
    a = F("Bài 1", "COMPOSED_OF", "Cam thảo")
    assert C2.support(a, [F("Phương khác", "COMPOSED_OF", "Quốc lão")], M)          # same concept, formula subject free
    assert not C2.support(a, [F("Bài 1", "TREATED_BY", "Cam thảo")], M)
    assert not C2.support(a, None, M)
    h = F("Bạch chỉ", "ENTERS_MERIDIAN", "Phế")
    assert not C2.support(h, [F("Xuyên khung", "ENTERS_MERIDIAN", "Phế")], M)       # herb subject must match (M2)
    assert C2.support(h, [F("bạch chỉ", "ENTERS_MERIDIAN", "Phế")], M)


def test_rel_group():
    from ov_common import rel_group
    assert rel_group("INDICATED_FOR·bang8") == rel_group("LISTED_IN_INDEX_GROUP") == rel_group("INDICATED_FOR") == "INDICATED_FOR"
    assert rel_group("TMProhibition") == rel_group("cấm dùng") == "CAM"
    assert rel_group("FOO") == ""


TC_GOOD = [N.norm_l1("Lấy cam thảo tám phân và gừng sống sắc uống").split()]


def vals(*xs):
    return [{"kind": "text", "text": x} for x in xs]


def test_e1_first(M):
    f = F("Bài 1", "COMPOSED_OF", "Nhân sâm")
    tb = Text("cam thảo gừng sống")
    # value nowhere on T_C (s >= 0.35) and not in T_B at L2 -> E1, even if E2 would also hold
    ref = [F("Bài 1", "TREATED_BY", "Nhân sâm")]
    assert C2.error_type(f, vals("Nhân sâm"), ref, [], M, tb, TC_GOOD)[0] == "E1"
    # same, but printed in T_B at L2 -> not E1; ends equal under another relation -> E2
    tb2 = Text("nhan sam cam thảo")
    assert C2.error_type(f, vals("Nhân sâm"), ref, [], M, tb2, TC_GOOD)[0] == "E2"
    # no T_C at all -> E1 cannot hold
    assert C2.error_type(f, vals("Nhân sâm"), ref, [], M, tb, [])[0] == "E2"


def test_e3_with_arbiter(M):
    f = F("Bài 1", "COMPOSED_OF", "cam thảo")
    ref = [F("Bài 1", "COMPOSED_OF", "cam thải")]
    code, ex = C2.error_type(f, vals("cam thảo"), ref, [], M, Text("cam thảo"), TC_GOOD)
    assert code == "E3" and ex["winner"] == "A"
    tc_b = [N.norm_l1("Lấy cam thải tám phân").split()]
    code, ex = C2.error_type(f, vals("cam thảo"), ref, [], M, Text("cam thảo"), tc_b)
    assert code == "E1" or (code == "E3" and ex["winner"] == "B")
    code, ex = C2.error_type(f, vals("cam thảo"), ref, [], M, Text("cam thảo"), [N.norm_l1("cam thảo cam thải").split()])
    assert code == "E3" and ex["winner"] == "undecided"


def test_e4_e5_e0(M):
    f = F("Bài 1", "COMPOSED_OF", "gừng sống")
    tb = Text("gừng sống")
    other = [F("Bài 2", "COMPOSED_OF", "gừng sống")]
    assert C2.error_type(f, vals("gừng sống"), [], other, M, tb, TC_GOOD)[0] == "E4"
    assert C2.error_type(f, vals("gừng sống"), [], [], M, tb, TC_GOOD)[0] == "E5"
    near = [F("Bài 1", "COMPOSED_OF", "gừng khô nướng")]      # same relation, Jaccard 1/4 < 0.3 -> not near
    assert C2.error_type(f, vals("gừng sống"), near, [], M, tb, TC_GOOD)[0] == "E5"
    near = [F("Bài 1", "COMPOSED_OF", "gừng già")]            # Jaccard 1/3 -> near, levenshtein > 0.2 -> E0
    assert C2.error_type(f, vals("gừng sống"), near, [], M, tb, TC_GOOD)[0] == "E0"


def test_supported_after():
    assert C2.supported_after(True, "", {})
    assert C2.supported_after(False, "E5", {})
    assert C2.supported_after(False, "E3", {"winner": "A"})
    assert not C2.supported_after(False, "E3", {"winner": "B"})
    assert not C2.supported_after(False, "E3", {"winner": "undecided"})
    assert C2.supported_upper(False, "E3", {"winner": "undecided"})
    for e in ("E1", "E2", "E4", "E0"):
        assert not C2.supported_after(False, e, {}) and not C2.supported_upper(False, e, {})


def test_h2_primary_uses_raw_when_flagged():
    rows = [{"sach": "NDTH", "quan_he": "X", "sup_raw": False, "sup_after": True, "sup_upper": True},
            {"sach": "DTL", "quan_he": "Y", "sup_raw": True, "sup_after": True, "sup_upper": True}]
    strata = {("NDTH", "X"): (100, 1), ("DTL", "Y"): (100, 1)}
    r = C2.h2(rows, strata, set())
    assert r["primary"]["weighted"]["p"] == 1.0
    r = C2.h2(rows, strata, {"NDTH"})
    assert r["primary"]["weighted"]["p"] == 0.5 and r["after"]["weighted"]["p"] == 1.0


def test_s8_subset():
    rows = [{"sach": "A", "quan_he": "x", "dot": "2", "sup_raw": True, "sup_after": True, "sup_upper": True},
            {"sach": "B", "quan_he": "y", "dot": "1", "sup_raw": False, "sup_after": False, "sup_upper": False}]
    r = C2.s8_subset(rows, {("A", "x"): (300, 1), ("B", "y"): (100, 1)}, set())
    assert r["n"] == 1 and r["strata_without_new"] == {("B", "y"): 0.25}
    assert r["est"]["primary"]["weighted"]["p"] == 1.0


def test_relation_matrix_and_dice(M):
    A = {"u": [F("Bài", "COMPOSED_OF", "Gừng"), F("Bài", "HAS_SYMPTOM", "ho"), F("Bài", "COMPOSED_OF", "Nghệ")]}
    R = {"u": [F("Bài", "COMPOSED_OF", "gừng"), F("Bài", "INDICATED_FOR", "ho")]}
    t = C2.relation_matrix(A, R, M)
    assert t[("COMPOSED_OF", "COMPOSED_OF")] == 1 and t[("HAS_SYMPTOM", "INDICATED_FOR")] == 1 and t[("COMPOSED_OF", "(none)")] == 1
    d = C2.dice_units(A, R, M)
    assert d["n_pairs"] == 1 and d["pooled"]["dice"] == pytest.approx(2 / 5)


def test_noise_kinds_deterministic():
    r1, r2 = random.Random(20261105), random.Random(20261105)
    assert C2.noise_tone("cam thảo", r1) == C2.noise_tone("cam thảo", r2)
    rng = random.Random(1)
    for _ in range(20):
        n = C2.noise_tone("cam thảo", rng)
        assert n != "cam thảo" and N.norm_l2(n) == N.norm_l2("cam thảo")
    rng = random.Random(2)
    n = C2.noise_syllable("cam thảo", rng, ["gừng", "nghệ", "cam"])
    assert n != "cam thảo" and len(n.split()) == 2
    n = C2.noise_digit("12 g", random.Random(3))
    assert n != "12 g" and n.endswith(" g") and n[:2].isdigit()
    assert C2.noise_digit("ba chỉ", random.Random(3)) is None


def test_set_tone():
    assert C2._set_tone("thảo", "\u0301") == "tháo"
    assert C2._set_tone("cam", "\u0300") == "càm"
    assert C2._set_tone("quế", "") == "quê"
    assert C2._set_tone("hoa", "\u0300") == "hòa"


def test_s7_flag():
    tc = N.norm_l1("Cam thảo tám phân, gừng sống ba lát, Bạch truật hai đồng cân").split()
    per = {"NDTH": [("cam thảo", "vi", "img", tc), ("gừng sống", "vi", "img", tc), ("Bạch truật", "vi", "img", tc)]}
    r = C2.s7_calibration(per, ["bạch", "gừng", "nghệ", "sâm"])
    g = r["NDTH"]["by_kind"]["(gop)"]
    assert r["NDTH"]["n_values"] == 3 and g["n"] >= 3
    assert g["noisy"][0] == 0 and not r["NDTH"]["flag"]
    # a T_C that holds the noisy forms only -> the arbiter picks noise -> flag
    r2 = C2.s7_calibration({"HN": [("ab", "vi", "i", ["xy"])]}, ["xy"], threshold=0.10)
    assert set(r2["HN"]) >= {"flag", "n_values"}


def test_closed_and_open_fields():
    recA = {"muc": [{"so": 1, "tieu_de": "Trúng phong cấm khẩu", "phuong": [{"vi": ["Gừng", "Cam thảo"], "duong_dung": "uong",
                                                                          "cam_ky": [{"nguyen_van": "kiêng gió"}]}]}]}
    recB = {"muc": [{"so": 1, "tieu_de": "Trúng phong cấm khẩu", "phuong": [{"vi": [{"ten": "Gừng"}, {"ten": "Cam thảo"}], "duong_dung": "xoa"}]}]}
    items = C2.closed_items("NDTH", recA, recB, "img", ov_match.align_entries, ov_match.align_values)
    f = {x[0] for x in items}
    assert {"loi_cam", "duong_dung", "o_gia_tri"} <= f
    lc = [x for x in items if x[0] == "loi_cam"][0]
    assert lc[2:] == (1, 0)
    dd = [x for x in items if x[0] == "duong_dung"]
    assert len(dd) == 16 and sum(a for _, _, a, _ in dd) == 1 and sum(b for _, _, _, b in dd) == 1
    s = C2.closed_summary(items)
    assert "(gop)" in s and s["(gop)"]["n_pages"] == 1
    opens = C2.open_values("NDTH", recA, recB, ov_match.align_entries, ov_match.align_values)
    o = C2.open_summary(opens)
    assert o["tieu_de"]["eq_l01"] == 1.0
    assert o["ten_vi"]["n"] == 2   # NDTH herb objects {"ten"} are read like strings


def test_meridian_items_hn():
    rec = {"kinh": [{"ten": "Thủ Thái âm Phế kinh", "tang_phu": "Phế", "thuoc": {"bo": ["Nhân sâm"], "dan_kinh": ["Bạch chỉ (đi lên)"]}}]}
    m = C2.meridian_items(rec)
    assert m[(N.norm_l1("Nhân sâm"), "PHE")] == {"bo"}
    assert (N.norm_l1("Bạch chỉ"), "PHE") in m
