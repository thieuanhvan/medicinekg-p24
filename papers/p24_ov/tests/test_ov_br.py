# -*- coding: utf-8 -*-
import csv

import ov_br
from ov_common import rel_group


def test_b_record_fixed_fields():
    parsed = {"quyen": "I", "muc": [{"so": 1, "phuong": [{"vi": [{"ten": "Gừng"}, {"ten": "Nghệ", "vai_tro": "quan"}]}]}]}
    r = ov_br.b_record("NDTH", "data/sources/books/ndth/pages/pdf-045.jpg", parsed, None)
    assert r["trang_pdf"] == 45 and r["ghi_chu"] == ""
    assert r["muc"][0]["phuong"][0]["vi"] == ["Gừng", {"ten": "Nghệ", "vai_tro": "quan"}]
    r = ov_br.b_record("HN", "data/sources/books/hnghia/pages/pdf-418.jpg", {"phan": "phuong"}, {"tac_pham": "T", "ma_nguon": "HNGTYT_TT501"})
    assert r["trang_pdf"] == 418 and r["ma_nguon"] == "HNGTYT_TT501" and r["tac_pham"] == "T"


def _w(p, cols, rows):
    with p.open("w", encoding="utf-8-sig", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=cols)
        w.writeheader()
        w.writerows(rows)


def test_graph_facts_filters(tmp_path):
    g = tmp_path / "data/graph"
    g.mkdir(parents=True)
    _w(g / "nodes.csv", ["node_id", "node_name"], [{"node_id": "P1", "node_name": "Bài một"}, {"node_id": "VI_G", "node_name": "Gừng"}])
    cols = ["source", "predicate", "target", "ma_nguon", "quyen", "chuong", "muc", "trang", "cach_lay", "vai_tro", "luong", "dieu_kien", "trang_thai_dong"]
    base = {"source": "P1", "target": "VI_G", "quyen": "I", "chuong": "c", "muc": "1", "cach_lay": "may_sinh", "vai_tro": "", "luong": "",
            "dieu_kien": "", "trang_thai_dong": "active"}
    _w(g / "edges.csv", cols, [dict(base, predicate="GOM", ma_nguon="NDTH_TT501", trang="50"),
                               dict(base, predicate="GOM", ma_nguon="NDTH_TT501", trang="99"),            # page outside S_C2
                               dict(base, predicate="GOM", ma_nguon="NDTH_TT501", trang="50", cach_lay="trich_tay"),   # BR-2
                               dict(base, predicate="GOM", ma_nguon="DTL", trang="50"),                   # not a P2 book
                               dict(base, predicate="THUOC_BENH", ma_nguon="NDTH_TT501", trang="50"),     # not a fact relation
                               dict(base, predicate="GOM", ma_nguon="NDTH_TT501", trang="50", trang_thai_dong="deprecated")])
    fs = ov_br.graph_facts(tmp_path, {"NDTH": {50}})
    assert len(fs) == 1 and fs[0]["quan_he"] == "COMPOSED_OF" and fs[0]["doi_tuong"] == "Gừng" and rel_group(fs[0]["quan_he"]) == "COMPOSED_OF"
