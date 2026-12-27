"""P25: nap BAN GHI TRANG (JSON) thanh DO THI (nodes.csv + edges.csv).

Cho toi truoc tep nay, duong ong P25 sinh ra `data/sources/books/ndth/trang/*.json` voi cau
truc long, va KHONG co dinh nghia nao noi no bien thanh nut va canh ra sao. Tuc
la co hai mo hinh du lieu song song, khong dau vao nhau. Tep nay lap cho ay,
theo dung muc 6 cua tai lieu thiet ke luoc do.

Dau ra dat o `data/graph/`, cung luoc do voi `data/curated/`, nen kiem duoc
bang chinh bo kiem cu:

    python load_graph.py
    python check_schema.py graph

BON QUYET DINH KHOA, va vi sao.

1. MUC GOP THEO (benh, so), KHONG theo trang. Mot muc chung trai hai trang phai
   thanh MOT nut. Gop theo trang thi mot muc bi cat doi va do thi co hai nut cho
   mot chung benh. Nut mang trang DAU TIEN; con moi CANH mang trang cua chinh
   bai thuoc sinh ra no - do moi la xuat xu dung.

2. PHUONG CO TEN LAY TEN LAM KHOA. "Huong to am" o trang in 54 va o trang in 67
   la MOT phuong, nen phai la MOT nut. Day chinh la co che khien hang A o cap
   canh tro nen dat duoc: hai cho khac nhau cua sach cung chep mot phuong.
   Phuong vo danh thi khoa theo muc chua no.

   He qua phai xu ly chu khong duoc lam ngo: neu hai lan xuat hien liet ke tap
   vi KHAC NHAU, gop lai se cho ra hop cua hai tap, tuc noi doi. Bo nap KHONG
   im lang - no bao cao tung truong hop lech o cuoi.

3. GIA_THEM SINH NUT PHUONG MOI + CANH BIEN_THE_CUA. Tap vi cua bien the =
   tap goc TRU `bo_vi` CONG `vi`. Neu nhap gia_them thang vao phuong goc thi do
   thi khang dinh bai thuoc luon chua vi ay, con sach thi noi "chi khi nao...".

4. PHONG_BENH, CHAN_DOAN, HINH_VE KHONG SINH CANH DIEU TRI. Chung di vao bang
   rieng. Sinh canh DIEU_TRI_BANG tu mot muc phong benh la khang dinh sach noi
   mot dieu no khong noi.

CAC TRUONG XUAT XU tren moi canh: ma_nguon = NDTH_TT501, quyen tu ban ghi,
trang = so trang in cua trang chua chinh bai thuoc ay, cach_lay = may_sinh
(day la du lieu MAY doc - khong duoc tron voi bo trich tay), nhan_goc suy tu
tieu de muc chung bang dung ham cua bo kiem, ma_tham_dinh trong (hang A/B suy dan tu corroboration.csv, 16/09).
"""
from __future__ import annotations

import collections
import csv
import datetime
import json
import re
import shutil
import sys
import unicodedata
from collections import Counter, defaultdict
from pathlib import Path

from ndth_page_record import suy_vai_tro
from check_pregnancy_prohibitions import giai_doan_bai
from parse_dose import tach as parse_dose, nguyen_van_cua, tach_luong, ra_gam
from herb_dose import lieu_gam   # 09/12/2026 (Lop 4): lieu ngay cua muc vi -> gam

for _luong in (sys.stdout, sys.stderr):
    try:
        _luong.reconfigure(encoding="utf-8-sig")
    except (AttributeError, ValueError):
        pass

GOC = Path(__file__).parent
TRANG = GOC / "data" / "sources" / "books" / "ndth" / "trang"
RA = GOC / "data" / "graph"
CURATED = GOC / "data" / "curated"
TOM_Y_CT = {r["ma"]: r["tom_y"] for r in csv.DictReader((CURATED / "footnote_gists.csv").open(encoding="utf-8-sig"))} if (CURATED / "footnote_gists.csv").exists() else {}  # spec §14 diem 7


MA_NGUON = "NDTH_TT501"
# 17/09/2026 19:40 (kiem thu cong dot 1, may phat hien): ma_nguon suy tu `quyen` ngay trong them_canh, khong con
# phu thuoc cac cho ghi de theo khoa (pha HN / HNTY / TCDL) - truoc do 566 canh CHUAN_HOA cua vi / benh thuoc HN,
# HNTY, TCDL mang NDTH_TT501 (book HN 212, HNTY 224, TCDL 130).
MA_NGUON_THEO_QUYEN = {"HN": "HNGTYT_TT501", "HNTY": "HNTY", "TCDL": "TRACUUDUOCLIEU", "DTL": "DTL"}   # v13 18/09: Do Tat Loi
CACH_LAY = "may_sinh"
# 16/09/2026 (spec §14 diem 6): KHONG con cot hang_bc tren canh; hang A/B la suy dan khi truy van tu corroboration.csv.

# Dung dung ham suy nhan cua bo kiem, khong chep lai. Neu chep lai thi hai ben
# se troi ra khoi nhau, ma bo kiem lai chinh la ben se doi chieu.
_argv = sys.argv[:]
sys.argv = [sys.argv[0]]          # check_schema doc argv o muc module
try:
    from check_schema import nhan_goc_tu_tieu_de
finally:
    sys.argv = _argv


def ten_vi(v) -> str:
    """Phan tu cua `vi` la chuoi hoac {ten, vai_tro}; lay ten ra."""
    return v if isinstance(v, str) else v.get("ten", "")


def ma(s: str) -> str:
    """Chuoi -> manh ma an toan: bo dau, chu hoa, ky tu la thanh gach duoi."""
    s = s.lower().replace("đ", "d")
    s = "".join(c for c in unicodedata.normalize("NFD", s)
                if not unicodedata.combining(c))
    return re.sub(r"_+", "_", re.sub(r"[^a-z0-9]+", "_", s)).strip("_").upper()


# 03/12/2026 (P24 §0W.5 item 5, CPU part): closed cue lists for the safety layer. Changing a list changes the graph: log it in the fix log.
# TOXIC_HERBS = frozen list of the 26/10/2026 slot-safety pilot (paper24/slot_pilot/slot_safety_pilot_a.py), not extended here.
TOXIC_HERBS = ["phụ tử", "ô đầu", "mã tiền", "bán hạ", "nam tinh", "ba đậu", "cam toại", "đại kích", "nguyên hoa", "thương lục", "hoàng nàn", "chu sa",
               "thần sa", "khinh phấn", "thạch tín", "tín thạch", "nhân ngôn", "hùng hoàng", "thủy ngân", "lá ngón", "cà độc dược", "khổ luyện", "xạ can"]
_RE_VI_DOC = re.compile(r"(?<!\w)(" + "|".join(map(re.escape, TOXIC_HERBS)) + r")(?!\w)")
_RE_CO_DOC = re.compile(r"(có độc|hơi độc|ít độc|rất độc|đại độc|độc mãnh liệt|độc hại)")
_RE_THAI = re.compile(r"(?<!\w)(thai|có thai|chửa|có mang)(?!\w)")
_RE_TUONG_KY = re.compile(r"(?<!\w)(tương phản|tương úy|tương uý|tương ố|tương sát|thập bát phản|thập cửu úy|thập cửu uý)(?!\w)")


def la_vi_doc(ten: str) -> bool:
    """Herb name contains an item of the frozen TOXIC_HERBS list (word-bounded, case-insensitive)."""
    return bool(_RE_VI_DOC.search(unicodedata.normalize("NFC", ten or "").lower()))


def co_doc_tu(doc: str) -> str:
    """Printed toxicity text -> '1' toxic / '0' 'khong doc...' / '' not decidable by the closed cues ('khong doc lam', 'hay nhiem doc')."""
    t = unicodedata.normalize("NFC", doc or "").lower().strip()
    if not t or t.startswith("không độc lắm"): return ""
    if t.startswith("không độc"): return "0"
    return "1" if (_RE_CO_DOC.search(t) or t == "độc") else ""


def nhom_an_toan_tu(r: dict) -> str:
    """Prohibition row -> safety_class codes (';'): an_uong (diet: loai an_uong), co_thai (pregnancy: condition co_thai or a pregnancy cue
    in the verbatim / description / condition text), tuong_ky (herb-herb incompatibility: closed cue list _RE_TUONG_KY). '' = none of the three."""
    txt = unicodedata.normalize("NFC", " ".join(r.get(c, "") or "" for c in ("nguyen_van", "mo_ta", "dieu_kien_nv"))).lower()
    out = []
    if r.get("loai") == "an_uong": out.append("an_uong")
    if "co_thai" in (r.get("dieu_kien") or "").split(";") or _RE_THAI.search(txt): out.append("co_thai")
    if _RE_TUONG_KY.search(txt): out.append("tuong_ky")
    return ";".join(out)

_TELEX_DAU = {"\u0301": "s", "\u0300": "f", "\u0309": "r", "\u0303": "x", "\u0323": "j"}
_TELEX_CHU = {"â": "aa", "ê": "ee", "ô": "oo", "ă": "aw", "ơ": "ow", "ư": "uw", "đ": "dd"}

def ma_telex(s: str) -> str:
    """Manh ma GIU DAU theo loi go Telex (moi am tiet: chu + dau cuoi): 'bấc' -> BAACS, 'bạc' -> BACJ, 'dâu' -> DAAU, 'dầu' -> DAAUF,
    'đậu' -> DDAAUJ. Chi dung khi ma() (bo dau) lam hai ten khac nhau trung ma (15/09/2026: 39 khai niem vi thuoc, 2 trieu chung)."""
    ra = []
    for tu in re.split(r"[^\w]+", s.lower()):
        if not tu: continue
        chu, dau = "", ""
        for ch in tu:
            d = unicodedata.normalize("NFD", ch); goc = d[0]; phu = [m for m in d[1:] if m not in _TELEX_DAU]
            for m in d[1:]:
                if m in _TELEX_DAU: dau = _TELEX_DAU[m]
            b = unicodedata.normalize("NFC", goc + "".join(phu))
            chu += _TELEX_CHU.get(b, goc if goc.isascii() else b)
        ra.append(re.sub(r"[^a-z0-9]", "", chu + dau))
    return "_".join(x for x in ra if x).upper()

def va_cham(tens) -> set:
    """Tap ma() bi >=2 ten khac nhau (chu thuong) dung chung -> nhung nhom phai dung ma_telex."""
    nhom = collections.defaultdict(set)
    for t in tens: nhom[ma(t)].add(t.lower().strip())
    return {k for k, v in nhom.items() if len(v) > 1}

def ma_nhom(tien_to: str, ten: str, vc: set) -> str:
    """Id khai niem/bien the: <tien_to>_<ma(ten)>; neu ma(ten) nam trong nhom va cham thi <tien_to>_<ma_telex(ten)> (CA nhom doi, doi xung)."""
    m = ma(ten)
    return f"{tien_to}_{ma_telex(ten) if m in vc else m}"


# TACH TIEU DE MUC (14/09/2026). Sach in tieu de muc kieu liet ke: "Kinh tri <benh>,
# <trieu chung>, <trieu chung>, ..., <loi hua ket qua>". Truoc day ca chuoi la
# node_name cua CHUNG - mot nut mang nhieu thu, cach nhau bang dau phay (anh Van
# soi ra). Nay: ve dau = chung chinh (node_name cua CHUNG); ve la quan the ->
# thuoc tinh doi_tuong; ve la loi hua ket qua -> thuoc tinh ket_qua_hua; con lai
# = TRIEU_CHUNG (nut rieng, canh CO_TRIEU_CHUNG co thu_tu). Khong tach trong
# ngoac don. Heuristic, cach_lay = suy_dien; nguyen van giu o cot tieu_de.
RE_NHAN_GOC = re.compile(r"^(Kinh trị|Kinh nghiệm|Truyền trị)\s*[:\-]?\s*", re.I)
RE_KET_QUA = re.compile(r"(thuốc này|thang này|bài này|phương này|đơn này|\bthời\b|\bthì\b|\bkhỏi\b|\blành\b|công hiệu|hay lắm|rất hay|bảo đảm|tức khắc|liền khỏi|không thành|khó chữa|dễ chữa|không chữa được)", re.I)
RE_DOI_TUONG = re.compile(r"^(người lớn|trẻ con|trẻ em|con trẻ|đàn bà|phụ nữ|đàn ông|con trai|con gái|sản phụ|người già|người có thai|có thai|thai phụ|trẻ sơ sinh)\b", re.I)
RE_DAU_VE = re.compile(r"^(hoặc|và|lại|cùng|hay|kèm)\s+", re.I)
# 03/12/2026 (P24 §0T item 1, pilot A L): a title clause after the first comma that opens with 'không nên' / 'chớ' is a treatment ADVICE
# ('không nên chuyên chữa về tỳ vị', 'không nên trừ nhiệt'), not a symptom; it goes to the advice field (node column loi_dan = advice) and
# never yields a CO_TRIEU_CHUNG edge. Closed list as in §0T; 'cấm' / 'kiêng' / 'đừng' openings are counted in the fix log, not moved.
RE_LOI_DAN = re.compile(r"^(không nên|chớ)(?!\w)", re.I)


# 30/09/2026 (actor:tav chap nhan de xuat cua tro ly; L5 P24): ve in gop MOT cong dung va MOT trieu chung that -> tach thanh hai ve; phan cong dung
# vao lop cong_dung (vocab_symptoms.RE_CONG_DUNG), phan trieu chung sinh lai canh CO_TRIEU_CHUNG. Nguyen van tieu_de va trang KHONG doi. Liet ke tung cau, khong luat chung.
TACH_VE_TAY = {"trừ hư lạnh ở hạ tiêu và tiểu tiện đi luôn": ("trừ hư lạnh ở hạ tiêu", "tiểu tiện đi luôn")}   # NDTH Q.VII 'Bổ ích' muc 5, in 218


# 01/10/2026 (loi con ton P24, bug 2): tieu de KHONG mo bang 'Kinh tri' van mang tien to gioi thieu phuong ('Trị …', 'Lại có phương …', 'Các phương kinh
# nghiệm chữa …', 'Truyền phương trị …', 'Nghiệm phương có tác dụng …') -> boc tien to khi chuan hoa ten chung (node_name); nguyen van giu o tieu_de.
# Moi mau phai ket thuc bang dong tu chua / tri / co tac dung / dung de (hoac 'Lai co phuong'), de khong boc 'Phương thuốc phòng ngừa …' thanh rong.
RE_TIEN_TO_TIEU_DE = [
    re.compile(r"^phụ\s*:\s*", re.I),
    re.compile(r"^(kinh trị|truyền trị)\s*[:\-]?\s*", re.I),
    re.compile(r"^(?:(?:một|các|lại có)\s+)?(?:bài\s+)?(?:truyền phương|kinh phương|nghiệm phương|phương|bài)(?:\s+thuốc)?(?:\s+(?:kinh nghiệm|kinh trị|đã kinh nghiệm|này))?"
               r"\s*[:\-]?\s*(?:rất hay\s+)?(?:chuyên\s+)?(?:(?:chữa|trị|kinh trị|có tác dụng|dùng để)\s+|(?=(?:dùng|làm|giải|nhuộm)\s))", re.I),   # 01/10: '… kinh nghiệm dùng rửa mắt / làm cho tóc dài / giải độc …' giu dong tu
    re.compile(r"^lại có phương\s+(?:chuyên\s+)?", re.I),
    re.compile(r"^(?:một\s+)?(?:truyền phương|kinh phương)\s+(?=trừ\s)", re.I),   # 'Một truyền phương trừ muỗi' -> 'trừ muỗi' (giu dong tu: phan loai phi y te)
    re.compile(r"^(?:chuyên\s+)?(?:trị|chữa)\s+(?=\S)", re.I),
]
# 01/10/2026 (bug 2/3): duoi loi khen hieu qua dinh vao ve ('… (cốt huy) đều hay cả') -> boc duoi sang ket_qua, giu ve trieu chung.
RE_DUOI_KHEN = re.compile(r"\s+(đều hay cả|đều hay|cũng trị được|cũng chữa được|đều trị được|đều chữa được|đều công hiệu)\s*$", re.I)
# 01/10/2026 (bug 3): cau 'Phương này có thể / có tác dụng …' mo danh sach CONG DUNG cua bai: ve ay va moi ve SAU no -> ket_qua (khong phai trieu chung).
RE_MO_CONG_DUNG = re.compile(r"\b(phương|bài|thuốc|thang|đơn) này (có thể|có tác dụng|lại có thể)\b", re.I)
# 01/10/2026 (bug 4): cong dung PHI Y TE (duoc ca, diet / duoi con trung, tru sau hai cay) - khong phai trieu chung / benh / chi dinh chua benh.
# Dung chung cho vocab_symptoms.phan_loai (lop 'phi_y_te') va bo nap (chi dinh cua muc / don).
RE_PHI_Y_TE = re.compile(r"^(duốc cá|đánh bả cá|diệt (côn trùng|ruồi|chuột|dòi|sâu bọ|mối|mọt)|đuổi muỗi|muỗi \(đuổi|trừ (sâu|muỗi)(?![\wÀ-ỹ])|thuốc trừ sâu"
                         r"|sâu bọ (phá hoại cây|hại cây)|sâu bọ, côn trùng ở vườn|sâu bọ$|sâu bọ \(cánh)", re.I)


def chia_vi_bien_the(ph: dict) -> tuple[dict, dict]:
    """01/10/2026 (bug 6, P24 loi con ton): ban ghi trang NDTH liet ke o ph['vi'] ca vi chi thuoc bien the (gia_them). Tra ve
    (bt_cua, dk_trich): bt_cua = {ten vi: (k, 'gia_them' | 'theo_cau')} - vi KHONG thuoc bai goc: (a) vi co trong gia_them[k].vi; (b) vi chi duoc nhac lan dau
    SAU vi gia them dau tien cua bien the k, trong pham vi cau bien the (toi vi gia them cua bien the k+1; neu cau bien the nam trong ngoac thi toi dau dong ngoac).
    dk_trich = {k: (dieu_kien, ly_do)}: 'có phương (gia)' -> 'không nêu điều kiện' (sach khong neu dieu kien); dieu kien rong -> trich cum 'nếu / như / hoặc … thì'
    ngay truoc vi gia them (ly_do ghi ro la trich tu nguyen van)."""
    gts = ph.get("gia_them") or []
    if not gts: return {}, {}
    low = nguyen_van_cua(ph).lower()
    base = [ten_vi(v) for v in ph.get("vi", [])]
    bt_cua: dict = {}
    for k, gt in enumerate(gts, 1):
        for v in gt.get("vi") or []:
            if v in base and v not in bt_cua: bt_cua[v] = (k, "gia_them")
    moc = []   # (vi tri vi gia them dau tien, k)
    for k, gt in enumerate(gts, 1):
        ps = [low.find(v.lower()) for v in gt.get("vi") or [] if v and low.find(v.lower()) >= 0]
        if ps: moc.append((min(ps), k))
    moc.sort()
    for i, (p, k) in enumerate(moc):
        het = moc[i + 1][0] if i + 1 < len(moc) else len(low)
        if low[:p].count("(") > low[:p].count(")"):   # cau bien the trong ngoac ('(có phương gia Hồ tiêu …)')
            q = low.find(")", p); het = min(het, q if q >= 0 else het)
        for v in base:
            if v in bt_cua or not v: continue
            q = low.find(v.lower())
            if p < q < het: bt_cua[v] = (k, "theo_cau")
    dk_trich: dict = {}
    for k, gt in enumerate(gts, 1):
        dk = (gt.get("dieu_kien") or "").strip()
        if dk and re.match(r"^có phương\b", dk, re.I):
            con = re.sub(r"^có phương(\s+khác)?(\s+gia(\s+thêm)?)?[\s,\-–]*", "", dk, flags=re.I).strip(" ,-–")
            dk_trich[k] = (con or "không nêu điều kiện", "sách in 'Có phương gia …': một phương khác thêm vị, 'có phương' không phải điều kiện")
        elif not dk:
            p = next((pp for pp, kk in moc if kk == k), -1)
            nv_gt = (gt.get("nguyen_van") or "").lower()   # ban ghi co nguyen van rieng cua bien the -> chi trich trong cau ay
            if nv_gt:
                ps = [nv_gt.find(v.lower()) for v in gt.get("vi") or [] if v and nv_gt.find(v.lower()) > 0]
                p, low_k = (min(ps), nv_gt) if ps else (-1, nv_gt)
            else: low_k = low
            if p > 0:
                seg = re.split(r"[.;]", low_k[:p])[-1]
                m = list(re.finditer(r"(?:^|,)\s*(?:(?:nếu là|nếu|như|hoặc có|hoặc)\s+)?([^,]{2,80}?)\s+thì\s+((?:\S+\s+){0,4})$", seg))
                if m:
                    dk_trich[k] = (re.sub(r"^(nếu là|nếu|như|hoặc có|hoặc)\s+", "", m[-1].group(1).strip()), "điều kiện trích từ cụm 'nếu / hoặc … thì' của nguyên văn (bộ nạp, 01/10/2026)")
    return bt_cua, dk_trich


def boc_tien_to(t: str) -> str:
    """01/10/2026: boc tien to gioi thieu phuong khoi ten chung (lap toi khi het doi); con rong / qua ngan thi giu nguyen."""
    goc = t
    for _ in range(3):
        cu = t
        for rx in RE_TIEN_TO_TIEU_DE:
            m = rx.match(t)
            if m and len(t[m.end():].strip(" ,.:")) >= 2: t = t[m.end():].strip(" ,.:")
        if t == cu: break
    return t if t else goc


def tach_tieu_de(tieu_de: str) -> dict:
    t = tieu_de.strip()
    m = RE_NHAN_GOC.match(t)
    core = t[m.end():].strip() if m else t
    core = boc_tien_to(core)   # 01/10/2026 (bug 2)
    # khong cat trong ngoac don
    ve, buf, sau = [], "", 0
    for ch in core:
        if ch == "(": sau += 1
        elif ch == ")": sau = max(0, sau - 1)
        if ch in ",;" and sau == 0:
            ve.append(buf); buf = ""
        else:
            buf += ch
    ve.append(buf)
    ve = [v.strip(" .;:") for v in ve if v.strip(" .;:")]
    if not ve:
        return {"chung_chinh": t, "trieu_chung": [], "doi_tuong": [], "ket_qua": [], "loi_dan": []}
    # ve dau la quan the ("Kinh tri nguoi lon, tre con nong khat...") -> doi_tuong,
    # chung chinh la ve khong-quan-the dau tien.
    ra = {"chung_chinh": "", "trieu_chung": [], "doi_tuong": [], "ket_qua": [], "loi_dan": []}
    # Quan the la TIEN TO cua ve dau ("tre con cam tich" = doi tuong 'tre con' +
    # chung 'cam tich'; "nguoi lon, tre con nong khat" = hai doi tuong + chung).
    # Boc dan cac cum quan the o dau; het cum ma con chu thi phan con lai la chung
    # chinh; het ca ve thi sang ve ke.
    i0 = 0; dt = []
    while i0 < len(ve):
        v = ve[i0]
        while True:
            m_ = RE_DOI_TUONG.match(v)
            if not m_:
                break
            dt.append(m_.group(1)); v = v[m_.end():].strip(" ,")
        if v:
            ve[i0] = v
            break
        i0 += 1
    if i0 >= len(ve):          # toan bo la quan the: giu nguyen ve dau lam chung
        i0 = 0; dt = []
    ra["doi_tuong"] = dt
    ra["chung_chinh"] = ve[i0]
    cd = False   # 01/10/2026 (bug 3): da gap 'Phương này có thể …' -> cac ve sau la cong dung cua bai
    cau = re.split(r"\.\s+", ve[i0], maxsplit=1)   # 'đậu mọc không tốt. Phương này có thể giải độc' -> chung = cau dau, cau cong dung -> ket_qua
    if len(cau) == 2 and cau[0].strip() and RE_MO_CONG_DUNG.search(cau[1]):
        ra["chung_chinh"] = cau[0].strip(); ra["ket_qua"].append(cau[1].strip()); cd = True
    for v in ve[i0 + 1:]:
        v2 = RE_DAU_VE.sub("", v).strip()
        v2 = re.sub(r"^(chữa|trị)\s+(được\s+)?(các\s+)?(chứng\s+)?(?=\S)", "", v2, flags=re.I).strip()   # 01/10 (bug 2): 've chữa ho ra máu' -> 'ho ra máu'
        md = RE_DUOI_KHEN.search(v2)
        if md and v2[:md.start()].strip():
            ra["ket_qua"].append(md.group(1)); v2 = v2[:md.start()].strip()
        if cd or RE_MO_CONG_DUNG.search(v2):
            cd = True; ra["ket_qua"].append(v2); continue
        if RE_LOI_DAN.match(v2):   # 03/12/2026 (P24 §0T item 1): 'không nên trừ nhiệt', 'chớ …' = treatment advice, not a symptom -> loi_dan, no CO_TRIEU_CHUNG
            ra["loi_dan"].append(v2); continue
        if RE_KET_QUA.search(v2): ra["ket_qua"].append(v2)
        elif RE_DOI_TUONG.match(v2): ra["doi_tuong"].append(v2)
        else: ra["trieu_chung"].extend(TACH_VE_TAY.get(v2, (v2,)))   # 30/09/2026: ve gop cong dung + trieu chung -> tach (TACH_VE_TAY)
    cau = re.split(r"\.\s+", ra["chung_chinh"], maxsplit=1)
    if cd and len(cau) == 2 and cau[0].strip():   # 01/10/2026: cau thu hai cua chung dung ngay truoc cau cong dung ('Trường ung. Hột xoài, thuốc này …') -> khong thuoc ten chung
        ra["chung_chinh"] = cau[0].strip(); ra["ket_qua"].insert(0, cau[1].strip())
    return ra


# ve KHONG phai trieu chung / benh: cong nang (dong tu: bo, loi tieu, giai doc, cam mau...), cau ke cach dung / bo phan / nhan xet, ve qua dai
RE_BO_VE = re.compile(r"^(thuốc|làm thuốc|dùng|còn dùng|cũng dùng|nên|đều|có thể|xem|thường|hiện nay|theo|người ta|tây y|đông y|ở |tại |trong |ngoài |ngày|mỗi|liều|sắc|hãm|ngâm|tán|giã|đắp|uống|ăn|nấu|"
                      r"bổ|lợi|giải|cầm|điều|kích thích|giảm|tẩy|phá|thanh|nhuận|trừ|tiêu|an thần|an thai|sát trùng|thông|hạ|bồi|tăng|chống|mạnh|ích|dưỡng|hoạt|khu|tán|hòa|hoà|ôn|tư|liễm|cố|sinh|chỉ|bình|trấn|khai|tráng|làm|có tác dụng|tác dụng|dễ|long|hóa|hoá|gây|trợ|kháng|giúp|hỗ trợ|bó|hàn|thầy|"
                      r"tính|vị|mùi|màu|cây|lá|vỏ|rễ|hoa|quả|hạt|củ|thân|cành|nhựa|dầu|nước|rau|toàn cây|bộ phận|cao (thuốc|lỏng|mềm|đặc|khô|dán)|bột|viên|thang|rượu|nhân dân|dân gian|kinh nghiệm|nghiên cứu|cách|phải|đây|đó|những|các|một|cho nên|vì|do|nếu|khi|sau|trước)\b", re.I)
RE_BO_TRONG = re.compile(r"( dùng | được | để | làm | có | là | với | bằng | như | cho | mà | và | hoặc | hay | thì | rất | nhiều | ít | cũng | còn | đã | sẽ | phải | nên | theo | tây y| đông y|nghiên cứu|trường hợp|chú ý|thuốc | dạng |kháng sinh|tinh dầu| mạch )", re.I)


def bang_chung_tv(tc: str, ten_chuan: str, tv: dict) -> str:
    """22/09 05:50: bang chung cua canh CHUAN_HOA tu tu vung trieu chung: ten in = ten khai niem (khong ke hoa/thuong, khoang trang, ve bo dau/ve trong ngoac) -> 'exact_name'
    (may kiem duoc, khong can nguoi); con lai (dong nghia theo mau, khop khong dau...) van 'heuristic' (hang doi duyet)."""
    a = re.sub(r"\s+", " ", tc.strip().lower()); b = re.sub(r"\s+", " ", (ten_chuan or "").strip().lower())
    return "exact_name" if a == b or re.sub(r"\s*\([^)]*\)", "", a).strip(" ,.;") == b else "heuristic"

def bang_chung_goc(ten_in: str, goc: str) -> str:
    """22/09 06:00: bang chung canh CHUAN_HOA vi thuoc tu tu vung (vocab_herbs tach bo phan / dang / bao che / trang thai khoi ten in):
    'exact_name' = ten in bang ten khai niem; 'root_name' = ten in BAT DAU hay KET THUC bang ten khai niem (Lá dâu tươi -> dâu: phan con lai la bo phan /
    trang thai, may kiem duoc); con lai (goc nam giua, goc do quy tac tach) = 'heuristic' (hang doi duyet)."""
    a = re.sub(r"\s+", " ", re.sub(r"\s*\([^)]*\)", "", ten_in).strip().lower()); b = re.sub(r"\s+", " ", (goc or "").strip().lower())
    if not b: return "heuristic"
    if a == b: return "exact_name"
    if a.startswith(b + " ") or a.endswith(" " + b): return "root_name"
    if " " + b + " " in " " + a + " ":   # goc nam giua: phan truoc / sau deu la tu bo phan / trang thai / bo nghia (danh sach dong herb_vocab_lists)
        i = (" " + a + " ").index(" " + b + " "); truoc = (" " + a + " ")[:i].split(); sau = (" " + a + " ")[i + len(b) + 2:].split()
        from herb_vocab_lists import BO_PHAN, TRANG_THAI_LIST
        ok = set(BO_PHAN) | set(TRANG_THAI_LIST) | {"nước", "mật", "cứt", "phân", "lông", "máu", "tiết", "gan", "tủy", "xương", "thịt", "trứng", "râu", "tro", "đọt", "mầm", "cành", "cuống", "tai", "múi", "ngọn", "cây", "con", "trống", "mái", "đực", "cái", "nái", "to", "nhỏ", "già", "non", "cũ", "mới", "nóng", "nguội", "ấm", "sống", "khô", "tươi", "lâu", "năm", "đốt", "thành", "than", "phơi", "tẩm", "rượu", "nung", "tán", "nhỏ", "ngâm", "thái", "rửa", "sạch", "sao", "vàng", "cốt", "nướng", "múc", "ra", "tro", "dây"}   # + tu bao che (đốt thành than, tẩm rượu nung tán nhỏ, phơi khô, sao vàng)
        if all(w in ok for w in truoc + sau): return "root_name"
    return "heuristic"

def teaser_web(t: str) -> str:
    """Dong 'Cong dung' o dau trang tracuuduoclieu.vn la TOM TAT bi site cat giua chu ('mun n') -> bo ve cuoi dang do; bo rac HTML."""
    t = re.sub(r"<[^>]+>.*$", "", t or "", flags=re.S).strip()
    if t and not t.endswith((".", ")", "…")): t = re.sub(r"[,;][^,;]*$", "", t)
    return t

BO_PHAN_DON = {"ruột", "mật", "ngực", "tim", "huyết", "phong", "thấp", "tiểu tiện", "đại tiện", "gan", "thận", "phổi", "dạ dày", "da", "máu", "khí", "đờm", "tỳ", "vị", "can", "phế", "tâm",
               "bụng", "đầu", "mắt", "tai", "mũi", "họng", "răng", "lưỡi", "miệng", "lưng", "gối", "tay", "chân", "xương", "gân", "cơ", "kinh", "thai"}

# 22/09/2026 09:55: 'Tinh vi quy kinh' cua Do Tat Loi (312/753 muc co) -> tinh / vi / doc rieng (nhu tu dien 499 vi NDTH) + canh QUY_KINH (ENTERS_MERIDIAN)
# tu ve 'vao hai kinh can va tam tieu'; truoc day ca chuoi nam trong nature. Ten Han-Viet cua vi (cam / kho / tan / toan / ham / sap / dam) quy ve tieng Viet;
# tinh giu chu sach dung (on / han / binh / luong / nhiet, 'am' -> on, 'lanh' -> han, 'mat' -> luong). Nguyen van van o SourceSection 'khi_vi'.
_DTL_VI = [("cay", r"cay|tân"), ("ngọt", r"ngọt|cam"), ("đắng", r"đắng|khổ"), ("chua", r"chua|toan"), ("mặn", r"mặn|hàm"), ("chát", r"chát|sáp"), ("nhạt", r"nhạt|đạm"), ("thơm", r"thơm")]
_DTL_TINH = [("đại hàn", "đại hàn"), ("rất hàn", "đại hàn"), ("rất lạnh", "đại hàn"), ("hơi hàn", "hơi hàn"), ("hơi lạnh", "hơi hàn"), ("hơi lương", "hơi lương"), ("hơi mát", "hơi lương"), ("hơi ôn", "hơi ôn"), ("hơi ấm", "hơi ôn"), ("hơi nóng", "hơi nhiệt"),
             ("đại nhiệt", "đại nhiệt"), ("rất nóng", "đại nhiệt"), ("hàn", "hàn"), ("lạnh", "hàn"), ("lương", "lương"), ("mát", "lương"), ("bình", "bình"), ("ôn", "ôn"), ("ấm", "ôn"), ("nhiệt", "nhiệt"), ("nóng", "nhiệt")]
_DTL_KINH = [("tâm bào lạc", "KINH_THU_QUYET_AM_TAM_BAO_LAC"), ("tâm bào", "KINH_THU_QUYET_AM_TAM_BAO_LAC"), ("đại trường", "KINH_THU_DUONG_MINH_DAI_TRUONG"), ("đại tràng", "KINH_THU_DUONG_MINH_DAI_TRUONG"), ("tiểu trường", "KINH_THU_THAI_DUONG_TIEU_TRUONG"), ("tiểu tràng", "KINH_THU_THAI_DUONG_TIEU_TRUONG"),
             ("bàng quang", "KINH_TUC_THAI_DUONG_BANG_QUANG"), ("tam tiêu", "KINH_THU_THIEU_DUONG_TAM_TIEU"), ("phế", "KINH_THU_THAI_AM_PHE"), ("tỳ", "KINH_TUC_THAI_AM_TY"), ("tì", "KINH_TUC_THAI_AM_TY"), ("tâm", "KINH_THU_THIEU_AM_TAM"), ("thận", "KINH_TUC_THIEU_AM_THAN"),
             ("đởm", "KINH_TUC_THIEU_DUONG_DOM"), ("đảm", "KINH_TUC_THIEU_DUONG_DOM"), ("can", "KINH_TUC_QUYET_AM_CAN"), ("vị", "KINH_TUC_DUONG_MINH_VI")]
def tach_tinh_vi_dtl(van: str, van_qk: str = "", ten: str = "") -> dict:
    """-> {tinh, vi ('; '), doc, kinh [id KINH_], kinh_van}. van = cau 'tinh vi' (DTL: ca cau, ve 'vao ... kinh' co the nam trong; web: muc 'Tinh vi' rieng),
    van_qk = muc 'Quy kinh' rieng (web) neu co. Tinh = tu som nhat trong phan tinh vi (cat truoc 'tac dung / cong nang / chu tri / lieu / kieng / chua');
    quy kinh = cac cau co 'vao'/'quy' va 'kinh' (bo ngoac nguon), tang phu -> id kinh; 10:05 22/09: mo rong cho trang web (nhieu nguon trong mot muc)."""
    t = " ".join(unicodedata.normalize("NFC", van).lower().split())
    tq = " ".join(unicodedata.normalize("NFC", van_qk).lower().split())
    dau = t.split(";")[0]
    dau_tv = re.split(r"\bvào\b|tác dụng|công năng|công dụng|chủ trị|liều|kiêng|\bchữa\b|\btrị\b", dau)[0]
    dau_tv = re.sub(r"\([^)]*\)", " ", dau_tv)
    # 09/12/2026 (Lop 4): bo ten muc / ten khac truoc khi tim tinh - 'Mao lương vị đắng, …, tính bình' cho tinh 'lương' tu ten, 'Hàn the …' -> 'hàn', 'Toàn cây bình bát …' -> 'bình'; chi manh ten <= 4 tu, khong mo bang vị/tính (ten khac DTL 747 co ngoac mo ta 'vị mặn')
    for _t in sorted({" ".join(x.split()) for x in re.split(r"[,;()]", unicodedata.normalize("NFC", ten).lower()) if x.strip() and len(x.split()) <= 4 and not re.match(r"\s*(vị|tính|khí|có|không|hơi)(?![\wÀ-ỹ])", x.strip().lower())}, key=len, reverse=True):
        dau_tv = re.sub(rf"(?<![\wÀ-ỹ]){re.escape(_t)}(?![\wÀ-ỹ])", " ", dau_tv)
    vi = [v for v, pat in _DTL_VI if re.search(rf"(?<![\wÀ-ỹ])(?:{pat})(?![\wÀ-ỹ])", dau_tv)]
    hits = [(m.start(), v) for k, v in _DTL_TINH for m in [re.search(rf"(?<![\wÀ-ỹ]){k}(?![\wÀ-ỹ])", dau_tv)] if m]
    tinh = min(hits)[1] if hits else ""
    m = re.search(r"(không độc|hơi có độc|hơi độc|ít độc|rất độc|đại độc|có độc|độc)", dau_tv)
    doc = {"hơi có độc": "hơi độc", "đại độc": "rất độc"}.get(m.group(1), m.group(1)) if m else ""
    kinh, kv = [], []
    for cau in re.split(r"[.;]", t + ". " + tq):
        if not re.search(r"\bkinh\b", cau) or not re.search(r"\bvào\b|\bquy\b|\bnhập\b", cau): continue
        seg = re.sub(r"\([^)]*\)", " ", cau); seg = re.split(r"tác dụng|công năng|công dụng|chủ trị|liều|kiêng", seg)[0]
        # 09/12/2026 (Lop 4): chi lay phan SAU 'vào / quy / nhập' - 'vị đắng, tính hàn, vào kinh can' khong duoc ra kinh Vi tu chu 'vị' (vi dang); ~100/227 canh -> Vi cu sai vi vay
        kv.append(re.sub(r"\s+", " ", seg).strip(" ,."))   # ly do giu ca cau (khong doi chu tren canh cu)
        _sau = re.split(r"(?<![\wÀ-ỹ])(?:vào|quy|qui|nhập)(?![\wÀ-ỹ])", seg, maxsplit=1)
        if len(_sau) == 2: seg = _sau[1]
        for k, kid in _DTL_KINH:
            if re.search(rf"(?<![\wÀ-ỹ]){k}(?![\wÀ-ỹ])", seg) and kid not in kinh: kinh.append(kid); seg = re.sub(rf"(?<![\wÀ-ỹ]){k}(?![\wÀ-ỹ])", " ", seg)
    return {"tinh": tinh, "vi": "; ".join(vi), "doc": doc, "kinh": kinh, "kinh_van": "; ".join(kv)}

def bo_phan_dtl(r: dict) -> tuple[dict, dict]:
    """01/10/2026 (bug 5, P24 loi con ton): muc Do Tat Loi co nhieu bo phan (thit / gan / tiet de; la sen / lien phong; qua lau bi / nhan) nhung cau quy kinh /
    chu tri chi noi cho MOT bo phan. Luoc do khong co khai niem bo phan tren canh (INDICATED_FOR / ENTERS_MERIDIAN), nen KHONG tach nut: tra ve bo phan de ghi vao
    reason + co can xem tren nut muc. -> (kinh_bp {id kinh: bo phan}, tc_bp {ve chu tri: bo phan}).
    Chu ngu cua cau 'X vị …, tính …, vào … kinh' (cau 'vào … kinh' dung rieng thi lay chu ngu cau truoc); ve chu tri: dau ngoac cuoi '(thịt)' / '(gan)' hoac
    doan '<bo phan>: …' cua muc Cong dung chua ve ay. Chi tinh la bo phan khi chu ngu KHONG phai ten muc / ten khac, va tu dau nam trong danh sach bo phan
    (herb_vocab_lists.BO_PHAN) hoac chu ngu co trong muc 'Bộ phận dùng'."""
    from herb_vocab_lists import BO_PHAN
    ten = {" ".join(x.split()) for x in re.split(r"[,;()]", ((r.get("ten_vi") or "") + ";" + (r.get("ten_khac") or "")).lower()) if x.strip()}
    bpd = set()   # ten bo phan in o muc 'Bộ phận dùng': dau muc + ten trong ngoac dau ('vỏ quả phơi khô (qua lâu bì)', 'hạt sen (thạch liên tử, liên nhục)')
    for it in re.split(r";", (r.get("bo_phan_dung") or "")):
        m = re.match(r"^\s*([^(:]+?)\s*(?:\(([^)]*)\))?\s*(?:[,:]|$)", it)
        if m:   # chi ten trong ngoac: khong chu hoa (dia danh 'Cao Bằng', 'châu Mỹ'), <= 4 tu, khong mo bang dong tu cach dung
            for x in [m.group(1)] + re.split(r",", m.group(2) or ""):   # dau muc ('tâm sen', 'ngó sen') + ten trong ngoac ('qua lâu bì')
                x = " ".join(x.split())
                if x and x == x.lower() and len(x.split()) <= 4 and not re.match(r"^(đắp|bôi|xông|ngậm|xoa|nhỏ|cho|sắc|uống|ngâm|tắm|rửa|nấu|giã|tán|dùng|ăn|ép|thắp|làm|\d)", x): bpd.add(x)
    ten_muc = " ".join((r.get("ten_vi") or "").lower().split())
    def la_bp(s):
        s = " ".join(re.split(r"\s+[—–-]\s+", (s or "").lower())[0].split()).strip(" ,:")
        if not s or s == ten_muc or re.match(r"^(vào|quy|có|hơi|không|rất|tài liệu|theo|đông y|tây y|thuốc|dùng|nhân dân|các|cả)\b", s): return ""
        w = s.split()
        if w[0] in BO_PHAN or " ".join(w[:2]) in BO_PHAN or s in bpd: return s   # bo phan co ten (ke ca khi ten khac cua muc liet ke no)
        return ""
    kinh_bp, prev = {}, ""
    t = " ".join(unicodedata.normalize("NFC", r.get("tinh_vi_quy_kinh") or "").lower().split())
    for cau in re.split(r"[.;]", t):
        m = re.match(r"^\s*([^,;:()]{2,40}?)\s+(vị|tính)\b", cau); s = m.group(1).strip() if m and not re.match(r"^\s*(vào|quy)\b", cau) else ""
        if s: prev = s
        if not (re.search(r"\bkinh\b", cau) and re.search(r"\bvào\b|\bquy\b|\bnhập\b", cau)): continue
        bp = la_bp(s or prev)
        if not bp: continue
        seg = re.split(r"tác dụng|công năng|công dụng|chủ trị|liều|kiêng", re.sub(r"\([^)]*\)", " ", cau))[0]
        _sau = re.split(r"(?<![\wÀ-ỹ])(?:vào|quy|qui|nhập)(?![\wÀ-ỹ])", seg, maxsplit=1)   # 09/12/2026: nhu tach_tinh_vi_dtl (chu 'vị' cua vi dang khong phai kinh Vi)
        if len(_sau) == 2: seg = _sau[1]
        for k, kid in _DTL_KINH:
            if re.search(rf"(?<![\wÀ-ỹ]){k}(?![\wÀ-ỹ])", seg):
                kinh_bp.setdefault(kid, bp); seg = re.sub(rf"(?<![\wÀ-ỹ]){k}(?![\wÀ-ỹ])", " ", seg)
    doan = []   # (bo phan, than doan) cua muc Cong dung
    for d in re.split(r";", " ".join((r.get("cong_dung") or "").lower().split())):
        m = re.match(r"^\s*([^:;,()]{2,40}?)\s*(?:\([^)]*\))?\s*:\s*(.+)$", d)
        doan.append((la_bp(m.group(1)), m.group(2)) if m else ("", d))
    tc_bp = {}
    for tc in [v.strip(" .;") for v in re.split(r"[;]", r.get("chu_tri") or "") if v.strip(" .;")]:
        m = re.search(r"\(([^()]{2,20})\)\s*$", tc)
        bp = la_bp(m.group(1)) if m else ""
        if not bp:
            goc = re.sub(r"\s*\([^()]*\)\s*$", "", tc).lower()
            bp = next((b for b, than in doan if goc and goc in than), "")   # doan DAU TIEN chua ve (khong co -> ca vi)
        if bp: tc_bp[tc] = bp
    return kinh_bp, tc_bp


def tach_chi_dinh(van: str) -> list[str]:
    """21/09 20:55: cau chi dinh / cong dung (Hong Nghia, HNTY, tracuuduoclieu.vn) -> cac ve trieu chung / benh in (chu dau thuong): tach dau phay / cham phay /
    cham (khong cat trong ngoac); bo tien to 'Chua (cac chung)', doi tuong 'tre em / phu nu', ve ket qua / khuyen dung, ve cong nang (dong tu), ve ke cach dung /
    bo phan / nhan xet, ve dai > 45 ky tu hay > 6 tu, ve mot tu chi bo phan, ve bi cat ('mun n'). Dung chung cho bo nap va vocab_symptoms.cac_ve()."""
    t = re.sub(r"<[^>]+>.*$", "", van or "", flags=re.S); t = re.sub(r"\s*Cập nhật:.*$", "", t)
    t = re.sub(r"^\s*(chữa|trị|chủ trị|kinh trị|dùng chữa|dùng trị|dùng làm thuốc chữa|thông dụng chữa)\s*(các\s+chứng|chứng|các\s+bệnh|bệnh)?\s*", "", t.strip(), flags=re.I)
    ve, buf, sau = [], "", 0
    for ch in t:
        if ch == "(": sau += 1
        elif ch == ")": sau = max(0, sau - 1)
        if ch in ",;." and sau == 0: ve.append(buf); buf = ""
        else: buf += ch
    ve.append(buf); ra = []
    for v in ve:
        v = re.sub(r"\([^)]*\)", "", v).split(" - ")[0].split(" – ")[0].strip(" .;:-–"); v = RE_DAU_VE.sub("", v).strip()
        v = re.sub(r"^(còn |cũng |chuyên |chủ yếu |đặc biệt |dùng ngoài |dùng trong |dùng để |dùng )?(chữa|trị|chủ trị|kinh trị|trừ|trừa)\s+(các\s+chứng|chứng|các\s+bệnh|bệnh)?\s*", "", v, flags=re.I).strip()
        m_ = RE_DOI_TUONG.match(v)
        while m_: v = v[m_.end():].strip(" ,:"); m_ = RE_DOI_TUONG.match(v)
        v = re.sub(r"^(bị|mắc|đang|hay|thường)\s+", "", v).strip()
        if not v or v.lower() in BO_PHAN_DON or len(v.split()[-1]) == 1: continue
        if len(v) > 45 or len(v) < 2 or len(v.split()) > 6 or RE_KET_QUA.search(v) or RE_BO_VE.match(v) or RE_BO_TRONG.search(" " + v + " ") or not re.search(r"[a-zà-ỹ]", v, re.I): continue
        ra.append(v[0].lower() + v[1:])
    return ra

# TU VUNG TRIEU CHUNG (14/09/2026): data/vocab/symptom_variants.csv do
# vocab_symptoms.py sinh tu chinh cac ve TRIEU_CHUNG; bo nap doc lai de
# (a) khong sinh nut cho ve khong phai trieu chung (so lieu, chi dan, giai thich,
# tien luong, manh vo) - dua vao cot ve_khac cua muc; (b) gan ten_chuan/nhom;
# (c) sinh nut KHAI_NIEM_TC + canh CHUAN_HOA. Thu tu tai lap: bo nap (chua co tu
# vung) -> vocab_symptoms.py -> bo nap lai.
# LOP THE va LY LUAN CHUONG (14/09/2026): trich tay tu phan luan benh mo dau
# chuong (JSON trang chi giu muc/phuong, khong giu doan ly luan). Bang curated:
#   data/curated/patterns.csv     the_id, benh_id, ten_the, tang, trieu_chung, co_che, trang...
#   data/curated/condition_doctrine.csv benh_id, nguyen_nhan, tien_luong, trang...
# Nut THE (entity THE), canh THE_CUA -> BENH, CO_TRIEU_CHUNG tu THE (cung phep tach
# va tu vung nhu tieu de muc); thuoc tinh nguyen_nhan/tien_luong/trang_ly_luan tren BENH.
def nap_curated(ten: str) -> list[dict]:
    f = GOC / "data" / "curated" / ten
    if not f.exists():
        return []
    with f.open(encoding="utf-8-sig") as fh:
        return list(csv.DictReader(fh))


def nap_tu_vung(ten: str, khoa: str) -> dict:
    """Bang tu vung data/vocab/<ten>, khoa theo cot `khoa`. Rong neu chua sinh (chay tu_vung_*.py truoc)."""
    f = GOC / "data" / "vocab" / ten
    if not f.exists():
        return {}
    with f.open(encoding="utf-8-sig") as fh:
        return {r[khoa]: r for r in csv.DictReader(fh) if r[khoa]}


def nap_tu_vung_tc() -> dict:
    f = GOC / "data" / "vocab" / "symptom_variants.csv"
    if not f.exists():
        return {}
    with f.open(encoding="utf-8-sig") as fh:
        return {r["ten_goc"]: r for r in csv.DictReader(fh)}


def ap_quyet_da_chi(g, chi_dung: bool = False) -> dict:
    """21/09/2026 17:30: ap phan quyet hang doi 'khai niem vi mang > 1 chi' (data/vocab/herb_concept_multi_genus_<stamp>.csv, hop dong app §25) -
    doc data/curated/vocab_decisions.csv kind = da_chi (row_id = id khai niem): tach (sua_thanh = id trang web / muc DTL, ';') -> canh CHUAN_HOA
    trang/muc -> khai niem thanh deprecated (sua_boi = nguoi quyet), nut trang/muc khong con canh CHUAN_HOA hien hanh -> can_kiem = *_khong_khop
    de khoi C cho no khai niem rieng theo ten khoa hoc; dung -> khai niem duoc danh dau da xem (sua_boi). Goi TRUOC khoi C. Tra ve so dem."""
    f2 = GOC / "data" / "curated" / "vocab_decisions.csv"; n = collections.Counter(); g.cam_cap = getattr(g, "cam_cap", set())   # (trang/muc, khai niem) da tach - khoi C khong noi lai
    if not f2.exists(): return n
    with f2.open(encoding="utf-8-sig") as fh: rows = [r for r in csv.DictReader(fh) if r.get("kind") == "da_chi" and r.get("quyet")]
    for r in rows:
        kid = r["row_id"]; by = r.get("quyet_boi") or "actor:tav"; at = (r.get("quyet_luc") or "")[:10]
        if kid not in g.nut: continue
        if r["quyet"] == "dung":
            if not g.nut[kid].get("sua_boi", "").startswith("actor:tav"): g.nut[kid]["sua_boi"] = by; g.nut[kid]["sua_luc"] = at; n["dung"] += 1
            continue
        if r["quyet"] != "tach" or chi_dung: continue
        for sid in [x.strip() for x in (r.get("sua_thanh") or "").split(";") if x.strip()]:
            for k, e in g.canh.items():
                if k[0] == sid and e["predicate"] == "CHUAN_HOA" and e["target"] == kid and e.get("trang_thai_dong") != "deprecated":
                    e["trang_thai_dong"] = "deprecated"; e["sua_boi"] = by; e["sua_luc"] = at; n["canh_tach"] += 1   # ly do nam o vocab_decisions.csv (kind da_chi) + AuditLog deprecate
            g.cam_cap.add((sid, kid))
            con = sum(1 for k, e in g.canh.items() if k[0] == sid and e["predicate"] == "CHUAN_HOA" and e.get("trang_thai_dong") != "deprecated")
            if sid in g.nut and con == 0: g.nut[sid]["can_kiem"] = "tcdl_khong_khop" if sid.startswith("WEB_") else "dtl_khong_khop"; n["nut_tro_lai_hang_doi"] += 1
            elif sid in g.nut and con == 1 and g.nut[sid].get("can_kiem") == "1": g.nut[sid]["can_kiem"] = ""; n["het_da_nghia"] += 1   # con mot khai niem -> het co da nghia
        n["tach"] += 1
    return n


def ap_quyet_tu_vung_vi(g) -> dict:
    """21/09/2026 (hop dong app §24): ap PHAN QUYET cua chuyen gia tren hang doi ra soat tu vung vi (app > Duyet tu vung > tep
    data/vocab/herb_concept_review_<stamp>.csv) - doc data/app/export/app_Revision.csv (chi dong accepted; curation_store.export_accepted),
    table_name = ten tep, row_id = '<kind>:<ids>', field = quyet | sua_thanh. Dong khong bao gio xoa: khai niem bo -> trang_thai_dong =
    deprecated, canh CHUAN_HOA cu -> deprecated + canh moi (bang_chung = reviewer, can_cu = app:<row_id>); sua_boi / sua_luc = nguoi quyet.
      cum_khac_dau / trung_ten : gop (sua_thanh = id khai niem GIU) | giu_ca_hai | doi_ten (sua_thanh = 'KV_ID=ten moi' hoac ten moi -> id cuoi)
      mo_coi                   : gop (sua_thanh = id khai niem giu) | noi_lai (sua_thanh = id nut bien the, ';' nhieu) | bo
      khai_niem_chung          : sai (sua_thanh = id khai niem dung, hoac 'khong_co') | dung
      rac_tach_cau             : bo | doi_ten (sua_thanh = ten moi)
    Tra ve so dem de in."""
    f = GOC / "data" / "app" / "export" / "app_Revision.csv"; f2 = GOC / "data" / "curated" / "vocab_decisions.csv"
    n = collections.Counter()
    quyet: dict[str, dict] = {}
    if f.exists():
        with f.open(encoding="utf-8-sig") as fh:
            for r in csv.DictReader(fh):
                if not (r.get("table_name") or "").startswith("herb_concept_review_") or r.get("field") not in ("quyet", "sua_thanh"): continue
                if (r.get("curation_status") or "accepted") != "accepted": continue
                d = quyet.setdefault(r["row_id"], {"quyet": "", "sua_thanh": "", "by": "", "at": "", "tbl": r["table_name"]})
                d[r["field"]] = (r.get("new_value") or "").strip(); d["by"] = r.get("decided_by") or r.get("proposed_by") or "actor:app"; d["at"] = (r.get("decided_at") or r.get("proposed_at") or "")[:10]
    if f2.exists():   # 21/09: phan quyet ghi tay / do tro ly doc tung dong theo yeu cau anh (table, row_id, kind, quyet, sua_thanh, quyet_boi, quyet_luc) - cung ma quyet nhu hang doi app
        with f2.open(encoding="utf-8-sig") as fh:
            for r in csv.DictReader(fh):
                if r.get("table") not in ("TMHerbConcept", "TMSymptomConcept", "NORMALISED_TO") or not r.get("quyet"): continue
                quyet[f"{r['kind']}:{r['row_id']}"] = {"quyet": r["quyet"].strip(), "sua_thanh": (r.get("sua_thanh") or "").strip(), "by": r.get("quyet_boi") or "actor:tav", "at": (r.get("quyet_luc") or "")[:10], "tbl": "vocab_decisions"}
    if not quyet: return n
    KN = ("KHAI_NIEM_VI", "KHAI_NIEM_TC")
    def canh_cua(kid): return [k for k, e in g.canh.items() if e["predicate"] == "CHUAN_HOA" and e["target"] == kid]
    def deprecate(r, by, at): r["trang_thai_dong"] = "deprecated"; r["sua_boi"] = by; r["sua_luc"] = at
    def noi(s, giu, e_cu, by, at, rid):
        """canh CHUAN_HOA moi s -> giu, thua toa do canh cu, bang_chung reviewer."""
        k = (s, "CHUAN_HOA", giu)
        if k in g.canh: return
        e = dict(e_cu); e.update({"target": giu, "bang_chung": "reviewer", "can_cu": f"app:{rid}", "trang_thai_dong": "active", "nhap_boi": by, "nhap_luc": at, "sua_boi": by, "sua_luc": at}); g.canh[k] = e
    def gop(bo, giu, by, at, rid):
        if bo not in g.nut or giu not in g.nut or bo == giu: n["loi_id"] += 1; return
        for k in canh_cua(bo):
            e = g.canh[k]; noi(k[0], giu, e, by, at, rid); deprecate(e, by, at)
        deprecate(g.nut[bo], by, at); g.nut[bo]["can_kiem"] = ""; n["gop"] += 1
    for rid, d in quyet.items():
        q, st, by, at = d["quyet"], d["sua_thanh"], d["by"], d["at"]
        if not q: continue
        kind, _, ids = rid.partition(":")
        if kind in ("cum_khac_dau", "trung_ten", "mo_coi"):
            lst = [x for x in ids.split(";") if x]
            if q == "gop" and st in lst or (q == "gop" and kind == "mo_coi" and st.startswith("KV_")):
                for bo in lst:
                    if bo != st: gop(bo, st, by, at, rid)
            elif q == "doi_ten" and st:
                kid, _, ten = st.partition("=")
                if not ten: kid, ten = lst[-1], st
                if kid in g.nut: g.nut[kid]["node_name"] = ten.strip(); g.nut[kid]["ten_vi"] = ten.strip(); g.nut[kid]["sua_boi"] = by; g.nut[kid]["sua_luc"] = at; n["doi_ten"] += 1
                else: n["loi_id"] += 1
            elif q == "noi_lai" and st:
                giu = lst[-1]
                for sid in [x.strip() for x in st.split(";") if x.strip()]:
                    if sid in g.nut and giu in g.nut:
                        cu = [k for k, e in g.canh.items() if e["predicate"] == "CHUAN_HOA" and e["source"] == sid]
                        mau = g.canh[cu[0]] if cu else {"source": sid, "predicate": "CHUAN_HOA", "target": giu, "ma_nguon": MA_NGUON, "quyen": "", "chuong": "", "muc": "", "thu_tu": "", "trang": "", "cach_lay": "reviewer", "nhan_goc": "khong_ghi"}
                        for k in cu: deprecate(g.canh[k], by, at)
                        noi(sid, giu, mau, by, at, rid); n["noi_lai"] += 1
                    else: n["loi_id"] += 1
            elif q == "bo":
                for kid in ([lst[-1]] if kind == "mo_coi" else lst):
                    if kid in g.nut: deprecate(g.nut[kid], by, at); n["bo"] += 1
            elif q in ("giu_ca_hai", "dung", "sai"):
                for kid in lst:
                    if kid in g.nut: g.nut[kid]["can_kiem"] = ""; g.nut[kid]["sua_boi"] = by; g.nut[kid]["sua_luc"] = at
                n["giu"] += 1
        elif kind == "khai_niem_chung":
            sid, _, kid = ids.partition("->")
            k = (sid, "CHUAN_HOA", kid)
            if q == "sai" and k in g.canh:
                deprecate(g.canh[k], by, at)
                if st.startswith(("KV_", "KB_", "KTC_")) and st in g.nut: noi(sid, st, g.canh[k], by, at, rid)   # 21/09 20:20: duyet tai cho cung dung cho benh danh (KB_)
                elif st and st != "khong_co" and sid in g.nut: g.nut[sid]["can_kiem"] = "1"
                n["sai_canh"] += 1
            elif q == "dung" and k in g.canh: g.canh[k]["bang_chung"] = "reviewer"; g.canh[k]["can_cu"] = f"app:{rid}"; g.canh[k]["sua_boi"] = by; g.canh[k]["sua_luc"] = at; n["dung_canh"] += 1
        elif kind == "rac_tach_cau":
            kid = ids
            if kid not in g.nut: n["loi_id"] += 1; continue
            if q == "bo":
                for k in canh_cua(kid):
                    deprecate(g.canh[k], by, at)
                    if k[0] in g.nut: g.nut[k[0]]["can_kiem"] = "1"; g.nut[k[0]]["nhom_tc"] = "" if g.nut[k[0]].get("nhom_tc") == "khac" else g.nut[k[0]].get("nhom_tc", "")   # 21/09: 'khac' cua khai niem bo -> chua xep (rong)
                if g.nut[kid].get("nhom_tc") == "khac": g.nut[kid]["nhom_tc"] = ""
                deprecate(g.nut[kid], by, at); n["bo"] += 1
            elif q == "doi_ten" and st: g.nut[kid]["node_name"] = st; g.nut[kid]["ten_vi"] = st; g.nut[kid]["sua_boi"] = by; g.nut[kid]["sua_luc"] = at; n["doi_ten"] += 1
            elif q == "dung": g.nut[kid]["can_kiem"] = ""; n["giu"] += 1
    return n


from herb_vocab_lists import DANG as _DANG

def ma_bo_phan(text: str) -> str:
    """21/09/2026: bo phan dung MA (danh sach BO_PHAN, herb_vocab_lists) quet tu doan mo ta in (Do Tat Loi 'Bo phan dung', trang web):
    'la co lan it canh non ...' -> 'lá;cành'. Thu tu xuat hien; tu khoa dai truoc ('vỏ rễ' truoc 'vỏ' / 'rễ'); khong co tu nao -> rong (mo ta o part_used_text)."""
    from herb_vocab_lists import BO_PHAN
    t = " ".join(unicodedata.normalize("NFC", text or "").lower().split()); hits = []
    for k in sorted(BO_PHAN, key=len, reverse=True):
        m = re.search(r"(?<![\wÀ-ỹ])" + re.escape(k) + r"(?![\wÀ-ỹ])", t)
        if m: hits.append((m.start(), k)); t = t[:m.start()] + " " * len(k) + t[m.end():]
    return ";".join(k for _, k in sorted(hits))

def khong_dau(s: str) -> str:
    s = s.replace("đ", "d").replace("Đ", "D")
    return "".join(c for c in unicodedata.normalize("NFD", s)
                   if not unicodedata.combining(c))


class DoThi:
    def __init__(self) -> None:
        self.nut: dict[str, dict] = {}
        self.canh: dict[tuple, dict] = {}
        self.canh_bo = 0
        self.toa_do: dict[str, dict] = {}   # nut -> toa do tac pham (quyen, chuong, muc, thu_tu, trang) lay tu canh dau tien (18/09/2026)
        self.trung_ten: dict[str, set] = {}   # id bi >=2 ten khac nhau (loi bo dau) - in canh bao cuoi lan nap

    def them_nut(self, nid: str, ten: str, loai: str, **them) -> str:
        if (nid in self.nut and loai in ("TRIEU_CHUNG", "VI_THUOC", "KHAI_NIEM_VI", "KHAI_NIEM_TC", "KHAI_NIEM_BENH")   # id sinh tu ten -> hai ten = loi
                and self.nut[nid]["node_name"].strip().lower() != (ten or "").strip().lower() and loai == self.nut[nid]["entity_type"]):
            # cung id, ten khac: dau hieu ma() bo dau lam hai ten trung (15/09/2026: 'mật xanh'/'mặt xanh'); ghi de bao cuoi lan nap
            self.trung_ten.setdefault(nid, set()).update({self.nut[nid]["node_name"], ten})
        if nid not in self.nut:
            # node_name CO DAU (14/09/2026, anh Van): ban khong dau chi dung cho id.
            self.nut[nid] = {"node_id": nid, "node_name": ten,
                             "entity_type": loai, "ten_khoa_hoc": "",
                             "ho_thuc_vat": "", "muc_khop": "",
                             "vi_tri_bang_tra": "", "ten_vi": ten,
                             "can_kiem": "", "tieu_de": "", "doi_tuong": "",
                             "ket_qua_hua": "", "benh_id": "", "ve_khac": "",
                             "ten_chuan": "", "nhom_tc": "", "tang": "", "co_che": "",
                             "nguyen_nhan": "", "tien_luong": "", "trang_ly_luan": "",
                             "bo_phan": "", "bo_phan_in": "", "dang_dung": "", "bao_che": "", "trang_thai": "", "bang_vi_so": "", "loai_tv": "", "loi_dan": "", **them}
        return nid

    def them_canh(self, s: str, p: str, t: str, *, quyen, trang, nhan_goc,
                  duong_dung="", vai_tro="", vai_tro_ghi="", chuong="", muc="",
                  thu_tu="", nguoi_lam="", nguoi_nhan="", ngoi_ghi="",
                  lop="tac_gia", cach_lay=None, can_cu="", ly_do="",
                  toa_do="", giai_duoc="", luong="", luong_so_min="", luong_so_max="",
                  luong_don_vi="", luong_chung="", bang_chung="", dieu_kien="") -> None:
        # Canh BAC phan biet theo can_cu: mot bai co the bac HAI loi cam cua
        # cung mot muc (Re co tranh + gung song, in 243).
        # QUY_KINH (pha C): mot vi co the vao cung mot kinh voi HAI vai tro (Dai hoang: ta + luong) -> khoa them vai_tro.
        khoa = (s, p, t) if p not in ("BAC", "QUY_KINH", "TAC_DONG_KINH") else ((s, p, t, can_cu) if p == "BAC" else (s, p, t, vai_tro))   # v18 30/09: TAC_DONG_KINH khoa nhu QUY_KINH
        if khoa in self.canh:
            self.canh_bo += 1      # trung bo ba: giu ban dau tien
            return
        # TOA DO KE THUA (18/09/2026, ra cau truc buoc 3 - kiem_cot: REFERS_TO / FOLLOWS_METHOD / PATTERN_OF / SUBSTITUTE_FOR
        # co book/chapter/entry_no rong): mot canh duoc PHAT BIEU trong muc cua nut nguon, nen khi noi goi khong dua
        # (quyen, chuong, muc, thu_tu) thi lay cua nut nguon - da ghi o lan dau nut ay mang toa do (xem cuoi ham).
        if not chuong and s in self.toa_do:
            td = self.toa_do[s]
            quyen = quyen or td["quyen"]; chuong = td["chuong"]; muc = muc or td["muc"]; thu_tu = thu_tu or td["thu_tu"]; trang = trang or td["trang"]
        # TOA DO THEO TAC PHAM (them 12/09/2026): (quyen, chuong, muc, thu_tu)
        # la khoa song qua lan xep chu; `trang` chi con la thuoc tinh phu cua
        # ban in 2007. Xem theory 6.27 va phu luc A cua chinh ban in (in 363)
        # - nguoi bien tap cung chi muc theo quyen/chuong/muc, khong theo trang.
        self.canh[khoa] = {"source": s, "predicate": p, "target": t,
                           "ma_nguon": MA_NGUON_THEO_QUYEN.get(quyen, MA_NGUON), "quyen": quyen,
                           "chuong": chuong, "muc": muc, "thu_tu": thu_tu,
                           "trang": trang,
                           "cach_lay": cach_lay or CACH_LAY, "nhan_goc": nhan_goc,
                           "ma_tham_dinh": "", "duong_dung": duong_dung,
                           # Vai tro cua LAN NHAC nay, chi ghi khi ban ghi trang
                           # da ghi de vi phep suy tu lop bao che cho ra sai. De
                           # trong nghia la theo phep suy - KHONG nghia la vi hop
                           # thanh.
                           "vai_tro": vai_tro, "vai_tro_ghi": vai_tro_ghi,
                           # HAI NGOI cua hanh dong (12/09/2026): ai lam, len ai.
                           # ngoi_ghi = 1 khi ban ghi noi; 0 khi la mac dinh
                           # (thay_thuoc, benh_nhan) do bo nap dien.
                           "nguoi_lam": nguoi_lam, "nguoi_nhan": nguoi_nhan,
                           # LOP NOI (12/09/2026): `tac_gia` = loi cua Tue Tinh
                           # qua ban dich; `bien_tap_2007` = chan trang cua nguoi
                           # bien tap ban in 2007. Ghi tuong minh tren MOI canh
                           # de hai lop khong tron nhau.
                           "lop": lop,
                           # CANH BAC (12/09/2026): `can_cu` = ma loi cam bi bac
                           # (dong prohibitions.csv hoac nut CHU_THICH_BIEN_TAP), `ly_do`
                           # = vi sao goi la mau thuan. Trong o moi canh khac.
                           "can_cu": can_cu, "ly_do": ly_do,
                           # CANH CHUAN_HOA (15/09/2026, schema v4): `bang_chung` = ai noi hai ten la mot:
                           # heuristic (luat cua tro ly) / dictionary_499 (tu dien 499 vi cua chinh sach) /
                           # author_asserted (chinh Tue Tinh noi, trong Hong Nghia: can_cu = HNGTYT_TT501:HN_Cnnnn)
                           # / reviewer (thay thuoc duyet). Trong o moi canh khac.
                           "bang_chung": bang_chung,
                           # CANH BIEN_THE_CUA (schema v4, pha B Hong Nghia 15/09/2026): `dieu_kien` = dieu kien gia giam do sach neu
                           # ("neu than minh dau nhuc"); NDTH: dieu_kien_bien_the cua ban ghi trang. Trong o canh khac.
                           "dieu_kien": dieu_kien,
                           # CANH THAM_CHIEU (12/09/2026): `toa_do` = he toa do
                           # con tro dung (so_muc / so_phuong / so_trang / ten_bai
                           # / chu_thich / o_tren), `giai_duoc` = 1 neu con tro
                           # giai duoc trong ban 2007, 0 neu dich la du kien.
                           "toa_do": toa_do, "giai_duoc": giai_duoc,
                           # LUONG VAT LIEU cua lan nhac (12/09/2026): doan chu
                           # sach in ("Hat sen 2 lang"), so + don vi khi doc
                           # duoc, may_sinh tu parse_dose.tach_luong;
                           # luong_chung = 1 khi suy tu cau chung ("deu bang
                           # nhau", "moi vi 2 dong") - chi ap cho vi hop_thanh.
                           # Trong = sach khong ghi luong cho lan nhac nay.
                           "luong": luong, "luong_so_min": luong_so_min,
                           "luong_so_max": luong_so_max, "luong_don_vi": luong_don_vi,
                           "luong_chung": luong_chung,
                           "ngoi_ghi": ngoi_ghi}
        if chuong:   # 18/09/2026: ghi toa do tac pham cho nut nguon (va nut dich khi muc dinh nghia nut dich: bai cua chi dinh)
            self.toa_do.setdefault(s, {"quyen": quyen, "chuong": chuong, "muc": muc, "thu_tu": thu_tu, "trang": trang})
            if p == "DIEU_TRI_BANG": self.toa_do.setdefault(t, {"quyen": quyen, "chuong": chuong, "muc": muc, "thu_tu": thu_tu, "trang": trang})


def nap_trang() -> list[dict]:
    ra = []
    for f in sorted(TRANG.glob("*.json")):
        ra.append(json.loads(f.read_text(encoding="utf-8-sig")))
    return ra


def main() -> int:
    bg = nap_trang()
    if not bg:
        raise SystemExit("chua co ban ghi trang nao")
    g = DoThi()
    TU_VUNG_TC = nap_tu_vung_tc()
    def _them_trieu_chung(cid, van, predicate, toa, ly_do, chi_da_biet=False):
        """21/09 20:55 (anh Van chon viec 1: chi dinh cua Hong Nghia / HNTY / tracuuduoclieu.vn vao do thi): ve trieu chung / benh in tu tach_chi_dinh()
        -> nut TRIEU_CHUNG (id theo tu vung nhu NDTH / DTL) + canh `predicate` (CO_TRIEU_CHUNG cho muc chi dinh, CHU_TRI cho trang vi) cach_lay = suy_dien.
        vocab_symptoms.cac_ve() doc cung cac cau bang cung ham -> khai niem. Tra ve so canh."""
        k = 0
        for tc in tach_chi_dinh(van):
            tv = TU_VUNG_TC.get(tc)
            if tv and tv["loai"] != "trieu_chung": continue
            if chi_da_biet and not tv: continue   # Hong Nghia: chi dinh la van xuoi ke chung (nhieu ve khong phai trieu chung) -> chi nhan ve DA CO trong tu vung
            tcid = tv["tc_id"] if tv and tv.get("tc_id") else f"TC_{ma(tc)}"
            if tcid not in g.nut: g.them_nut(tcid, tc, "TRIEU_CHUNG")
            if tv:
                ten_chuan = tv["ten_chuan"] or tc; g.nut[tcid]["ten_chuan"] = ten_chuan; g.nut[tcid]["nhom_tc"] = tv["nhom"]
                if not g.nut[tcid].get("can_kiem"): g.nut[tcid]["can_kiem"] = "tu_vung" if tv["can_kiem"] == "1" else ""
                kid = tv["khai_niem_id"] or f"KTC_{ma(ten_chuan)}"   # khai niem trieu chung + canh CHUAN_HOA (nhu NDTH / DTL)
                if kid not in g.nut: g.them_nut(kid, ten_chuan, "KHAI_NIEM_TC"); g.nut[kid]["nhom_tc"] = tv["nhom"]
                if (tcid, "CHUAN_HOA", kid) not in g.canh:
                    g.them_canh(tcid, "CHUAN_HOA", kid, nhan_goc="khong_ghi", cach_lay="suy_dien", bang_chung=bang_chung_tv(tc, ten_chuan, tv), can_cu=tv.get("can_cu", ""), **toa)
            k += 1
            if (cid, predicate, tcid) in g.canh: continue
            g.them_canh(cid, predicate, tcid, nhan_goc="khong_ghi", cach_lay="suy_dien", thu_tu=str(k), **({"ly_do": ly_do} if predicate == "CHU_TRI" else {}), **toa)   # HAS_SYMPTOM khong co cot ly do / can cu
        return k
    phong_benh, chan_doan, hinh_ve, ke_toan, phep_chua = [], [], [], [], []
    sau_dung_thuoc = []
    cam_ky = []           # bang rieng (12/09/2026), xem chu thich noi ghi
    # 03/12/2026 (P24 §0T item 3): curated supplement of prohibitions missed by the page records, keyed (trang_pdf, muc, phuong order)
    CAM_BO_SUNG: dict = {}; n_cam_bo_sung = 0
    buoc_che_tho = []     # 03/12/2026 (P24 §0W.5 item 5): every NDTH bao_che.buoc step with its doi_tuong; filtered to toxic herbs before writing
    _fbs = CURATED / "prohibitions_supplement_20261203.csv"
    if _fbs.exists():
        for _r in csv.DictReader(_fbs.open(encoding="utf-8-sig")):
            CAM_BO_SUNG.setdefault((int(_r["trang_pdf"]), _r["muc"], int(_r["phuong_thu_tu"])), []).append(_r)
    cam_ky_muc_cho = []   # cam ky cap muc, doi den cuoi de dien `vi` khi nut da co
    dem_ck_muc: Counter = Counter()
    CT_MAC_DINH_MUC = {"an_uong": "benh_nhan", "hanh_vi": "benh_nhan",
                       "dung_cu": "nguoi_che", "vat_lieu": "nguoi_che",
                       "dong_tac": "nguoi_che", "nguoi_dung": "thay_thuoc"}
    chu_thich_bt = []     # bang rieng cho lop bien tap 2007 (12/09/2026)
    thu_thuat = []        # lop thu thuat - buoc tren benh nhan (12/09/2026)
    lieu = []             # lieu / so lan / thoi diem / thoi gian (12/09/2026)
    def _them_lieu(pid, van, toa):
        """21/09 20:35 (anh Van chon viec (4)): LIEU DUNG cua phuong Hong Nghia / HNTY / Do Tat Loi tu cot cach_dung (sach) -> doses.csv qua parse_dose.tach,
        cung khuon NDTH / TCDL (may_sinh; lieu_lan / so_lan / chia_lan / thoi_diem / thoi_gian / quy_tac; dong can -> gam qua ra_gam). Vang mat = khong dong."""
        k = 0
        for j_, d_ in enumerate(parse_dose(van or ""), 1):
            lieu.append({"phuong": pid, "loai": d_["loai"], "gia_tri": d_["gia_tri"], "so_min": "" if d_["so_min"] is None else d_["so_min"], "so_max": "" if d_["so_max"] is None else d_["so_max"],
                         "don_vi": d_["don_vi"], "so_gam_min": ra_gam(d_["so_min"], d_["don_vi"]) if d_["so_min"] is not None else "", "so_gam_max": ra_gam(d_["so_max"], d_["don_vi"]) if d_["so_max"] is not None else "",
                         "bien": "", "quy_tac": "", "cach_lay": "may_sinh", **toa, "thu_tu": str(j_)}); k += 1
        return k
    muc_nguon = []        # SourceSection (v12 20:30): tung muc co tieu de cua mot muc tu, nguyen van (17/09/2026 20:40: bat dau voi 108 bai web)
    canh_ct_cho = []      # canh CHU_THICH_CHO hoan toi khi moi nut VI da co
    nhan_de_quyen: dict[str, str] = {}
    chuong_theo_quyen: dict[str, set] = defaultdict(set)
    # Phuong co ten: theo doi tap vi cua tung lan xuat hien de phat hien lech.
    lan_xuat_hien: dict[str, list[tuple[int, tuple[str, ...]]]] = defaultdict(list)
    # Cac lan mot phuong co ten duoc TIEP tu trang truoc - dem rieng, xem
    # loi comment o cho ghi vao.
    tiep_theo_ten: dict[str, list[int]] = defaultdict(list)
    # Muc co `ten_phuong` MA KHONG CO PHUONG NAO: in 219 muc 15 chi mang mot
    # loi tro '(Cach che va lieu dung xem muc Hu lao, phuong so 11 o tren)'.
    # Muc ay ve ban chat la MOT CANH - no noi bai o chuong Hu lao cung chua duoc
    # cac chung cua chuong Bo ich - chu khong phai mot nut moi. Bo dem `lan_xuat_hien`
    # khong thay no (no khong co `vi` de so), nen phai dem rieng, khong thi mot
    # tham chieu bat qua chuong bien mat khong dau vet.
    tro_toi_ten: dict[str, list[int]] = defaultdict(list)
    dem_muc_khong_so: Counter = Counter()
    # SO THU TU PHUONG VO DANH DEM THEO MUC, XUYEN TRANG (them 12/09/2026).
    # Truoc do pid = f"{cid}_P{j}" voi j dem lai tu 1 o MOI TRANG: mot muc chay
    # sang trang sau thi bai dau tien cua trang sau (P01) VA vao bai dau tien
    # cua trang truoc (P01) - hai bai khac vi thanh mot nut, tap vi gop nham.
    # Dem tren du lieu 12/09: 132 trang mo bang muc tiep + phuong vo danh,
    # muc 21 'Cac thu lo' (in 333-334) co 16 bai ma do thi chi co 15 nut.
    dem_phuong_cid: Counter = Counter()
    # Bai cuoi cung da nap cua moi muc - de noi bien the bi ranh trang cat.
    pid_cuoi_cid: dict[str, str] = {}
    ng_theo_cid: dict[str, str] = {}

    for d in bg:
        tp, ti = d["trang_pdf"], d["trang_in_doc_duoc"]
        quyen = d["quyen"]
        loai_trang = d.get("loai_trang", "bai_thuoc")
        ke_toan.append({"trang_pdf": tp, "trang_in": ti, "quyen": quyen,
                        "loai_trang": loai_trang,
                        "benh": d.get("benh", ""),
                        "so_muc": len(d.get("muc", []))})
        # NHAN DE QUYEN: mot cap phan loai do chinh sach dat ra, tren dau cap
        # chuong benh. Chi co tren trang bia quyen. Gom lai de moi CHUNG trong
        # quyen ay tra duoc ve lop cua no.
        if d.get("nhan_de_quyen"):
            nhan_de_quyen[quyen] = d["nhan_de_quyen"]

        for e in (d.get("phong_benh") or []):
            for v in e.get("vi", []):
                phong_benh.append({"benh": e.get("benh") or d.get("benh", ""),
                                   "ten_vi": v, "mo_ta": e.get("mo_ta", ""),
                                   "ma_nguon": MA_NGUON, "quyen": quyen,
                                   "trang": ti})
        for e in (d.get("chan_doan") or []):
            for v in e.get("vi", []):
                chan_doan.append({"benh": e.get("benh") or d.get("benh", ""),
                                  "ten_vi": v, "mo_ta": e.get("mo_ta", ""),
                                  "ma_nguon": MA_NGUON, "quyen": quyen,
                                  "trang": ti})
        for e in (d.get("hinh_ve") or []):
            hinh_ve.append({"chu_thich": e.get("chu_thich") or "",
                            "doc_duoc": "1" if e.get("doc_duoc") else "0",
                            "vi_tri": e.get("vi_tri", ""),
                            "ma_nguon": MA_NGUON, "quyen": quyen, "trang": ti})

        # CHU THICH CHAN TRANG CUA NGUOI BIEN TAP 2007 -> nut CHU_THICH_BIEN_TAP
        # (12/09/2026). Day la lop noi THU HAI trong cung mot trang in: tac gia
        # (qua ban dich) noi "dung Ban mieu", nguoi bien tap noi "Ban mieu cam
        # uong". Truoc hom nay 22 chan trang chi nam trong ban ghi; do thi khong
        # co cho cho mot loi noi KHONG PHAI cua tac gia, nen hoac bo, hoac tron.
        # Khoa theo TRANG IN chu khong theo (quyen, chuong, muc): chan trang la
        # vat cua ban in 2007, khong phai cua tac pham - day la lop duy nhat ma
        # so trang la toa do dung. Canh CHU_THICH_CHO chi sinh khi ban ghi neu
        # `vi` (9/22); chan trang noi ve benh, ve thuat ngu, hay marker treo
        # khong co chan trang thi chi co nut + dong bang, khong bia canh.
        for e in (d.get("chu_thich_ban_in") or []):
            so_ct = e.get("so")
            nid = f"CTBT_{tp}_{so_ct}"
            nv = e.get("nguyen_van") or ""
            treo = bool(e.get("khong_co_chan_trang"))
            # 16/09/2026 (spec §14 diem 7): chan trang cua bien tap 2007 KHONG tai phan phoi nguyen van;
            # do thi giu tom y (data/curated/footnote_gists.csv, nhap boi tro ly) + toa do trang.
            tom_y = TOM_Y_CT.get(nid, "")
            if nv and not tom_y: raise SystemExit(f"chu thich {nid} chua co tom y trong data/curated/footnote_gists.csv")
            g.them_nut(nid, tom_y if nv else f"[marker ({so_ct}) treo, khong co chan trang]",
                       "CHU_THICH_BIEN_TAP")
            v = e.get("vi")
            vid = f"VI_{ma(v)}" if v else ""
            if vid:
                # Nut VI cua chinh trang nay chua sinh o thoi diem nay (chan
                # trang doc truoc bai). Hoan canh toi sau vong lap.
                canh_ct_cho.append((nid, vid, v, quyen, ti, d.get("benh", ""), str(so_ct)))   # 18/09: + chuong cua trang, so chan trang
            chu_thich_bt.append({
                "ma": nid, "so": so_ct, "trang_pdf": tp, "trang_in": ti, "quyen": quyen,
                "vi": vid, "chu_duoc_chu": e.get("chu_duoc_chu", ""),
                "khong_co_chan_trang": "1" if treo else "0",
                "tom_y": tom_y, "ma_nguon": MA_NGUON, "lop": "bien_tap_2007"})

        if loai_trang != "bai_thuoc":
            continue

        cid_theo_so: dict[str, str] = {}
        ng_theo_so: dict[str, str] = {}
        for m in d.get("muc", []):
            benh = m.get("benh") or d["benh"]
            so = m.get("so")
            if so is None:
                dem_muc_khong_so[(quyen, benh)] += 1
                khoa_so = f"X{dem_muc_khong_so[(quyen, benh)]}"
            else:
                khoa_so = f"{int(so):02d}" if str(so).isdigit() else str(so)
            chuong_theo_quyen[quyen].add(benh)
            # ID NUT CHUNG MANG CA QUYEN (them 11/09/2026). Truoc do id la
            # CHUNG_<benh>_M<so>, nen hai chuong CUNG TEN o hai quyen va nhau:
            # 'Trang nhac' (ten suy sai cua chuong IX Q.VI, in 186) gop nham
            # voi 'Trang nhac' that cua Q.X (in 327-328) - hai muc, hai bai,
            # hai quyen thanh mot nut. Quyen dat SAU ten chuong de cac tien to
            # "CHUNG_<benh>_" (papers/paper25/do_duong_co_so.py) van khop.
            cid = f"CHUNG_{ma(benh)}_Q{quyen}_M{khoa_so}"
            moi = cid not in g.nut
            g.them_nut(cid, m["tieu_de"], "CHUNG")
            if moi:
                # TACH TIEU DE (14/09/2026): xem tach_tieu_de.
                tt_ = tach_tieu_de(m["tieu_de"])
                g.nut[cid]["node_name"] = tt_["chung_chinh"]
                g.nut[cid]["tieu_de"] = m["tieu_de"]
                g.nut[cid]["doi_tuong"] = " | ".join(tt_["doi_tuong"])
                g.nut[cid]["ket_qua_hua"] = " | ".join(tt_["ket_qua"])
                g.nut[cid]["loi_dan"] = " | ".join(tt_["loi_dan"])   # 03/12/2026 (P24 §0T item 1): advice clauses of the title (TMIndication.advice)
                g.nut[cid]["can_kiem"] = "tach_tieu_de" if (tt_["trieu_chung"] or tt_["doi_tuong"] or tt_["ket_qua"] or tt_["loi_dan"]) else ""
                if RE_PHI_Y_TE.match(tt_["chung_chinh"]): g.nut[cid]["can_kiem"] = "phi_y_te"   # 01/10/2026 (bug 4): 'trừ muỗi' - cong dung phi y te, khong phai chi dinh chua benh
                # NUT BENH (chuong): tu truong `benh` cua trang, truoc day chi la
                # toa do trong id.
                bid = f"BENH_{ma(benh)}_Q{quyen}"
                g.them_nut(bid, benh, "BENH")
                g.nut[cid]["benh_id"] = bid
                g.them_canh(cid, "THUOC_BENH", bid, quyen=quyen, trang=ti,
                            nhan_goc="khong_ghi", chuong=benh, muc=str(so))
                k_ = 0
                for tc in tt_["trieu_chung"]:
                    tv = TU_VUNG_TC.get(tc)
                    if tv and tv["loai"] != "trieu_chung":
                        # ve khong phai trieu chung: giu tren muc, khong bia nut
                        g.nut[cid]["ve_khac"] = (g.nut[cid]["ve_khac"] + " || " if g.nut[cid]["ve_khac"] else "") + f"{tv['loai']}: {tc}"
                        continue
                    k_ += 1
                    tcid = tv["tc_id"] if tv and tv.get("tc_id") else f"TC_{ma(tc)}"   # id tu tu vung: tranh 'mật xanh' trung 'mặt xanh' khi bo dau
                    g.them_nut(tcid, tc, "TRIEU_CHUNG")
                    g.them_canh(cid, "CO_TRIEU_CHUNG", tcid, quyen=quyen, trang=ti,
                                nhan_goc=nhan_goc_tu_tieu_de(m["tieu_de"]), chuong=benh,
                                muc=str(so), thu_tu=str(k_), cach_lay="suy_dien")
                    if tv:
                        ten_chuan = tv["ten_chuan"] or tc
                        g.nut[tcid]["ten_chuan"] = ten_chuan; g.nut[tcid]["nhom_tc"] = tv["nhom"]
                        g.nut[tcid]["can_kiem"] = "tu_vung" if tv["can_kiem"] == "1" else ""
                        kid = tv["khai_niem_id"] or f"KTC_{ma(ten_chuan)}"
                        g.them_nut(kid, ten_chuan, "KHAI_NIEM_TC")
                        g.nut[kid]["nhom_tc"] = tv["nhom"]
                        g.them_canh(tcid, "CHUAN_HOA", kid, quyen=quyen, trang=ti, nhan_goc="khong_ghi",
                                    chuong=benh, muc=str(so), cach_lay="suy_dien", bang_chung=bang_chung_tv(tc, ten_chuan, tv), can_cu=tv.get("can_cu", ""))
            # NHAN GOC LA THUOC TINH CUA MUC, KHONG CUA TRANG (12/09/2026): mot
            # muc chay sang trang sau mang tieu de rut gon '(tiep in N) ...' o
            # trang sau, nen suy lai tu tieu de ay cho ra nhan khac voi nhan suy
            # tu tieu de day du o trang dau - bo kiem luoc do bao 9 canh lech
            # (CHUNG_MUN_NHOT_QX_M03). Suy MOT lan tu tieu de dau tien cua muc.
            if moi:
                ng_theo_cid[cid] = nhan_goc_tu_tieu_de(m["tieu_de"])
            ng = ng_theo_cid[cid]
            # CAM KY CAP MUC (12/09/2026): danh sach cam cua ca chuong / ca sach
            # (Duong thai in 237-238). pham_vi = "muc"; `vi` chi dien khi ten
            # da co nut VI_THUOC (khong bia nut cho ten chua tung xuat hien
            # trong bai nao - Le lo, Thuy ngan...), `ten_vi` luon co.
            for e in (m.get("cam_ky_muc") or []):
                # Dem XUYEN TRANG theo cid (muc 3 Duong thai chay in 237 -> 238):
                # dem lai tu 1 o moi trang thi 'Bim bim' (238) de len 'Ban mieu'
                # (237) - bat duoc 12/09 khi tra ma cho bang mau thuan.
                dem_ck_muc[cid] += 1
                k = dem_ck_muc[cid]
                tv = e.get("ten_vi", "")
                vid = f"VI_{ma(tv)}" if tv else ""
                cam_ky_muc_cho.append({
                    "ma": f"CK_{cid}_M{k}", "phuong": "", "muc_id": cid,
                    "vi": vid, "ten_vi": tv, "pham_vi": "muc",
                    "dieu_kien": e.get("dieu_kien") or "khong_ghi",
                    "dieu_kien_ghi": "1" if e.get("dieu_kien") else "0",
                    "dieu_kien_nv": e.get("dieu_kien_nv", ""),
                    "danh_sach_mo": "1" if m.get("danh_sach_mo") else "0",
                    "loai": e.get("loai", ""),
                    "chu_the": e.get("chu_the") or CT_MAC_DINH_MUC.get(e.get("loai"), ""),
                    "chu_the_ghi": "1" if e.get("chu_the") else "0",
                    "thoi_han": e.get("thoi_han") or "khong_ghi",
                    "co_che": e.get("co_che") or "khong_ghi",
                    "mo_ta": e.get("mo_ta", ""), "nguyen_van": e.get("nguyen_van", ""),
                    "ma_nguon": MA_NGUON, "quyen": quyen, "chuong": benh,
                    "muc": str(so), "thu_tu": "", "trang": ti})
            cid_theo_so[str(m.get("so"))] = cid
            ng_theo_so[str(m.get("so"))] = ng

            # PHAI loai ca muc TIEP SANG TRANG SAU. Mot muc mo o cuoi trang va
            # co phuong nam o trang ke tiep cung co `phuong` rong tren ban ghi
            # nay - nhung no khong phai mot muc chi-tro-toi.
            #
            # Lan chay dau tien cua phep kiem nay bao "in 217: Phu tang chi bao ->
            # KHONG TIM THAY bai duoc tro toi", trong khi bai ay nam ngay o in 218.
            # Do la DUNG loi ma vong truoc vua sua cho phep kiem "lech tap vi"
            # (mot muc tiep trang bi dem thanh mot lan xuat hien moi) - mac lai
            # trong cung mot tep, mot vong sau. Ghi ra day vi mot loi lap lai la
            # mot du kien ve nguoi viet, khong phai mot su co.
            if m.get("ten_phuong") and not m.get("phuong") and not m.get("tiep_trang_sau"):
                tro_toi_ten[m["ten_phuong"]].append(ti)

            for j, ph in enumerate(m.get("phuong", []), 1):
                ten_ph = ph.get("ten_phuong")
                if ten_ph:
                    # KHOA BAI CO TEN = TEN + MUC (12/09/2026, P23 buoc 1 cau
                    # H5-04). Truoc do pid = PHUONG_<ten> cho ca sach: 'Bi cap
                    # hoan' in 132 (Dai hoang, Can khuong, Ba dau...) va in 201
                    # (Mu cay vu bo, Bo hong bep, Gung...) - hai bai khac han -
                    # thanh MOT nut, tap vi tron. Bo nap da in canh bao 'LECH
                    # TAP VI' tu 10/09 ma khong ai sua khoa; mot cau HOI tren
                    # do thi moi bat duoc. Mot bai bi ranh trang cat (Cao bo am
                    # in 213-214) van la mot nut vi cid cua muc tiep trang
                    # khong doi.
                    pid = f"PHUONG_{ma(ten_ph)}__{cid[len('CHUNG_'):]}"
                    g.them_nut(pid, ten_ph, "PHUONG")
                    # MOT MUC TIEP TU TRANG TRUOC KHONG PHAI MOT LAN XUAT
                    # HIEN MOI. Them 10/09/2026 sau khi bo do bao "Cao bo am:
                    # 2 lan (in 213, 214) - LECH TAP VI", trong khi do la MOT
                    # bai duy nhat bi trang giay cat doi: nua dau o cuoi in 213,
                    # nua sau o dau in 214, va moi nua chi nhac nhung vi cua
                    # rieng no.
                    #
                    # Cho lech nay khong vo hai vi bao thua. No vo hai vi bao
                    # NHAM THU: canh bao "lech tap vi" ton tai de bat mot TEN
                    # dung cho HAI BAI KHAC NHAU (Bi cap hoan o in 132 va in
                    # 201, hai tap vi giao rong). Neu cung canh bao ay cung keu
                    # o moi bai bi cat trang thi no khong con phan biet duoc hai
                    # chuyen - va mot canh bao khong phan biet duoc thi som muon
                    # cung bi bo qua, dung luc no keu that.
                    if not m.get("tiep_muc_truoc"):
                        lan_xuat_hien[ten_ph].append(
                            (ti, tuple(sorted(ten_vi(v) for v in ph.get("vi", [])))))
                    else:
                        tiep_theo_ten[ten_ph].append(ti)
                else:
                    dem_phuong_cid[cid] += 1
                    tt = dem_phuong_cid[cid]
                    if ph.get("bien_the_cua_phuong_truoc") and cid in pid_cuoi_cid:
                        # BIEN THE BI RANH TRANG CAT KHOI BAI GOC: 'Theo phuong
                        # tren gia them ...' o dau trang sau. Ban ghi theo trang
                        # khong dat gia_them qua trang, nen ghi thanh phuong rieng
                        # co co `bien_the_cua_phuong_truoc`; o day noi lai bang
                        # canh BIEN_THE_CUA toi bai cuoi cua cung muc o trang truoc.
                        # Sau cho tren du lieu: in 130, 139, 252, 261, 340, 350.
                        goc = pid_cuoi_cid[cid]
                        pid = f"{goc}_BTT"
                        dk = ph.get("dieu_kien_bien_the") or "theo phương trên, gia thêm"
                        g.them_nut(pid, f"{g.nut[goc]['ten_vi']} (gia giảm: {dk})", "PHUONG")
                        g.them_canh(pid, "BIEN_THE_CUA", goc, quyen=quyen, trang=ti,
                                    nhan_goc=ng, chuong=benh, muc=str(so), thu_tu=str(tt), dieu_kien=dk)
                    else:
                        pid = f"{cid}_P{tt:02d}"
                        g.them_nut(pid, f"{m['tieu_de']} — phương {tt}", "PHUONG")
                        # ten hien thi ngan (14/09/2026): chung chinh + so bai; nguyen van o ten_vi
                        g.nut[pid]["node_name"] = f"{g.nut[cid]['node_name']} — phương {tt}"
                        # 01/10/2026 (bug 1): phuong mo bang 'Hoặc …' la phuong THAY THE cua gach truoc, ban ghi trang tach thanh phuong rieng -> giu nut (khoa khong doi), ghi dau
                        if re.match(r"^\s*hoặc\b", nguyen_van_cua(ph), re.I):
                            g.nut[pid]["ve_khac"] = "phương thay thế: sách in 'Hoặc …' nối tiếp phương trước (cùng gạch), bản ghi trang tách thành phương riêng"
                    pid_cuoi_cid[cid] = pid
                g.them_canh(cid, "DIEU_TRI_BANG", pid, quyen=quyen, trang=ti,
                            nhan_goc=ng, chuong=benh, muc=str(so), thu_tu=str(j))

                dd = ph.get("duong_dung", "")
                # KHOA TU CHOI LEN CANH (12/09/2026): bai co duong dung ma tap gia
                # tri khong chua (`duong_dung_ngoai_tu_vung`) khong duoc de trong
                # - trong co nghia 'chua ghi', con day la 'da doc, khong dat ten
                # duoc'. Bo kiem luoc do chap nhan dung mot token nay.
                if not dd and ph.get("duong_dung_ngoai_tu_vung"):
                    dd = "ngoai_tu_vung"
                elif not dd and ph.get("duong_dung_khong_ghi"):
                    dd = "khong_ghi"
                # Phan tu cua `vi` co the la {ten, vai_tro} khi phep suy tu lop
                # bao che cho ra ket qua sai. Vai tro ay phai di theo CANH, vi
                # no la thuoc tinh cua LAN NHAC chu khong cua ten: trang in 101
                # ghi Ba dau `tac_nhan` (nhet vao cu toi, nuong, roi BO DI) -
                # mot canh GOM khong mang vai tro se noi rang bai thuoc ay CO
                # Ba dau trong thanh phan, ma Ba dau la vi rat doc.
                nl = ph.get("nguoi_lam") or "thay_thuoc"
                nn = ph.get("nguoi_nhan") or "benh_nhan"
                ngoi = "1" if (ph.get("nguoi_lam") or ph.get("nguoi_nhan")) else "0"
                vai_cua: dict[str, tuple[str, str]] = {}  # ten vi -> (vai_tro, ghi)
                luong_cua = tach_luong(nguyen_van_cua(ph), [ten_vi(v) for v in ph.get("vi", [])])
                # 01/10/2026 (bug 6, P24 loi con ton): ban ghi trang liet ke o `vi` CA vi cua bien the ('Có phương gia Khương hoàng', 'nếu đau thì gia Xạ hương')
                # -> bai goc KHONG mang vi chi thuoc gia_them; vi chi duoc nhac SAU vi gia them trong cung cau bien the ('… hòa giấm …, … hòa với rượu') cung thuoc bien the.
                bt_cua, dk_trich = chia_vi_bien_the(ph)
                for v in ph.get("vi", []):
                    tv = ten_vi(v)
                    if tv in bt_cua:   # vi cua bien the: khong sinh canh GOM cho bai goc; vai: ban ghi noi -> giu; vi gia them -> chua_xet (nhu cu); vi theo cau -> suy
                        vai_cua[tv] = (v["vai_tro"], "1") if isinstance(v, dict) and v.get("vai_tro") else (("chua_xet", "0") if bt_cua[tv][1] == "gia_them" else (suy_vai_tro(tv, ph.get("bao_che")), "0"))
                        continue
                    # Vai tro (12/09/2026): KHONG con de trong. Ghi tay thi lay
                    # ghi tay (vai_tro_ghi = 1); khong thi SUY tu lop bao che
                    # bang chinh ham cua bo kiem ban ghi (vai_tro_ghi = 0) - ke
                    # ca `chua_xet` khi bai chua co lop bao che. Truoc do cot
                    # nay trong o 10.698/10.710 canh va phep suy chi song trong
                    # mot script do luong, tuc do thi khong biet Giay boc nuong
                    # khac Hat sen o cho nao.
                    if isinstance(v, dict) and v.get("vai_tro"):
                        vt, vtg = v["vai_tro"], "1"
                    else:
                        vt, vtg = suy_vai_tro(tv, ph.get("bao_che")), "0"
                    vai_cua[tv] = (vt, vtg)
                    vid = f"VI_{ma(tv)}"
                    g.them_nut(vid, tv, "VI_THUOC")
                    lq = luong_cua.get(tv)
                    # Cau chung "deu bang nhau" chi noi ve VI HOP THANH; thang,
                    # tac nhan, do dung khong nhan luong chung.
                    if lq and lq["chung"] and vt != "hop_thanh":
                        lq = None
                    lk = dict(luong=lq["gia_tri"],
                              luong_so_min="" if lq["so_min"] is None else lq["so_min"],
                              luong_so_max="" if lq["so_max"] is None else lq["so_max"],
                              luong_don_vi=lq["don_vi"], luong_chung=str(lq["chung"])) if lq else {}
                    g.them_canh(pid, "GOM", vid, quyen=quyen, trang=ti,
                                nhan_goc=ng, duong_dung=dd, vai_tro=vt,
                                vai_tro_ghi=vtg, **lk,
                                chuong=benh, muc=str(so), thu_tu=str(j),
                                nguoi_lam=nl, nguoi_nhan=nn, ngoi_ghi=ngoi)

                # SAU KHI DUNG THUOC: gom sang tep rieng, KHONG sinh canh dieu
                # tri. Day la nhung thu sach ke ra de dung VE SAU (chan mot tac
                # dung qua manh, hoac boi bo sau khi khoi); chung khong chua benh
                # cua chuong. Sinh canh (benh, DIEU_TRI_BANG, ...) tu chung la
                # noi sai han y sach - va da tung sai that voi con oc buou o
                # trang in 102.
                # LIEU DUNG -> bang rieng `doses.csv` (12/09/2026). Hai nguon:
                # (1) may_sinh: parse_dose.tach() tren nguyen_van - moi dong
                #     la mot DOAN CHU sach in + so/don vi khi doc duoc;
                # (2) trich_tay: khoa `lieu` cua ban ghi (quy tac theo tuoi /
                #     chung / suc). Bai khong khop mau, khong ghi tay -> khong
                #     dong nao. Khong dien 0.
                for r in parse_dose(nguyen_van_cua(ph)):
                    lieu.append({
                        "phuong": pid, "loai": r["loai"], "gia_tri": r["gia_tri"],
                        "so_min": "" if r["so_min"] is None else r["so_min"],
                        "so_max": "" if r["so_max"] is None else r["so_max"],
                        "don_vi": r["don_vi"], "bien": "", "quy_tac": "",
                        "cach_lay": "may_sinh", "ma_nguon": MA_NGUON, "quyen": quyen,
                        "chuong": benh, "muc": str(so), "thu_tu": str(j), "trang": ti})
                for e in ph.get("lieu") or []:
                    lieu.append({
                        "phuong": pid, "loai": e.get("loai", ""), "gia_tri": e.get("gia_tri", ""),
                        "so_min": "", "so_max": "", "don_vi": "",
                        "bien": e.get("bien", ""), "quy_tac": e.get("quy_tac", ""),
                        "cach_lay": "trich_tay", "ma_nguon": MA_NGUON, "quyen": quyen,
                        "chuong": benh, "muc": str(so), "thu_tu": str(j), "trang": ti})

                # THU THUAT -> bang rieng `procedure_steps.csv` (12/09/2026): buoc tren
                # BENH NHAN, song song voi lop bao che (buoc tren VAT LIEU). Khong
                # sinh canh: mot buoc khong phai quan he giua hai thuc the. Vao
                # PNML nhu chuyen tiep "[BN] ..." (export_pnml.py).
                # 03/12/2026 (P24 §0W.5 item 5): keep the parsed preparation steps (page record bao_che.buoc) for the toxic-herb step table.
                _bc = ph.get("bao_che")
                for b_ in ((_bc.get("buoc") or []) if isinstance(_bc, dict) else []):
                    _dt = b_.get("doi_tuong") or []
                    _dt = [_dt] if isinstance(_dt, str) else [x for x in _dt if isinstance(x, str)]
                    _tn = b_.get("tac_nhan") or []
                    _tn = [_tn] if isinstance(_tn, str) else [x for x in _tn if isinstance(x, str)]
                    if _dt:
                        buoc_che_tho.append({"phuong": pid, "doi_tuong": _dt, "tt": str(b_.get("tt", "")), "dong_tac": b_.get("dong_tac", "") or "",
                                             "chi_tiet": b_.get("chi_tiet", "") or "", "tac_nhan": "; ".join(_tn),
                                             "ma_nguon": MA_NGUON, "quyen": quyen, "chuong": benh, "muc": str(so), "thu_tu": str(j), "trang": ti})
                for b_ in ph.get("thu_thuat") or []:
                    thu_thuat.append({
                        "phuong": pid, "tt": str(b_.get("tt", "")),
                        "dong_tac": b_.get("dong_tac", ""),
                        "vi_tri": b_.get("vi_tri", ""), "so_moi": b_.get("so_moi", ""),
                        "nguoi_lam": b_.get("nguoi_lam") or "thay_thuoc",
                        "nguoi_lam_ghi": "1" if b_.get("nguoi_lam") else "0",
                        "dieu_kien": b_.get("dieu_kien", ""),
                        "chi_tiet": b_.get("chi_tiet", ""),
                        "ma_nguon": MA_NGUON, "quyen": quyen, "chuong": benh,
                        "muc": str(so), "thu_tu": str(j), "trang": ti})

                # CAM KY -> bang rieng `prohibitions.csv` (12/09/2026). Truoc do 103 loi
                # cam nam trong ban ghi ma bo nap KHONG doc - do thi khong biet
                # bai nao ky thai. Khong sinh nut/canh: loi cam khong phai la
                # quan he giua hai thuc the, no la mot RANG BUOC tren mot bai
                # (hoac mot vi trong bai), co chu the, pham vi, thoi han, co che.
                CT_MAC_DINH = {"an_uong": "benh_nhan", "hanh_vi": "benh_nhan",
                               "dung_cu": "nguoi_che", "vat_lieu": "nguoi_che",
                               "dong_tac": "nguoi_che", "nguoi_dung": "thay_thuoc"}
                # Dieu kien mac dinh theo loai (12/09/2026, dieu_kien_ghi = 0):
                # nguoi_dung KHONG co mac dinh - loi cam theo hang nguoi phai
                # noi hang nao (bo kiem luoc do bat).
                DK_MAC_DINH = {"an_uong": "dang_dung_thuoc", "hanh_vi": "dang_dung_thuoc",
                               "dung_cu": "khi_che", "vat_lieu": "khi_che", "dong_tac": "khi_che"}
                for k, e in enumerate(ph.get("cam_ky") or [], 1):
                    v = e.get("vi")
                    cam_ky.append({
                        "ma": f"CK_{pid}_{k}", "phuong": pid, "muc_id": cid,
                        "vi": f"VI_{ma(v)}" if v else "", "ten_vi": v or "",
                        "pham_vi": "vi" if v else "phuong",
                        "dieu_kien": e.get("dieu_kien") or DK_MAC_DINH.get(e.get("loai"), "khong_ghi"),
                        "dieu_kien_ghi": "1" if e.get("dieu_kien") else "0",
                        "dieu_kien_nv": e.get("dieu_kien_nv", ""),
                        "danh_sach_mo": "0",
                        "loai": e.get("loai", ""),
                        "chu_the": e.get("chu_the") or CT_MAC_DINH.get(e.get("loai"), ""),
                        "chu_the_ghi": "1" if e.get("chu_the") else "0",
                        "thoi_han": e.get("thoi_han") or "khong_ghi",
                        "co_che": e.get("co_che") or "khong_ghi",
                        "mo_ta": e.get("mo_ta", ""),
                        "nguyen_van": e.get("nguyen_van", ""),
                        "ma_nguon": MA_NGUON, "quyen": quyen, "chuong": benh,
                        "muc": str(so), "thu_tu": str(j), "trang": ti})
                # 03/12/2026 (P24 §0T item 3): prohibitions the page record missed (pilot A M_flag reads + the 'dam duc' item dropped from an
                # avoidance list). Curated file keyed by (pdf page, entry, formula order); id CK_<pid>_S<k> so it never collides with page-record ids.
                for k, e in enumerate([x for x in CAM_BO_SUNG.get((int(tp), str(so), j), []) if x["chuong"] in ("", benh)], 1):   # chuong: page 318 holds two chapters with entries 1-2
                    cam_ky.append({
                        "ma": f"CK_{pid}_S{k}", "phuong": pid, "muc_id": cid, "vi": "", "ten_vi": "", "pham_vi": "phuong",
                        "dieu_kien": e["dieu_kien"] or DK_MAC_DINH.get(e["loai"], "khong_ghi"), "dieu_kien_ghi": "1" if e["dieu_kien"] else "0",
                        "dieu_kien_nv": e["dieu_kien_nv"], "danh_sach_mo": "0", "loai": e["loai"],
                        "chu_the": e["chu_the"] or CT_MAC_DINH.get(e["loai"], ""), "chu_the_ghi": "1" if e["chu_the"] else "0",
                        "thoi_han": "khong_ghi", "co_che": "khong_ghi", "mo_ta": e["mo_ta"], "nguyen_van": e["nguyen_van"],
                        "ma_nguon": MA_NGUON, "quyen": quyen, "chuong": benh, "muc": str(so), "thu_tu": str(j), "trang": ti,
                        "nhap_boi": "actor:assistant", "nhap_luc": "2026-12-03"})
                    n_cam_bo_sung += 1

                for e in (ph.get("sau_dung_thuoc") or []):
                    for tv in (e.get("vi") or []) or [""]:
                        sau_dung_thuoc.append({
                            "benh": benh, "ten_vi": tv,
                            "loai": e.get("loai", ""),
                            "nguyen_van": e.get("nguyen_van", ""),
                            "ma_nguon": MA_NGUON, "quyen": quyen, "trang": ti})

                # Bien the co dieu kien.
                for k, gt in enumerate(ph.get("gia_them") or [], 1):
                    bid = f"{pid}_BT{k}"
                    dk, ly_dk = dk_trich.get(k, (gt.get("dieu_kien") or "không nêu điều kiện", ""))   # 01/10/2026 (bug 6): 'có phương' khong phai dieu kien; 'nếu X thì' trich tu nguyen van
                    g.them_nut(bid, f"{g.nut[pid]['ten_vi']} (gia giảm: {dk})",
                               "PHUONG")
                    g.them_canh(bid, "BIEN_THE_CUA", pid, quyen=quyen, trang=ti,
                                nhan_goc=ng, chuong=benh, muc=str(so), thu_tu=str(j), dieu_kien=dk, **({"ly_do": ly_dk} if ly_dk else {}))
                    # 30/09/2026 (L4): bien the KHONG thua huong chi dinh cua bai goc (bo CHUNG -DIEU_TRI_BANG-> bien the); dieu kien nam o BIEN_THE_CUA.dieu_kien
                    # 01/10/2026 (bug 6): tap bien the = bai goc (da bo vi cua moi bien the) - bo_vi + vi gia them + vi theo cau cua CHINH bien the nay
                    tap = [ten_vi(v) for v in ph.get("vi", [])
                           if ten_vi(v) not in set(gt.get("bo_vi") or []) and ten_vi(v) not in bt_cua]
                    tap += [v for v in gt.get("vi", []) if v not in tap]
                    tap += [v for v, (kk, loai_) in bt_cua.items() if kk == k and loai_ == "theo_cau" and v not in tap]
                    for v in tap:
                        vid = f"VI_{ma(v)}"
                        g.them_nut(vid, v, "VI_THUOC")
                        # Vi ke thua tu bai goc giu vai cua bai goc; vi gia them
                        # khong co lop bao che rieng nen la `chua_xet` - khong
                        # doan `hop_thanh` cho no.
                        vt, vtg = vai_cua.get(v, ("chua_xet", "0"))
                        g.them_canh(bid, "GOM", vid, quyen=quyen, trang=ti,
                                    nhan_goc=ng, duong_dung=dd,
                                    vai_tro=vt, vai_tro_ghi=vtg,
                                    chuong=benh, muc=str(so), thu_tu=str(j),
                                    nguoi_lam=nl, nguoi_nhan=nn, ngoi_ghi=ngoi)

        # PHEP CHUA. Chi pham vi MUC va the thuc CHI DINH moi sinh canh.
        #
        # Pham vi CHUONG khong sinh canh: sach phat bieu ve ca chuong benh, khong
        # ve tung muc, ma do thi thi khong co nut "chuong". Gan cho tung muc la
        # khang dinh sach noi mot dieu no khong noi - dung cai loi ma ca luoc do
        # nay dung de tranh.
        #
        # The thuc CAM ("cho nen dung thuoc nong") cung khong sinh canh THEO_PHEP:
        # canh ay co nghia "chung nay chua theo phep kia", khong dien ta duoc mot
        # dieu cam. Van ghi vao bang de khong mat du lieu.
        for e in (d.get("phep_chua") or []):
            # Phep o pham vi QUYEN khong thuoc benh nao ca: no phat bieu cho
            # ca quyen. Neu de mac dinh roi ve `d["benh"]` thi doan tua Quyen
            # III se bi gan cho rieng chuong Tho huyet - sai han, vi sach neu no
            # cho ca sau benh xuat huyet.
            if e.get("pham_vi") == "quyen":
                benh_pc = ""
            else:
                benh_pc = e.get("benh") or d.get("benh", "")
            sinh_canh = e.get("pham_vi") == "muc" and e.get("the_thuc") == "chi_dinh"
            for ten in e.get("ten", []):
                phid = f"PHEP_{ma(ten)}"
                if sinh_canh:
                    cid = cid_theo_so.get(str(e.get("muc_so")))
                    if cid:
                        g.them_nut(phid, ten, "PHEP_CHUA")
                        g.them_canh(cid, "THEO_PHEP", phid, quyen=quyen, trang=ti,
                                    nhan_goc=ng_theo_so.get(str(e.get("muc_so")), ""), chuong=benh_pc, muc=str(e.get("muc_so")))   # 18/09: toa do muc
                phep_chua.append({
                    "ten_phep": ten, "benh": benh_pc,
                    "pham_vi": e.get("pham_vi", ""),
                    "muc_so": e.get("muc_so", ""),
                    "the_thuc": e.get("the_thuc", ""),
                    "sinh_canh": "1" if sinh_canh else "0",
                    "nguyen_van": e.get("nguyen_van", ""),
                    "ma_nguon": MA_NGUON, "quyen": quyen, "trang": ti})

    # --- LOP THE + LY LUAN CHUONG (14/09/2026) ---------------------------------
    for r in nap_curated("condition_doctrine.csv"):
        b = g.nut.get(r["benh_id"])
        if not b:
            print(f"  ly_luan_benh: khong co nut {r['benh_id']}"); continue
        b["nguyen_nhan"] = r["nguyen_nhan"]; b["tien_luong"] = r["tien_luong"]; b["trang_ly_luan"] = r["trang"]
        if r.get("ghi_chu_ten"): b["tieu_de"] = f"{r['ten_chuong_in']} {r['ghi_chu_ten']}".strip()
    so_the = 0
    thu_tu_the: dict[str, int] = {}   # 18/09: thu tu the trong chuong (order_no INTEGER)
    for r in nap_curated("patterns.csv"):
        if r["benh_id"] not in g.nut:
            print(f"  the_benh: khong co nut {r['benh_id']}"); continue
        tid = r["the_id"]
        g.them_nut(tid, f"{g.nut[r['benh_id']]['node_name']} thể {r['ten_the']}", "THE")
        g.nut[tid].update({"tang": r["tang"], "co_che": r["co_che"], "tieu_de": r["trieu_chung"], "benh_id": r["benh_id"], "can_kiem": ""})
        g.them_canh(tid, "THE_CUA", r["benh_id"], quyen=r["quyen"], trang=r["trang"], nhan_goc="khong_ghi",
                    chuong=g.nut[r["benh_id"]]["node_name"], muc="y lý đầu chương", thu_tu=str(thu_tu_the.setdefault(r["benh_id"], 0) + 1), cach_lay=r["cach_lay"])   # 18/09: the benh o phan y ly dau chuong; thu_tu = so thu tu the
        thu_tu_the[r["benh_id"]] += 1
        k_ = 0
        for tc in [v.strip(" .;") for v in re.split(r"[,;]", r["trieu_chung"]) if v.strip(" .;")]:
            tv = TU_VUNG_TC.get(tc)
            k_ += 1; tcid = tv["tc_id"] if tv and tv.get("tc_id") else f"TC_{ma(tc)}"
            g.them_nut(tcid, tc, "TRIEU_CHUNG")
            g.them_canh(tid, "CO_TRIEU_CHUNG", tcid, quyen=r["quyen"], trang=r["trang"], nhan_goc="khong_ghi",
                        chuong=g.nut[r["benh_id"]]["node_name"], thu_tu=str(k_), cach_lay="suy_dien")
            if tv and tv["loai"] == "trieu_chung":
                ten_chuan = tv["ten_chuan"] or tc
                g.nut[tcid]["ten_chuan"] = ten_chuan; g.nut[tcid]["nhom_tc"] = tv["nhom"]
                kid = tv["khai_niem_id"] or f"KTC_{ma(ten_chuan)}"
                g.them_nut(kid, ten_chuan, "KHAI_NIEM_TC"); g.nut[kid]["nhom_tc"] = tv["nhom"]
                g.them_canh(tcid, "CHUAN_HOA", kid, quyen=r["quyen"], trang=r["trang"], nhan_goc="khong_ghi",
                            chuong=g.nut[r["benh_id"]]["node_name"], cach_lay="suy_dien", bang_chung=bang_chung_tv(tc, ten_chuan, tv), can_cu=tv.get("can_cu", ""))
        so_the += 1
    if so_the:
        print(f"  the: {so_the} nut THE (trich tay, data/curated/patterns.csv)")

    # --- HONG NGHIA PHA B (15/09/2026): 13 phuong gia giam + Bo am don + 37 phuong thuong han -------------
    # data/sources/books/hnghia/formulas.csv / formula_ingredients.csv / modifications.csv (hn_name_pairs.py tu ban ghi trang). Cung bo lop voi NDTH, tien to HN:
    #   BENH_HN_* (2 chuong)  <-THUOC_BENH-  CHUNG_HN_<phuong> (chi dinh = tieu_de)  -DIEU_TRI_BANG->  PHUONG_HN_<phuong>  -GOM->  VI_<ten>
    #   PHUONG_HN_<phuong>_GGnn  -BIEN_THE_CUA(dieu_kien)->  PHUONG_HN_<phuong>; tap vi bien the = goc - bot + them (nhu NDTH)
    #   PHUONG_HN_<phuong>  -BIEN_THE_CUA(ly_do='tuc X gia giam')->  PHUONG_HN_GOC_<X> (phuong kinh dien sach nhac, khong co cong thuc)
    f_ph = GOC / "data" / "sources" / "books" / "hnghia" / "formulas.csv"
    if f_ph.exists():
        def _doc(t): return list(csv.DictReader((GOC / "data" / "sources" / "books" / "hnghia" / t).open(encoding="utf-8-sig")))
        HN = "HNGTYT_TT501"
        CHUONG = {"thap_tam_phuong": ("BENH_HN_THAP_TAM_PHUONG", "Mười ba phương gia giảm (chủ trị các bệnh)", "Thập tam phương gia giảm"),
                  "thuong_han_37": ("BENH_HN_THUONG_HAN", "Thương hàn (ba mươi bảy phương)", "Thương hàn tam thập thất chuỳ")}
        vi_cua = collections.defaultdict(list)
        for r in _doc("formula_ingredients.csv"): vi_cua[r["phuong_id"]].append(r)
        gg_cua = collections.defaultdict(list)
        for r in _doc("modifications.csv"): gg_cua[r["phuong_id"]].append(r)
        def _canh_hn(s, p, t, r, trang="", **k):   # 30/09/2026 (L1): trang = trang cua CHINH dong nguon (modifications / formula_ingredients); rong -> trang bai goc
            g.them_canh(s, p, t, quyen="HN", trang=(trang or r["trang_in"]).split(";")[0], nhan_goc="khong_ghi", chuong=CHUONG[r["nhom"]][2], muc=str(r["so"]), cach_lay="trich_tay", **k)
            g.canh[(s, p, t) if p != "BAC" else (s, p, t, k.get("can_cu", ""))]["ma_nguon"] = HN
        def _tach_vi(s):
            """'Thach cao nung 2 dong can (tan bot...)' -> (ten, luong). Ten = phan truoc so dau tien / ngoac; luong = phan con lai."""
            s = s.strip(); m = re.match(r"^([^\d(]+?)\s*(\(.*|\d.*)?$", s)
            return (m.group(1).strip(" ,;"), (m.group(2) or "").strip()) if m else (s, "")
        def _luong(t):
            """'3 dong can (tam ruou)' -> cac cot luong_*; 'bang nhau' -> luong_chung=1; rong -> {}. Don vi: dong can, dong, lang, phan, qua, mieng, tep, cu, lat, nhat, chen, muong, la, cay, ly."""
            t = (t or "").strip()
            if not t: return {}
            if "bằng nhau" in t.lower(): return dict(luong=t, luong_chung="1")
            m = re.search(r"(\d+(?:[.,]\d+)?)(?:\s*[-–]\s*(\d+(?:[.,]\d+)?))?\s*(đồng cân|đồng|lạng|phân|quả|miếng|tép|củ|lát|nhát|chén|muỗng|lá|cây|ly|nụ|dúm|nắm|ngọn|cái|hột|cân|bát|con|thìa|cáp|phần|viên|tờ|đôi|cánh|nhúm|múi|kg|g|gam|ml)?", t)
            if not m: return dict(luong=t, luong_chung="0")
            a = float(m.group(1).replace(",", ".")); b = float(m.group(2).replace(",", ".")) if m.group(2) else a
            return dict(luong=t, luong_so_min=int(a) if a == int(a) else a, luong_so_max=int(b) if b == int(b) else b, luong_don_vi=(m.group(3) or ""), luong_chung="0")
        n_ph = n_gg = n_goc = n_lieu_hn = n_tc_hn = n_cam_hn = 0
        for bid, ten, _ in CHUONG.values(): g.them_nut(bid, ten, "BENH")
        for r in _doc("formulas.csv"):
            if r["so"] == "0": continue   # loi dan cua 37 phuong, khong phai phuong
            bid, _, chuong = CHUONG[r["nhom"]]
            pid = f"PHUONG_{ma(r['phuong_id'])}"; cid = f"CHUNG_{ma(r['phuong_id'])}"
            ten = r["ten"] + (f" ({r['ghi_ten']})" if r["ghi_ten"] else "")
            g.them_nut(pid, ten, "PHUONG"); g.nut[pid]["ten_vi"] = ten
            n_lieu_hn += _them_lieu(pid, r["cach_dung"], {"ma_nguon": HN, "quyen": "HN", "chuong": chuong, "muc": str(r["so"]), "trang": r["trang_in"].split(";")[0]})   # 21/09: lieu dung tu cot cach_dung
            g.them_nut(cid, f"{r['ten']} — chỉ định", "CHUNG"); g.nut[cid].update({"tieu_de": r["chi_dinh"], "can_kiem": "", "benh_id": bid, "ve_khac": (f"kinh: {r['kinh']}" if r["kinh"] else "")})
            _canh_hn(cid, "THUOC_BENH", bid, r); _canh_hn(cid, "DIEU_TRI_BANG", pid, r)
            n_tc_hn += _them_trieu_chung(cid, r["chi_dinh"], "CO_TRIEU_CHUNG", {"quyen": "HN", "trang": r["trang_in"].split(";")[0], "chuong": chuong, "muc": str(r["so"]), "lop": "tac_gia"}, "cột chỉ định của phương (Hồng Nghĩa)", chi_da_biet=True)   # 21/09: chi dinh -> trieu chung (chi ve da co trong tu vung)
            n_ph += 1
            for v in vi_cua[r["phuong_id"]]:
                vid = f"VI_{ma(v['vi'])}"; g.them_nut(vid, v["vi"], "VI_THUOC")
                _canh_hn(pid, "GOM", vid, r, trang=v.get("trang_in", ""), thu_tu=v["thu_tu"], duong_dung="uong", vai_tro="chua_xet", vai_tro_ghi="0", nguoi_lam="thay_thuoc", nguoi_nhan="benh_nhan", ngoi_ghi="0",
                         **_luong((v["luong"] + (f" ({v['ghi']})" if v["ghi"] else "")).strip()))
            goc_ten = re.sub(r"\([^)]*\)", "", r["goc"]).split(":")[0].strip() if r["goc"] else ""   # 21/09: '(so với) Lục nhất thuận khí thang: ...' -> 'Lục nhất thuận khí thang' (truoc day id rong PHUONG_HN_GOC_)
            if goc_ten:
                gid = f"PHUONG_HN_GOC_{ma(goc_ten)}"
                g.them_nut(gid, goc_ten + " (phương kinh điển sách nhắc, không có công thức riêng)", "PHUONG"); g.nut[gid]["can_kiem"] = "hnghia_goc"
                _canh_hn(pid, "BIEN_THE_CUA", gid, r, ly_do=f"tức {r['goc']} gia giảm"); n_goc += 1
            tap_goc = [v["vi"] for v in vi_cua[r["phuong_id"]]]
            for k, gg in enumerate(gg_cua[r["phuong_id"]], 1):   # k dem CA dong cam ky bi bo qua (L2) -> id GG phia sau khong truot
                vbid = f"{pid}_GG{k:02d}"
                if gg["hop"].startswith("(cấm"):   # 30/09/2026 (L2): dong gia giam la LOI CAM ('KHONG dung duoc bai nay') -> TMProhibition, khong sinh bien the
                    cam_ky.append({"ma": f"CK_{pid}_GG{k:02d}", "phuong": pid, "muc_id": cid, "vi": "", "ten_vi": "", "pham_vi": "phuong", "loai": "nguoi_dung" if gg["hop"].strip() == "(cấm)" else "phep_tri",   # 30/09 (actor:tav): '(cấm hãn)' / '(cấm bổ…)' cam mot PHEP CHUA
                                   "chu_the": "thay_thuoc", "chu_the_ghi": "0", "dieu_kien": "khac", "dieu_kien_ghi": "1", "dieu_kien_nv": gg["dieu_kien"],
                                   "thoi_han": "khong_ghi", "co_che": "khong_ghi", "danh_sach_mo": "0", "mo_ta": gg["hop"], "nguyen_van": gg["ghi"],
                                   "ma_nguon": HN, "quyen": "HN", "chuong": CHUONG[r["nhom"]][2], "muc": str(r["so"]), "thu_tu": str(k), "trang": gg["trang_in"].split(";")[0]})
                    n_cam_hn += 1; continue
                g.them_nut(vbid, f"{r['ten']} (gia giảm: {gg['dieu_kien']})", "PHUONG"); g.nut[vbid]["ten_vi"] = f"{ten} (gia giảm: {gg['dieu_kien']})"
                if gg["hop"]: g.nut[vbid]["ve_khac"] = "hợp phương: " + gg["hop"]
                _canh_hn(vbid, "BIEN_THE_CUA", pid, r, trang=gg["trang_in"], thu_tu=str(k), dieu_kien=gg["dieu_kien"], ly_do=gg["ghi"])
                # 30/09/2026 (L4): bo CHUNG -DIEU_TRI_BANG-> bien the (bien the chi noi qua BIEN_THE_CUA kem dieu_kien)
                bot = {ma(_tach_vi(x)[0]) for x in gg["bot"].split(" | ") if x}
                tap = [(v, "") for v in tap_goc if ma(v) not in bot] + [_tach_vi(x) for x in gg["them"].split(" | ") if x and not x.startswith("(")]
                for j, (v, luong) in enumerate(tap, 1):
                    vid = f"VI_{ma(v)}"; g.them_nut(vid, v, "VI_THUOC")
                    if g.nut[vid]["node_name"] != v and not g.nut[vid]["can_kiem"]: g.nut[vid]["can_kiem"] = "hnghia_gg"
                    _canh_hn(vbid, "GOM", vid, r, trang=gg["trang_in"], thu_tu=str(j), duong_dung="uong", vai_tro="chua_xet", vai_tro_ghi="0", nguoi_lam="thay_thuoc", nguoi_nhan="benh_nhan", ngoi_ghi="0", **_luong(luong))
                n_gg += 1
        print(f"  Hong Nghia pha B: {n_ph} phuong, {n_gg} bien the gia giam (BIEN_THE_CUA co dieu_kien), {n_cam_hn} dong gia giam la loi cam -> TMProhibition, {n_goc} phuong goc kinh dien; 2 chuong BENH_HN_*; {n_lieu_hn} dong lieu dung (may_sinh); {n_tc_hn} canh CO_TRIEU_CHUNG tu chi dinh (suy_dien)")

    # --- HONG NGHIA PHA C (15/09/2026): y luan -> LY_LUAN (TMTheory); 12 kinh -> KINH_LAC (TMMeridian); thuoc quy kinh -> QUY_KINH ----
    # data/sources/books/hnghia/doctrine.csv, organs.csv, meridians.csv, meridian_entries.csv (hn_name_pairs.py). Nut LY_LUAN: tieu_de = nguyen van, loai_ly_luan,
    # thuc_the, nguon_ly_luan (ban_1717 | tang_bo_1723), trang_ly_luan. Nut KINH_LAC: tang_phu, duong_di, thi_dong, so_sinh, kieng_an.
    # Canh QUY_KINH: VI_<ten> -> KINH_<ten kinh>, vai_tro = dan_kinh (quy kinh); bo|ta|on|luong -> TAC_DONG_KINH (v18 30/09/2026); ly_do = huong; ma_nguon HNGTYT_TT501.
    f_yl = GOC / "data" / "sources" / "books" / "hnghia" / "doctrine.csv"
    if f_yl.exists():
        def _doc(t): return list(csv.DictReader((GOC / "data" / "sources" / "books" / "hnghia" / t).open(encoding="utf-8-sig")))
        HN = "HNGTYT_TT501"; n_ll = n_k = n_qk = 0
        for r in _doc("doctrine.csv"):
            nid = f"LYLUAN_{ma(r['ly_luan_id'])}"
            g.them_nut(nid, r["ten"], "LY_LUAN")
            g.nut[nid].update({"tieu_de": r["nguyen_van"], "loai_ly_luan": r["loai"], "thuc_the": r["thuc_the"], "nguon_ly_luan": r["nguon_ly_luan"], "trang_ly_luan": r["trang_in"], "ve_khac": r["muc"]}); n_ll += 1
        for r in _doc("organs.csv"):
            nid = f"LYLUAN_{ma(r['tang_id'])}"
            g.them_nut(nid, f"Hình trạng {r['ten']}", "LY_LUAN")
            g.nut[nid].update({"tieu_de": r["mo_ta"], "loai_ly_luan": "tang_phu_hinh_trang", "thuc_the": r["thuoc_tinh"], "nguon_ly_luan": "ban_1717", "trang_ly_luan": r["trang_in"], "ve_khac": "Tạng phủ và kinh lạc — A"}); n_ll += 1
        kid_cua = {}
        for r in _doc("meridians.csv"):
            kid = f"KINH_{ma(r['ten'])}"; kid_cua[r["ten"]] = kid
            g.them_nut(kid, r["ten"], "KINH_LAC")
            g.nut[kid].update({"tang_phu": r["tang_phu"], "duong_di": r["duong_di"], "thi_dong": r["thi_dong"], "so_sinh": r["so_sinh"], "kieng_an": r["kieng"], "nguon_ly_luan": "ban_1717", "trang_ly_luan": r["trang_in"].split(";")[0]}); n_k += 1
        for r in _doc("meridian_entries.csv"):
            vid = f"VI_{ma(r['vi'])}"
            if vid not in g.nut: g.them_nut(vid, r["vi"], "VI_THUOC"); g.nut[vid]["can_kiem"] = "hnghia_qk"
            kid = kid_cua[r["kinh"]]
            # 30/09/2026 (L3, actor:tav chap nhan phuong an A): chi dan_kinh la quy kinh (QUY_KINH); bo/ta/on/luong = vi TAC DONG len kinh -> TAC_DONG_KINH (ACTS_ON_MERIDIAN)
            pd_ = "QUY_KINH" if r["tac_dung"] == "dan_kinh" else "TAC_DONG_KINH"
            g.them_canh(vid, pd_, kid, quyen="HN", trang=str(r["trang_in"]), nhan_goc="khong_ghi", chuong="Tạng phủ và kinh lạc — B", muc=r["kinh_id"].split("_")[-1],
                        cach_lay="trich_tay", vai_tro=r["tac_dung"], vai_tro_ghi="1", ly_do=r["huong"])
            kh = (vid, pd_, kid, r["tac_dung"])
            if kh in g.canh: g.canh[kh]["ma_nguon"] = HN; n_qk += 1
        print(f"  Hong Nghia pha C: {n_ll} nut LY_LUAN (TMTheory), {n_k} nut KINH_LAC (TMMeridian), {n_qk} canh QUY_KINH + TAC_DONG_KINH (vi -> kinh, khoa gom vai tro)")
    # --- v12 17/09/2026 10:55: Doc mach / Nham mach (ky kinh bat mach co huyet rieng) -> KINH_LAC, de 361 huyet WHO (load_acupoints.py) co kinh; nguon_ly_luan = who_1993
    f_kx = GOC / "data" / "sources" / "standards" / "who_acu" / "meridians_extra.csv"
    if f_kx.exists():
        for r in csv.DictReader(f_kx.open(encoding="utf-8-sig")):
            if r["node_id"] not in g.nut:
                g.them_nut(r["node_id"], r["ten"], "KINH_LAC"); g.nut[r["node_id"]].update({"tang_phu": r["ghi_chu"], "nguon_ly_luan": "who_1993"})
        print("  WHO 1993: +2 nut KINH_LAC (Doc mach, Nham mach)")

    # --- HOAT NHAN TOAT YEU (16/09/2026 chieu, v10): data/sources/books/hnty/{chapters,formulas,formula_ingredients,modifications,doctrine,footnotes}.csv
    # (hnty_page_record.py xuat, tu 58 ban ghi trang gitignore). Cung bo lop voi NDTH / Hong Nghia, tien to HNTY, quyen = "HNTY", ma_nguon = "HNTY":
    #   BENH_HNTY_CHnn (65 chuong, 6 khoa: noi/ngoai/thuong/phu/nhi/thu y) <-THUOC_BENH- CHUNG_HNTY_nnn (chi dinh cua phuong)
    #   CHUNG_HNTY_nnn -DIEU_TRI_BANG-> PHUONG_HNTY_nnn -GOM-> VI_<ten> (luong; vai_tro quan/than/ta/su khi sach ghi; duong_dung anh xa ve 16 ma)
    #   PHUONG_HNTY_nnn_GGkk -BIEN_THE_CUA(dieu_kien)-> PHUONG_HNTY_nnn: gia giam (them/bot), thang tuy chung, phuong rieng, bien the "hoac dung"
    #   HNTY_REF_nnn (3 muc nhi khoa tro ve 92/87/52) = CHUNG moi -DIEU_TRI_BANG-> PHUONG da co; HNTY_099 (goc = 098) -BIEN_THE_CUA-> PHUONG_HNTY_098
    #   doctrine.csv (phan II duong sinh, 25 doan tom y) -> LY_LUAN kind = duong_sinh, textual_layer = hnty_1980; footnotes.csv (41 tom y) -> CHU_THICH_BIEN_TAP lop bien_tap_1980
    #   Ten vi: "<bo_phan> <ten>" khi sach ghi bo phan (ma() trung voi nut NDTH cung ten -> cung nut, cung khai niem); ten moi -> nut VI moi, can_kiem = hnty.
    f_ht = GOC / "data" / "sources" / "books" / "hnty" / "formulas.csv"
    if f_ht.exists():
        def _doc(t): return list(csv.DictReader((GOC / "data" / "sources" / "books" / "hnty" / t).open(encoding="utf-8-sig")))
        HT = "HNTY"
        DD_HT = {"uong": "uong", "an": "uong", "xoa": "xoa", "xat": "xoa", "bop": "xoa", "nho_mui": "nho", "nho_mat": "nho", "nho_tai": "nho", "chuom": "chuom", "boi": "bo", "boi_huyet": "bo",
                 "diem_mat": "bo", "phet_hong": "bo", "xong": "xong", "xong_mui": "xong", "cuu": "cuu", "nut_mui": "nhet", "dan": "dan", "dap": "dap", "rit": "dap", "ngam": "ngam",
                 "thoi_tai": "thoi", "thoi_mui": "thoi", "rac": "rac"}
        VT_HT = {"quân": "quan", "thần": "than", "tá": "ta", "sứ": "su"}
        def _ten_vi_ht(v):
            bp = v["bo_phan"].split("(")[0].strip()
            if not bp or bp.startswith("cả"): return v["vi"]
            return (bp + " " + v["vi"][0].lower() + v["vi"][1:]).strip()
        def _ten_vi_ht_capital(v):
            t = _ten_vi_ht(v); return t[0].upper() + t[1:]
        BP_HT = {"lá", "rễ", "cành", "hột", "hạt", "vỏ", "quả", "nhân", "củ", "lá dây", "vỏ rễ", "cỏ", "gai", "lá già", "nước vắt", "vỏ, ngũ gia bì", "nhân hột dưa trời"}
        def _tach_vi_ht(x):
            """'Hoac huong (la)' -> ('La hoac huong', ''); 'Bach chi 1 dong can' -> _tach_vi; '(...)' ghi chu khac -> bo ngoac."""
            m = re.match(r"^(.+?)\s*\(([^()\d]+)\)\s*$", x.strip())
            if m and m.group(2).strip() in BP_HT:
                bp = m.group(2).strip().split(",")[0]; ten = m.group(1).strip()
                return ((bp + " " + ten[0].lower() + ten[1:]).capitalize() if bp != "nước vắt" else ten, "")
            if m: return (m.group(1).strip(), "")
            return _tach_vi(x)
        chuong_ht = {r["chuong_id"]: r for r in _doc("chapters.csv")}
        vi_ht = collections.defaultdict(list)
        for r in _doc("formula_ingredients.csv"): vi_ht[r["phuong_id"]].append(r)
        gg_ht = collections.defaultdict(list)
        for r in _doc("modifications.csv"): gg_ht[r["phuong_id"]].append(r)
        def _canh_ht(s, p, t, r, trang="", **k):   # 30/09/2026 (L1): nhu _canh_hn
            g.them_canh(s, p, t, quyen="HNTY", trang=(trang or r["trang_in"]).split(";")[0], nhan_goc="khong_ghi", chuong=r["benh"], muc=str(r["so"] or r["phuong_id"]), cach_lay="trich_tay", **k)
            kh = (s, p, t) if p != "BAC" else (s, p, t, k.get("can_cu", ""))
            if kh in g.canh: g.canh[kh]["ma_nguon"] = HT
        n_ph = n_gg = n_ref = n_vi_moi = 0
        for c in chuong_ht.values():
            bid = f"BENH_HNTY_{c['chuong_id'].split('_')[-1]}"
            g.them_nut(bid, c["benh"], "BENH"); g.nut[bid]["ve_khac"] = c["khoa_nhan"]
        pid_cua = {}; n_lieu_ht = n_tc_ht = 0
        for r in _doc("formulas.csv"):
            if r["phuong_id"].startswith("HNTY_REF_"): continue
            bid = f"BENH_HNTY_{r['chuong_id'].split('_')[-1]}"
            pid = f"PHUONG_{r['phuong_id']}"; cid = f"CHUNG_{r['phuong_id']}"; pid_cua[r["phuong_id"]] = pid
            ten = (r["ten"] or f"Phương {r['so']} ({r['benh']})") + (f" ({r['ghi_ten']})" if r["ghi_ten"] else "")
            g.them_nut(pid, ten, "PHUONG"); g.nut[pid].update({"ten_vi": ten, "dang_dung": r["dang"], "can_kiem": "1" if r["vo_danh"] == "1" else ""})
            n_lieu_ht += _them_lieu(pid, r["cach_dung"], {"ma_nguon": HT, "quyen": "HNTY", "chuong": r["chuong_id"], "muc": str(r["so"]), "trang": (r["trang_in"] or "").split(";")[0]})   # 21/09: lieu dung tu cot cach_dung
            g.nut[pid]["ve_khac"] = "; ".join(x for x in ((f"bào chế: {r['bao_che']}" if r["bao_che"] else ""), (f"cách dùng: {r['cach_dung']}" if r["cach_dung"] else ""),
                                                          (f"kiêng: {r['kieng']}" if r["kieng"] else ""), (f"y lý: {r['y_ly']}" if r["y_ly"] else ""), (f"công dụng: {r['cong_dung']}" if r["cong_dung"] else "")) if x)
            g.them_nut(cid, f"{r['ten'] or 'Phương ' + r['so']} — chỉ định", "CHUNG"); g.nut[cid].update({"tieu_de": r["chi_dinh"], "can_kiem": "", "benh_id": bid, "ve_khac": f"số {r['so_in'] or '(không số)'}; {chuong_ht[r['chuong_id']]['khoa_nhan']}"})
            _canh_ht(cid, "THUOC_BENH", bid, r); _canh_ht(cid, "DIEU_TRI_BANG", pid, r)
            n_tc_ht += _them_trieu_chung(cid, r["chi_dinh"], "CO_TRIEU_CHUNG", {"quyen": "HNTY", "trang": (r["trang_in"] or "").split(";")[0], "chuong": r["benh"], "muc": str(r["so"] or r["phuong_id"]), "lop": "tac_gia"}, "cột chỉ định của phương (HNTY)")   # 21/09
            n_ph += 1
            # route la MOT ma (tang vat ly): lay duong dung DAU TIEN sach ke (thuong la uong); cac duong khac nam trong 'cach dung' cua nut phuong
            dd = next((DD_HT[x] for x in r["duong_dung"].split("|") if x), "khong_ghi")
            for v in vi_ht[r["phuong_id"]]:
                tv = _ten_vi_ht_capital(v); vid = f"VI_{ma(tv)}"
                if vid not in g.nut: g.them_nut(vid, tv, "VI_THUOC"); g.nut[vid]["can_kiem"] = "hnty"; n_vi_moi += 1
                elif g.nut[vid]["node_name"] != tv and not g.nut[vid]["can_kiem"]: g.nut[vid]["can_kiem"] = "hnty_gg"
                vt = VT_HT.get(v["vai_tro"], "")
                _canh_ht(pid, "GOM", vid, r, trang=v.get("trang_in", ""), thu_tu=v["thu_tu"], duong_dung=dd, vai_tro=vt or "chua_xet", vai_tro_ghi="1" if vt else "0", nguoi_lam="thay_thuoc",
                         nguoi_nhan="suc_vat" if r["khoa"] == "thu_y" else "benh_nhan", ngoi_ghi="1" if r["khoa"] == "thu_y" else "0",
                         **_luong((v["luong"] + (f" ({v['ghi']})" if v["ghi"] else "")).strip()))
            if r["goc"] and r["goc"] in pid_cua:
                _canh_ht(pid, "BIEN_THE_CUA", pid_cua[r["goc"]], r, ly_do=f"phương {r['so']} = phương gốc thêm vị (sách ghi 'thêm')"); n_gg += 1
            tap_goc = [_ten_vi_ht_capital(v) for v in vi_ht[r["phuong_id"]]]
            for k, gg in enumerate(gg_ht[r["phuong_id"]], 1):
                vbid = f"{pid}_GG{k:02d}"
                nhan = gg["ten"] or (f"gia giảm: {gg['dieu_kien']}" if gg["loai"] in ("gia_giam", "boi") else (f"thang tuỳ chứng: {gg['dieu_kien']}" if gg["loai"] == "thang" else (f"phương riêng: {gg['dieu_kien']}" if gg["loai"] == "phuong_rieng" else ("phương kèm" if gg["loai"] == "phuong_kem" else "hoặc dùng"))))
                g.them_nut(vbid, f"{r['ten'] or 'Phương ' + r['so']} ({nhan})", "PHUONG"); g.nut[vbid]["ten_vi"] = f"{ten} ({nhan})"; g.nut[vbid]["ve_khac"] = "; ".join(x for x in (gg["cach"], gg["ghi"]) if x)
                _canh_ht(vbid, "BIEN_THE_CUA", pid, r, trang=gg["trang_in"], thu_tu=str(k), dieu_kien=gg["dieu_kien"], ly_do=gg["loai"])
                # 30/09/2026 (L4): bo CHUNG -DIEU_TRI_BANG-> bien the
                if gg["loai"] in ("gia_giam", "boi", "thang"):
                    bot = {ma(_tach_vi_ht(x)[0]) for x in gg["bot"].split(" | ") if x}
                    tap = [(v_, "") for v_ in tap_goc if ma(v_) not in bot] + [_tach_vi_ht(x) for x in (gg["them"] + (" | " if gg["them"] and gg["thang"] else "") + gg["thang"]).split(" | ") if x]
                else:
                    tap = [_tach_vi_ht(x) for x in gg["vi"].split(" | ") if x]
                for j, (v_, luong) in enumerate(tap, 1):
                    vid = f"VI_{ma(v_)}"
                    if vid not in g.nut: g.them_nut(vid, v_, "VI_THUOC"); g.nut[vid]["can_kiem"] = "hnty"; n_vi_moi += 1
                    elif g.nut[vid]["node_name"] != v_ and not g.nut[vid]["can_kiem"]: g.nut[vid]["can_kiem"] = "hnty_gg"
                    _canh_ht(vbid, "GOM", vid, r, trang=gg["trang_in"], thu_tu=str(j), duong_dung=dd, vai_tro="chua_xet", vai_tro_ghi="0", nguoi_lam="thay_thuoc",
                             nguoi_nhan="suc_vat" if r["khoa"] == "thu_y" else "benh_nhan", ngoi_ghi="0", **_luong(luong))
                n_gg += 1
        for r in _doc("formulas.csv"):
            if not r["phuong_id"].startswith("HNTY_REF_"): continue
            bid = f"BENH_HNTY_{r['chuong_id'].split('_')[-1]}"; cid = f"CHUNG_{r['phuong_id']}"
            g.them_nut(cid, f"{r['ten']} — chỉ định (nhi khoa, tham chiếu)", "CHUNG"); g.nut[cid].update({"tieu_de": r["chi_dinh"], "can_kiem": "hnty_tham_chieu", "benh_id": bid, "ve_khac": chuong_ht[r["chuong_id"]]["khoa_nhan"]})
            _canh_ht(cid, "THUOC_BENH", bid, r); _canh_ht(cid, "DIEU_TRI_BANG", pid_cua[r["goc"]], r); n_ref += 1
        n_ll = 0
        for r in _doc("doctrine.csv"):
            nid = f"LYLUAN_{ma(r['ly_luan_id'])}"
            g.them_nut(nid, r["ten"], "LY_LUAN")
            g.nut[nid].update({"tieu_de": r["tom_y"], "loai_ly_luan": "duong_sinh", "thuc_the": r["huyet"] or r["nguon_trich"], "nguon_ly_luan": "hnty_1980", "trang_ly_luan": r["trang_in"], "ve_khac": r["muc"] + (f"; {r['loai']}" if r["loai"] else "")}); n_ll += 1
        n_ct = 0
        for r in _doc("footnotes.csv"):
            nid = f"CTBT_HNTY_{r['trang_in']}_{r['so']}"
            g.them_nut(nid, r["tom_y"], "CHU_THICH_BIEN_TAP")
            chu_thich_bt.append({"ma": nid, "so": r["so"], "trang_pdf": r["trang_pdf"], "trang_in": r["trang_in"], "quyen": "HNTY", "vi": "", "chu_duoc_chu": "", "khong_co_chan_trang": "0",
                                 "tom_y": r["tom_y"], "ma_nguon": HT, "lop": "bien_tap_1980"}); n_ct += 1
        print(f"  Hoat Nhan Toat Yeu: {n_ph} phuong, {n_gg} bien the / gia giam, {n_ref} muc tham chieu, {len(chuong_ht)} chuong BENH_HNTY_*, {n_vi_moi} nut VI moi (can_kiem = hnty), {n_ll} LY_LUAN duong sinh, {n_ct} chu thich 1980")

    # --- DO TAT LOI (18/09/2026, v13; design_log §55/§58, anh Van "nap DTL"): data/sources/books/dtl/bang_tra_benh.csv = bang VIII "cac vi thuoc xep theo loai benh"
    # (in 1250-1259, pdf 1267-1276; 1.450 dong / 60 nhom) do CHINH TAC GIA lap -> bo ba truc tiep vi -> chua -> nhom benh, khong qua bai thuoc:
    #   BENH_DTL_<nhom_so> (60 nut BENH, loai_tv nhom_dtl, can_kiem dtl_nhom; khai niem KB de xuat o nhom_benh_concept.csv -> vocab_conditions.py)
    #   VI_<ma(ten)> (cung id voi NDTH / HNTY khi trung ten -> cung nut; ten moi -> nut VI moi, can_kiem = dtl)
    #   VI -CHU_TRI (INDICATED_FOR)-> BENH_DTL: quyen DTL, trang = trang in cua bang (1250-1259), muc = nhom.stt, ly_do = trang muc sach cua vi (cot trang_in) + doi chieu Muc luc
    # Nguyen tac: khong gop nut; vi cung ten NDTH = cung nut (nhu HNTY); ten bang VIII khac ten Muc luc (Khoi tu / Ky tu) giu nguyen nhu in.
    f_dtl = GOC / "data" / "sources" / "books" / "dtl" / "bang_tra_benh.csv"
    if f_dtl.exists():
        DTL_IN = {p_: p_ - 17 for p_ in range(1267, 1277)}   # pdf bang -> trang in (page_map: pdf = in + 17)
        n_dtl_vi = n_dtl_canh = 0; nhom_dtl = {}
        for r in csv.DictReader(f_dtl.open(encoding="utf-8-sig")):
            bid = f"BENH_DTL_{r['nhom_so']}"
            if bid not in g.nut:
                g.them_nut(bid, r["nhom_ten"], "BENH"); g.nut[bid].update({"loai_tv": "nhom_dtl", "can_kiem": "dtl_nhom", "ve_khac": f"Đỗ Tất Lợi, bảng VIII nhóm {r['nhom_so']} (in {DTL_IN.get(int(r['pdf_bang']), '')})", "tieu_de": r["nhom_ten"]})
                nhom_dtl[bid] = 0
            ten = re.sub(r"\s*\(.*?\)\s*$", "", r["ten_vi"]).strip()   # 'Cá ngựa (hải mã)' -> 'Cá ngựa'; giu nguyen hoa/thuong nhu in
            vid = f"VI_{ma(ten)}"
            if vid not in g.nut:
                g.them_nut(vid, ten, "VI_THUOC"); g.nut[vid]["can_kiem"] = "dtl"; g.nut[vid]["loai_tv"] = "vi_thuoc"; n_dtl_vi += 1
            trang_bang = str(DTL_IN.get(int(r["pdf_bang"]), ""))
            # 03/12/2026 (P24 §0W.5 item 4, reviewer 3): a table VIII row says the author LISTED the herb under a printed index group, not that the
            # herb is indicated for a disease (groups mix diseases, actions and 'giai doc / thuoc co doc'). The row moves out of CHU_TRI
            # (INDICATED_FOR) into its own relation XEP_NHOM_BANG = LISTED_IN_INDEX_GROUP; same coordinates (page of the table, muc = group.row,
            # reason = monograph page), so a sampled fact (herb, group, page) maps one-to-one onto the new row (prereg v3, Sua doi 1 S4).
            g.them_canh(vid, "XEP_NHOM_BANG", bid, quyen="DTL", trang=trang_bang, nhan_goc="khong_ghi", chuong="VIII. Bảng tra cứu các vị thuốc xếp theo loại bệnh", muc=f"{r['nhom_so']}.{r['stt']}",
                        thu_tu=r["stt"], cach_lay="trich_tay", vai_tro="", ly_do=f"mục sách tr. {r['trang_in']}" + (f"; mục lục: {r['ten_muc_luc']}" if r.get("ten_muc_luc") and r["ten_muc_luc"].strip().lower() != ten.lower() else "") + (f"; {r['ghi_chu']}" if r.get("ghi_chu") else ""))
            kh = (vid, "XEP_NHOM_BANG", bid)
            if kh in g.canh: g.canh[kh]["ma_nguon"] = "DTL"; n_dtl_canh += 1; nhom_dtl[bid] += 1
        print(f"  Do Tat Loi bang VIII: {len(nhom_dtl)} nhom benh (BENH_DTL_*), {n_dtl_canh} canh XEP_NHOM_BANG (vi -> nhom bang tra in; truoc 03/12/2026: CHU_TRI), {n_dtl_vi} nut VI moi (can_kiem = dtl)")
    # v13 18/09 11:15: bang IX "theo tinh chat Dong y" (251 dong) - chi bao dam nut vi ton tai; loai / canh TAGGED_WITH do load_book_classes.py sinh (lop chuan, TMUseTopic)
    f_dtl9 = GOC / "data" / "sources" / "books" / "dtl" / "bang_tra_tinh_chat.csv"
    if f_dtl9.exists():
        n9 = 0
        for r in csv.DictReader(f_dtl9.open(encoding="utf-8-sig")):
            ten = re.sub(r"\s*\(.*?\)\s*$", "", r["ten_vi"]).strip(); vid = f"VI_{ma(ten)}"
            if vid not in g.nut:
                g.them_nut(vid, ten, "VI_THUOC"); g.nut[vid]["can_kiem"] = "dtl"; g.nut[vid]["loai_tv"] = "vi_thuoc"; g.nut[vid]["trang_bang9"] = "1260"; n9 += 1   # trang_bang9: nut chi co o bang IX (khong canh do thi) -> ngay ghi = ngay chep bang IX
        print(f"  Do Tat Loi bang IX: {n9} nut VI moi (can_kiem = dtl); loai thuoc -> load_book_classes.py")
    # --- DO TAT LOI than sach (18/09/2026 12:40, anh Van: doc tron 753 muc, bao theo chuong; dtl_entries.py -> muc_vi.csv + don_thuoc_dtl.csv) ---
    #   Moi muc tu = mot nut VI_THUOC rieng cua nguon: DTL_<stt> (nhu WEB_TCDL_*: ten = tieu de muc; ten khac, ten khoa hoc, ho, bo phan, tinh vi quy kinh,
    #   cong dung, lieu) -> noi khai niem o khoi B (ten muc = ten khai niem / bien the; ten khoa hoc qua chuan 3080). Chuong cua sach = BENH_DTL_CH_<so>
    #   (muc sach, loai_tv chuong_dtl, KHONG phai benh danh -> vocab_conditions bo qua) <-CHU_TRI- DTL_<stt> (tac gia xep vi vao chuong).
    #   Moi ve 'chu_tri' = mot nut TRIEU_CHUNG (TC_<ve>, dung chung ten voi sach co) <-CHU_TRI- DTL_<stt> (INDICATED_FOR herb -> printed symptom / condition).
    #   Don thuoc in trong muc -> PHUONG_DTL_<stt>_<n> + CHUNG_DTL_<stt>_<n> (chi dinh) -THUOC_BENH-> chuong; -GOM-> VI_<thanh phan> (luong gam).
    #   Cong dung / lieu / bo phan / tinh vi = trich ngan (gist) -> SourceSection cua nut DTL_<stt>; khong nguyen van doan van (ban quyen 2004).
    f_mv = GOC / "data" / "sources" / "books" / "dtl" / "muc_vi.csv"
    if f_mv.exists():
        _CH = {}
        for r in csv.DictReader((GOC / "data" / "sources" / "books" / "dtl" / "muc_luc.csv").open(encoding="utf-8-sig")): _CH.setdefault(r["chuong_so"], r["chuong_ten"])
        def _ten_don(s): return re.sub(r"\s+", " ", (s or "")).strip(" .;")
        def _tp_dtl(txt):
            """'ich mau 800 g; ngai cuu 200 g; ta duoc (xiro) vua du 1000 g' -> [(ten, luong)] ; bo ve khong phai vi (nuoc, cach lam)."""
            out = []; _tp_dtl.alt = []
            # 01/10/2026 (bug 1, P24 loi con ton): 'hoặc' = LUA CHON, khong phai hai vi. Tach ';' chi ngoai ngoac; '(hoặc …)' bo khoi ten vi;
            # 'hoa hoặc lá cà độc dược' -> mot vi (cà độc dược), bo phan thay the ghi dau; 'sacarin hoặc đường' -> vi in truoc; '40 hoặc 60 g' -> luong thay the.
            # Moi lua chon ghi vao _tp_dtl.alt (bo nap chep sang other_clauses + needs_review cua PHUONG_DTL_*), khong sinh canh GOM thu hai.
            _ds, _buf, _sau = [], "", 0
            for ch in (txt or ""):
                _sau += (ch == "(") - (ch == ")"); _sau = max(_sau, 0)
                if ch == ";" and _sau == 0: _ds.append(_buf); _buf = ""
                else: _buf += ch
            _ds.append(_buf)
            _BP_ALT = r"(?:hoa|lá|rễ|vỏ|hạt|quả|cành|thân|củ|nhựa|búp|ngọn|cả cây|toàn cây)"
            for it in _ds:
                it = it.strip(" .")
                if not it: continue
                _dau = re.sub(r"\s*\(.*$", "", it)[:60]
                for m_alt in re.finditer(r"\((hoặc [^()]*)\)", it): _tp_dtl.alt.append(f"{_dau} ({m_alt.group(1)})")
                it = re.sub(r"\s*\(hoặc [^()]*\)", "", it).strip(" .")
                if not it: continue
                _luong_ep = ""
                _ngoai = re.sub(r"\([^()]*\)", lambda z: " " * len(z.group(0)), it)   # vi tri 'hoặc' ngoai ngoac
                m_h = re.search(r"\s+hoặc\s+", _ngoai)
                if m_h and not it.lower().startswith("hoặc"):
                    trai, phai = it[:m_h.start()].strip(), it[m_h.end():].strip()
                    _tp_dtl.alt.append(it[:120])
                    if re.fullmatch(_BP_ALT, trai, flags=re.I): it = phai   # 'hoa hoặc lá cà độc dược …' -> 'lá cà độc dược …' (tien to bo phan bo o duoi)
                    elif re.match(r"^[\d.,]", phai):   # luong thay the: 'cây ban khô 40 hoặc 60 g', '… 0,10 g (toàn quả) hoặc nhân khử dầu 0,02 g'
                        m_so = re.search(r"\s+([\d.,–-]+)\s*$", trai)
                        if m_so: it, _luong_ep = trai[:m_so.start()].strip(), m_so.group(1) + " hoặc " + phai
                        else: it = trai
                    else: it = trai
                low = it.lower()
                if re.match(r"^(nước|tá dược|xirô|đường|cồn|mật|rượu|dầu vừng|dầu|vadơlin|lanolin|hồ|giấy|vải|cao|dịch|đơn|ít|cả|hay|gấp|một ít|vài|lá tươi)\b", low) or "bằng nhau" in low or re.match(r"^\d", low) or re.match(r"^(tán|giã|sắc|nấu|đun|ngâm|mỗi|hai vị|ba vị|các vị|tất cả|hoặc|cách|có thể|thêm|trộn|làm|hái|rửa|phơi|cô|đốt|bọc|bột|băm|cắt|cho|gói|lọc|khuấy|để|xào|vắt|uống|bôi|đắp|viên)\b", low): continue
                it = re.sub(r"\s+(hái|thu hái|đào|cả cành|cả con|một nắm|nặng|bằng)\b.*$", "", it) if not re.search(r"\d\s*(g|kg|ml|%)", it) else it
                m = re.match(r"^(.*?)\s+((?:\d[\d.,]*(?:\s*[-–]\s*\d[\d.,]*)?)\s*(?:g|kg|mg|ml|lít|%|hạt|quả|lá|nắm|viên|con|củ|giọt|ống|cân|lạng|đồng cân|phần|cái|thìa|chén|bát|hột)(?=\s|$|[,;/)(]).*)$", it)
                ten, luong = (m.group(1), m.group(2)) if m else (it, "")
                if _luong_ep: luong = _luong_ep   # 01/10/2026 (bug 1): luong thay the '40 hoặc 60 g'
                ten = re.sub(r"\s*\(.*?\)\s*", " ", ten).strip(" ,:")
                ten = re.sub(r"\s*\([^)]*$", "", ten).strip(" ,:")   # 01/10/2026: ngoac mo khong dong ('Hoàng cầm (xuân', 'Ốc sên (đập') - ngoac chua ';' nay khong con bi cat
                ten = re.sub(r"\s+(mỗi (vị|thứ)|các vị|hai vị|ba vị|đều)$", "", ten)
                cac = [t.strip() for t in re.split(r"\s*,\s*", ten)] if "," in ten else [ten]   # 'ich mau, huong phu, ngai cuu moi thu 2 g' -> luong chung
                for ten in cac:
                    for _ in range(3): ten = re.sub(r"\s+(tứ chế|thất chế|sao vàng|sao đen|tán nhỏ|tán bột|giã nhỏ|giã nát|sấy khô|phơi khô|thái mỏng|bỏ vỏ|bóc vỏ|rửa sạch|thiêu tồn tính|đốt tồn tính|thái nhỏ|đã chế|bỏ đầu chân|bỏ hột|bỏ cuống|bỏ rễ con|bỏ rễ|tươi|khô|sao|chế|sống|nướng|nghiền|nấu|nước)$", "", ten, flags=re.I).strip(" ,")
                    ten = re.sub(r"^(bột|lá|rễ|hạt|hoa|quả|vỏ|củ|cành|thân|dây|cây|nhân(?! sâm)|toàn cây|dịch chiết|đọt|nhựa|dầu)\s+(?=\S)", "", ten, flags=re.I) if len(ten.split()) > 2 else ten   # 'bot ban ha' -> 'ban ha' (giu ten 2 tu nhu 'la mong tay' nguyen); 01/10/2026: 'nhân sâm' la ten vi, khong phai bo phan 'nhân' (P24 p24v:011)
                    ten = ten.strip()
                    if not ten or len(ten) > 60 or not re.search(r"[a-zA-ZÀ-ỹ]", ten): continue
                    out.append((ten[0].upper() + ten[1:], luong + (" (mỗi vị)" if len(cac) > 1 and luong else "")))
            return out
        _don = collections.defaultdict(list)
        for r in csv.DictReader((GOC / "data" / "sources" / "books" / "dtl" / "don_thuoc_dtl.csv").open(encoding="utf-8-sig")): _don[r["stt"]].append(r)
        n_mv = n_tc = n_cd_dtl = n_don = n_gom = n_vi_moi_d = n_lieu_dtl = n_qk_dtl = n_pyt_dtl = 0; bp_dtl = {}
        TOA_QK = {"quyen": "DTL", "nhan_goc": "khong_ghi", "chuong": "", "cach_lay": "trich_tay", "lop": "tac_gia"}
        for r in csv.DictReader(f_mv.open(encoding="utf-8-sig")):
            so_ch = r["chuong_so"]; chid = f"BENH_DTL_CH_{ma(so_ch)}"
            if chid not in g.nut:
                g.them_nut(chid, f"Chương {so_ch}: {_CH.get(so_ch, '')}", "BENH"); g.nut[chid].update({"loai_tv": "chuong_dtl", "ve_khac": "mục sách (chương của Đỗ Tất Lợi), không phải bệnh danh", "tieu_de": _CH.get(so_ch, "")})
            ten = r["ten_vi"].strip(); nid = f"DTL_{int(r['stt']):03d}"
            # 30/09/2026 (L1 DTL, P24 fix_plan): muc dai nhieu trang -> page cua canh = trang DAU muc; ghi khoang trang vao reason (khong doi schema; muc_vi.csv khong co trang cho tung ve)
            _kt = f"; mục in tr. {r['trang_in']}–{r['trang_in_cuoi']}, page = trang đầu mục" if r["trang_in_cuoi"] and r["trang_in_cuoi"] != r["trang_in"] else ""
            g.them_nut(nid, ten, "VI_THUOC")
            g.nut[nid].update({"ten_vi": (r["ten_khac"][:300] or ten), "ten_khoa_hoc": r["ten_khoa_hoc"][:200], "ho_thuc_vat": r["ho"][:120], "bo_phan_in": r["bo_phan_dung"][:300], "bo_phan": ma_bo_phan(r["bo_phan_dung"]), "loai_tv": "muc_dtl",
                               "cong_dung_td": r["cong_dung"][:500], "trang_td": r["trang_in"], "can_kiem": ""})
            _tv = tach_tinh_vi_dtl(r["tinh_vi_quy_kinh"], "", (r.get("ten_vi") or "") + ";" + (r.get("ten_khac") or "")) if r["tinh_vi_quy_kinh"].strip() else None   # 22/09 09:55: tinh / vi / doc rieng + quy kinh (truoc: ca chuoi vao nature)
            _kbp, _tbp = bo_phan_dtl(r)   # 01/10/2026 (bug 5): cau quy kinh / chu tri chi cua MOT bo phan -> reason ghi bo phan + co 'bo_phan' tren nut muc
            if _kbp or _tbp: bp_dtl[nid] = sorted(set(_kbp.values()) | set(_tbp.values()))
            _lg = lieu_gam(r["lieu_dung"])   # 09/12/2026 (Lop 4): lieu ngay ra gam cua muc (herb_dose.py) -> dose_g_min / dose_g_max / dose_review
            if _lg: g.nut[nid].update({"lieu_g_min": f"{_lg['g_min']:g}", "lieu_g_max": f"{_lg['g_max']:g}", "lieu_can_xem": _lg["review"]})
            if _tv:
                g.nut[nid].update({"tinh_td": _tv["tinh"], "vi_td": _tv["vi"], "doc_td": _tv["doc"]})
                for _kid in _tv["kinh"]:
                    if _kid in g.nut:
                        g.them_canh(nid, "QUY_KINH", _kid, **{**TOA_QK, "trang": r["trang_in"], "muc": r["stt"]}, vai_tro="vao", vai_tro_ghi="1", ly_do=f"mục 'Tính vị quy kinh': {_tv['kinh_van']}{_kt}" + (f"; bộ phận: {_kbp[_kid]} (câu quy kinh nói cho bộ phận này, không phải cả vị)" if _kid in _kbp else ""))
                        if (nid, "QUY_KINH", _kid, "vao") in g.canh: g.canh[(nid, "QUY_KINH", _kid, "vao")]["ma_nguon"] = "DTL"; n_qk_dtl += 1   # glossary_page = trang in cua muc (KHONG dung bang_vi_so: do la khoa cua quyen 499 vi)
            TOA = {"quyen": "DTL", "trang": r["trang_in"], "nhan_goc": "khong_ghi", "chuong": f"{so_ch}. {_CH.get(so_ch, '')}", "muc": r["stt"], "cach_lay": "trich_tay", "lop": "tac_gia"}
            def _canh_d(s, p, t, **k):
                g.them_canh(s, p, t, **{**TOA, **k}); kh = (s, p, t)
                if kh in g.canh: g.canh[kh]["ma_nguon"] = "DTL"
            # 03/12/2026 (P24 reviewer R1 item 4, actor:tav approved): monograph -> book chapter is structure (where the author placed the entry),
            # not an indication claim; moved out of CHU_TRI (INDICATED_FOR) into XEP_CHUONG_SACH = LISTED_IN_BOOK_CHAPTER, same coordinates.
            _canh_d(nid, "XEP_CHUONG_SACH", chid, thu_tu="0", ly_do="tác giả xếp vị vào chương" + _kt)
            k_ = 0
            for tc in [v.strip(" .;") for v in re.split(r"[;]", r["chu_tri"]) if v.strip(" .;")]:
                tv = TU_VUNG_TC.get(tc); k_ += 1
                if tv and tv["loai"] == "cong_dung": n_cd_dtl += 1; continue
                phi_yt = bool(tv and tv["loai"] == "phi_y_te")   # 01/10/2026 (bug 4): 'duốc cá', 'trừ sâu' - giu canh, vai tro phi_y_te, khong khai niem trieu chung   # 30/09/2026 (L5): ve cong dung ('an thần', 'giải độc'...) khong phai chu tri -> khong sinh INDICATED_FOR (nguyen van con o muc Cong dung / SourceSection); k_ van dem de thu_tu cac ve sau khong troi
                tcid = tv["tc_id"] if tv and tv.get("tc_id") else f"TC_{ma(tc)}"
                if tcid not in g.nut: g.them_nut(tcid, tc, "TRIEU_CHUNG")
                _canh_d(nid, "CHU_TRI", tcid, thu_tu=str(k_), ly_do="mục 'Công dụng và liều dùng'" + _kt + (f"; bộ phận: {_tbp[tc]} (chủ trị của bộ phận này, không phải cả vị)" if tc in _tbp else "") + ("; công dụng phi y tế (không phải chủ trị bệnh)" if phi_yt else ""),
                        **({"vai_tro": "phi_y_te"} if phi_yt else {}))
                if phi_yt: g.nut[tcid]["can_kiem"] = "phi_y_te"; n_pyt_dtl += 1
                if tv and tv["loai"] != "trieu_chung" and tv.get("nhom"): g.nut[tcid]["nhom_tc"] = tv["nhom"]   # 21/09: dong tien luong co nhom doc tay (khong khai niem)
                if tv and tv["loai"] == "trieu_chung":
                    ten_chuan = tv["ten_chuan"] or tc; g.nut[tcid]["ten_chuan"] = ten_chuan; g.nut[tcid]["nhom_tc"] = tv["nhom"]
                    kid = tv["khai_niem_id"] or f"KTC_{ma(ten_chuan)}"
                    if kid not in g.nut: g.them_nut(kid, ten_chuan, "KHAI_NIEM_TC"); g.nut[kid]["nhom_tc"] = tv["nhom"]
                    g.them_canh(tcid, "CHUAN_HOA", kid, quyen="DTL", trang=r["trang_in"], nhan_goc="khong_ghi", chuong=TOA["chuong"], muc=r["stt"], cach_lay="suy_dien", bang_chung=bang_chung_tv(tc, ten_chuan, tv), can_cu=tv.get("can_cu", ""))
                n_tc += 1
            for j_, (ma_muc, tieu_de_muc, van) in enumerate((("bao_che", "Bộ phận dùng, chế biến", r["bo_phan_dung"]), ("khi_vi", "Tính vị – quy kinh", r["tinh_vi_quy_kinh"]), ("cong_dung", "Công dụng", r["cong_dung"]),
                                                              ("lieu_dung", "Liều dùng", r["lieu_dung"]), ("nhan_xet", "Ghi chú", r["ghi_chu"])), 1):   # ma muc theo code list section_kind
                if van: muc_nguon.append({"chu_the_id": nid, "phan_muc": ma_muc, "tieu_de_muc": tieu_de_muc, "nguyen_van": van[:600], "lop": "tac_gia", "ma_nguon": "DTL", "quyen": "DTL", "chuong": TOA["chuong"], "muc": r["stt"], "thu_tu": str(j_), "trang": r["trang_in"]})
            for d in _don.get(r["stt"], []):
                pid = f"PHUONG_DTL_{int(r['stt']):03d}_{int(d['so_don'])}"; cid = f"CHUNG_DTL_{int(r['stt']):03d}_{int(d['so_don'])}"
                n_lieu_dtl += _them_lieu(pid, d["cach_dung"], {"ma_nguon": "DTL", "quyen": "DTL", "chuong": TOA["chuong"], "muc": f"{r['stt']}.{d['so_don']}", "trang": re.split(r"[-–,;]", d["trang_in"] or r["trang_in"])[0].strip()})   # 21/09: lieu dung
                ten_d = _ten_don(d["ten_don"]) or f"Đơn {d['so_don']} của mục {ten}"
                m_goc = re.search(r"\(([^()]*?(?:Trương Trọng Cảnh|Dược điển|thang|phương|Bản thảo|Hoà hán|Hoa hán|Cục phương|Chính trị|Y học|kinh nghiệm|Viện|bệnh viện|Quân y|Đỗ Tất Lợi)[^()]*)\)\s*$", ten_d, flags=re.I)
                g.them_nut(pid, re.sub(r"\s*\([^()]*\)\s*$", "", ten_d) if m_goc else ten_d, "PHUONG"); g.nut[pid].update({"ten_vi": ten_d, "tac_pham_goc": m_goc.group(1) if m_goc else "", "ve_khac": f"đơn thuốc in trong mục {ten} (Đỗ Tất Lợi, tr. {d['trang_in'] or r['trang_in']})"})
                g.them_nut(cid, f"{ten_d} — chỉ định", "CHUNG"); g.nut[cid].update({"tieu_de": d["chi_dinh"][:300], "can_kiem": "phi_y_te" if RE_PHI_Y_TE.match((d["chi_dinh"] or "").strip()) else "", "benh_id": chid, "ve_khac": f"đơn thuốc trong mục {ten}"})   # 01/10/2026 (bug 4): don tru sau / duoc ca -> phi_y_te
                TD = dict(TOA, trang=re.split(r"[-–,;]", d["trang_in"] or r["trang_in"])[0].strip(), muc=f"{r['stt']}.{d['so_don']}", nhan_goc=nhan_goc_tu_tieu_de(f"{ten_d} — chỉ định"))   # trang = so nguyen (trang dau); nhan_goc suy tu tieu de chi dinh (quy tac check_schema)
                def _canh_dd(s, p, t, **k):
                    g.them_canh(s, p, t, **{**TD, **k}); kh = (s, p, t)
                    if kh in g.canh: g.canh[kh]["ma_nguon"] = "DTL"
                _canh_dd(cid, "THUOC_BENH", chid); _canh_dd(cid, "DIEU_TRI_BANG", pid)
                for i_, (tv_, lg) in enumerate(_tp_dtl(d["thanh_phan"]), 1):
                    vid = f"VI_{ma(tv_)}"
                    if vid not in g.nut: g.them_nut(vid, tv_, "VI_THUOC"); g.nut[vid]["can_kiem"] = "dtl"; g.nut[vid]["loai_tv"] = "vi_thuoc"; n_vi_moi_d += 1
                    _cd = (d["cach_dung"] or "").lower(); _dd = []
                    for _pat, _code in (("uống|sắc|chiêu", "uong"), ("ngậm", "ngam"), ("đắp|dịt", "dap"), ("bôi|xát|chấm|phết", "bo"), ("rửa|thụt", "rua"), ("xông", "xong"), ("tắm|gội", "tam"), ("thổi", "thoi"), ("rắc", "rac"), ("nhỏ", "nho"), ("nhét|đặt", "nhet"), ("xoa", "xoa"), ("dán", "dan")):
                        if re.search(_pat, _cd): _dd.append(_code)
                    dd = ";".join(dict.fromkeys(_dd)) or "khong_ghi"
                    _canh_dd(pid, "GOM", vid, thu_tu=str(i_), duong_dung=dd, vai_tro="chua_xet", vai_tro_ghi="0", nguoi_lam="thay_thuoc", nguoi_nhan="benh_nhan", ngoi_ghi="0", **_luong(lg))
                    n_gom += 1
                if getattr(_tp_dtl, "alt", None):   # 01/10/2026 (bug 1): thanh phan co lua chon 'hoặc' -> mot canh GOM (vi in truoc), lua chon ghi dau + co can xem
                    g.nut[pid]["ve_khac"] += " || thành phần có lựa chọn 'hoặc' (một vị trong đồ thị, vị thay thế ở đây): " + " | ".join(_tp_dtl.alt)
                    if not g.nut[pid].get("can_kiem"): g.nut[pid]["can_kiem"] = "1"
                for k2, (ma_muc, tieu_de_muc, van) in enumerate((("thanh_phan", "Thành phần", d["thanh_phan"]), ("lieu_dung", "Cách dùng", d["cach_dung"]), ("chi_dinh", "Chỉ định", d["chi_dinh"])), 1):
                    if van: muc_nguon.append({"chu_the_id": pid, "phan_muc": ma_muc, "tieu_de_muc": tieu_de_muc, "nguyen_van": van[:600], "lop": "tac_gia", "ma_nguon": "DTL", "quyen": "DTL", "chuong": TOA["chuong"], "muc": TD["muc"], "thu_tu": str(k2), "trang": TD["trang"]})

                n_don += 1
            n_mv += 1
        print(f"  Do Tat Loi than sach: lieu dung {n_lieu_dtl} dong (may_sinh tu cach_dung); quy kinh {n_qk_dtl} canh tu muc Tinh vi quy kinh")
        print(f"  Do Tat Loi than sach: {n_mv} muc -> nut DTL_*, {n_tc} canh CHU_TRI -> trieu chung / benh in ({n_cd_dtl} ve cong dung bo qua, L5; {n_pyt_dtl} ve phi y te giu vai tro phi_y_te; {len(bp_dtl)} muc co cau cua mot bo phan), {n_don} don thuoc (PHUONG_DTL_*), {n_gom} canh GOM ({n_vi_moi_d} nut VI moi, can_kiem = dtl)")

    # --- NGUON WEB tracuuduoclieu.vn (v11, 16/09/2026 19:40; site dong y 14:10; crawl tron 5.647 trang 12:00, robots tuan thu) ----------------------
    # data/sources/web/tracuuduoclieu/{duoc_lieu,bai_thuoc,bai_thuoc_thanh_phan}.csv (crawl_tracuuduoclieu.py). Ma nguon TRACUUDUOCLIEU, quyen TCDL, lop trang_web, cach_lay crawl,
    # toa do = post id (cot `trang`, INTEGER) + slug (`muc`) + muc web (`chuong`). Khong nap cay_thuoc.csv (4.059 trang = tang loai, 14 % khop; xem doi_chieu_20260916_1204.md).
    #   Trang duoc lieu (1.453) -> nut VI_THUOC WEB_TCDL_<SLUG> (ten = tieu de trang; ten khoa hoc, ho, bo phan, cau cong dung, cau lieu); noi khai niem o khoi B (sau tu vung):
    #     site_name (ten trang / ten Viet cua trang = ten khai niem hoac bien the) va scientific_name (chi + loai = chuan QD 3080 -> STANDARDISED_AS -> khai niem).
    #   Bai thuoc (108) -> BENH_TCDL_BAI_THUOC (muc web, khong phai benh danh) <-THUOC_BENH- CHUNG_TCDL_<SLUG> (chi dinh) -DIEU_TRI_BANG-> PHUONG_TCDL_<SLUG>
    #     (origin_work = tac pham goc site ghi, form = dang bao che) -GOM-> VI_<ten thanh phan> (dung chung nut ten voi sach; ten moi -> can_kiem = tcdl; luong gam).
    #   27 chu de -> TMUseTopic + TAGGED_WITH (load_web_topics.py, lop chuan). Cac cau cong dung / lieu la trich ngan (site dong y); HTML khong tai phan phoi.
    f_web = GOC / "data" / "sources" / "web" / "tracuuduoclieu" / "duoc_lieu.csv"; NGAY_WEB = {}   # nut web -> ngay crawl (dau vet nhap)
    if f_web.exists():
        def _docw(t): return [{k: unicodedata.normalize("NFC", v) if isinstance(v, str) else v for k, v in r.items()} for r in csv.DictReader((GOC / "data" / "sources" / "web" / "tracuuduoclieu" / t).open(encoding="utf-8-sig"))]   # 21/09: NFC (11 o trang web o dang to hop)
        TCDL = "TRACUUDUOCLIEU"
        def _sach(s):
            """Cat rac HTML / chan trang con sot trong cot trich: '<div cl', 'Cap nhat: ... danh gia'."""
            s = (s or "").split("<")[0]; s = re.split(r"\s*Cập nhật:", s)[0]
            return re.sub(r"\s+", " ", s).strip(" .;")[:400]   # trich ngan; mot vai cot crawl con rac dai (dose_sentence 521 KB o mot bai)
        def _slug_id(slug): return slug.replace("-", "_").upper()
        def _canh_web(s, p, t, r, chuong, **k):
            g.them_canh(s, p, t, quyen="TCDL", trang=r["post_id"], nhan_goc="khong_ghi", chuong=chuong, muc=r["slug"], cach_lay="crawl", lop="trang_web", **k)
            kh = (s, p, t)
            if kh in g.canh: g.canh[kh]["ma_nguon"] = TCDL
        NGAY_WEB = {}
        f_gb = GOC / "data" / "sources" / "web" / "tracuuduoclieu" / "gbif.csv"   # load_web_gbif.py (v11 20:20)
        gbif_w = {r["slug"]: r for r in csv.DictReader(f_gb.open(encoding="utf-8-sig"))} if f_gb.exists() else {}
        n_pg = 0
        f_cd = GOC / "data" / "sources" / "web" / "tracuuduoclieu" / "cong_dung.csv"   # 21/09: truong 'Cong dung' tron ven (web_uses.py; uses_summary bi cat 400 ky tu)
        cong_dung_w = {r["slug"]: r["cong_dung"] for r in csv.DictReader(f_cd.open(encoding="utf-8-sig"))} if f_cd.exists() else {}
        n_tc_w = n_tc_wf = 0
        sec_w = {}; n_tv_w = n_qk_w = n_bp_w = 0   # 22/09 10:05: sections.csv (kind dl) -> {slug: {tv: muc 'Tinh vi' (+cong nang), qk: muc 'Quy kinh'}}
        _fsec = GOC / "data" / "sources" / "web" / "tracuuduoclieu" / "sections.csv"
        if _fsec.exists():
            csv.field_size_limit(10 ** 8)
            for _r in csv.DictReader(_fsec.open(encoding="utf-8-sig")):
                if _r["kind"] != "dl": continue
                _h = _r["section"].lower()
                if "bộ phận dùng" in _h or "bộ phận sử dụng" in _h: sec_w.setdefault(_r["slug"], {})["bp"] = (sec_w.get(_r["slug"], {}).get("bp", "") + " " + _r["text"].strip()).strip()   # 10:35: 736 trang
                if "tính vị" in _h or "tính, vị" in _h: sec_w.setdefault(_r["slug"], {})["tv"] = (sec_w.get(_r["slug"], {}).get("tv", "") + " " + _r["text"].strip()).strip()
                elif "quy kinh" in _h: sec_w.setdefault(_r["slug"], {})["qk"] = (sec_w.get(_r["slug"], {}).get("qk", "") + " " + _r["text"].strip()).strip()
        for r in _docw("duoc_lieu.csv"):
            nid = f"WEB_TCDL_{_slug_id(r['slug'])}"
            g.them_nut(nid, r["name"].strip(), "VI_THUOC")
            gb = gbif_w.get(r["slug"])
            if gb and gb["gbif_key"]: g.nut[nid].update({"gbif_khoa": gb["gbif_key"], "gbif_ten": gb["gbif_scientific_name"], "gbif_khop": gb["gbif_match_type"]})
            g.nut[nid].update({"ten_vi": _sach(r["vn_names"]) or r["name"].strip(), "ten_khoa_hoc": _sach(r["scientific_name"]), "ho_thuc_vat": _sach(r["family_latin"]) + (f" ({_sach(r['family_vn'])})" if r["family_vn"] else ""),
                               "bo_phan_in": _sach(r["part_used"])[:200], "bo_phan": ma_bo_phan(_sach(r["part_used"])), "loai_tv": "trang_web", "cong_dung_td": _sach(r["uses_summary"])[:500], "can_kiem": ""})
            NGAY_WEB[nid] = r["fetched_at"]; n_pg += 1
            _lg = lieu_gam(re.split(r"\s*Ghi chú:", _sach(r.get("dose_sentence") or ""))[0])   # 09/12/2026 (Lop 4): cau lieu cua trang -> lieu ngay ra gam
            if _lg: g.nut[nid].update({"lieu_g_min": f"{_lg['g_min']:g}", "lieu_g_max": f"{_lg['g_max']:g}", "lieu_can_xem": _lg["review"]})
            _sw = sec_w.get(r["slug"])   # 22/09 10:05: muc 'Tinh vi' / 'Quy kinh' cua trang -> tinh / vi / doc + QUY_KINH (role vao) + SourceSection khi_vi
            if _sw and _sw.get("bp") and not g.nut[nid]["bo_phan"]:   # 10:35: muc 'Bo phan dung' cua trang (cot part_used cua crawl chi co 7 trang) -> part_used (ma) + part_used_text
                _bpt = _sach(_sw["bp"]).split(". ")[0][:200]
                g.nut[nid].update({"bo_phan_in": _bpt, "bo_phan": ma_bo_phan(_bpt)}); n_bp_w += bool(g.nut[nid]["bo_phan"])
                muc_nguon.append({"chu_the_id": nid, "phan_muc": "bao_che", "tieu_de_muc": "Bộ phận dùng", "nguyen_van": _sach(_sw["bp"])[:1500], "lop": "trang_web", "ma_nguon": TCDL, "quyen": "TCDL", "chuong": "Tra cứu dược liệu", "muc": r["slug"], "trang": r["post_id"], "thu_tu": "0"})
            if _sw:
                _tv = tach_tinh_vi_dtl(_sw.get("tv", ""), _sw.get("qk", ""), (r.get("name") or "") + ";" + (r.get("vn_names") or ""))
                g.nut[nid].update({"tinh_td": _tv["tinh"], "vi_td": _tv["vi"], "doc_td": _tv["doc"]}); n_tv_w += bool(_tv["tinh"] or _tv["vi"])
                TOA_TV = {"ma_nguon": TCDL, "quyen": "TCDL", "chuong": "Tra cứu dược liệu", "muc": r["slug"], "trang": r["post_id"]}
                for k_, (ma_muc, tieu_de_muc, van) in enumerate((("khi_vi", "Tính vị", _sw.get("tv", "")), ("khi_vi", "Quy kinh", _sw.get("qk", ""))), 1):
                    if van: muc_nguon.append({"chu_the_id": nid, "phan_muc": ma_muc, "tieu_de_muc": tieu_de_muc, "nguyen_van": van[:1500], "lop": "trang_web", **TOA_TV, "thu_tu": str(k_)})
                for _kid in _tv["kinh"]:
                    if _kid in g.nut:
                        g.them_canh(nid, "QUY_KINH", _kid, quyen="TCDL", trang=r["post_id"], nhan_goc="khong_ghi", chuong="Tra cứu dược liệu", muc=r["slug"], cach_lay="trich_tay", lop="trang_web", vai_tro="vao", vai_tro_ghi="1", ly_do=f"mục 'Quy kinh' / 'Tính vị': {_tv['kinh_van'][:300]}")
                        if (nid, "QUY_KINH", _kid, "vao") in g.canh: g.canh[(nid, "QUY_KINH", _kid, "vao")]["ma_nguon"] = TCDL; n_qk_w += 1
            n_tc_w += _them_trieu_chung(nid, teaser_web(cong_dung_w.get(r["slug"]) or r["uses_summary"]), "CHU_TRI", {"quyen": "TCDL", "trang": r["post_id"], "chuong": "Tra cứu dược liệu", "muc": r["slug"], "lop": "trang_web"}, "trường 'Công dụng' của trang")   # 21/09: cong dung -> trieu chung / benh in (INDICATED_FOR)
        # bai thuoc
        bid_w = "BENH_TCDL_BAI_THUOC"
        g.them_nut(bid_w, "Tra cứu bài thuốc (mục web tracuuduoclieu.vn, không phải bệnh danh)", "BENH"); g.nut[bid_w]["ve_khac"] = "web section"
        tp_w = collections.defaultdict(list)
        for r in _docw("bai_thuoc_thanh_phan.csv"): tp_w[r["formula_slug"]].append(r)
        n_ph = n_vi_moi = 0
        for r in _docw("bai_thuoc.csv"):
            sid = _slug_id(r["slug"]); pid = f"PHUONG_TCDL_{sid}"; cid = f"CHUNG_TCDL_{sid}"
            ten = re.sub(r"\s*\([^)]*\)\s*$", "", r["name"]).strip() or r["name"].strip()
            m_goc = re.search(r"\(\s*([^)]*?)\s*\)\s*$", r["name"])   # 17/09 20:40: "Ten bai ( Tam dac than phuong )" -> tac pham goc khi cot origin_work trong
            goc_w = _sach(r["origin_work"]) or (_sach(m_goc.group(1)) if m_goc else "")
            lieu_w = _sach(r["dose_sentence"]); lieu_w = re.split(r"\s*Ghi chú:", lieu_w)[0].strip(" .;"); dang = re.sub(r"^Dạng\s+", "", _sach(r["preparation_form"]))
            g.them_nut(pid, ten, "PHUONG"); g.nut[pid].update({"ten_vi": r["name"].strip(), "tac_pham_goc": goc_w, "dang_dung": dang, "ve_khac": f"url: {r['url']}"})   # 20:40: lieu -> doses.csv + source_sections.csv, khong con trong ve_khac
            # 17/09 20:40 (anh Van): LIEU DUNG cua trang -> doses.csv qua parse_dose (may_sinh; lieu_ngay / lieu_lan / chia_lan / thoi_diem), va nguyen van tung muc -> source_sections.csv
            TOA_W = {"ma_nguon": TCDL, "quyen": "TCDL", "chuong": "Tra cứu bài thuốc", "muc": r["slug"], "trang": r["post_id"]}
            for j_, d_ in enumerate(parse_dose(lieu_w), 1):
                lieu.append({"phuong": pid, "loai": d_["loai"], "gia_tri": d_["gia_tri"], "so_min": "" if d_["so_min"] is None else d_["so_min"], "so_max": "" if d_["so_max"] is None else d_["so_max"],
                             "don_vi": d_["don_vi"], "bien": "", "quy_tac": "", "cach_lay": "may_sinh", **TOA_W, "thu_tu": str(j_)})
            _tp_txt = "; ".join(v["ingredient_text"].strip() for v in tp_w[r["slug"]] if v["ingredient_text"].strip())
            for k_, (ma_muc, tieu_de_muc, van) in enumerate((("thanh_phan", "Thành phần", _tp_txt), ("dang", "Dạng bào chế", _sach(r["preparation_form"])), ("chi_dinh", "Chỉ định", _sach(r["indication"])),
                                                          ("lieu_dung", "Liều dùng", lieu_w), ("xuat_xu", "Xuất xứ", goc_w)), 1):
                if van: muc_nguon.append({"chu_the_id": pid, "phan_muc": ma_muc, "tieu_de_muc": tieu_de_muc, "nguyen_van": van, "lop": "trang_web", **TOA_W, "thu_tu": str(k_)})
            g.them_nut(cid, f"{ten} — chỉ định", "CHUNG"); g.nut[cid].update({"tieu_de": _sach(r["indication"]), "benh_id": bid_w, "ve_khac": "Tra cứu bài thuốc"})
            n_tc_wf += _them_trieu_chung(cid, r["indication"], "CO_TRIEU_CHUNG", {"quyen": "TCDL", "trang": r["post_id"], "chuong": "Tra cứu bài thuốc", "muc": r["slug"], "lop": "trang_web"}, "mục 'Chỉ định' của bài thuốc web")   # 21/09
            _canh_web(cid, "THUOC_BENH", bid_w, r, "Tra cứu bài thuốc"); _canh_web(cid, "DIEU_TRI_BANG", pid, r, "Tra cứu bài thuốc")
            NGAY_WEB[pid] = NGAY_WEB[cid] = r["fetched_at"]; n_ph += 1
            dd = "uong" if re.search(r"uống|sắc", lieu_w.lower()) else "khong_ghi"
            for v in tp_w[r["slug"]]:
                tv = v["ingredient_name"].strip()
                if not tv: continue
                tv = tv[0].upper() + tv[1:]; vid = f"VI_{ma(tv)}"
                if vid not in g.nut: g.them_nut(vid, tv, "VI_THUOC"); g.nut[vid]["can_kiem"] = "tcdl"; n_vi_moi += 1
                _canh_web(pid, "GOM", vid, r, "Tra cứu bài thuốc", thu_tu=v["order"], duong_dung=dd, vai_tro="chua_xet", vai_tro_ghi="0", nguoi_lam="thay_thuoc", nguoi_nhan="benh_nhan", ngoi_ghi="0",
                          **_luong(v["amount"]))
        print(f"  tracuuduoclieu.vn: cong dung -> {n_tc_w} canh CHU_TRI (trang -> trieu chung / benh in, suy_dien); bai thuoc: {n_tc_wf} canh CO_TRIEU_CHUNG")
        print(f"  tracuuduoclieu.vn: tinh vi {n_tv_w} trang, quy kinh {n_qk_w} canh, bo phan dung {n_bp_w} trang (muc Tinh vi / Quy kinh / Bo phan dung, sections.csv)")
        print(f"  tracuuduoclieu.vn: {n_pg} trang duoc lieu -> nut WEB_TCDL_* (GBIF {sum(1 for v in gbif_w.values() if v['gbif_key'])}), {n_ph} bai thuoc, {n_vi_moi} nut VI moi tu thanh phan (can_kiem = tcdl)")



    # --- TU VUNG VI THUOC va BENH (14/09/2026 13:00) -------------------------
    # Cung khuon voi trieu chung: nut VI_THUOC / BENH giu ten dung nhu sach in; tu vung
    # (data/vocab/herb_variants.csv, condition_variants.csv - heuristic, chua ai duyet) gan
    # ten_chuan + khai niem (KHAI_NIEM_VI = mot cay/con/chat; KHAI_NIEM_BENH = mot benh danh)
    # qua canh CHUAN_HOA. Toa do canh = canh dau tien cham nut (GOM / THUOC_BENH), vi khai
    # niem khong co trang rieng. Tap nut VI/BENH KHONG phu thuoc tu vung, nen khong co vong.
    tv_vi = nap_tu_vung("herb_variants.csv", "ten_goc")
    tv_benh = nap_tu_vung("condition_variants.csv", "benh_id")
    # Hong Nghia (schema v4, 15/09/2026): cap han_viet<->nom do CHINH TAC GIA noi -> canh CHUAN_HOA cua bien the mang ten do,
    # toi dung khai niem ma cap tro toi, duoc bang_chung = author_asserted (chi xac_nhan / them_ten_*, KHONG mau_thuan / moi).
    hn_cap = collections.defaultdict(list)
    f_hn = GOC / "data" / "sources" / "books" / "hnghia" / "vocab_match.csv"
    if f_hn.exists():
        for r in csv.DictReader(f_hn.open(encoding="utf-8-sig")):
            if r["ket_luan"] in ("xac_nhan", "them_ten_hv", "them_ten_nom"):
                for ten in (r["han_viet"], r["nom"]):
                    hn_cap[ma(re.sub(r"\s*\([^)]*\)", "", ten))].append((r["khai_niem_de_xuat"], r["cap_id"]))
    toa_do = {}
    for k_, e in g.canh.items():
        s_, p_, t_ = k_[0], k_[1], k_[2]
        if p_ == "GOM":
            toa_do.setdefault(t_, e)
        elif p_ == "THUOC_BENH":
            toa_do.setdefault(t_, e)
    for k_, e in g.canh.items():
        s_, p_, t_ = k_[0], k_[1], k_[2]
        toa_do.setdefault(t_, e); toa_do.setdefault(s_, e)
    so_vi = so_benh = 0
    for nid, nut in list(g.nut.items()):
        if nut["entity_type"] == "VI_THUOC" and nut["node_name"] in tv_vi and not nid.startswith(("WEB_", "DTL_")):   # WEB_ / DTL_: noi khai niem o khoi B rieng (site_name / entry_name / scientific_name), giu thuoc tinh cua nguon
            r = tv_vi[nut["node_name"]]; kid = r["khai_niem_id"]; loai_kn = "KHAI_NIEM_VI"
            nut.update({"ten_chuan": r["ten_chuan"], "bo_phan": r["bo_phan"], "dang_dung": r["dang"], "bao_che": r["bao_che"],
                        "trang_thai": r["trang_thai"], "bang_vi_so": r["bang_vi_so"], "loai_tv": r["loai"]})
            so_vi += 1
        elif nut["entity_type"] == "BENH" and nid in tv_benh:
            r = tv_benh[nid]; kid = r["khai_niem_id"]; loai_kn = "KHAI_NIEM_BENH"
            nut.update({"ten_chuan": r["ten_chuan"], "loai_tv": r["loai"]})
            so_benh += 1
        else:
            continue
        e = toa_do.get(nid)
        if not e:
            continue
        g.them_nut(kid, r["ten_chuan"], loai_kn)
        if loai_kn == "KHAI_NIEM_VI":
            can_cu = r.get("can_cu", ""); bc = "dictionary_499" if can_cu.startswith("bang_vi") else bang_chung_goc(nut["node_name"], r["ten_chuan"])   # 22/09: exact_name / root_name / heuristic
            caps = [c for k_, c in hn_cap.get(ma(re.sub(r"\s*\([^)]*\)", "", nut["node_name"])), []) if k_ == kid]
            if caps: bc = "author_asserted"; can_cu = f"{can_cu};HNGTYT_TT501:{';'.join(sorted(set(caps)))}"
        else:
            can_cu = r.get("can_cu", ""); bc = bang_chung_tv(nut["node_name"], r["ten_chuan"], r) if loai_kn == "KHAI_NIEM_BENH" else "heuristic"
        g.them_canh(nid, "CHUAN_HOA", kid, quyen=e["quyen"], trang=e["trang"], nhan_goc="khong_ghi",
                    chuong=e.get("chuong", ""), cach_lay="suy_dien", bang_chung=bc, can_cu=can_cu)
    # v10 17:20 (16/09/2026): khai niem MOI chi do ten trong Hoat Nhan Toat Yeu sinh ra (moi bien the CHUAN_HOA la nut VI can_kiem = hnty,
    # hoac benh la BENH_HNTY_*) -> can_kiem = "hnty": hang doi duyet dot 5 cho app (review_app_contract §3.1: needs_review in bang_vi/hnghia/hnty).
    kn_nguon = collections.defaultdict(set)
    for k_, e in g.canh.items():
        if e["predicate"] == "CHUAN_HOA":
            src = g.nut.get(e["source"], {})
            kn_nguon[e["target"]].add("hnty" if (src.get("can_kiem") == "hnty" or e["source"].startswith("BENH_HNTY_")) else ("tcdl" if src.get("can_kiem") == "tcdl" else "khac"))
    so_kn_ht = so_kn_web = 0
    for kid, ng in kn_nguon.items():
        if g.nut[kid]["entity_type"] not in ("KHAI_NIEM_VI", "KHAI_NIEM_BENH") or g.nut[kid]["can_kiem"]: continue
        if ng == {"hnty"}: g.nut[kid]["can_kiem"] = "hnty"; so_kn_ht += 1
        elif ng == {"tcdl"}: g.nut[kid]["can_kiem"] = "tcdl"; so_kn_web += 1   # v11: khai niem chi do ten thanh phan bai thuoc web sinh ra
    print(f"  khai niem chi tu HNTY (can_kiem = hnty, hang doi dot 5): {so_kn_ht}; chi tu thanh phan bai thuoc web (can_kiem = tcdl): {so_kn_web}")

    # --- WEB khoi B (v11): noi trang duoc lieu WEB_TCDL_* voi khai niem vi (sau khi tu vung da tao khai niem) --------------------------------------
    # (1) site_name: tieu de trang hoac mot ten Viet cua trang (vn_names) = ten khai niem hoac ten bien the (herb_variants.ten_goc, khong dau/co dau theo kd());
    # (2) scientific_name: chi + loai cua trang = scientific_name cua muc chuan QD 3080 -> STANDARDISED_AS -> khai niem (can_cu = moh:<code>).
    # Khong khop duong nao -> can_kiem = tcdl_khong_khop (trang van la nut, chua noi). Khong sinh khai niem moi tu trang web (vocab_herbs bo WEB_).
    if f_web.exists():
        # 21/09/2026 (ra soat thu cong): khop CO DAU truoc; khoa khong dau chi dung khi khong co ket qua co dau VA chi mot khai niem mang khoa do
        # (truoc day chi khoa khong dau -> 'Dau' = dau/dau/dau, 'Cay' = cay/cay, 'Cu nau' -> 'dau', 'Cay muoi' -> 'muoi': 35 canh sai toi khai niem chung chung).
        kn_theo_ten = {}; kn_theo_ten_dau = {}
        def _kd(t): return " ".join(t.lower().split())
        for kid, nut in g.nut.items():
            if nut["entity_type"] == "KHAI_NIEM_VI": kn_theo_ten.setdefault(khong_dau(nut["node_name"]).lower().strip(), set()).add(kid); kn_theo_ten_dau.setdefault(_kd(nut["node_name"]), set()).add(kid)
        for ten_goc, r in tv_vi.items(): kn_theo_ten.setdefault(khong_dau(ten_goc).lower().strip(), set()).add(r["khai_niem_id"]); kn_theo_ten_dau.setdefault(_kd(ten_goc), set()).add(r["khai_niem_id"])
        def tim_kn(ten, khong_dau_ok=True):
            """khai niem theo ten: co dau truoc; khong dau chi khi duy nhat, ten >= 2 tieng va noi goi cho phep (ten chinh, khong phai ten khac)."""
            t = re.sub(r"\s*\([^)]*\)", "", ten); kd = _kd(t); k = khong_dau(t).lower().strip()
            hits = kn_theo_ten_dau.get(kd, set())
            if hits or not khong_dau_ok or len(kd.split()) < 2: return hits
            c = kn_theo_ten.get(k, set()); return c if len(c) == 1 else set()
        def tim_std(ten, khong_dau_ok=True):
            t = re.sub(r"\s*\([^)]*\)", "", ten); kd = _kd(t); k = khong_dau(t).lower().strip()
            hits = std_theo_ten_dau.get(kd, set()) if std_theo_ten_dau else set()
            if hits or not khong_dau_ok or len(kd.split()) < 2: return hits
            c = std_theo_ten.get(k, set()) if std_theo_ten else set(); return c if len(c) == 1 else set()
        def _sci2(s):
            m = re.match(r"^\s*([A-Z][a-z-]+)\s+([a-z][a-z-]+)", s or "")
            return f"{m.group(1)} {m.group(2)}" if m and m.group(2) not in ("sp", "spp", "var", "subsp", "cv") else ""
        std_theo_sci = collections.defaultdict(set); kn_theo_std = collections.defaultdict(set)
        f_std = GOC / "data" / "sources" / "standards" / "moh" / "TMHerbStandard.csv"; f_sa = GOC / "data" / "sources" / "standards" / "moh" / "STANDARDISED_AS.csv"
        if f_std.exists():
            for r in csv.DictReader(f_std.open(encoding="utf-8-sig")):
                for part in r["scientific_name"].split(";"):
                    k2 = _sci2(part.strip())
                    if k2: std_theo_sci[k2].add((r["node_id"], r["moh_code"]))
            # 21/09 21:30 (viec 4 - bo phu thuoc hai luot): TRUOC doc STANDARDISED_AS.csv do load_standard ghi o LAN CHAY TRUOC (chuoi phai chay hai luot, ket qua lech
            # 12 canh); NAY tinh ngay trong lan chay: muc chuan -> khai niem theo cung quy tac load_standard.khop_khai_niem (ten muc / alias = ten khai niem, hoac = ten
            # bien the VI_THUOC da co canh CHUAN_HOA toi dung mot khai niem). Tep STANDARDISED_AS.csv van la san pham cua load_standard (co phan quyet nguoi duyet).
            _kn_ten = {n["node_name"].strip().lower(): nid for nid, n in g.nut.items() if n["entity_type"] == "KHAI_NIEM_VI"}
            _bt_kn = collections.defaultdict(set)
            for (a_, rel_, b_, *_), _e in g.canh.items():
                if rel_ == "CHUAN_HOA" and b_.startswith("KV_") and a_ in g.nut and g.nut[a_]["entity_type"] == "VI_THUOC" and _e.get("trang_thai_dong") != "deprecated":
                    for c_ in (g.nut[a_]["node_name"], g.nut[a_].get("ten_chuan", "")):
                        if c_: _bt_kn[" ".join(c_.lower().split())].add(b_)
            for r in csv.DictReader(f_std.open(encoding="utf-8-sig")):
                for alias in [r["name"]] + [x for x in r["aliases"].split(";") if x]:
                    a_ = " ".join(alias.lower().replace(" ", " ").split())
                    if a_ in _kn_ten: kn_theo_std[r["node_id"]].add(_kn_ten[a_])
                    elif len(_bt_kn.get(a_, ())) == 1: kn_theo_std[r["node_id"]].add(next(iter(_bt_kn[a_])))
            std_theo_gbif = collections.defaultdict(set)   # (4) cung usageKey GBIF (v11 20:20)
            for r in csv.DictReader(f_std.open(encoding="utf-8-sig")):
                if r["gbif_key"] and r["gbif_match_type"] != "GENUS": std_theo_gbif[r["gbif_key"]].add((r["node_id"], r["moh_code"]))
            std_theo_ten = collections.defaultdict(set); std_theo_ten_dau = collections.defaultdict(set)   # (3) ten / alias cua muc chuan QD 3080 -> muc -> khai niem (qua STANDARDISED_AS)
            for r in csv.DictReader(f_std.open(encoding="utf-8-sig")):
                for t in [r["name"]] + [x.strip() for x in r["aliases"].split(";") if x.strip()]:
                    std_theo_ten[khong_dau(t).lower().strip()].add((r["node_id"], r["moh_code"])); std_theo_ten_dau[_kd(t)].add((r["node_id"], r["moh_code"]))
        else: std_theo_ten = {}; std_theo_ten_dau = {}; std_theo_gbif = {}
        n_ten = n_sci = n_gb = n_khong = 0
        for r in _docw("duoc_lieu.csv"):
            nid = f"WEB_TCDL_{_slug_id(r['slug'])}"
            if nid not in g.nut: continue
            khop = {}   # kid -> (bang_chung, can_cu)
            for i_ten, ten in enumerate([r["name"]] + [x.strip() for x in re.split(r"[,;]", r["vn_names"]) if x.strip()]):
                for kid in tim_kn(ten, i_ten == 0):
                    if kid in g.nut and g.nut[kid]["entity_type"] == "KHAI_NIEM_VI": khop.setdefault(kid, ("site_name", f"site name = {ten.strip()}"))   # 18/09: tv_vi co the tro khai niem chua co nut o lan nap nay
            for i_ten, ten in enumerate([r["name"]] + [x.strip() for x in re.split(r"[,;]", r["vn_names"]) if x.strip()]):
                for sid, code in tim_std(ten, i_ten == 0):
                    for kid in kn_theo_std.get(sid, ()):
                        if kid in g.nut: khop.setdefault(kid, ("site_name", f"site name = {ten.strip()} = moh:{code}"))
            k2 = _sci2(r["scientific_name"])
            for sid, code in sorted(std_theo_sci.get(k2, ())):
                for kid in kn_theo_std.get(sid, ()):
                    if kid in g.nut: khop.setdefault(kid, ("scientific_name", f"moh:{code} {k2}"))
            gk = g.nut[nid].get("gbif_khoa", "")
            if gk and g.nut[nid].get("gbif_khop") != "GENUS":
                for sid, code in sorted(std_theo_gbif.get(gk, ())):
                    for kid in kn_theo_std.get(sid, ()):
                        if kid in g.nut: khop.setdefault(kid, ("gbif_key", f"{gk} = moh:{code}"))
            if not khop:
                g.nut[nid]["can_kiem"] = "tcdl_khong_khop"; n_khong += 1; continue
            for kid, (bc, cc) in khop.items():
                g.them_canh(nid, "CHUAN_HOA", kid, quyen="TCDL", trang=r["post_id"], nhan_goc="khong_ghi", chuong="Tra cứu dược liệu", muc=r["slug"], cach_lay="crawl", lop="trang_web", bang_chung=bc, can_cu=cc)
                if (nid, "CHUAN_HOA", kid) in g.canh: g.canh[(nid, "CHUAN_HOA", kid)]["ma_nguon"] = TCDL
                if bc == "site_name": n_ten += 1
                elif bc == "scientific_name": n_sci += 1
                else: n_gb += 1
            if len(khop) > 1: g.nut[nid]["can_kiem"] = "1"   # trang tro >1 khai niem: nguoi duyet quyet
        print(f"  tracuuduoclieu.vn khoi B: canh CHUAN_HOA trang -> khai niem: {n_ten} theo ten, {n_sci} theo ten khoa hoc (QD 3080), {n_gb} theo GBIF key; trang khong khop: {n_khong}")
        # --- DTL khoi B (18/09 12:40): noi muc tu DTL_<stt> voi khai niem vi: (1) entry_name = tieu de muc / ten khac = ten khai niem hay bien the;
        #     (2) scientific_name qua chuan QD 3080. Khong khop -> can_kiem = dtl_khong_khop (muc van la nut). Khong sinh khai niem moi tu muc sach.
        f_mv2 = GOC / "data" / "sources" / "books" / "dtl" / "muc_vi.csv"
        if f_mv2.exists():
            n_ten = n_sci = n_khong = 0
            for r in csv.DictReader(f_mv2.open(encoding="utf-8-sig")):
                nid = f"DTL_{int(r['stt']):03d}"
                if nid not in g.nut: continue
                khop = {}
                cac_ten = [r["ten_vi"]] + [x.strip() for x in re.split(r"[;]", r["ten_khac"]) if x.strip() and "(" not in x.split()[0] and "nhầm" not in x.lower()]   # 21/09: bo ten khac ghi '(nham)'
                for i_ten, ten in enumerate(cac_ten):
                    chinh = i_ten == 0   # 21/09: ten chinh duoc khop khong dau (duy nhat) va bo tien to chung; ten khac chi khop co dau, chi bo 'cay '
                    t2 = re.sub(r"^(cây|củ|hạt|lá|quả|hoa|con)\s+" if chinh else r"^cây\s+", "", re.sub(r"\s*\([^)]*\)", "", ten).strip(), flags=re.I)
                    kids = tim_kn(ten, chinh) or (tim_kn(t2, chinh) if t2 != ten and len(ten.split()) > 1 else set())
                    for kid in kids:
                        if kid in g.nut and g.nut[kid]["entity_type"] == "KHAI_NIEM_VI": khop.setdefault(kid, ("entry_name", f"entry name = {ten.strip()}"))
                    for sid, code in (tim_std(ten, chinh) or (tim_std(t2, chinh) if t2 != ten and len(ten.split()) > 1 else set())):
                        for kid in kn_theo_std.get(sid, ()):
                            if kid in g.nut: khop.setdefault(kid, ("entry_name", f"entry name = {ten.strip()} = moh:{code}"))
                for part in re.split(r"[;(]", r["ten_khoa_hoc"]):
                    k2 = _sci2(part.strip())
                    for sid, code in sorted(std_theo_sci.get(k2, ())):
                        for kid in kn_theo_std.get(sid, ()):
                            if kid in g.nut: khop.setdefault(kid, ("scientific_name", f"moh:{code} {k2}"))
                if not khop:
                    g.nut[nid]["can_kiem"] = "dtl_khong_khop"; n_khong += 1; continue
                for kid, (bc, cc) in khop.items():
                    g.them_canh(nid, "CHUAN_HOA", kid, quyen="DTL", trang=r["trang_in"], nhan_goc="khong_ghi", chuong=f"{r['chuong_so']}. {_CH.get(r['chuong_so'], '')}", muc=r["stt"], cach_lay="trich_tay", lop="tac_gia", bang_chung=bc, can_cu=cc)
                    if (nid, "CHUAN_HOA", kid) in g.canh: g.canh[(nid, "CHUAN_HOA", kid)]["ma_nguon"] = "DTL"
                    if bc == "entry_name": n_ten += 1
                    else: n_sci += 1
                if len(khop) > 1: g.nut[nid]["can_kiem"] = "1"
            print(f"  Do Tat Loi khoi B: canh CHUAN_HOA muc -> khai niem: {n_ten} theo ten, {n_sci} theo ten khoa hoc (QD 3080); muc khong khop: {n_khong}")

        # --- KHOI C (21/09/2026 15:55, anh Van giao tro ly quyet: 'ra lo NORMALISED_TO'): trang web / muc DTL con khong khop ---------------
        # Truoc: 710 trang + 156 muc khong noi khai niem vi khai niem chi sinh tu NDTH / tu dien / Hong Nghia (khong sinh tu sach DTL hay web).
        # Nay: (1) cung chi + loai (ten khoa hoc) voi mot trang / muc DA noi -> noi cung khai niem (chi khi duy nhat; >1 -> can_kiem = 1);
        #      (2) muc DTL con lai co ten khoa hoc = mot chuyen khao cua sach -> SINH khai niem (can_kiem = dtl), ten = ten muc bo 'Cây ';
        #      (3) trang web con lai: cung ten khoa hoc voi (2) -> noi; khong thi co GBIF khop MUC LOAI -> sinh khai niem (can_kiem = tcdl);
        #      khong ten khoa hoc / GBIF chi toi chi -> giu tcdl_khong_khop (hang doi). Cach lay = suy_dien theo ten khoa hoc; anh duyet tren app.
        _qd = ap_quyet_da_chi(g)   # 21/09 17:30: tach trang/muc khac chi truoc khi khoi C xet ten khoa hoc
        if _qd: print(f"  phan quyet da_chi (vocab_decisions.csv): {dict(_qd)}")
        if f_web.exists() and f_mv2.exists():
            web_rows = {f"WEB_TCDL_{_slug_id(r['slug'])}": r for r in _docw("duoc_lieu.csv")}
            dtl_rows = {f"DTL_{int(r['stt']):03d}": r for r in csv.DictReader(f_mv2.open(encoding="utf-8-sig"))}
            def _k2_cua(nid):
                r = web_rows.get(nid) or dtl_rows.get(nid) or {}
                for part in re.split(r"[;(]", r.get("scientific_name") or r.get("ten_khoa_hoc") or ""):
                    k2 = _sci2(part.strip())
                    if k2: return k2
                return ""
            sci_kn = collections.defaultdict(set); kn_sci = collections.defaultdict(set)   # loai -> khai niem; khai niem -> cac loai da noi
            for (a, rel, b, *_), _c in list(g.canh.items()):
                if rel == "CHUAN_HOA" and _c.get("trang_thai_dong") != "deprecated" and (a in web_rows or a in dtl_rows) and b in g.nut and g.nut[b]["entity_type"] == "KHAI_NIEM_VI":
                    k2 = _k2_cua(a)
                    if k2: sci_kn[k2].add(b); kn_sci[b].add(k2)
            cam = getattr(g, "cam_cap", set())
            def _kn_sach(k2, nid=""):
                """khai niem duy nhat mang loai k2 VA chi mang mot loai (khai niem da 'nhiem' nhieu loai - lon/de/me/chia voi - khong nhan them, tranh lan loi); khong noi lai cap da tach (da_chi)."""
                kids = sci_kn.get(k2, set())
                if len(kids) == 1 and kn_sci[next(iter(kids))] == {k2} and (nid, next(iter(kids))) not in cam: return next(iter(kids))
                return ""
            def _kid_moi(ten, k2, nid=""):
                """id khai niem moi; ten khong dau (trang web ghi 'Me', 'Vai') co the trung id cua khai niem co dau ('mè', 'vải'), hay trung ten khai niem
                vua tach khoi (da_chi: 'Chìa vôi' Ipomoea ≠ 'chìa vôi' Cissus) -> them loai vao id."""
                kid = ten_kn.get(ten) or ma_nhom("KV", ten, vc)
                if kid in g.nut and (g.nut[kid]["node_name"].strip().lower() != ten or (nid, kid) in cam): kid = f"KV_{ma(ten)}_{ma(k2)}"
                return kid
            ten_kn = {n["node_name"].strip().lower(): nid for nid, n in g.nut.items() if n["entity_type"] == "KHAI_NIEM_VI"}
            def _noi(nid, kid, can_cu):
                r = web_rows.get(nid)
                if r: g.them_canh(nid, "CHUAN_HOA", kid, quyen="TCDL", trang=r["post_id"], nhan_goc="khong_ghi", chuong="Tra cứu dược liệu", muc=r["slug"], cach_lay="suy_dien", lop="trang_web", bang_chung="scientific_name", can_cu=can_cu); g.canh[(nid, "CHUAN_HOA", kid)]["ma_nguon"] = TCDL
                else:
                    r = dtl_rows[nid]; g.them_canh(nid, "CHUAN_HOA", kid, quyen="DTL", trang=r["trang_in"], nhan_goc="khong_ghi", chuong=f"{r['chuong_so']}. {_CH.get(r['chuong_so'], '')}", muc=r["stt"], cach_lay="suy_dien", lop="tac_gia", bang_chung="scientific_name", can_cu=can_cu); g.canh[(nid, "CHUAN_HOA", kid)]["ma_nguon"] = "DTL"
                g.nut[nid]["can_kiem"] = ""
            cho = [nid for nid in list(dtl_rows) + list(web_rows) if nid in g.nut and g.nut[nid].get("can_kiem") in ("dtl_khong_khop", "tcdl_khong_khop")]
            n1 = n2 = n3 = n4 = n_da = 0
            for nid in cho:   # (1)
                k2 = _k2_cua(nid); kid = _kn_sach(k2, nid) if k2 else ""
                if kid: _noi(nid, kid, f"{k2} = cùng tên khoa học với trang/mục đã nối"); n1 += 1
                elif k2 and len(sci_kn.get(k2, ())) > 1: g.nut[nid]["can_kiem"] = "1"; n_da += 1
            vc = va_cham(list(ten_kn) + [re.sub(r"^cây\s+", "", r["ten_vi"].strip(), flags=re.I) for r in dtl_rows.values()] + [r["name"].strip() for r in web_rows.values()])
            for nid in cho:   # (2) muc DTL -> khai niem moi
                if nid not in dtl_rows or g.nut[nid].get("can_kiem") != "dtl_khong_khop": continue
                k2 = _k2_cua(nid)
                if not k2: continue
                ten = re.sub(r"^cây\s+", "", re.sub(r"\s*\([^)]*\)", "", dtl_rows[nid]["ten_vi"]).strip(), flags=re.I).strip().lower()
                kid = _kid_moi(ten, k2, nid)
                if kid not in g.nut: g.them_nut(kid, ten, "KHAI_NIEM_VI"); g.nut[kid]["can_kiem"] = "dtl"; ten_kn[ten] = kid; n2 += 1
                sci_kn[k2].add(kid); kn_sci[kid].add(k2); _noi(nid, kid, f"{k2} = mục Đỗ Tất Lợi {dtl_rows[nid]['stt']}")
            for nid in cho:   # (3) trang web -> noi khai niem DTL moi, hoac sinh khai niem neu GBIF khop muc loai
                if nid not in web_rows or g.nut[nid].get("can_kiem") != "tcdl_khong_khop": continue
                k2 = _k2_cua(nid); kid = _kn_sach(k2, nid) if k2 else ""
                if kid: _noi(nid, kid, f"{k2} = cùng tên khoa học với mục Đỗ Tất Lợi"); n3 += 1; continue
                if k2 and len(sci_kn.get(k2, ())) > 1: g.nut[nid]["can_kiem"] = "1"; n_da += 1; continue
                if not k2 or not g.nut[nid].get("gbif_khoa") or g.nut[nid].get("gbif_khop") == "GENUS": continue
                ten = re.sub("[\u200b\ufeff]", "", web_rows[nid]["name"]).strip().lower()
                kid = _kid_moi(ten, k2, nid)
                if kid not in g.nut: g.them_nut(kid, ten, "KHAI_NIEM_VI"); g.nut[kid]["can_kiem"] = "tcdl"; ten_kn[ten] = kid; n4 += 1
                sci_kn[k2].add(kid); kn_sci[kid].add(k2); _noi(nid, kid, f"{k2} = GBIF {g.nut[nid]['gbif_khoa']} ({g.nut[nid].get('gbif_ten', '')})")
            con = sum(1 for nid in cho if g.nut[nid].get("can_kiem") in ("dtl_khong_khop", "tcdl_khong_khop"))
            print(f"  khoi C (ten khoa hoc): {n1} noi vao khai niem da co; {n2} khai niem moi tu muc DTL; {n3} trang web noi vao khai niem DTL moi; {n4} khai niem moi tu trang web (GBIF muc loai); {n_da} da nghia (can_kiem = 1); con khong khop: {con}")

    # --- TINH / VI / DOC / CONG DUNG tu quyen ban thao 499 vi cua NDTH (in 17-49; doc anh 15/09/2026) ---
    # Gan len VI_THUOC (TMHerb, ten nhu sach viet) qua so muc bang_vi_so ma tu vung da khop - KHONG gan len khai niem,
    # vi muc tu dien mo ta mot vi thuoc cu the (bo phan + cach che: 'Ba ruou' khac 'ruou', 'xuong hum' khac 'thit hum'),
    # cung tang voi TMHerb; gan len khai niem se lan sang bo phan khac. Sach noi, khong suy.
    f_bv = GOC / "data" / "sources" / "books" / "ndth" / "glossary.csv"
    if f_bv.exists():
        bv = {r["so"]: r for r in csv.DictReader(f_bv.open(encoding="utf-8-sig")) if r.get("cong_dung") or r.get("tinh")}
        so_td = 0; muc_td = set()
        for nid, nut in list(g.nut.items()):
            if nut["entity_type"] != "VI_THUOC" or not nut.get("bang_vi_so"):
                continue
            r = bv.get(nut["bang_vi_so"])
            if not r:
                continue
            nut.update({"tinh_td": r["tinh"], "vi_td": r["vi"], "khi_td": r["khi"], "doc_td": r["doc"],
                        "cong_dung_td": r["cong_dung"], "bao_che_td": r["bao_che"], "trang_td": r["trang_in"]})
            so_td += 1; muc_td.add(r["so"])
        print(f"  quyen 499 vi: {so_td} VI_THUOC (TMHerb) mang tinh/vi/doc/cong dung cua {len(muc_td)} muc tu dien (data/sources/books/ndth/glossary.csv)")
    if so_vi or so_benh:
        print(f"  tu vung: {so_vi} VI_THUOC va {so_benh} BENH gan khai niem (data/vocab/)")
        bc = collections.Counter(e["bang_chung"] for e in g.canh.values() if e["predicate"] == "CHUAN_HOA")
        print(f"  CHUAN_HOA bang_chung: {dict(bc)}")

    # --- THAY THE (schema v4, 15/09/2026): vi Nam dung thay vi Bac, sach tu neu -----
    # data/sources/books/hnghia/substitutions.csv: moi dong = (khai niem Nam) -THAY_THE-> (khai niem Bac), ma_nguon HNGTYT_TT501, lop theo
    # ai noi (chu thich 2007 = bien_tap_2007; cau phu = tac_gia), can_cu = cho neu, ly_do = nguyen van tom tat.
    # Khai niem chua co trong NDTH (ho lo ba, day, dua, lau lo) duoc tao voi can_kiem = "hnghia".
    f_tt = GOC / "data" / "sources" / "books" / "hnghia" / "substitutions.csv"
    if f_tt.exists():
        ten_kn = {n["node_name"].strip().lower(): nid for nid, n in g.nut.items() if n["entity_type"] == "KHAI_NIEM_VI"}
        tt_rows = list(csv.DictReader(f_tt.open(encoding="utf-8-sig")))
        vc = va_cham(list(ten_kn) + [r["ten_nam"] for r in tt_rows] + [r["ten_bac"] for r in tt_rows])
        so_tt = 0
        for r in tt_rows:
            ids = []
            for ten in (r["ten_nam"], r["ten_bac"]):
                kid = ten_kn.get(ten.strip().lower()) or ma_nhom("KV", ten, vc)
                if kid not in g.nut:
                    g.them_nut(kid, ten, "KHAI_NIEM_VI"); g.nut[kid]["can_kiem"] = "hnghia"; ten_kn[ten.strip().lower()] = kid
                ids.append(kid)
            g.them_canh(ids[0], "THAY_THE", ids[1], quyen="HN", trang=r["trang_in"], nhan_goc="khong_ghi", chuong="Nam dược quốc ngữ phú", muc=r["cap_id"],   # 18/09: muc = cap trong substitutions.csv
                        cach_lay="trich_tay", lop=r["lop"], can_cu=f"{r['ma_nguon']}:{r['can_cu']}:{r['cap_id']}", ly_do=r["ly_do"],
                        duong_dung="", vai_tro="")
            g.canh[(ids[0], "THAY_THE", ids[1])]["ma_nguon"] = r["ma_nguon"]
            so_tt += 1
        print(f"  thay the: {so_tt} canh THAY_THE (data/sources/books/hnghia/substitutions.csv, HNGTYT_TT501)")


    # --- TU DIEN 499 VI + MUC XXIII THANH NUT (15/09/2026 toi, anh: 'nap 364 muc tu dien thanh nut luon') ---
    # Moi muc tu dien = mot nut VI_THUOC (TMHerb) rieng, id BV_<so> / BV_TD_<so>, node_name = dau muc Han-Viet, ten_vi = ten Nom,
    # loai_tv = tu_dien_499 | thap_di, nguon_ly_luan (textual_layer) = ban_thao_499 | thap_di_doi_sau, mang tinh/vi/doc/cong dung.
    # Nut nay -CHUAN_HOA-> khai niem (bang_chung = dictionary_499, can_cu = bang_vi:<so>:ten_nom); khai niem chua co thi tao
    # (can_kiem = "bang_vi"). Ten trong bai thuoc da khop muc (bang_vi_so) van giu canh CHUAN_HOA rieng cua no -> hai duong toi
    # cung khai niem, khong noi VI_THUOC voi VI_THUOC. Goc/bo phan lay tu vocab_herbs.nap_bang_vi() (cung heuristic).
    f_bv = GOC / "data" / "sources" / "books" / "ndth" / "glossary.csv"; f_td = GOC / "data" / "sources" / "books" / "ndth" / "glossary_addenda.csv"
    if f_bv.exists():
        import importlib
        tvv = importlib.import_module("vocab_herbs")
        bang, _khoa = tvv.nap_bang_vi()
        td = list(csv.DictReader(f_td.open(encoding="utf-8-sig"))) if f_td.exists() else []
        for r in td:
            tn = re.sub(r"\s*\[[^\]]*\]\s*", " ", r["ten_nom"]); tn = re.sub(r"\([^)]*\)", "", tn)
            phan = [x.strip(" .") for x in re.split(r"[,;]", tn) if x.strip(" .")]
            r["_goc"] = tvv.tach(phan[0])["goc"] if phan else tvv.kd(r["dau_muc"]); r["_bo_phan"] = tvv.tach(phan[0])["bo_phan"] if phan else ""
        ten_kn = {n["node_name"].strip().lower(): nid for nid, n in g.nut.items() if n["entity_type"] == "KHAI_NIEM_VI"}
        vc = va_cham(list(ten_kn) + [m["_goc"] for m in bang] + [r["_goc"] for r in td])
        so_nut = so_kn_moi = 0
        for lop, rows in (("tu_dien_499", bang), ("thap_di", td)):
            for m in rows:
                if not m["_goc"]:
                    continue
                nid = f"BV_{int(m['so']):03d}" if lop == "tu_dien_499" else f"BV_TD_{int(m['so']):03d}"
                g.them_nut(nid, m["dau_muc"], "VI_THUOC")
                nut = g.nut[nid]
                nut.update({"ten_vi": m["ten_nom"] or m["dau_muc"], "loai_tv": lop, "bang_vi_so": m["so"] if lop == "tu_dien_499" else "",
                            "nguon_ly_luan": "ban_thao_499" if lop == "tu_dien_499" else "thap_di_doi_sau",
                            "ten_chuan": m["_goc"], "bo_phan": m["_bo_phan"], "trang_td": m["trang_in"]})
                if lop == "tu_dien_499":
                    nut.update({"tinh_td": m.get("tinh", ""), "vi_td": m.get("vi", ""), "khi_td": m.get("khi", ""), "doc_td": m.get("doc", ""),
                                "cong_dung_td": m.get("cong_dung", ""), "bao_che_td": m.get("bao_che", "")})
                kid = ten_kn.get(m["_goc"].strip().lower()) or ma_nhom("KV", m["_goc"], vc)
                if kid not in g.nut:
                    g.them_nut(kid, m["_goc"], "KHAI_NIEM_VI"); g.nut[kid]["can_kiem"] = "bang_vi"; ten_kn[m["_goc"].strip().lower()] = kid; so_kn_moi += 1
                chuong = m.get("loai", "") if lop == "tu_dien_499" else "XXIII - Những vị thuốc lọm lặt thêm (Bản thảo thập di)"
                g.them_canh(nid, "CHUAN_HOA", kid, quyen="BT", trang=str(m["trang_in"]), nhan_goc="khong_ghi", chuong=chuong,
                            muc=str(m["so"]), cach_lay="suy_dien", bang_chung="dictionary_499",
                            can_cu=f"bang_vi:{m['so']}:ten_nom" if lop == "tu_dien_499" else f"thap_di:{m['so']}:ten_nom",
                            lop="tac_gia" if lop == "tu_dien_499" else "doi_sau")
                so_nut += 1
        print(f"  tu dien thanh nut: {so_nut} VI_THUOC (BV_*: {len(bang)} muc 499 + {len(td)} muc XXIII), {so_kn_moi} KHAI_NIEM_VI moi (can_kiem = bang_vi)")


    # --- 683 CAP HAN-VIET <-> NOM CUA HONG NGHIA THANH NUT (15/09/2026 toi, anh: 'nap 374 cap moi Hong Nghia luon') ---
    # Cung cach voi tu dien NDTH: moi cap (Nam duoc quoc ngu phu, HNGTYT_TT501) = mot nut VI_THUOC/TMHerb `HN_Cnnnn`,
    # node_name = ten Han-Viet, ten_vi = ten Nom, loai_tv = hnghia_phu, nguon_ly_luan = ban_1717, ma_nguon HNGTYT_TT501;
    # -CHUAN_HOA-> khai niem ma vocab_match.csv de xuat (bang_chung = author_asserted: chinh tac gia noi hai ten la mot),
    # can_cu = HNGTYT_TT501:<cap_id>:<ket_luan>. Khai niem chua co (374 cap 'moi') thi tao, can_kiem = "hnghia";
    # 19 cap mau_thuan (HV va Nom tro hai khai niem NDTH khac nhau) van noi toi khai niem de xuat, nut mang can_kiem = hnghia_mau_thuan.
    f_kh = GOC / "data" / "sources" / "books" / "hnghia" / "vocab_match.csv"; f_ct = GOC / "data" / "sources" / "books" / "hnghia" / "name_pairs.csv"
    if f_kh.exists():
        cd_ct = {r["cap_id"]: r for r in csv.DictReader(f_ct.open(encoding="utf-8-sig"))} if f_ct.exists() else {}
        ten_kn = {n["node_name"].strip().lower(): nid for nid, n in g.nut.items() if n["entity_type"] == "KHAI_NIEM_VI"}
        so_hn = so_kn_hn = 0; kl_dem = collections.Counter()
        for r in csv.DictReader(f_kh.open(encoding="utf-8-sig")):
            kid = r["khai_niem_de_xuat"]
            if not kid:
                continue
            nid = "HN_" + r["cap_id"].split("_", 1)[1]           # HN_C0001
            ct = cd_ct.get(r["cap_id"], {})
            g.them_nut(nid, r["han_viet"], "VI_THUOC")
            g.nut[nid].update({"ten_vi": r["nom"] or r["han_viet"], "loai_tv": "hnghia_phu", "nguon_ly_luan": "ban_1717",
                               "ten_chuan": r["goc_nom"], "bo_phan": r["bo_phan_nom"] if r["bo_phan_nom"] not in _DANG else "", "dang_dung": r["bo_phan_nom"] if r["bo_phan_nom"] in _DANG else "", "trang_td": r["trang_in"],   # 21/09: 'nước / bột / sữa / dầu' la DANG, khong phai bo phan
                               "cong_dung_td": ct.get("cong_dung", ""), "can_kiem": "hnghia_mau_thuan" if r["ket_luan"] == "mau_thuan" else ""})
            if kid not in g.nut:
                g.them_nut(kid, r["goc_nom"] or r["nom"], "KHAI_NIEM_VI"); g.nut[kid]["can_kiem"] = "hnghia"; so_kn_hn += 1
            g.them_canh(nid, "CHUAN_HOA", kid, quyen="HN", trang=str(r["trang_in"]), nhan_goc="khong_ghi", chuong="Nam dược quốc ngữ phú",
                        muc=str(ct.get("doan_so", "")), thu_tu=str(ct.get("cau_so", "")), cach_lay="trich_tay", bang_chung="author_asserted",
                        can_cu=f"{r['ma_nguon']}:{r['cap_id']}:{r['ket_luan']}", lop="tac_gia")
            g.canh[(nid, "CHUAN_HOA", kid)]["ma_nguon"] = r["ma_nguon"]
            so_hn += 1; kl_dem[r["ket_luan"]] += 1
        print(f"  Hong Nghia cap ten thanh nut: {so_hn} VI_THUOC (HN_C*: {dict(kl_dem)}), {so_kn_hn} KHAI_NIEM_VI moi (can_kiem = hnghia)")

    # 01/10/2026 (bug 5): muc DTL co cau quy kinh / chu tri chi cua mot bo phan -> co 'bo_phan' (bo phan ghi o reason cua tung canh); khong de len co khac (dtl_khong_khop...)
    for nid_, bps_ in locals().get("bp_dtl", {}).items():
        if nid_ in g.nut and not g.nut[nid_].get("can_kiem"): g.nut[nid_]["can_kiem"] = "bo_phan"
    # 03/12/2026 (P24 §0W.5 item 5, CPU part): page-anchored toxicity flag on TMHerb. Only rows whose toxicity text comes from a printed
    # glossary / monograph page (trang_td filled) get a flag; web pages (no page) stay empty. Closed cue list, see co_doc_tu().
    n_co_doc = Counter()
    for n_ in g.nut.values():
        if n_["entity_type"] == "VI_THUOC" and n_.get("doc_td") and n_.get("trang_td"):
            n_["co_doc"] = co_doc_tu(n_["doc_td"]); n_co_doc[n_["co_doc"] or "?"] += 1
    print(f"  co_doc (toxicity_flag, page-anchored): {dict(n_co_doc)}")
    # 03/12/2026 (P24 §0W.5 item 12): tags. thu_y = veterinary section E of Hoat Nhan Toat Yeu (chapter ve_khac 'E - Thu y'), propagated to the
    # chapter's indications (THUOC_BENH) and their formulas (DIEU_TRI_BANG); ngoac_vuong = a square-bracket insertion in the printed name / title
    # (NDTH / HNTY entries; editorial marker nodes and Do Tat Loi monographs excluded, their brackets are not a translator gloss).
    _ty = {k for k, n_ in g.nut.items() if n_["entity_type"] == "BENH" and str(n_.get("ve_khac", "")).startswith("E - Thú y")}
    _ty_c = {k[0] for k in g.canh if k[1] == "THUOC_BENH" and k[2] in _ty}
    _ty_p = {k[2] for k in g.canh if k[1] == "DIEU_TRI_BANG" and k[0] in _ty_c}
    n_tag = Counter()
    for k, n_ in g.nut.items():
        tags = []
        if k in _ty or k in _ty_c or k in _ty_p: tags.append("thu_y")
        if (("[" in (n_.get("ten_vi") or "")) or ("[" in (n_.get("tieu_de") or ""))) and n_["entity_type"] != "CHU_THICH_BIEN_TAP" and not k.startswith("DTL_"):
            tags.append("ngoac_vuong")
        if tags:
            n_["nhan_gan"] = ";".join(tags); n_tag.update(f"{t}:{n_['entity_type']}" for t in tags)
    print(f"  nhan_gan (tags): {dict(n_tag)}")
    # 03/12/2026 (P24 §0W.5 item 5): preparation steps of toxic herbs (NDTH page records). Toxic = closed list TOXIC_HERBS (frozen in the 26/10
    # slot-safety pilot) or the herb node carries the page-anchored co_doc = 1. One row per (step, toxic herb named in doi_tuong).
    buoc_che_doc = []; _dem_bcd = Counter()
    for r in buoc_che_tho:
        for ten in r["doi_tuong"]:
            vid_ = f"VI_{ma(ten)}"
            if not (la_vi_doc(ten) or g.nut.get(vid_, {}).get("co_doc") == "1"): continue
            goc = f"BCD_{r['phuong']}_{r['tt']}_{ma(ten)}"; _dem_bcd[goc] += 1
            buoc_che_doc.append({"ma": goc if _dem_bcd[goc] == 1 else f"{goc}_{_dem_bcd[goc]}", "phuong": r["phuong"], "vi": vid_ if vid_ in g.nut else "", "ten_vi": ten,
                                 **{c: r[c] for c in ("tt", "dong_tac", "chi_tiet", "tac_nhan", "ma_nguon", "quyen", "chuong", "muc", "thu_tu", "trang")}})
    print(f"  buoc_che_vi_doc: {len(buoc_che_doc)} buoc / {len({r['phuong'] for r in buoc_che_doc})} bai / {len({r['ten_vi'] for r in buoc_che_doc})} ten vi (tu {len(buoc_che_tho)} buoc bao che co doi_tuong)")
    # --- ghi ra -------------------------------------------------------------
    RA.mkdir(parents=True, exist_ok=True)
    COT_N = ["node_id", "node_name", "entity_type", "ten_khoa_hoc", "ho_thuc_vat",
             "muc_khop", "vi_tri_bang_tra", "ten_vi", "can_kiem",
             "tieu_de", "doi_tuong", "ket_qua_hua", "benh_id", "ve_khac", "ten_chuan", "nhom_tc",
             "tang", "co_che", "nguyen_nhan", "tien_luong", "trang_ly_luan", "bo_phan_in",
             "bo_phan", "dang_dung", "bao_che", "trang_thai", "bang_vi_so", "loai_tv",
             "loai_ly_luan", "thuc_the", "nguon_ly_luan", "tang_phu", "duong_di", "thi_dong", "so_sinh", "kieng_an",   # v4 pha C
             "tinh_td", "vi_td", "khi_td", "doc_td", "cong_dung_td", "bao_che_td", "trang_td",   # v4 quyen 499 vi NDTH (15/09)
             "gbif_khoa", "gbif_ten", "gbif_khop",   # v11 20:20: GBIF cho trang web (load_web_gbif.py)
             "tac_pham_goc",
             "loi_dan", "co_doc", "lieu_g_min", "lieu_g_max", "lieu_can_xem", "nhan_gan"]   # 09/12/2026 (Lop 4): lieu ngay ra gam (herb_dose.py)   # 03/12/2026 (P24): advice clauses of a title, page-anchored toxicity flag, tags   # 17/09/2026 20:40: tac pham goc cua bai (web origin_work) - truoc day gan vao nut nhung KHONG co trong COT_N nen bi DictWriter bo (108/108 trong)
    COT_E = ["source", "predicate", "target", "ma_nguon", "quyen", "chuong", "muc",
             "thu_tu", "trang",
             "cach_lay", "nhan_goc", "ma_tham_dinh", "duong_dung",
             "vai_tro", "vai_tro_ghi", "nguoi_lam", "nguoi_nhan", "ngoi_ghi", "lop",
             "can_cu", "ly_do", "bang_chung", "dieu_kien", "toa_do", "giai_duoc",
             "luong", "luong_so_min", "luong_so_max", "luong_don_vi", "luong_chung", "luong_gam_min", "luong_gam_max"]   # v11 20:45: quy doi gam (parse_dose.GAM, 1 dong can = 3,75 g)

    # 16/09/2026 (luoc do vat ly chot cho dev, schema_physical.py): (a) 8 bang chi tiet truoc day KHONG co khoa dong -> cot `ma` dau bang,
    # sinh tat dinh tu toa do (bai / quyen+trang) + so thu tu trong cung toa do, nen them dong o trang khac khong doi id dong cu;
    # (b) bang noi bang TEN chuong (`benh`) -> them `benh_id` = khoa nut BENH giai theo (quyen, ten): ten chuong trung giua quyen nguoi lon
    # va quyen nhi (Cam mao QI / QIX) nen phai giai theo quyen; khong giai duoc (bia quyen) thi de trong.
    KHOA_TU_SINH = {"after_use.csv": ("AU", ("quyen", "trang")), "doses.csv": ("DOSE", ("phuong",)), "procedure_steps.csv": ("STEP", ("phuong",)),
                    "prevention.csv": ("PREV", ("quyen", "trang")), "diagnosis.csv": ("DIAG", ("quyen", "trang")), "plates.csv": ("PLATE", ("quyen", "trang")),
                    "treatment_principles.csv": ("TP", ("quyen", "trang")), "corroboration.csv": ("CORR", ("ma_benh", "ma_vi", "ma_nguon")),
                    "source_sections.csv": ("SEC", ("chu_the_id", "phan_muc"))}   # v12 20:40
    benh_theo_quyen: dict[tuple[str, str], str] = {}
    for nid, n in g.nut.items():
        if n["entity_type"] != "BENH": continue
        m = re.search(r"_Q([IVX]+)$", nid); q = m.group(1) if m else "HN"
        for ten_b in (n.get("node_name"), n.get("ten_vi"), n.get("ten_chuan")):
            if ten_b: benh_theo_quyen.setdefault((q, ten_b), nid)

    # 30/09/2026 (L6 mo rong cho bang chi tiet, P24 L2 + quyet dinh phep_tri cua actor:tav): so tung o cua bang chi tiet voi tep cua lan chay truoc.
    # O doi -> sua_boi = actor:assistant, sua_luc = hom nay + mot dong data/graph/log/loader_changes.csv / o; hang moi -> insert; hang mat ->
    # deprecate. Hang khong doi giu dau moi hon cua lan truoc.
    # 30/09/2026 11:20 (buoc 0 kiem trang P24): mo rong tu prohibitions.csv sang MOI bang chi tiet loader ghi (tru nodes/edges da co L6 rieng).
    # Khoa: `ma` (tu sinh qua KHOA_TU_SINH hoac co san); bang khong co `ma` dung khoa tu nhien trong KHOA_DIF (da kiem duy nhat 30/09).
    # Hang mang phan quyet NGUOI (sua_boi khac actor:assistant / nhap_boi, vd sources.csv doc tu curated): phan quyet moi -> giu nguoi lam actor;
    # phan quyet cu -> giu dau nguoi tren hang, o doi ghi actor:assistant (cung quy tac voi nodes/edges).
    KHOA_DIF = {"cross_references.csv": ("source", "target", "trang_source"), "pages.csv": ("quyen", "trang_pdf"), "volumes.csv": ("quyen",),
                "sources.csv": ("ma_nguon",), "verification.csv": ("ma_tham_dinh",)}
    def _dif_chi_tiet(ten, cot, hang):
        import datetime as _d, subprocess as _p
        from schema_names import BANG_CHI_TIET as _BCT, cot_en as _ce
        f = RA / ten
        if not f.exists(): return
        khoa = KHOA_DIF.get(ten, ("ma",))
        _k = lambda r: "|".join(str(r.get(c) or "") for c in khoa)
        with f.open(encoding="utf-8-sig") as fh: cu = {_k(r): r for r in csv.DictReader(fh)}
        try: cm = _p.run(["git", "rev-parse", "--short", "HEAD"], capture_output=True, text=True, cwd=GOC).stdout.strip()
        except Exception: cm = ""
        at = _d.datetime.now().astimezone().replace(microsecond=0).isoformat(); hom = _d.date.today().isoformat(); via = f"load_graph.py @ {cm}"
        bang = _BCT.get(ten[:-4], ten); dv = set(DAU_VET) - {"trang_thai_dong"}; nk = []
        def _l(rid, act, fld="", old="", new="", note="loader re-derivation", ai="actor:assistant", luc=None):
            nk.append({"table_name": bang, "row_id": rid, "action": act, "field": fld, "old_value": old, "new_value": new, "actor_id": ai, "at": luc or at, "via": via, "note": note})
        moi = set()
        for r in hang:
            m_ = _k(r); moi.add(m_); p_ = cu.get(m_)
            if p_ is None:
                if cu: _l(m_, "insert", note="new row derived by the loader (loader re-derivation)")
                continue
            doi = [c for c in cot if c not in dv and c in p_ and ("" if r.get(c) is None else str(r.get(c))) != (p_.get(c) or "")]
            if not doi:
                if (p_.get("sua_luc") or "") > (r.get("sua_luc") or "") and p_.get("sua_boi"): r["sua_boi"] = p_["sua_boi"]; r["sua_luc"] = p_["sua_luc"]
                continue
            nguoi = r.get("sua_boi") not in ("actor:assistant", "", None) and r.get("sua_boi") != r.get("nhap_boi")
            quyet_moi = nguoi and (r.get("sua_boi"), r.get("sua_luc")) != (p_.get("sua_boi"), p_.get("sua_luc"))
            if quyet_moi: ai, luc, note = r["sua_boi"], r["sua_luc"], "accepted human decision applied by the loader"
            else:
                ai, luc, note = "actor:assistant", at, "loader re-derivation"
                if not nguoi: r["sua_boi"] = "actor:assistant"; r["sua_luc"] = hom
            for c in doi:
                act = "deprecate" if c == "trang_thai_dong" and str(r.get(c) or "") == "deprecated" else "update"
                _l(m_, act, _ce([c])[0], p_.get(c) or "", "" if r.get(c) is None else str(r.get(c)), note, ai, luc)
        for m_, p_ in cu.items():   # 07/10/2026 (audit F1): soft delete - keep the row as deprecated (log carries the old value); already deprecated -> unchanged, no log
            if m_ in moi: continue
            r_ = dict(p_); hang.append(r_)
            old = p_.get("trang_thai_dong") or "active"
            if old == "deprecated": continue
            r_["trang_thai_dong"] = "deprecated"
            if not (p_.get("sua_boi") not in ("actor:assistant", "", None) and p_.get("sua_boi") != p_.get("nhap_boi")): r_["sua_boi"] = "actor:assistant"; r_["sua_luc"] = hom
            _l(m_, "deprecate", "record_status", old, "deprecated", note="other: row no longer derived by the loader (loader re-derivation); kept as deprecated (soft delete)")
        if nk:
            fn = RA / "log" / "loader_changes.csv"; fn.parent.mkdir(parents=True, exist_ok=True); new_ = not fn.exists()
            with fn.open("a", newline="", encoding="utf-8-sig" if new_ else "utf-8") as fh:
                w = csv.DictWriter(fh, fieldnames=["table_name", "row_id", "action", "field", "old_value", "new_value", "actor_id", "at", "via", "note"], lineterminator="\n")
                if new_: w.writeheader()
                w.writerows(nk)
        print(f"  {ten}: so voi lan chay truoc -> {len(nk)} dong nhat ky moi")
    def ghi(ten: str, cot: list[str], hang) -> None:
        # 15/09/2026: moi bang chi tiet cung mang 4 cot dau vet (ngay_dong / DAU_VET dinh nghia o khoi DAU VET NHAP, truoc lan goi dau)
        hang = list(hang)
        if ten in KHOA_TU_SINH and hang and isinstance(hang[0], dict):
            tien_to, khoa = KHOA_TU_SINH[ten]; dem: Counter = Counter()
            for r in hang:
                goc = "_".join(str(r.get(k, "")).replace(" ", "") for k in khoa); dem[goc] += 1
                r["ma"] = f"{tien_to}_{goc}_{dem[goc]:02d}" if khoa != ("phuong",) else f"{r['phuong']}_{tien_to}{dem[goc]:02d}"
            cot = ["ma"] + [c for c in cot if c != "ma"]
        if "benh" in cot and hang and isinstance(hang[0], dict):
            for r in hang:
                r["benh_id"] = benh_theo_quyen.get((r.get("quyen", ""), r.get("benh", "")), "") if r.get("benh") else ""
            cot = list(cot); cot.insert(cot.index("benh") + 1, "benh_id")
        if ten not in ("nodes.csv", "edges.csv"):   # v9 16/09: MOI bang (ke ca volumes/pages/sources, ke ca bang rong) mang 7 cot dau vet
            cot = list(cot) + [c for c in DAU_VET if c not in cot]
            for r in hang:
                r.setdefault("nhap_luc", ngay_dong(r.get("ma_nguon"), r.get("quyen"), r.get("trang") or r.get("trang_in") or r.get("trang_source")) or NGAY_CURATED)
                dau_vet_mac_dinh(r)
        if ten not in ("nodes.csv", "edges.csv"): _dif_chi_tiet(ten, cot, hang)   # 30/09/2026: MOI bang chi tiet cung khong doi im lang (buoc 0, 11:20)
        with (RA / ten).open("w", newline="", encoding="utf-8-sig") as fh:
            w = csv.DictWriter(fh, fieldnames=cot, extrasaction="ignore")
            w.writeheader()
            w.writerows(hang)

    for r in cam_ky_muc_cho:
        if r["vi"] and r["vi"] not in g.nut:
            r["vi"] = ""          # ten chua tung la vi cua bai nao: khong bia nut
        cam_ky.append(r)

    # CANH BAC - "TRANG SAU BAC" (12/09/2026). Hai nguon:
    # (1) SUY DIEN tu bang cam ky + chuong: loi cam cap muc co dieu_kien co_thai
    #     (danh sach ky thai in 237-238) vs bai DUNG vi ay o giai doan co_thai
    #     (chuong Duong thai / Dong thai, hoac tieu de noi 'luc co thai'), tru
    #     bai day thai chet / sot nhau. Cung mot ham `giai_doan_bai` voi
    #     check_pregnancy_prohibitions.py; bo kiem luoc do doi chieu lai.
    # (2) TRICH TAY tu data/sources/books/ndth/contradictions.json: nhung cap doc duoc khi doc sach
    #     (long ga 309/324; chan trang 246 bac chinh bai no chu).
    # source = cho noi NGUOC, target = nut giu loi cam. Khong sinh nut moi.
    ck_theo_vi = {}
    for r in cam_ky:
        if r["pham_vi"] == "muc" and r["vi"] and "co_thai" in r["dieu_kien"].split(";"):
            ck_theo_vi.setdefault(r["vi"], r)
    ten_muc = {nid: n["ten_vi"] for nid, n in g.nut.items() if n["entity_type"] == "CHUNG"}
    so_bac_suy = 0
    for k_, e in list(g.canh.items()):
        s_, p_, t_ = k_[0], k_[1], k_[2]
        if p_ != "GOM" or t_ not in ck_theo_vi:
            continue
        cid_ = next((c for c in ten_muc if s_.startswith(c + "_")), "")
        if giai_doan_bai(e["chuong"], ten_muc.get(cid_, "")) != "co_thai":
            continue
        r = ck_theo_vi[t_]
        g.them_canh(s_, "BAC", r["muc_id"], quyen=e["quyen"], trang=e["trang"],
                    nhan_goc="khong_ghi", chuong=e["chuong"], muc=e["muc"], thu_tu=e["thu_tu"],
                    cach_lay="suy_dien", can_cu=r["ma"],
                    ly_do=f"bài ở giai đoạn có thai dùng {r['ten_vi']} đang trong danh sách kỵ thai (in {r['trang']})")
        so_bac_suy += 1
    tep_mt = CURATED / "contradictions.json"
    so_bac_tay = 0
    if tep_mt.exists():
        for r in json.loads(tep_mt.read_text(encoding="utf-8-sig")).get("mau_thuan", []):
            if r["source"] not in g.nut or r["target"] not in g.nut:
                print(f"  ! mau_thuan: {r['source']} -> {r['target']}: nut khong co, bo qua")
                continue
            g.them_canh(r["source"], "BAC", r["target"], quyen=g.nut[r["target"]].get("quyen", "") or "",
                        trang=str(r["trang_source"]), nhan_goc="khong_ghi",
                        lop=r.get("lop", "tac_gia"), cach_lay="trich_tay",
                        can_cu=r["can_cu"], ly_do=r["ly_do"])
            so_bac_tay += 1
    print(f"  BAC {so_bac_suy} canh suy dien (ky thai) + {so_bac_tay} canh trich tay (contradictions.json)")

    # THAM CHIEU NOI BO (12/09/2026): data/curated/cross_references.json. Con tro
    # giai duoc -> canh THAM_CHIEU giai_duoc = 1 (trich_tay). Con tro KHONG giai
    # duoc trong ban 2007 (in 284 tro 'quyen VII muc 4 trang 257') -> canh toi
    # dich DU KIEN, giai_duoc = 0, cach_lay = suy_dien - de do thi noi ro "sach
    # tro sai, day la cho toi doan no muon tro" thay vi im. Con tro toi bai
    # NGOAI sach (Tu vat thang) khong co dich -> chi vao bang.
    tham_chieu = []
    tep_tc = CURATED / "cross_references.json"
    if tep_tc.exists():
        for r in json.loads(tep_tc.read_text(encoding="utf-8-sig")).get("tham_chieu", []):
            dich = r.get("target") or r.get("dich_du_kien") or ""
            if r["source"] not in g.nut:
                print(f"  ! tham_chieu: nguon {r['source']} khong co nut, bo qua")
                continue
            if dich and dich not in g.nut:
                print(f"  ! tham_chieu: dich {dich} khong co nut, bo qua canh")
                dich = ""
            if dich:
                g.them_canh(r["source"], "THAM_CHIEU", dich,
                            quyen=g.nut[r["source"]].get("quyen", "") or "",
                            trang=str(r["trang_source"]), nhan_goc="khong_ghi",
                            lop=r.get("lop", "tac_gia"),
                            cach_lay="trich_tay" if r.get("giai_duoc") else "suy_dien",
                            ly_do=r.get("ghi_chu", ""), toa_do=r["toa_do"],
                            giai_duoc="1" if r.get("giai_duoc") else "0")
            tham_chieu.append({
                "source": r["source"], "target": r.get("target", ""),
                "dich_du_kien": r.get("dich_du_kien", ""), "co_canh": "1" if dich else "0",
                "toa_do": r["toa_do"], "giai_duoc": "1" if r.get("giai_duoc") else "0",
                "lop": r.get("lop", "tac_gia"), "trang_source": r["trang_source"],
                "trang_target": r.get("trang_target", ""), "nguyen_van": r["nguyen_van"],
                "ghi_chu": r.get("ghi_chu", ""), "ma_nguon": MA_NGUON})
    print(f"  THAM_CHIEU {sum(1 for r in tham_chieu if r['co_canh'] == '1')} canh "
          f"({sum(1 for r in tham_chieu if r['giai_duoc'] == '1')} giai duoc) / "
          f"{len(tham_chieu)} con tro trong bang")

    for nid, vid, v, q_, ti_, benh_, so_ct_ in canh_ct_cho:
        if vid in g.nut:
            g.them_canh(nid, "CHU_THICH_CHO", vid, quyen=q_, trang=ti_,
                        nhan_goc="khong_ghi", lop="bien_tap_2007", chuong=benh_, muc=f"chú thích {so_ct_}")   # 18/09: chan trang nam trong chuong cua trang; muc = so chan trang
        else:
            print(f"  ! chan trang {nid}: vi {v!r} khong co nut VI_THUOC, khong sinh canh")

    if g.trung_ten:
        # ghi ra de nguoi doc quyet: loi go (gop la dung) hay hai vi khac nhau (phai tach id) - data/vocab/id_collisions.csv (15/09/2026)
        with (GOC / "data" / "vocab" / "id_collisions.csv").open("w", encoding="utf-8-sig", newline="") as fh:
            w = csv.writer(fh); w.writerow(["node_id", "entity_type", "cac_ten", "so_ten", "QUYET (loi_go | khac_vi)", "GHI_CHU"])
            for k, v in sorted(g.trung_ten.items()): w.writerow([k, g.nut[k]["entity_type"], " | ".join(sorted(v)), len(v), "", ""])
        print(f"  CANH BAO: {len(g.trung_ten)} id mang >=2 ten khac nhau (ma() bo dau lam trung) -> data/vocab/id_collisions.csv; vd " + "; ".join(f"{k}={sorted(v)}" for k, v in list(g.trung_ten.items())[:4]))

    # --- DAU VET NHAP (15/09/2026 toi, anh: "moi dataset nhap vao phai co datetime va nguoi nhap") ---
    # Moi nut / canh / dong bang chi tiet mang 4 cot: nhap_boi (entered_by), nhap_luc (entered_at), duyet_boi, duyet_luc.
    # nhap_boi = "assistant" (Claude Opus 5 doc anh, ghi ban ghi trang, chay script; chi dao: Thieu Anh Van) cho moi dong sinh tu ban ghi;
    # nhap_luc = NGAY GHI BAN GHI TRANG ma dong ay lay ra (mtime tep data/sources/books/ndth/trang, data/sources/books/hnghia/trang, data/sources/books/ndth/bang_vi_trang);
    # canh tu vung (CHUAN_HOA heuristic/dictionary tu ten trong bai) = ngay tep tu vung. duyet_* de trong toi khi phieu thay thuoc ve.
    # 21/09/2026 (ra soat Bai thuoc): vai tro `chua_xet` (9.666 canh GOM cua HN / HNTY / DTL / web - sach khong noi) -> suy theo quy tac cua NDTH:
    # dung moi (nuoc, ruou, giam...) -> do_dung, chat ket dinh (mat, ho, keo, sap) -> ket_dinh, bai mot vi -> tac_nhan, con lai -> hop_thanh; vai_tro_ghi giu 0 (khong phai sach noi)
    _gom = collections.defaultdict(list)
    for k_, e in g.canh.items():
        if k_[1] == "GOM": _gom[k_[0]].append(k_)
    _KD = {"mật", "mật ong", "hồ", "keo", "sáp", "sáp ong", "hồ nếp", "cháo"}; n_vt = collections.Counter()
    for pid, ks in _gom.items():
        for k_ in ks:
            e = g.canh[k_]
            if e.get("vai_tro") != "chua_xet": continue
            nut = g.nut.get(k_[2], {}); ten = (nut.get("ten_chuan") or nut.get("node_name") or "").lower().strip()
            if ten in _KD: vt = "ket_dinh"
            elif nut.get("loai_tv") == "dung_moi": vt = "do_dung"
            elif len(ks) == 1: vt = "tac_nhan"
            else: vt = "hop_thanh"
            e["vai_tro"] = vt; n_vt[vt] += 1
    print(f"  vai tro suy cho canh GOM chua_xet: {dict(n_vt)}")
    # 22/09/2026 06:15 (phieu do vai tro 100 bai: vai tro may dung 78 %; loi he thong = dung moi bi ghi tac_nhan trong bai nhieu vi, chat ket dinh ghi tac_nhan,
    # chat duy nhat cua bai ghi hop_thanh): quy tac chuan cho MOI canh GOM chua co vai tro sach noi (vai_tro_ghi = 0), tru quan/than/ta/su/nhien_lieu/thang
    # ('thang' = dung moi 'lam thang' cua NDTH, giu): dung moi -> do_dung; ket dinh -> ket_dinh; chat duy nhat (ngoai dung moi / ket dinh) -> tac_nhan; con lai -> hop_thanh.
    _KD2 = _KD | {"mật ong", "sữa", "váng sữa", "mỡ", "mỡ heo", "mỡ lợn", "mỡ sữa", "lòng trắng trứng gà", "lòng trắng trứng", "cơm", "cơm nguội", "cháo", "cháo nóng", "nước cháo", "thịt quả táo", "kẹo mạch nha", "mật mía", "hồ nếp", "giấm cơm"}
    _VL = {"giấy", "giấy ướt", "lụa", "túi lụa", "bông", "vải", "ống tre", "vòng tre", "bong bóng heo", "đất sét", "bánh chưng"}   # vat lieu thu thuat -> nhien_lieu
    def _dung_moi(nut, ten): return nut.get("loai_tv") == "dung_moi" or ten.startswith(("nước ", "rượu", "giấm", "dấm", "dầu ")) or ten in ("nước", "đồng tiện")
    n_vt2 = collections.Counter()
    for pid, ks in _gom.items():
        chat = [k_ for k_ in ks if g.canh[k_].get("trang_thai_dong") != "deprecated" and not _dung_moi(g.nut.get(k_[2], {}), (g.nut.get(k_[2], {}).get("ten_chuan") or g.nut.get(k_[2], {}).get("node_name") or "").lower().strip())
                and (g.nut.get(k_[2], {}).get("ten_chuan") or g.nut.get(k_[2], {}).get("node_name") or "").lower().strip() not in _KD2 | _VL]
        for k_ in ks:
            e = g.canh[k_]
            if e.get("vai_tro_ghi") == "1" or e.get("vai_tro") in ("quan", "than", "ta", "su", "nhien_lieu", "thang") or e.get("trang_thai_dong") == "deprecated": continue
            nut = g.nut.get(k_[2], {}); ten = (nut.get("ten_chuan") or nut.get("node_name") or "").lower().strip()
            if ten in _VL: vt = "nhien_lieu"
            elif _dung_moi(nut, ten): vt = "do_dung"
            elif ten in _KD2: vt = "ket_dinh" if chat else "tac_nhan"
            elif len(chat) == 1: vt = "tac_nhan"
            else: vt = "hop_thanh"
            if vt != e.get("vai_tro"): n_vt2[f"{e.get('vai_tro')}->{vt}"] += 1; e["vai_tro"] = vt
    print(f"  vai tro chuan lai theo quy tac 22/09 (canh khong phai sach noi): {dict(n_vt2)}")
    # 22/09/2026 06:25 (phieu do vai tro bai thuoc, viec (3)): phan quyet tren data/vocab/formula_role_review_<stamp>.csv (+ Revision accepted cua app,
    # table_name = ten tep, row_id = '<phuong>-><vi>', field = quyet | sua_thanh): quyet sai + sua_thanh = vai tro dung -> doi vai_tro (sua_boi = nguoi quyet;
    # baseline cua tro ly = actor:assistant), sua_thanh = 'bo' -> canh GOM deprecated (dong khong phai vi thuoc). vai_tro_ghi giu nguyen (khong phai sach noi).
    _frf = sorted((GOC / "data" / "vocab").glob("formula_role_review_*.csv"))
    if _frf:
        _fr = {r["row_id"]: r for r in csv.DictReader(_frf[-1].open(encoding="utf-8-sig"))}
        _fa = GOC / "data" / "app" / "export" / "app_Revision.csv"
        if _fa.exists():
            for r in sorted(csv.DictReader(_fa.open(encoding="utf-8-sig")), key=lambda r: r.get("proposed_at") or ""):
                if r.get("table_name") == _frf[-1].stem and r.get("field") in ("quyet", "sua_thanh") and (r.get("curation_status") or "accepted") == "accepted" and r["row_id"] in _fr:
                    _fr[r["row_id"]][r["field"]] = (r.get("new_value") or "").strip(); _fr[r["row_id"]]["quyet_boi"] = r.get("decided_by") or r.get("proposed_by") or "actor:app"; _fr[r["row_id"]]["quyet_luc"] = (r.get("decided_at") or r.get("proposed_at") or "")[:10]
        n_fr = collections.Counter()
        for rid, r in _fr.items():
            if r.get("quyet") != "sai" or not r.get("sua_thanh"): continue
            pid, _, vid = rid.partition("->"); k_ = (pid, "GOM", vid)
            if k_ not in g.canh: n_fr["thieu"] += 1; continue
            e = g.canh[k_]; by = r.get("quyet_boi") or "actor:assistant"; at = (r.get("quyet_luc") or "")[:10]
            if r["sua_thanh"] == "bo": e["trang_thai_dong"] = "deprecated"; n_fr["bo"] += 1
            else: e["vai_tro"] = r["sua_thanh"]; n_fr["doi"] += 1
            e["sua_boi"] = by; e["sua_luc"] = at
        print(f"  phieu vai tro bai thuoc ({_frf[-1].name}): {dict(n_fr)}")
    # 21/09/2026: phan quyet chuyen gia tren hang doi tu vung vi (app) - ap SAU moi canh CHUAN_HOA (sach, web, DTL), TRUOC dau vet mac dinh
    _q = ap_quyet_tu_vung_vi(g); _q2 = ap_quyet_da_chi(g, chi_dung=True)   # 21/09 17:30: khai niem 'dung' sinh sau khoi C (tu dien / Hong Nghia) cung duoc danh dau da xem
    if _q: print(f"  phan quyet tu vung vi (app): {dict(_q)}")
    # 21/09/2026: nhom trieu chung tu data/curated/symptom_group_review.csv (symptom_group_assign.py, theo yeu cau anh Van) -> khai niem + bien the
    # mang nhom do ghi sua_boi = quyet_boi, sua_luc = quyet_luc; 29/09/2026: ca 3.683 dong do tro ly soan (luat tu khoa / doc tung muc) -> quyet_boi = actor:assistant (truoc ghi nham actor:tav); phan quyet that cua anh Van di qua app (Revision) va ghi de cot nay
    _tc2kn = {k_[0]: k_[2] for k_ in g.canh if k_[1] == "CHUAN_HOA" and k_[2].startswith("KTC_")}
    _rv = GOC / "data" / "curated" / "symptom_group_review.csv"
    if _rv.exists():
        with _rv.open(encoding="utf-8-sig") as fh: _rvd = {r["khai_niem_id"]: r for r in csv.DictReader(fh) if r["nhom"] and r["nhom"] != "khac"}
        n_rv = 0
        for nid, nut in g.nut.items():
            kid = nid if nut["entity_type"] == "KHAI_NIEM_TC" else ""
            if nut["entity_type"] == "TRIEU_CHUNG":
                kid = _tc2kn.get(nid, "")
            r_ = _rvd.get(kid)
            if r_ and nut.get("nhom_tc") == r_["nhom"]: nut["sua_boi"] = r_["quyet_boi"]; nut["sua_luc"] = r_["quyet_luc"]; n_rv += 1
        print(f"  nhom trieu chung theo symptom_group_review: {n_rv} nut ghi sua_boi = quyet_boi")
    import datetime as _dt
    def _ngay(p): return _dt.date.fromtimestamp(p.stat().st_mtime).isoformat() if p.exists() else ""
    ACTOR = "actor:assistant"   # v9: Actor id (bang Actor); tro ly doc anh + chay loader duoi chi dao Thieu Anh Van
    def dau_vet_mac_dinh(r):
        """v9: nhap_boi/nhap_luc da co -> sua_* = nhap_* (chua sua), trang_thai_dong = active."""
        r.setdefault("nhap_boi", ACTOR); r["nhap_boi"] = ACTOR if r.get("nhap_boi") in ("", "assistant") else r["nhap_boi"]
        r.setdefault("nhap_luc", ""); r.setdefault("sua_boi", r["nhap_boi"]); r.setdefault("sua_luc", r["nhap_luc"])
        r.setdefault("trang_thai_dong", "active")
    NGAY_TRANG = {}   # (ma_nguon, quyen_nhom, trang_in) -> ngay ghi
    for thu_muc, nguon, nhom in ((GOC / "data" / "sources" / "books" / "ndth" / "trang", "NDTH_TT501", "bai"), (GOC / "data" / "sources" / "books" / "hnghia" / "trang", "HNGTYT_TT501", "hn"),
                                 (GOC / "data" / "sources" / "books" / "ndth" / "bang_vi_trang", "NDTH_TT501", "bt"),
                                 (GOC / "data" / "sources" / "books" / "hnty" / "trang", "HNTY", "hnty")):
        for p in sorted(thu_muc.glob("*.json")):
            try:
                d = json.load(p.open(encoding="utf-8"))
            except Exception:
                continue
            ti = d.get("trang_in_doc_duoc") or d.get("trang_in")
            if ti: NGAY_TRANG[(nguon, nhom, str(ti))] = _ngay(p)
    _td = GOC / "data" / "sources" / "books" / "ndth" / "bang_vi_trang" / "thap_di.json"
    if _td.exists():
        for v in json.load(_td.open(encoding="utf-8")).get("vi", []): NGAY_TRANG.setdefault(("NDTH_TT501", "bt", str(v["trang_in"])), _ngay(_td))
    NGAY_KHOP_HN = _ngay(GOC / "data" / "sources" / "books" / "hnghia" / "vocab_match.csv")
    NGAY_TU_VUNG = _ngay(GOC / "data" / "vocab" / "herb_variants.csv")
    NGAY_CURATED = _ngay(GOC / "data" / "curated" / "edges.csv")
    def _nhom(mn, quyen): return "bt" if quyen == "BT" else ("hn" if (mn == "HNGTYT_TT501" or quyen == "HN") else ("hnty" if (mn == "HNTY" or quyen == "HNTY") else ("tcdl" if quyen == "TCDL" else ("dtl" if quyen == "DTL" else "bai"))))
    # v13 18/09: bang VIII Do Tat Loi chep 18/09/2026 (data/sources/books/dtl/bang_tra_benh.csv) -> ngay ghi cua moi trang bang
    _f_dtl = GOC / "data" / "sources" / "books" / "dtl" / "bang_tra_benh.csv"
    if _f_dtl.exists():
        for _p in range(1250, 1260): NGAY_TRANG[("DTL", "dtl", str(_p))] = _ngay(_f_dtl)
    _f_dtl9 = GOC / "data" / "sources" / "books" / "dtl" / "bang_tra_tinh_chat.csv"   # v13 18/09 11:15: bang IX (in 1260-1264)
    if _f_dtl9.exists():
        for _p in range(1260, 1265): NGAY_TRANG[("DTL", "dtl", str(_p))] = _ngay(_f_dtl9)
    _f_mv3 = GOC / "data" / "sources" / "books" / "dtl" / "muc_vi.csv"   # 18/09 12:40: than sach - ngay ghi = ngay chep muc (mtime muc_vi.csv)
    if _f_mv3.exists():
        for _r in csv.DictReader(_f_mv3.open(encoding="utf-8-sig")):
            for _p in range(int(_r["trang_in"]), int(_r["trang_in_cuoi"] or _r["trang_in"]) + 1): NGAY_TRANG[("DTL", "dtl", str(_p))] = _ngay(_f_mv3)
        _f_dd3 = GOC / "data" / "sources" / "books" / "dtl" / "don_thuoc_dtl.csv"
        if _f_dd3.exists():
            for _r in csv.DictReader(_f_dd3.open(encoding="utf-8-sig")):
                if _r["trang_in"]: NGAY_TRANG[("DTL", "dtl", _r["trang_in"].strip())] = _ngay(_f_dd3)   # trang '32-33' giu nguyen chuoi
    # v11: canh web (quyen TCDL) -> ngay crawl (fetched_at) theo post id
    for _t in ("duoc_lieu.csv", "bai_thuoc.csv"):
        _f = GOC / "data" / "sources" / "web" / "tracuuduoclieu" / _t
        if _f.exists():
            for r in csv.DictReader(_f.open(encoding="utf-8-sig")): NGAY_TRANG[("TRACUUDUOCLIEU", "tcdl", r["post_id"])] = r["fetched_at"]
    def ngay_dong(mn, quyen, trang):
        if not trang: return ""
        return NGAY_TRANG.get((mn or MA_NGUON, _nhom(mn, quyen), str(trang).split(";")[0].strip()), "")
    thieu = collections.Counter()
    for k_, e in g.canh.items():
        if e["predicate"] == "CHUAN_HOA" and e.get("bang_chung") in ("heuristic", "dictionary_499") and not (e["source"].startswith("BV_") or e["source"].startswith("HN_C")):
            ng = NGAY_TU_VUNG
        elif e["predicate"] in ("BAC", "THAM_CHIEU") and not ngay_dong(e.get("ma_nguon"), e.get("quyen"), e.get("trang")):
            ng = NGAY_CURATED
        else:
            ng = ngay_dong(e.get("ma_nguon"), e.get("quyen"), e.get("trang"))
        if not ng and e["predicate"] == "CHUAN_HOA" and e.get("bang_chung") == "author_asserted": ng = NGAY_KHOP_HN
        if not ng: thieu[e["predicate"]] += 1
        e.update({"nhap_boi": ACTOR, "nhap_luc": ng})
    _fx = GOC / "data" / "sources" / "standards" / "who_acu" / "meridians_extra.csv"
    NGAY_WHO_ACU = datetime.datetime.fromtimestamp(_fx.stat().st_mtime, datetime.timezone(datetime.timedelta(hours=7))).strftime("%Y-%m-%dT%H:%M:%S+07:00") if _fx.exists() else ""
    ngay_nut = {}
    for k_, e in g.canh.items():
        for nid in (e["source"], e["target"]):
            if e["nhap_luc"] and (nid not in ngay_nut or e["nhap_luc"] < ngay_nut[nid]): ngay_nut[nid] = e["nhap_luc"]
    thieu_nut = 0
    for nid, nut in g.nut.items():
        ng = ngay_nut.get(nid, "")
        if not ng and nut.get("trang_ly_luan"): ng = ngay_dong("HNTY", "HNTY", nut["trang_ly_luan"]) if nid.startswith("LYLUAN_HNTY_") else ngay_dong("HNGTYT_TT501", "HN", nut["trang_ly_luan"])
        if not ng and nid.startswith("CTBT_HNTY_"): ng = ngay_dong("HNTY", "HNTY", nid.split("_")[2])
        if not ng and nid in NGAY_WEB: ng = NGAY_WEB[nid]
        if not ng and nid.startswith("CTBT_"): ng = ngay_dong("NDTH_TT501", "", nid.split("_")[1])
        if not ng and nut.get("trang_td"): ng = ngay_dong("NDTH_TT501" if nid.startswith("BV_") else "HNGTYT_TT501", "BT" if nid.startswith("BV_") else "HN", nut["trang_td"])
        if not ng and nut.get("nguon_ly_luan") == "who_1993": ng = NGAY_WHO_ACU   # v12 10:55: Doc mach / Nham mach (khong co trang sach)
        if not ng and nut.get("trang_bang9"): ng = ngay_dong("DTL", "DTL", nut["trang_bang9"])   # v13 18/09 11:15: vi chi co o bang IX Do Tat Loi (canh TAGGED_WITH o lop chuan)
        if not ng: thieu_nut += 1
        nut.update({"nhap_boi": ACTOR, "nhap_luc": ng})
    print(f"  dau vet nhap: {len(g.nut) - thieu_nut}/{len(g.nut)} nut va {sum(1 for e in g.canh.values() if e['nhap_luc'])}/{len(g.canh)} canh co ngay ghi; thieu ngay theo canh: {dict(thieu)}")
    DAU_VET = ["nhap_boi", "nhap_luc", "sua_boi", "sua_luc", "trang_thai_dong"]   # v9: created_by/date, updated_by/date, record_status (duyet = update, ghi AuditLog)
    for r in list(g.nut.values()) + list(g.canh.values()): dau_vet_mac_dinh(r)
    # 22/09/2026 05:30: NGAY TAO KHONG TROI. nhap_luc cua canh tu vung / nut khai niem lay theo mtime tep tu vung (sinh lai moi lan chay) -> sang ngay moi
    # created_date > updated_date (phan quyet 21/09) va check_physical vo. Nay: (1) giu nhap_luc cu neu nut / canh da co trong nodes.csv / edges.csv cua lan chay
    # truoc (min cua hai gia tri) - ngay tao la ngay dong xuat hien lan dau; (2) khong bao gio tao sau sua (nhap_luc <= sua_luc).
    # 30/09/2026 (L6, P24 fix_plan): doc CA HANG cua lan chay truoc (khong chi nhap_luc) de so gia tri cu / moi o buoc duoi.
    def _khoa_canh(r):   # cung khoa voi g.canh (them_canh): BAC them can_cu, QUY_KINH them vai_tro
        return (r["source"], r["predicate"], r["target"]) + ((r.get("can_cu", ""),) if r["predicate"] == "BAC" else (r.get("vai_tro", ""),) if r["predicate"] in ("QUY_KINH", "TAC_DONG_KINH") else ())
    def _cu_hang(ten, khoa):
        f = GOC / "data" / "graph" / ten; ra = {}
        if f.exists():
            with f.open(encoding="utf-8-sig") as fh:
                for r in csv.DictReader(fh): ra.setdefault(khoa(r), r)
        return ra
    cu_hn = _cu_hang("nodes.csv", lambda r: r["node_id"]); cu_he = _cu_hang("edges.csv", _khoa_canh)
    n_giu = n_sua = 0
    for nid, r in g.nut.items():
        v = (cu_hn.get(nid) or {}).get("nhap_luc") or ""
        if v and (not r["nhap_luc"] or v < r["nhap_luc"]): r["nhap_luc"] = v; n_giu += 1
    for k, r in g.canh.items():
        v = (cu_he.get(k) or {}).get("nhap_luc") or ""
        if v and (not r["nhap_luc"] or v < r["nhap_luc"]): r["nhap_luc"] = v; n_giu += 1
    for r in list(g.nut.values()) + list(g.canh.values()):
        if r.get("sua_luc") and r.get("nhap_luc") and r["nhap_luc"][:10] > r["sua_luc"][:10]: r["nhap_luc"] = r["sua_luc"]; n_sua += 1
        if not r.get("sua_luc") or r["sua_luc"][:10] < r["nhap_luc"][:10]: r["sua_luc"] = r["nhap_luc"]
    print(f"  ngay tao: giu tu lan chay truoc {n_giu}; ep nhap_luc <= sua_luc {n_sua}")
    # 30/09/2026 (L6): KHONG DOI IM LANG. So tung o noi dung (tru dau vet va cot tinh sau luong_gam_*) cua hang moi voi hang cua lan chay truoc:
    #   o doi -> sua_boi = actor:assistant, sua_luc = hom nay (tru khi hang mang phan quyet NGUOI MOI trong lan nay: giu nguoi ay);
    #   moi o doi = mot dong nhat ky data/graph/log/loader_changes.csv (append-only; export_mm_bridge chep sang AuditLog, mot dong / o).
    #   Hang khong doi giu sua_* cua lan truoc (dau cu khong bi xoa khi chay lai). Hang moi / hang mat cung ghi (insert / deprecate).
    #   Thu muc con log/ de cac script quet data/graph/*.csv (export_tables, export_neo4j, check_tables) khong coi nhat ky la bang chi tiet.
    import subprocess as _sp
    from schema_names import NHAN as _NHAN, QUAN_HE as _QH, cot_en as _cot_en
    try: _commit = _sp.run(["git", "rev-parse", "--short", "HEAD"], capture_output=True, text=True, cwd=GOC).stdout.strip()
    except Exception: _commit = ""
    HOM_NAY = _dt.date.today().isoformat(); BAY_GIO = _dt.datetime.now().astimezone().replace(microsecond=0).isoformat()
    VIA = f"load_graph.py @ {_commit}"
    BO_SO = set(DAU_VET) - {"trang_thai_dong"} | {"luong_gam_min", "luong_gam_max"}
    def _s(v): return "" if v is None else str(v)
    def _row_id(r, la_canh):
        if not la_canh: return r["node_id"]
        return "|".join([r["source"], r["target"]] + ([_s(r.get("can_cu"))] if r["predicate"] == "BAC" else [_s(r.get("vai_tro"))] if r["predicate"] in ("QUY_KINH", "TAC_DONG_KINH") else []))
    nhat_ky = []; dem_l6 = Counter()
    kept_nodes, kept_edges = [], []   # 07/10/2026 (audit F1): rows no longer derived are KEPT as deprecated (soft delete), never dropped
    def _keep_lost(p, ten_bang, rid, kept):
        """Soft delete: carry a previous-run row that the loader no longer derives. Already deprecated -> carried unchanged, no log
        (idempotent). Active -> record_status deprecated + one AuditLog row with the old value. A human decision stamp on the row is
        kept (no re-attribution); the deprecation itself is logged as actor:assistant."""
        r = dict(p); kept.append(r)
        old = _s(p.get("trang_thai_dong")) or "active"
        if old == "deprecated": dem_l6["giu_deprecated"] += 1; return
        r["trang_thai_dong"] = "deprecated"
        human = p.get("sua_boi") not in (ACTOR, "", None) and p.get("sua_boi") != p.get("nhap_boi")
        if not human: r["sua_boi"] = ACTOR; r["sua_luc"] = HOM_NAY
        nhat_ky.append({"table_name": ten_bang, "row_id": rid, "action": "deprecate", "field": "record_status", "old_value": old, "new_value": "deprecated",
                        "actor_id": ACTOR, "at": BAY_GIO, "via": VIA, "note": "other: row no longer derived by the loader (loader re-derivation); kept as deprecated (soft delete)"})
        dem_l6["hang_mat"] += 1
    def _so(moi, cu, cot, la_canh, kept):
        for k, r in moi.items():
            ten_bang = _QH.get(r["predicate"], r["predicate"]) if la_canh else _NHAN.get(r["entity_type"], r["entity_type"])
            p = cu.get(k)
            if p is None:
                if cu: nhat_ky.append({"table_name": ten_bang, "row_id": _row_id(r, la_canh), "action": "insert", "field": "", "old_value": "", "new_value": "", "actor_id": ACTOR, "at": BAY_GIO, "via": VIA, "note": "new row derived by the loader (loader re-derivation)"}); dem_l6["hang_moi"] += 1
                continue
            doi = [c for c in cot if c not in BO_SO and c in p and _s(r.get(c)) != (p.get(c) or "")]
            if not doi:   # dau moi hon cua lan truoc (bo nap / quyet dinh) khong bi xoa khi chay lai
                if (p.get("sua_luc") or "") > (r.get("sua_luc") or "") and p.get("sua_boi"): r["sua_boi"] = p["sua_boi"]; r["sua_luc"] = p["sua_luc"]; dem_l6["giu_dau_cu"] += 1
                continue
            nguoi = r.get("sua_boi") not in (ACTOR, "", None) and r.get("sua_boi") != r.get("nhap_boi")
            quyet_moi = nguoi and (r.get("sua_boi"), r.get("sua_luc")) != (p.get("sua_boi"), p.get("sua_luc"))
            if quyet_moi: ai, luc, note = r["sua_boi"], r["sua_luc"], "accepted human decision applied by the loader"
            else:
                ai, luc, note = ACTOR, BAY_GIO, "loader re-derivation"
                if not nguoi: r["sua_boi"] = ACTOR; r["sua_luc"] = HOM_NAY   # hang mang phan quyet nguoi CU: giu dau nguoi, chi ghi nhat ky
            dem_l6["hang_doi"] += 1
            for c in doi:
                act = "deprecate" if c == "trang_thai_dong" and _s(r.get(c)) == "deprecated" else "update"
                nhat_ky.append({"table_name": ten_bang, "row_id": _row_id(r, la_canh), "action": act, "field": _cot_en([c])[0], "old_value": p.get(c) or "", "new_value": _s(r.get(c)),
                                "actor_id": ai, "at": luc, "via": VIA, "note": note}); dem_l6["o_doi"] += 1
        for k, p in cu.items():
            if k in moi: continue
            ten_bang = _QH.get(p["predicate"], p["predicate"]) if la_canh else _NHAN.get(p["entity_type"], p["entity_type"])
            _keep_lost(p, ten_bang, _row_id(p, la_canh), kept)
    _so(g.nut, cu_hn, COT_N + ["trang_thai_dong"], False, kept_nodes); _so(g.canh, cu_he, COT_E + ["trang_thai_dong"], True, kept_edges)
    F_NK = RA / "log" / "loader_changes.csv"; COT_NK = ["table_name", "row_id", "action", "field", "old_value", "new_value", "actor_id", "at", "via", "note"]
    if nhat_ky:
        F_NK.parent.mkdir(parents=True, exist_ok=True); moi_tep = not F_NK.exists()
        with F_NK.open("a", newline="", encoding="utf-8-sig" if moi_tep else "utf-8") as fh:
            w = csv.DictWriter(fh, fieldnames=COT_NK, lineterminator="\n")
            if moi_tep: w.writeheader()
            w.writerows(nhat_ky)
    print(f"  L6 so voi lan chay truoc: {dict(dem_l6)} -> {len(nhat_ky)} dong nhat ky moi ({F_NK.relative_to(GOC)})")
    COT_N = COT_N + DAU_VET; COT_E = COT_E + DAU_VET
    ghi("nodes.csv", COT_N, list(g.nut.values()) + kept_nodes)
    # v11 20:45 (anh Van chot 1 dong can = 3,75 g): luong -> gam tren canh GOM va dong TMDose khi don vi la can nang (parse_dose.GAM); don vi khac de trong
    n_gam = 0
    for e in g.canh.values():
        e["luong_gam_min"] = ra_gam(e.get("luong_so_min"), e.get("luong_don_vi")) if e.get("luong_so_min") != "" else ""
        e["luong_gam_max"] = ra_gam(e.get("luong_so_max"), e.get("luong_don_vi")) if e.get("luong_so_max") != "" else ""
        if e["luong_gam_min"] != "": n_gam += 1
    n_gam_d = 0
    for r in lieu:
        r["so_gam_min"] = ra_gam(r.get("so_min"), r.get("don_vi")) if r.get("so_min") not in ("", None) else ""
        r["so_gam_max"] = ra_gam(r.get("so_max"), r.get("don_vi")) if r.get("so_max") not in ("", None) else ""
        if r["so_gam_min"] != "": n_gam_d += 1
    print(f"  quy doi gam (1 dong can = 3,75 g): {n_gam} canh GOM co luong_gam, {n_gam_d} dong lieu co so_gam")
    ghi("edges.csv", COT_E, list(g.canh.values()) + kept_edges)
    ghi("after_use.csv",
        ["benh", "ten_vi", "loai", "nguyen_van", "ma_nguon", "quyen", "trang"],
        sau_dung_thuoc)
    ghi("cross_references.csv", ["source", "target", "dich_du_kien", "co_canh", "toa_do", "giai_duoc",
                           "lop", "trang_source", "trang_target", "nguyen_van", "ghi_chu",
                           "ma_nguon"], tham_chieu)
    ghi("editorial_footnotes.csv", ["ma", "so", "trang_pdf", "trang_in", "quyen", "vi",
                                   "chu_duoc_chu", "khong_co_chan_trang", "tom_y",
                                   "ma_nguon", "lop"], chu_thich_bt)
    ghi("doses.csv", ["phuong", "loai", "gia_tri", "so_min", "so_max", "don_vi", "so_gam_min", "so_gam_max", "bien",
                     "quy_tac", "cach_lay", "ma_nguon", "quyen", "chuong", "muc", "thu_tu",
                     "trang"], lieu)
    ghi("source_sections.csv", ["chu_the_id", "phan_muc", "tieu_de_muc", "nguyen_van", "lop", "ma_nguon", "quyen", "chuong", "muc", "thu_tu", "trang"], muc_nguon)   # v12 20:40
    ghi("procedure_steps.csv", ["phuong", "tt", "dong_tac", "vi_tri", "so_moi", "nguoi_lam",
                          "nguoi_lam_ghi", "dieu_kien", "chi_tiet", "ma_nguon", "quyen",
                          "chuong", "muc", "thu_tu", "trang"], thu_thuat)
    # 03/12/2026 (P24 §0W.5 item 5): safety_class on every prohibition row (after entry-level rows were appended), closed rules in nhom_an_toan_tu().
    for r in cam_ky: r["nhom_an_toan"] = nhom_an_toan_tu(r)
    print(f"  nhom_an_toan: {dict(Counter(r['nhom_an_toan'] or '-' for r in cam_ky))}")
    ghi("toxic_processing_steps.csv", ["ma", "phuong", "vi", "ten_vi", "tt", "dong_tac", "chi_tiet", "tac_nhan", "ma_nguon", "quyen", "chuong", "muc", "thu_tu", "trang"], buoc_che_doc)   # 03/12/2026 P24 §0W.5 item 5
    ghi("prohibitions.csv", ["ma", "phuong", "muc_id", "vi", "ten_vi", "pham_vi", "loai", "nhom_an_toan",
                       "chu_the", "chu_the_ghi", "dieu_kien", "dieu_kien_ghi", "dieu_kien_nv", "thoi_han",
                       "co_che", "danh_sach_mo", "mo_ta", "nguyen_van", "ma_nguon", "quyen",
                       "chuong", "muc", "thu_tu", "trang"], cam_ky)
    ghi("prevention.csv", ["benh", "ten_vi", "mo_ta", "ma_nguon", "quyen", "trang"],
        phong_benh)
    ghi("diagnosis.csv", ["benh", "ten_vi", "mo_ta", "ma_nguon", "quyen", "trang"],
        chan_doan)
    ghi("plates.csv", ["chu_thich", "doc_duoc", "vi_tri", "ma_nguon", "quyen", "trang"],
        hinh_ve)
    # 22/09/2026 09:15: phap chua cua sach -> phap dieu tri BYT cung ten (QD 3080 PL IV, load_term_standards.py); ten in co '/' = tuong duong
    _pl4 = GOC / "data/sources/standards/moh/TMTreatmentMethodStandard.csv"; _pc = {}
    if _pl4.exists():
        for _r in csv.DictReader(_pl4.open(encoding="utf-8-sig")):
            for _t in [_r["name"]] + [x for x in _r["aliases"].split("; ") if x]: _pc.setdefault(" ".join(_t.lower().split()), _r["node_id"])
    for r in phep_chua: r["phap_chuan"] = _pc.get(" ".join(str(r["ten_phep"]).lower().split()), "")
    ghi("treatment_principles.csv", ["ten_phep", "phap_chuan", "benh", "pham_vi", "muc_so", "the_thuc",
                          "sinh_canh", "nguyen_van", "ma_nguon", "quyen", "trang"],
        phep_chua)
    # Moi CHUNG deu thuoc mot quyen, va quyen co the co nhan de phan. Ghi ra
    # de kiem duoc phan loai cua sach: neu mot chuong trong Quyen III hoa ra
    # khong lien quan gi den xuat huyet thi hoac ta doc sai hoac sach xep khong
    # chat - ca hai deu dang biet.
    lop = [{"quyen": q, "nhan_de_quyen": nhan_de_quyen.get(q, ""),
            # Dem chuong tu cac nut CHUNG, KHONG tu `benh` cua trang. Mot
            # chuong co the mo o NUA DUOI mot trang va khi ay `benh` cua trang
            # van la chuong truoc - Quyen II co hai chuong nhu the (Xot ruot mo
            # giua trang in 97, Chung uat mo giua trang in 107). Dem theo trang
            # cho 16, dem theo muc cho 18. Con so dung la 18.
            "so_chuong": len(chuong_theo_quyen[q]),
            "so_trang": sum(1 for r in ke_toan if r["quyen"] == q)}
           for q in sorted({r["quyen"] for r in ke_toan})]
    # 16/09/2026: TMText la bang cha cua cot `book` (quyen) tren moi canh / bang chi tiet -> phai co du ba ma quyen ngoai I-X:
    # BT = bang tra 499 vi cua NDTH (in 17-49), HN = Hong Nghia Giac Tu Y Thu (in 371-498); moi dong mang ma_nguon (Source).
    for r in lop: r["ma_nguon"] = "NDTH_TT501"
    _trang = lambda q: {e["trang"] for e in g.canh.values() if e.get("quyen") == q and e.get("trang")}
    lop.append({"quyen": "BT", "nhan_de_quyen": "Bảng tra 499 vị thuốc (Nam dược thần hiệu, in 17–49)", "so_chuong": 0, "so_trang": len(_trang("BT")), "ma_nguon": "NDTH_TT501"})
    lop.append({"quyen": "HN", "nhan_de_quyen": "Hồng Nghĩa Giác Tư Y Thư (in 371–498)", "so_chuong": sum(1 for n in g.nut.values() if n["entity_type"] == "BENH" and n["node_id"].startswith("BENH_HN_")),
                "so_trang": len(_trang("HN")), "ma_nguon": "HNGTYT_TT501"})
    # v10 (16/09/2026): Hoat Nhan Toat Yeu = tac pham thu ba, an ban rieng (NXB Y hoc 1980), ma_nguon HNTY, quyen HNTY
    lop.append({"quyen": "HNTY", "nhan_de_quyen": "Hoạt nhân toát yếu (Hoàng Đôn Hoà; NXB Y học 1980, in 13–72)", "so_chuong": sum(1 for n in g.nut.values() if n["entity_type"] == "BENH" and n["node_id"].startswith("BENH_HNTY_")),
                "so_trang": len(_trang("HNTY")), "ma_nguon": "HNTY"})
    lop.append({"quyen": "DTL", "nhan_de_quyen": "Đỗ Tất Lợi — Những cây thuốc và vị thuốc Việt Nam (NXB Y học, in lần XII 2004; bảng VIII in 1250–1259)", "so_chuong": sum(1 for n in g.nut.values() if n["entity_type"] == "BENH" and n["node_id"].startswith("BENH_DTL_")),
                "so_trang": len(_trang("DTL")), "ma_nguon": "DTL"})   # v13 18/09
    lop.append({"quyen": "TCDL", "nhan_de_quyen": "tracuuduoclieu.vn — Tra cứu dược liệu (Viện Dược liệu; crawl 16/09/2026; 'page' = post id của site, 'entry_no' = slug, URL = https://tracuuduoclieu.vn/<slug>.html)",
                "so_chuong": 1, "so_trang": len(_trang("TCDL")), "ma_nguon": "TRACUUDUOCLIEU"})
    ghi("volumes.csv", ["quyen", "nhan_de_quyen", "so_chuong", "so_trang", "ma_nguon"], lop)
    ghi("pages.csv", ["trang_pdf", "trang_in", "quyen", "loai_trang", "benh", "so_muc"],
        ke_toan)
    # Bo kiem doi ba tep nay o cung thu muc.
    ghi("sources.csv", ["ma_nguon", "ten_sach", "tac_gia", "ban_dich", "nxb", "nam", "isbn", "doi", "loai_nguon", "qua_dich_may", "lan_in", "lich_su_ban_in", "vai_tro", "ngon_ngu", "truy_cap", "url", "ngay_truy_cap"],   # v12 07:20: + ngon ngu / quyen truy cap / url / ngay truy cap
        [dict({k: v for k, v in r.items() if k not in ("sua_boi", "sua_luc")}, nhap_luc=NGAY_CURATED, **({"sua_boi": r["sua_boi"], "sua_luc": r["sua_luc"]} if r.get("sua_boi") else {})) for r in csv.DictReader((CURATED / "sources.csv").open(encoding="utf-8-sig"))])   # v9: sources cung mang dau vet; 21/09: sua_boi/sua_luc tu tep (ra soat)
    ghi("verification.csv", ["ma_tham_dinh", "nguoi_duyet", "vai_tro", "ngay", "ket_luan"], [])
    # 16/09/2026 (spec §14 diem 6): chung thuc doc lap nap tu curated (18 dong, id do thi), co dau vet nhap.
    # v13 18/09/2026 10:05: bang VII ten Han cua Do Tat Loi + khop SymMap (dtl_ten_han.py -> ten_han_symmap.csv) -> bang chi tiet TMHerbSinoName (khong dung bridge)
    _f_th = GOC / "data" / "sources" / "books" / "dtl" / "ten_han_symmap.csv"
    if _f_th.exists():
        _th = []
        for r in csv.DictReader(_f_th.open(encoding="utf-8-sig")):
            vid = r["vi_id"] if r["vi_id"] in g.nut else ""
            _th.append({"ma": f"dtlhan:{int(r['stt']):03d}" + (f".{r['symmap_pinyin']}" if r["symmap_pinyin"] else ""), "ten_han_viet": r["ten_han_viet"], "chu_han": r["chu_han"], "chu_han_gian_the": r["chu_han_gian_the"],
                        "ten_latin": r["ten_latin"], "xem": r["xem"], "symmap_id": r["symmap_herb_id"], "symmap_pinyin": r["symmap_pinyin"], "symmap_chu_han": r["symmap_chinese"], "symmap_latin": r["symmap_latin"],
                        "cach_khop": r["khop"] if r["khop"] != "khong" else "none", "vi": vid, "khai_niem_id": r["khai_niem_vi"] if vid else "", "ma_nguon": "DTL", "quyen": "DTL", "trang": r["trang_in"], "nhap_luc": _ngay(_f_th)})
        ghi("ten_han_dtl.csv", ["ma", "ten_han_viet", "chu_han", "chu_han_gian_the", "ten_latin", "xem", "symmap_id", "symmap_pinyin", "symmap_chu_han", "symmap_latin", "cach_khop", "vi", "khai_niem_id", "ma_nguon", "quyen", "trang"], _th)
        print(f"  Do Tat Loi bang VII: {len(_th)} dong TMHerbSinoName ({sum(1 for x in _th if x['symmap_id'])} khop SymMap, {sum(1 for x in _th if x['vi'])} co nut vi)")
    ghi("corroboration.csv", ["ma_benh", "ma_vi", "ma_nguon", "vi_tri", "cach_tra", "ghi_chu"],
        [dict(r, nhap_luc=NGAY_CURATED) for r in csv.DictReader((CURATED / "corroboration.csv").open(encoding="utf-8-sig"))])

    # --- bao cao ------------------------------------------------------------
    lt = Counter(r["entity_type"] for r in g.nut.values())
    lc = Counter(r["predicate"] for r in g.canh.values())
    print(f"Nap {len(bg)} ban ghi trang -> {RA}\n")
    print(f"  nut  {len(g.nut):5d}   " + " · ".join(f"{k} {v}" for k, v in lt.most_common()))
    print(f"  canh {len(g.canh):5d}   " + " · ".join(f"{k} {v}" for k, v in lc.most_common()))
    print(f"  canh trung bo ba da gop: {g.canh_bo}")
    print(f"  chu_thich_bien_tap {len(chu_thich_bt)} nut, "
          f"{sum(1 for r in chu_thich_bt if r['vi'])} canh CHU_THICH_CHO, "
          f"{sum(1 for r in chu_thich_bt if r['khong_co_chan_trang'] == '1')} marker treo")
    _gl = [e for e in g.canh.values() if e["predicate"] == "GOM" and e["luong"]]
    print(f"  luong vat lieu: {len(_gl)} / {sum(1 for e in g.canh.values() if e['predicate'] == 'GOM')} canh GOM "
          f"({sum(1 for e in _gl if e['luong_chung'] == '1')} suy tu cau chung)")
    _lb = {r["phuong"] for r in lieu}
    print(f"  lieu {len(lieu)} dong / {len(_lb)} bai ("
          f"{sum(1 for r in lieu if r['cach_lay'] == 'trich_tay')} ghi tay; "
          f"{dict(Counter(r['loai'] for r in lieu).most_common())})")
    print(f"  thu_thuat {len(thu_thuat)} buoc tren benh nhan / "
          f"{len({r['phuong'] for r in thu_thuat})} bai (bang rieng; "
          f"{Counter(r['dong_tac'] for r in thu_thuat).most_common(5)})")
    print(f"  cam_ky {len(cam_ky)} dong (bang rieng, {sum(1 for r in cam_ky if r['chu_the_ghi'] == '1')} "
          f"chu the ghi ro, {sum(1 for r in cam_ky if r['thoi_han'] != 'khong_ghi')} co thoi han, "
          f"{sum(1 for r in cam_ky if r['co_che'] != 'khong_ghi')} co co che, "
          f"{sum(1 for r in cam_ky if r['pham_vi'] == 'muc')} cap muc, "
          f"{sum(1 for r in cam_ky if r['dieu_kien'] != 'khong_ghi')} co dieu kien)")
    print(f"  cam_ky bo sung (prohibitions_supplement_20261203.csv): {n_cam_bo_sung}/{sum(len(v) for v in CAM_BO_SUNG.values())} dong khop bai")
    assert n_cam_bo_sung == sum(len(v) for v in CAM_BO_SUNG.values()), "prohibitions_supplement: some rows did not match a formula (trang_pdf, muc, phuong order)"
    print(f"{chr(10)}  sau_dung_thuoc {len(sau_dung_thuoc)} dong "
          f"(gom rieng, KHONG sinh canh dieu tri)")
    print(f"\n  phong_benh {len(phong_benh)} dong · chan_doan {len(chan_doan)} · "
          f"hinh_ve {len(hinh_ve)} · phep_chua {len(phep_chua)}")
    for r in phep_chua:
        dau = "sinh canh " if r["sinh_canh"] == "1" else "chi ghi bang"
        print(f"    [{dau}] {r['benh']} / {r['ten_phep']}  "
              f"(pham vi {r['pham_vi']}, {r['the_thuc']}, trang in {r['trang']})")
    kh = Counter(r["loai_trang"] for r in ke_toan)
    print(f"  ke toan trang: " + " · ".join(f"{k} {v}" for k, v in kh.most_common()))

    print("\nPHUONG CO TEN")
    if not lan_xuat_hien:
        print("  (chua gap phuong co ten nao)")
    for ten, ds in sorted(lan_xuat_hien.items()):
        trang = ", ".join(str(t) for t, _ in ds)
        tap = {v for _, v in ds}
        dau = "  " if len(ds) == 1 else "* "
        tiep = tiep_theo_ten.get(ten) or []
        them = (" [+ tiep sang in " + ", ".join(str(t) for t in tiep) + "]") if tiep else ""
        print(f"{dau}{ten}: {len(ds)} lan (trang in {trang}){them}")
        if len(tap) > 1:
            print("     LECH TAP VI giua cac lan xuat hien - KHONG duoc gop ngam:")
            for t, v in ds:
                print(f"       trang {t}: {', '.join(v)}")
    if tro_toi_ten:
        print()
        print("  MUC CHI TRO TOI MOT BAI KHAC, khong co phuong nao cua rieng no:")
        for ten, ds in sorted(tro_toi_ten.items()):
            o = lan_xuat_hien.get(ten) or []
            cho = (", ".join(f"in {t}" for t, _ in o)) if o else "KHONG TIM THAY bai duoc tro toi"
            for t in ds:
                print(f"    in {t}: \"{ten}\" -> {cho}")
        print("    Day la CANH giua hai chuong, khong phai nut moi. Bo nap lay `vi`")
        print("    lam co so nen khong sinh duoc canh nay; ghi ra de khong mat.")

    nhieu = [t for t, ds in lan_xuat_hien.items() if len(ds) > 1]
    if nhieu:
        print(f"\n  {len(nhieu)} phuong xuat hien TU HAI LAN TRO LEN. Day la cho hang A")
        print("  o cap canh tro nen dat duoc; xem muc 5.2 tai lieu thiet ke luoc do.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
