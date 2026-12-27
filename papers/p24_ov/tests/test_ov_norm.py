# -*- coding: utf-8 -*-
import pytest

import ov_norm as N


@pytest.mark.parametrize("new,old", N.TONE_PAIRS)
def test_tone_position_table(new, old):
    assert N.norm_l0("h" + new) == N.norm_l0("h" + old) == "h" + new


def test_tone_examples():
    assert N.norm_l0("hoà") == N.norm_l0("hòa")
    assert N.norm_l0("thuỷ") == N.norm_l0("thủy")
    assert N.norm_l0("Thuỷ") == "thuỷ"


def test_no_other_change_at_l0_l1():
    assert N.norm_l0("nhứt") != N.norm_l0("nhất")
    assert N.norm_l1("giầy") != N.norm_l1("giày")


@pytest.mark.parametrize("a,b", [("kỹ", "kĩ"), ("lý", "lí"), ("mỹ", "mĩ"), ("kỳ", "kì"), ("ly", "li")])
def test_l1_iy(a, b):
    assert N.norm_l0(a) != N.norm_l0(b)
    assert N.norm_l1(a) == N.norm_l1(b)


@pytest.mark.parametrize("w", ["tuy", "tay", "mây", "quy", "thuỷ"])
def test_l1_not_uy_ay(w):
    assert N.norm_l1(w) == N.norm_l0(w)


def test_l2():
    assert N.norm_l2("Đương quy") == "duong quy"
    assert N.norm_l2("Bạch thược") == N.norm_l2("bach thuoc")


def test_l0_punct_footnote_digits():
    assert N.norm_l0("  Sắc  uống(1), ngày 2 lần. ") == "sắc uống ngày 2 lần"
    assert N.norm_l0("8g") == "8 g"
    assert N.norm_l0("lấy 0,5 g") == "lấy 0.5 g"
    assert N.norm_l0("«Hoài sơn»—tán") == "hoài sơn tán"


def test_quantities():
    assert N.quantities("hai lạng rưỡi") == [(2.5, "lạng")]
    assert N.quantities("mười hai đồng cân") == [(12.0, "đồng cân")]
    assert N.quantities("nửa chén") == [(0.5, "chén")]
    assert N.quantities("Cam thảo 8g") == [(8.0, "g")]
    assert N.quantities("8 gam") == [(8.0, "g")]
    assert N.quantities("5 mililit") == N.quantities("5 ml")
    assert N.quantities("ba chỉ") != N.quantities("ba đồng cân")
    assert N.quantities("bốn phân") == N.quantities("tư phân") == [(4.0, "phân")]
    assert N.quantities("một trăm hạt") == [(100.0, "hạt")]
    assert N.quantities("bằng nhau") == []
    assert N.parse_quantity("ba quả") == (3.0, "quả")


def test_strip_loader():
    assert N.strip_loader("cam mũi — phương 3") == "cam mũi"
    assert N.strip_loader("Đạo xích ẩm — chỉ định") == "Đạo xích ẩm"
    assert N.strip_loader("Sài hồ bách hợp thang (gia giảm: bách hợp bệnh)") == "Sài hồ bách hợp thang"
    assert N.strip_loader("Bài chữa kinh nguyệt không đều") == "kinh nguyệt không đều"
    assert N.strip_loader("phương 2") is None
    assert N.strip_loader(" — phương 1") is None


def test_meridian_aliases():
    for name in ("Phế", "kinh Phế", "Phế kinh", "thủ thái âm", "Thủ Thái âm Phế"):
        assert N.meridian_key("", name) == "PHE", name
    assert N.meridian_key("KINH_TUC_DUONG_MINH_VI", "") == "VI"
    assert N.meridian_key("KINH_THU_QUYET_AM_TAM_BAO_LAC", "") == "TAM_BAO"
    t = N.norm_l1("vị đắng, tính hàn").split()
    assert not any(N.contains_seq(a, t) for a in N.meridian_aliases("VI"))
    t = N.norm_l1("vào kinh vị").split()
    assert any(N.contains_seq(a, t) for a in N.meridian_aliases("VI"))


def test_levenshtein():
    assert N.levenshtein("kitten", "sitting") == 3 == N.levenshtein_py("kitten", "sitting")
    import random
    rng = random.Random(5)
    for _ in range(300):
        a = "".join(rng.choice("aăâbđ ơ") for _ in range(rng.randrange(12)))
        b = "".join(rng.choice("aăâbđ ơ") for _ in range(rng.randrange(12)))
        assert N.levenshtein(a, b) == N.levenshtein_py(a, b)
    assert N.nlev("abc", "abc") == 0.0
    assert abs(N.nlev("abcd", "abce") - 0.25) < 1e-12
    assert N.cer("abce", "abcd") == 0.25


def test_arbiter_windows():
    page = N.norm_l1("Lấy cam thảo tám phân sắc uống").split()
    assert N.arbiter_score("Cam thảo", page) == 0.0
    assert N.arbiter_score("cam thao", page) > 0.0
    assert N.arbiter_score("", page) == 1.0


def test_adjudicate_margins():
    page = ["abcdefghij"]               # one syllable, 10 characters
    # A exact (s=0), B one char off (s=0.1): gap 0.10 -> A wins
    assert N.adjudicate("abcdefghij", "abcdefghix", page) == "A"
    # A one char off (0.1), B two chars off (0.2): gap 0.10, sA 0.1 <= 0.2 -> A
    assert N.adjudicate("abcdefghix", "abcdefghyx", page) == "A"
    # gap below 0.10 -> undecided
    assert N.adjudicate("abcdefghij", "abcdefghij", page) == "undecided"
    # winner score above 0.20 -> undecided: A 3 off (0.3), B 6 off (0.6)
    assert N.adjudicate("abcdefgxyz", "abcduvwxyz", page) == "undecided"
    # B side wins symmetric
    assert N.adjudicate("abcdefghix", "abcdefghij", page) == "B"


def test_jaccard_l2():
    assert N.jaccard_l2("Trúng phong", "trung phong") == 1.0
    assert N.jaccard_l2("a b", "b c") == pytest.approx(1 / 3)
