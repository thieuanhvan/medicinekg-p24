# -*- coding: utf-8 -*-
import ov_c1 as C1
from ov_c1 import MATCH, NOTFOUND, PARTIAL, Text


def v(text, kind="text", **kw):
    return {"kind": kind, "text": text, **kw}


def test_match_l0_l1():
    T = Text("Lấy Hoàng kỳ, Cam thảo sắc uống")
    assert C1.match_value(v("cam thảo"), T) == (MATCH, "")
    assert C1.match_value(v("hoàng kì"), T) == (MATCH, "")       # L1 i/y


def test_partial_l2():
    T = Text("Lấy Hoàng kỳ, Cam thảo sắc uống")
    assert C1.match_value(v("cam thao"), T) == (PARTIAL, "lech_dau")


def test_partial_half_run():
    T = Text("dùng rễ cây gai tươi giã nát")
    assert C1.match_value(v("rễ cây gai khô"), T) == (PARTIAL, "mot_phan_chu")   # 3/4 contiguous
    # run only of function words -> not partial
    assert C1.match_value(v("và với cỏ xước"), Text("và với nhau")) == (NOTFOUND, "")
    # run shorter than half
    assert C1.match_value(v("rễ ba bốn năm"), T) == (NOTFOUND, "")


def test_quantity_kinds():
    T = Text("Cam thảo 8 g, Gừng ba lát")
    assert C1.match_value(v("8 g", "luong", q=(8.0, "g")), T) == (MATCH, "")
    assert C1.match_value(v("8 gam", "luong", q=(8.0, "g")), T) == (MATCH, "")
    assert C1.match_value(v("8 lạng", "luong", q=(8.0, "lạng")), T) == (PARTIAL, "lech_luong")
    assert C1.match_value(v("ba quả", "luong", q=(3.0, "quả")), T) == (PARTIAL, "lech_luong")
    assert C1.match_value(v("năm chén", "luong", q=(5.0, "chén")), T) == (NOTFOUND, "")


def test_meridian_value():
    T = Text("Bạch chỉ vào kinh Phế")
    assert C1.match_value(v("Thủ Thái âm Phế", "kinh", kinh="PHE"), T) == (MATCH, "")
    assert C1.match_value(v("x", "kinh", kinh="PHE"), Text("vao kinh phe")) == (PARTIAL, "lech_dau")
    assert C1.match_value(v("x", "kinh", kinh="THAN"), T) == (NOTFOUND, "")


def test_event_level():
    assert C1.event_label([MATCH, MATCH]) == MATCH
    assert C1.event_label([MATCH, PARTIAL]) == PARTIAL
    assert C1.event_label([PARTIAL, NOTFOUND]) == NOTFOUND
    assert C1.event_label([]) == C1.NOVALUE


def test_true_page():
    vals = [v("cam thảo"), v("gừng")]
    pages = [(10, Text("cam thảo")), (11, Text("gừng cam thảo")), (12, Text("gừng cam thảo"))]
    assert C1.true_page(vals, pages) == 11
    pages = [(10, Text("cam thảo")), (11, Text("gừng"))]
    assert C1.true_page(vals, pages) == 10          # tie on 1 value: earliest
    assert C1.true_page(vals, [(10, Text("xyz"))]) is None
    assert C1.true_page(vals, [(9, None), (10, Text("gừng"))]) == 10


def test_k_class():
    assert C1.k_class("NDTH", "COMPOSED_OF", True) == "K1"
    assert C1.k_class("NDTH", "COMPOSED_OF", False) == "K2"
    assert C1.k_class("NDTH", "TREATED_BY", True) == "K2"
    assert C1.k_class("HN", "ACTS_ON_MERIDIAN", True) == "K1"
    assert C1.k_class("HN", "COMPOSED_OF", True) == "K2"
    assert C1.k_class("HNTY", "TMProhibition", True) == "K2"
    assert C1.k_class("DTL", "INDICATED_FOR·bang8", False) == "K2"
    assert C1.k_class("DTL", "INDICATED_FOR·muc", False) == "K3"
    assert C1.k_class("DTL", "COMPOSED_OF", False) == "K3"


def test_values_of():
    nodes = {"VI_SAT": {"node_name": "Sắt"}}
    f = {"quan_he": "COMPOSED_OF", "chu_the": "cam mũi — phương 3", "doi_tuong": "Tóc rối", "chu_the_id": "P", "doi_tuong_id": "VI_TOC"}
    vals = C1.values_of(f, {"quantity": "8 g"}, nodes)
    assert [x["kind"] for x in vals] == ["vi", "luong"] and vals[1]["q"] == (8.0, "g")
    vals = C1.values_of(f, {"quantity": "bằng nhau"}, nodes)
    assert vals[1]["kind"] == "text"
    f = {"quan_he": "TREATED_BY", "chu_the": "âm hộ sưng", "doi_tuong": "phương 2", "chu_the_id": "C", "doi_tuong_id": "P"}
    assert [x["text"] for x in C1.values_of(f, {}, nodes)] == ["âm hộ sưng"]       # structural formula name dropped
    f = {"quan_he": "ACTS_ON_MERIDIAN", "chu_the": "Bạch giao", "doi_tuong": "Thủ Thái âm Phế", "chu_the_id": "VI_BG",
         "doi_tuong_id": "KINH_THU_THAI_AM_PHE"}
    vals = C1.values_of(f, {"role": "bo"}, nodes)
    assert [x["kind"] for x in vals] == ["vi", "kinh", "vai"] and vals[2]["text"] == "bổ"
    f = {"quan_he": "VARIANT_OF", "chu_the": "X (gia giảm: ho)", "doi_tuong": "X", "chu_the_id": "V", "doi_tuong_id": "B"}
    vals = C1.values_of(f, {"condition": "ho"}, nodes, {"V": {"Cam thảo", "Gừng"}, "B": {"Cam thảo"}})
    assert [x["text"] for x in vals] == ["Gừng", "ho"]
    f = {"quan_he": "TMProhibition", "chu_the": "p", "doi_tuong": "", "chu_the_id": "P", "doi_tuong_id": ""}
    assert C1.values_of(f, {"herb_id": "VI_SAT"}, nodes)[0]["text"] == "Sắt"
    assert C1.values_of(f, {"description": "đồ sắt"}, nodes)[0]["text"] == "đồ sắt"


def test_run_c1_scopes_and_uncheckable():
    facts = [{"row_id": "r1", "sach": "NDTH", "quan_he": "COMPOSED_OF", "unit_id": "u", "anh_trang": "i2", "trang": "50"},
             {"row_id": "r2", "sach": "NDTH", "quan_he": "COMPOSED_OF", "unit_id": "w", "anh_trang": "i9", "trang": "70"}]
    values = {"r1": [v("cam thảo")], "r2": [v("gừng")]}
    unit_pages = {"u": [(49, "i1"), (50, "i2")], "w": [(70, "i9")]}
    tb = {"i1": "cam thảo", "i2": "sắc uống", "i9": None}
    rows = C1.run_c1(facts, values, unit_pages, tb, {"u": "cam thảo"}, {})
    r1, r2 = rows
    assert r1["c1b_entry"] == MATCH and r1["c1b_page"] == NOTFOUND
    assert r1["true_page"] == 49 and r1["page_distance"] == -1 and r1["class"] == "K1" and r1["c1a"] == MATCH
    assert r2["c1b_entry"] == C1.UNCHECKABLE and r2["class"] == "K2"


def test_domain_cells():
    rows = [{"sach": "A", "quan_he": "x", "ok": 1, "d": 1}, {"sach": "A", "quan_he": "x", "ok": 0, "d": 1},
            {"sach": "A", "quan_he": "x", "ok": 0, "d": 0}, {"sach": "A", "quan_he": "x", "ok": 0, "d": 0}]
    cells = C1.domain_cells(rows, {("A", "x"): (400, 4)}, lambda r: r["d"], lambda r: r["ok"])
    assert cells == [(200.0, 2, 1)]
