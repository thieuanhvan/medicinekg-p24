# -*- coding: utf-8 -*-
import importlib
import sys

import pytest

import ov_c3 as C3
import ov_match
import ov_norm as N
import ov_report
from conftest import P24FIX


@pytest.fixture(scope="module")
def rm():
    sys.path.insert(0, str(P24FIX))
    return importlib.import_module("recall_match")


class StubCH:
    def __init__(self, rm):
        self.rm = rm

    def nguoi(self, loai, text):
        return {"S:" + self.rm.ma(text)}

    def do_thi(self, loai, node_id, name):
        return {"S:" + self.rm.ma(name)}


def test_align_values_greedy():
    out = ov_match.align_values(["Cam thảo", "Gừng", "Bạch truật"], ["Gừng", "Cam thão", "Nghệ"])
    assert sorted((i, j) for i, j, _ in out) == [(0, 1), (1, 0)]


def test_align_entries_number_then_title():
    A = [{"id": "a1", "book": "NDTH", "pages": {50}, "no": "1", "title": "trúng phong"},
         {"id": "a2", "book": "NDTH", "pages": {50}, "no": "", "title": "cấm khẩu không nói"}]
    B = [{"id": "b2", "book": "NDTH", "pages": {50}, "no": "9", "title": "Cấm khẩu không nói được"},
         {"id": "b1", "book": "NDTH", "pages": {50, 51}, "no": "1", "title": "khác hẳn"},
         {"id": "b3", "book": "HN", "pages": {50}, "no": "1", "title": "trúng phong"}]
    assert ov_match.align_entries(A, B) == {"a1": "b1", "a2": "b2"}


def test_dice():
    d = ov_match.dice(3, 4, 6)
    assert d["dice"] == pytest.approx(0.6) and d["a_in_b"] == 0.75 and d["b_in_a"] == 0.5


def K(rm, ch, *facts):
    rows = [{"row_id": "r", "fact_key": f"k{i}", "quan_he": q, "chu_the_id": "", "chu_the": s, "doi_tuong_id": "", "doi_tuong": o}
            for i, (s, q, o) in enumerate(facts)]
    return C3.prepare_k(rows, rm, ch)


def test_recall_entry_basic(rm):
    ch = StubCH(rm)
    k = K(rm, ch, ("Bài", "COMPOSED_OF", "Gừng"), ("Bài", "COMPOSED_OF", "Cam thảo"), ("Bài", "TMProhibition", "đồ sắt"))
    B = [{"chu_the": "Bài", "quan_he": "COMPOSED_OF", "doi_tuong": "gừng"},
         {"chu_the": "Bài", "quan_he": "cấm dùng", "doi_tuong": "đồ sắt"},
         {"chu_the": "Bài", "quan_he": "COMPOSED_OF", "doi_tuong": "Nghệ vàng"}]
    r = C3.recall_entry(B, k, rm, ch, [])
    assert r["nB"] == 3 and r["nR"] == 3 and r["matched_R"] == 2 and r["auto_all"] == 2 and r["fab"] == 0
    assert C3.recall_entry(None, k, rm, ch, [])["b_thieu"]


def test_recall_fabricated_and_near(rm):
    ch = StubCH(rm)
    k = K(rm, ch, ("Bài", "COMPOSED_OF", "Cam thảo nướng"))
    tc = [N.norm_l1("Bài thuốc Cam thảo nướng sắc uống").split()]
    B = [{"chu_the": "Xyzw qrst", "quan_he": "COMPOSED_OF", "doi_tuong": "Hoàng liên đắng"},     # not on T_C -> fabricated
         {"chu_the": "Bài", "quan_he": "COMPOSED_OF", "doi_tuong": "Cam thảo nung"}]             # near pair, A's reading wins
    r = C3.recall_entry(B, k, rm, ch, tc)
    assert r["fab"] == 1 and r["nR"] == 1 and r["auto_R"] == 0 and r["adj_A"] == 1 and r["matched_R"] == 1
    assert r["auto_all"] == 0      # lower bound: automatic only, on all of B_F


def test_recall_summary_and_h4():
    per = {"r1": {"b_thieu": False, "matched_R": 7, "nR": 10, "auto_all": 6, "nB": 11, "fab": 1, "adj_A": 1, "adj_B": 0,
                  "adj_und": 0, "n1": 9, "m_chapman": 7},
           "r2": {"b_thieu": False, "matched_R": 1, "nR": 2, "auto_all": 1, "nB": 2, "fab": 0, "adj_A": 0, "adj_B": 0,
                  "adj_und": 0, "n1": 3, "m_chapman": 1}}
    s = C3.recall_summary(per, {"r1": "HN", "r2": "DTL"})
    g = s["(gop)"]
    assert g["recall"][0] == pytest.approx(8 / 12) and g["lower"][0] == pytest.approx(7 / 13)
    assert g["chapman"] == pytest.approx((10 * 11 / 8 - 1) + (4 * 3 / 2 - 1))
    assert g["entry_weighted"] == pytest.approx((0.7 + 0.5) / 2)
    assert C3.h4(s) == "yeu"


def test_lexical(rm):
    ch = StubCH(rm)
    k = K(rm, ch, ("Bài", "COMPOSED_OF", "Cam thảo"))
    for x in k:
        x["_khoa"] = {"KV_CT"}
    herb = {N.norm_l1("cam thảo"): {"KV_CT"}, N.norm_l1("bạch truật"): {"KV_BT"}}
    r = C3.lexical("Dùng cam thảo, bạch truật, vào kinh Phế", k, herb, ch)
    assert r == {"herb_occ": 2, "herb_miss": 1, "kinh_occ": 1, "kinh_miss": 1}


def test_report_has_all_placeholders(tmp_path):
    R = {"model": {"model": "m", "revision": "r"}, "c1": {}, "c2": {}, "c3": {}, "s7": {}, "arbiter": {}}
    names = {k for k, _ in ov_report.placeholders(R)}
    need = {"[[OV_MODEL_B]]", "[[OV_SUPPORT]]", "[[OV_SUPPORT_CI]]", "[[OV_SUPPORT_CI_REG]]", "[[OV_SUPPORT_NDTH]]", "[[OV_SUPPORT_HN]]",
            "[[OV_SUPPORT_HNTY]]", "[[OV_SUPPORT_DTL]]", "[[OV_AB_KAPPA]]", "[[OV_AB_AC1]]", "[[OV_AB_PABAK]]", "[[OV_AB_TABLE]]",
            "[[OV_AB_OPEN_FIELDS]]", "[[OV_R1_B_KAPPA]]", "[[OV_R1_B_AC1]]", "[[OV_RESOLUTION]]", "[[OV_ONPAGE_BY_BOOK]]",
            "[[OV_ERROR_TYPES]]", "[[OV_RELATION_MATRIX]]", "[[OV_THRESHOLD_OUTCOME]]", "[[RECALL_N_ENTRIES]]", "[[RECALL_N_PAGES]]",
            "[[RECALL_N_FACTS]]", "[[RECALL_ALL]]", "[[RECALL_NDTH]]", "[[RECALL_HN]]", "[[RECALL_HNTY]]", "[[RECALL_DTL]]",
            "[[RECALL_LOWER]]", "[[RECALL_BR]]", "[[RECALL_GRAPH_ONLY]]", "[[RECALL_MISSED_TYPES]]", "[[OV_C1A_K1]]",
            "[[OV_C1_CLASS_COUNTS]]", "[[OV_C1B]]", "[[OV_LOADER_STRING_FIDELITY]]", "[[OV_SUPPORT_BF]]", "[[OV_SUPPORT_NEW206]]",
            "[[OV_ARBITER_CALIB]]", "[[OV_ARBITER_FALLBACK]]", "[[OV_C1B_PARTIAL]]", "[[OV_DTL_VERBATIM_SHARE]]",
            "[[RECALL_CHAPMAN]]", "[[RECALL_ENTRY_WEIGHTED]]"}
    assert need <= names
    ov_report.write_report(R, tmp_path / "r.md")
    assert "Luật 1" in (tmp_path / "r.md").read_text(encoding="utf-8")


def test_cached_jac_equals_recall_match(rm):
    m = ov_match.Matcher(rm, StubCH(rm))
    for a, b in [("Cam thảo", "cam thao nuong"), ("", "x"), ("Đương quy", "đương qui"), ("a b c", "c d")]:
        assert m.jac(a, b) == rm.jac(a, b) and m.ma(a) == rm.ma(a)


def test_align_entries_same_number_two_chapters():
    A = [{"id": "a", "book": "NDTH", "pages": {64}, "no": "1", "title": "Nuốt chua"}]
    B = [{"id": "x", "book": "NDTH", "pages": {64}, "no": "1", "title": "Ợ hơi"},
         {"id": "y", "book": "NDTH", "pages": {64}, "no": "1", "title": "Nuốt chua"}]
    assert ov_match.align_entries(A, B) == {"a": "y"}
