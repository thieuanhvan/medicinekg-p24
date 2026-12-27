"""Tach LIEU / SO LAN / THOI DIEM / THOI GIAN dung thuoc ra khoi `nguyen_van`.

Vi sao la mot script rieng, va vi sao la MAY SINH. Tu 09/09 den 12/09 lieu dung
nam nguyen trong `nguyen_van` (design_log.md muc 5: "chua tach truong").
3.300 bai co nguyen van; ghi tay tung bai la mot cong viec doc lai ca sach, va
lam bang tay o quy mo ay thi chinh la loai lao dong ma bo du lieu nay do luong
la KHONG kiem duoc. Nen: mot bo mau DONG (regex), chay tren moi bai, ghi ra
tung DOAN CHU khop duoc (`gia_tri` = dung chu sach in) kem so va don vi khi doc
duoc; cach_lay = may_sinh tren moi dong. Bai nao khong khop mau nao thi KHONG
co dong - vang mat la vang mat, khong dien 0.

Bon loai (LIEU_LOAI):
  lieu_lan    lieu MOT LAN dung: "moi lan uong 2 dong", "lieu dung 1 muong"
  so_lan      so lan trong ngay: "ngay uong 3 lan", "moi ngay 2 lan"; "chia
              uong 3 lan" la CHIA mot thang - ghi loai chia_lan
  thoi_diem   luc dung: "luc doi", "sang som", "toi di ngu", "sau bua an"
  thoi_gian   thoi han / dieu kien dung: "3 ngay", "100 ngay", "den khoi thi
              thoi", "uong lau"
  quy_tac     lieu la MOT QUY TAC chu khong phai mot so (theo tuoi, theo chung):
              chi ghi tay o ban ghi (khoa `lieu` cua phuong), script nay chi
              DANH DAU cau co 'tuoi' de nguoi doc di tim.

Cai script nay KHONG lam: luong tung vi trong bai ("Hat sen 2 lang") - do la
lieu cua VAT LIEU, thuoc lop bao che, chua tach.

    python parse_dose.py            # thong ke + mau ngau nhien de doc lai
"""
from __future__ import annotations

import json
import random
import re
import sys
from collections import Counter
from pathlib import Path

for _l in (sys.stdout, sys.stderr):
    try:
        _l.reconfigure(encoding="utf-8-sig")
    except (AttributeError, ValueError):
        pass

TRANG = Path(__file__).parent / "data" / "sources" / "books" / "ndth" / "trang"

LIEU_LOAI = {"lieu_lan", "lieu_ngay", "so_lan", "chia_lan", "thoi_diem", "thoi_gian", "quy_tac"}   # 17/09/2026 20:40: lieu_ngay = luong MOT NGAY ("ngay uong 12 - 16g", trang web hien dai)

# So: chu so, khoang "2, 3" / "3 - 5" / "2-3", "nua", chu (mot..muoi).
CHU_SO = {"một": 1, "hai": 2, "ba": 3, "bốn": 4, "năm": 5, "sáu": 6, "bảy": 7,
          "tám": 8, "chín": 9, "mười": 10, "nửa": 0.5, "vài": None, "mấy": None}
SO = r"(?:\d+(?:[,.]\d+)?(?:\s*(?:,|-|–|đến|hay|hoặc)\s*\d+(?:[,.]\d+)?)?|nửa|một|hai|ba|bốn|năm|sáu|bảy|tám|chín|mười|vài|mấy)"
DON_VI = r"(?:đồng cân|đ/c|đồng|lạng|cân|thăng|hợp|chén con|chén|bát|viên|muỗng|thìa|nắm|vốc|phân|giọt|hột|hạt|quả|lát|cọng|con|cái|ly|cốc|liều|mồi|tấc|miếng|thang|hoàn|lần|(?<=\d)gam\b|(?<=\d\s)gam\b|(?<=\d)g\b|(?<=\d\s)g\b|(?<=\d)ml\b|(?<=\d\s)ml\b)"   # 17/09/2026 20:40: g / ml (nguon web hien dai; \b de "2 giờ" khong thanh "2 g")

MAU = {
    "lieu_lan": [
        rf"mỗi lần (?:uống|dùng|ăn|đổ|nhỏ|thổi|bôi|đắp|xông)?\s*(?:với\s+)?({SO})\s*({DON_VI})",
        rf"liều (?:dùng|uống)\s*(?:là\s+)?({SO})\s*({DON_VI})",
        rf"mỗi lần\s*({SO})\s*({DON_VI})",
    ],
    # 17/09/2026 20:40 (nguon web tracuuduoclieu): "Ngày uống 12 – 16g", "ngày dùng 8g" = LUONG MOT NGAY, khac lieu_lan (mot lan) va so_lan (dem lan)
    "lieu_ngay": [
        rf"(?:mỗi\s+)?ngày\s*(?:uống|dùng|ăn)?\s*(?:độ\s+|từ\s+)?({SO})\s*(gam\b|g\b|ml\b|đồng cân|đồng|lạng|viên|thang|hoàn)",
    ],
    "so_lan": [
        rf"(?:mỗi\s+)?ngày\s*(?:uống|dùng|đắp|bôi|thay|làm|xông|rửa|ăn|nhỏ)?\s*(?:độ\s+)?({SO})\s*(lần)",
        rf"({SO})\s*(lần)\s*(?:một|mỗi|trong)\s*ngày",
        rf"mỗi ngày\s*(?:uống|dùng)?\s*({SO})\s*(lần)",
    ],
    "chia_lan": [
        rf"chia\s*(?:làm|ra|uống|dùng)?\s*(?:uống\s+)?({SO})\s*(lần)",
    ],
    "thoi_diem": [
        r"(lúc đói bụng|lúc đói|khi đói|vào lúc đói|lúc bụng đói|bụng đói|sáng sớm|buổi sáng|mỗi buổi sáng|"
        r"tối đi ngủ|trước khi đi ngủ|lúc đi ngủ|tối trước khi ngủ|ban đêm|"
        r"sau bữa ăn|trước bữa ăn|sau khi ăn|trước khi ăn|lúc no|bất cứ lúc nào|bất kỳ lúc nào|"
        r"sáng và tối|sớm tối|sáng, trưa, chiều|nửa đêm|canh năm|gà gáy)",
    ],
    "thoi_gian": [
        rf"(?:trong|liền|luôn|độ|chừng)?\s*({SO})\s*(ngày|đêm|tháng|năm|hôm)\s*(?:liền|luôn|là khỏi|thì khỏi|thì thôi)?",
        r"(đến (?:khi )?khỏi thì thôi|khỏi thì thôi|đến khỏi|uống lâu(?: càng tốt| ngày)?|dùng lâu|suốt đời|lâu ngày càng tốt)",
    ],
}
MAU["so_lan"].append(r"(thường)\s+(?:uống|ăn|dùng|xức|bôi|ngậm|xoa|rửa)")
# 21/09/2026 20:40 (anh Van chon viec (4): lieu dung HN / HNTY / Do Tat Loi): ky hieu HIEN DAI cua Do Tat Loi 2004 - "4 g × 3 lần/ngày",
# "12 g × 1–2 lần/ngày", "1 viên × 2 lần/ngày", "3 g/ngày", "4–6 g/ngày", "15–20 viên/ngày", "3–5 ml/ngày", "bôi 2–3 lần/ngày",
# "chia nhiều lần" (khong so). Chi khop dau '×' / '/ngày' nen khong cham NDTH.
MAU["lieu_lan"].insert(0, rf"({SO})\s*(gam\b|g\b|ml\b|mg\b|viên|thìa|giọt|đồng cân)\s*(?:×|x)\s*{SO}\s*lần")
MAU["so_lan"].insert(0, rf"(?:×|x)?\s*({SO})\s*(lần)\s*/\s*ngày")
MAU["lieu_ngay"].insert(0, rf"({SO})\s*(gam\b|g\b|ml\b|mg\b|viên|thìa|giọt|đồng cân|thang)\s*/\s*ngày")
MAU["chia_lan"].append(r"chia\s*(?:làm|ra|uống)?\s*(nhiều)\s*(lần)")
MAU_C = {k: [re.compile(p, re.I) for p in v] for k, v in MAU.items()}
# Lieu la QUY TAC: theo tuoi, theo suc, theo chung, theo nguoi lon / tre con.
# 'tuoi' chi tinh khi di cung mot dong tac dung hoac mot don vi (tranh "nuoc
# dai tre con duoi 7 tuoi" - do la dac ta VAT LIEU).
MAU_QUY_TAC = re.compile(
    r"[^.;]*(?:\btuổi\b[^.;]{0,40}?(?:uống|dùng|đốt|cho|thêm|" + DON_VI + r")"
    r"|(?:uống|dùng|đốt|cho|thêm|" + DON_VI + r")[^.;]{0,40}?\btuổi\b"
    r"|tùy (?:sức|người|bệnh|lớn nhỏ|nhiều ít|chứng|theo|ý)[^.;]{0,60}?mà (?:uống|dùng|ăn|đổ|cho)"
    r"|người lớn[^.;]{0,80}trẻ (?:con|em|nhỏ)|trẻ (?:con|em|nhỏ)[^.;]{0,80}người lớn)[^.;]*", re.I)
# Thoi gian DUNG phai dung canh mot dong tac dung (hoac di sau 'trong/lien/do'),
# khong thi "Dau den 1 thang" (luong vi, in 256 - co le loi in cua 'thang') bi
# doc thanh thoi han.
TU_DUNG = re.compile(r"(uống|dùng|đắp|ăn|ngậm|làm|rịt|buộc|xông|rửa|bôi|xức|dán|nhỏ|thay|chườm|đặt|băng|"
                     r"trong|liền|luôn|độ|chừng|mỗi|cách|nghỉ|kiêng|cữ|ngâm mình|tắm|cứu|đốt|lành|khỏi)[^,;.]{0,30}$", re.I)

# Cau 'thoi_gian' hay bat nham: "ngam ... 3 ngay", "phoi 100 ngay" la thoi gian
# BAO CHE, khong phai thoi gian dung. Loai neu ngay truoc do la dong tac che.
TU_CHE = re.compile(r"(ngâm|phơi|ủ|chôn|treo|sấy|để|đậy|cất|tẩm|nấu|hầm|sao|nướng|giấu|vùi|hòa)\s*(?:vào|trong|kín|ở|dưới|lại|nước)?\s*[^,.;]{0,40}$", re.I)


def doc_so(s: str):
    """'2, 3' -> (2, 3); '3 - 5' -> (3, 5); 'nửa' -> (0.5, 0.5); 'vài' -> (None, None)."""
    s = s.strip().lower()
    if s in CHU_SO:
        v = CHU_SO[s]
        return (v, v)
    nums = [float(x) for x in re.findall(r"\d+", s)]
    if not nums:
        return (None, None)
    return (min(nums), max(nums))


def tach(nguyen_van: str) -> list[dict]:
    """Tra ve danh sach {loai, gia_tri, so_min, so_max, don_vi, vi_tri}."""
    ra = []
    if not nguyen_van:
        return ra
    for loai, mau in MAU_C.items():
        for rx in mau:
            for m in rx.finditer(nguyen_van):
                span = m.group(0).strip()
                if loai == "thoi_gian":
                    truoc = nguyen_van[max(0, m.start() - 45):m.start()]
                    if TU_CHE.search(truoc):
                        continue          # thoi gian bao che, khong phai thoi gian dung
                    sau = nguyen_van[m.end():m.end() + 12]
                    if m.lastindex and m.lastindex >= 2 and not TU_DUNG.search(truoc) \
                            and not re.match(r"\s*(thì|là|liền|luôn|mới)", sau):
                        continue          # "Dau den 1 thang": luong vi, khong phai thoi han
                so_min = so_max = None
                don_vi = ""
                if m.lastindex and m.lastindex >= 1 and loai != "thoi_diem":
                    so_min, so_max = doc_so(m.group(1))
                    if m.lastindex >= 2:
                        don_vi = (m.group(2) or "").lower()
                # Tranh ghi trung cung mot doan (mau 1 va mau 3 cua lieu_lan).
                if any(r["loai"] == loai and r["vi_tri"][0] <= m.start() < r["vi_tri"][1] for r in ra):
                    continue
                ra.append({"loai": loai, "gia_tri": span, "so_min": so_min, "so_max": so_max,
                           "don_vi": don_vi, "vi_tri": (m.start(), m.end())})
    for m in MAU_QUY_TAC.finditer(nguyen_van):
        cau = m.group(0).lower()
        # 'nuoc dai tre con duoi 7 tuoi', 'tuy dung nhieu hay it' (luong vat
        # lieu) - khong phai lieu dung.
        if ("nước đái" in cau or "nước tiểu" in cau) and "tuổi" in cau:
            continue
        if "tùy dùng nhiều hay ít" in cau or "tùy dùng" in cau:
            continue
        ra.append({"loai": "quy_tac", "gia_tri": m.group(0).strip(), "so_min": None, "so_max": None,
                   "don_vi": "", "vi_tri": (m.start(), m.end())})
    ra.sort(key=lambda r: r["vi_tri"])
    return ra


def tach_bo() -> dict:
    """{(trang_pdf, muc_idx, j): [dong]} cho MOI phuong co nguyen van - dung chung
    cho bo nap (ghi doses.csv) va bo kiem luoc do (chay lai, so so dong)."""
    ra = {}
    for f in sorted(TRANG.glob("*.json")):
        d = json.loads(f.read_text(encoding="utf-8-sig"))
        for mi, m in enumerate(d.get("muc", [])):
            for j, ph in enumerate(m.get("phuong", []), 1):
                t = nguyen_van_cua(ph)
                ds = tach(t) if t else []
                if ds:
                    ra[(d["trang_pdf"], mi, j)] = ds
    return ra


def nguyen_van_cua(ph: dict) -> str:
    t = (ph.get("bao_che") or {}).get("nguyen_van", "")
    if not t:
        mm = re.search(r'Nguyen van: "([^"]*)"', ph.get("ghi_chu", "") or "")
        t = mm.group(1) if mm else ""
    return t


def main() -> int:
    bo = []
    for f in sorted(TRANG.glob("*.json")):
        d = json.loads(f.read_text(encoding="utf-8-sig"))
        for m in d.get("muc", []):
            for j, ph in enumerate(m.get("phuong", []), 1):
                t = nguyen_van_cua(ph)
                if t:
                    bo.append((d["trang_in_doc_duoc"], m.get("so"), j, t, tach(t)))
    n = len(bo)
    co = Counter()
    for *_, ds in bo:
        for k in {r["loai"] for r in ds}:
            co[k] += 1
    print(f"{n} bai co nguyen van")
    for k in ("lieu_lan", "so_lan", "chia_lan", "thoi_diem", "thoi_gian", "quy_tac"):
        print(f"  {k:<10} {co[k]:>5} bai ({100 * co[k] / n:.1f}%)")
    print(f"  khong khop mau nao: {sum(1 for *_, ds in bo if not ds)} bai")
    dv = Counter(r["don_vi"] for *_, ds in bo for r in ds if r["loai"] == "lieu_lan")
    print("  don vi lieu_lan:", dict(dv.most_common(12)))
    random.seed(12)
    print("\nMAU NGAU NHIEN (doc lai bang mat):")
    for t, so, j, nv, ds in random.sample(bo, 14):
        print(f"\n[in {t} muc {so} bai {j}] {nv[:220]}")
        for r in ds:
            print(f"    {r['loai']:<10} {r['gia_tri']!r}  so={r['so_min']}-{r['so_max']} dv={r['don_vi']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())


# ---------------------------------------------------------------------------
# LUONG TUNG VI (12/09/2026, docs muc 7.13): "Hat sen 2 lang", "deu 1 nam",
# "moi vi 3 dong", "deu bang nhau". Thuoc lop VAT LIEU, ghi len canh GOM.
# Cung ky luat: doan chu nhu in, so + don vi khi doc duoc, may_sinh; khong
# khop -> de trong (khong phai 0).
# ---------------------------------------------------------------------------
# 'lan', 'lieu', 'moi', 'hoan' khong phai don vi LUONG vat lieu ("do va phoi 9 lan").
# 03/12/2026 (P24 §0T item 2, pilot A): the second replace never matched (DON_VI continues '|hoàn|lần|(?<=\d)gam…'), so 'lần' stayed a
# quantity unit ('Gai bồ kết chín lần chưng' -> amount '9 lần'). Drop 'lần' explicitly. 'hoàn' is left as it was (not in the fix list; counted in the log).
DON_VI_LUONG = DON_VI.replace("|liều|mồi|", "|").replace("|hoàn|lần)", ")").replace("|lần|", "|")
assert "|lần|" not in DON_VI_LUONG and "lần)" not in DON_VI_LUONG
_LUONG_CHUNG = re.compile(
    rf"(?:đều|mỗi vị|mỗi thứ|các vị đều|hai vị đều|ba vị đều|cả hai|cả ba)\s*(?:dùng\s+|lấy\s+)?(?:là\s+)?"
    rf"(bằng nhau|như nhau|đều nhau|({SO})\s*({DON_VI_LUONG})(\s*rưỡi)?)", re.I)


# QUY DOI DON VI CAN TA -> GAM (anh Van chot 16/09/2026 20:45, v11 bo sung): he can ta co, 1 dong can = 3,75 g.
#   1 can = 16 lang = 600 g; 1 lang = 10 dong can = 37,5 g; 1 dong can (dong, d/c) = 10 phan = 3,75 g; 1 phan = 10 ly = 0,375 g; 1 ly = 0,0375 g.
#   Chu thich ban HNTY 1980 ghi ~4 g/dong can (lam tron); dataset dung 3,75 thong nhat. Don vi the tich (thang, bat, chen) va dem (qua, con, nam) KHONG quy doi.
GAM = {"cân": 600.0, "lạng": 37.5, "đồng cân": 3.75, "đồng": 3.75, "đ/c": 3.75, "phân": 0.375, "ly": 0.0375, "g": 1.0, "gam": 1.0, "gram": 1.0, "kg": 1000.0}

def ra_gam(so, don_vi):
    """so (str/float) + don vi -> gam (float) hoac '' neu khong phai don vi can nang."""
    try: x = float(str(so).replace(",", "."))
    except (TypeError, ValueError): return ""
    f = GAM.get((don_vi or "").strip().lower())
    return round(x * f, 4) if f is not None else ""

# 03/12/2026 (P24 §0T item 2): closed list of words that may stand between a herb name and its own amount (part, state, processing, quality).
TU_MO_TA_VI = set("bỏ ruột vỏ lõi hột hạt xơ sao vàng đen cháy tẩm nướng chín sống tươi khô giã nát dập sạch rửa đốt tồn tính già non cả rễ lá "
                  "cành ngọn thái mỏng nhỏ to lớn trắng đỏ tán bột bóc cạo lông đầu chân cánh mắt mấu tốt thật loại thượng hạng ngon chế tứ thất "
                  "gọt gốc thân củ quả tim nhân búp mầm hoa mật gừng giấm rượu muối".split())
# 'gừng giấm rượu muối' are there as processing agents ('Hậu phác tẩm gừng 3 đồng'); when Gừng / Rượu is itself an ingredient of the
# passage the other-herb check in tach_luong rejects the gap, so its amount is not taken.


# 03/12/2026: old / new tone placement ('qủa' / 'quả', 'hoà' / 'hòa', 'thuỷ' / 'thủy'); same length, so positions in the text are kept.
_DAU_CU = {"qủa": "quả", "oà": "òa", "oá": "óa", "oả": "ỏa", "oã": "õa", "oạ": "ọa", "uỳ": "ùy", "uý": "úy", "uỷ": "ủy", "uỹ": "ũy", "uỵ": "ụy"}


def _chuan_dau(s: str) -> str:
    for a, b in _DAU_CU.items():
        s = s.replace(a, b)
    return s


def _cau_gia_giam(low: str, p: int) -> tuple[int, bool]:
    """03/12/2026 (P24 §0T item 2): start of the sentence holding position p, and whether that sentence is a modification sentence
    ('Phương trên thêm …', '… gia …', 'Nếu … thì thêm …'). Sentences end at '.' or ';'."""
    s = max(low.rfind(".", 0, p), low.rfind(";", 0, p)) + 1
    seg = low[s:p]
    return s, bool(re.search(r"(phương trên|bài trên|thang trên|gia thêm|(?<!\w)gia(?!\w)|^\s*(?:thêm|nếu|như|hoặc)(?!\w))", seg))


def tach_luong(nguyen_van: str, ten_vi: list[str]) -> dict:
    """{ten_vi: {gia_tri, so_min, so_max, don_vi, chung}} cho vi nao doc duoc luong.

    Uu tien luong ghi NGAY SAU ten vi ("Hat sen 2 lang", "Hoa hoe (sao) 3 dong").
    Neu khong, va cau co 'deu N don_vi' / 'deu bang nhau' / 'moi vi N don_vi'
    thi ap cho MOI vi khong co luong rieng, danh dau chung = 1 (luong SUY tu
    mot cau chung, khong ghi canh ten).
    """
    ra: dict = {}
    if not nguyen_van or not ten_vi:
        return ra
    low_all = nguyen_van.lower()
    khac_ten = [t.lower() for t in ten_vi if t]
    for ten in ten_vi:
        if not ten:
            continue
        # 03/12/2026 (P24 §0T item 2, pilot A Dm): two shapes of an own amount after the herb name.
        #  (a) separator then amount ('Ngải cứu: 1 nắm', 'Hẹ, 1 nắm giã nát'), unless the name is itself preceded by an amount: then the number
        #      after the comma is the NEXT item's amount printed before its name ('3 lát gừng, 1 quả táo' -> Gừng must not take '1 quả').
        #  (b) no separator, up to 4 intervening words ('Chỉ xác bỏ ruột 2 lạng'); the words may not contain another herb name of the passage
        #      (else 'A B 3 lát' would give B's amount to A). Before: only 'thứ …' / 'dùng|lấy|độ|chừng' could stand between name and number,
        #      so 'Chỉ xác bỏ ruột 2 lạng' fell through to the shared 'đều 1 lạng'.
        rx_a = re.compile(re.escape(ten) + rf"\s*(?:\([^)]{{0,40}}\))?\s*[,;:]\s*(?:thứ\s+\w+\s+)?(?:dùng\s+|lấy\s+|độ\s+|chừng\s+)?"
                          rf"({SO})\s*({DON_VI_LUONG})\b(\s*rưỡi)?", re.I)
        rx_truoc = re.compile(rf"(?:^|[^\w])({SO})\s*(?:(?:{DON_VI_LUONG})\b\s*)?$", re.I)   # the name is already preceded by its own amount
        rx_b = re.compile(re.escape(ten) + rf"\s*(?:\([^)]{{0,40}}\))?\s*(?:thứ\s+\w+\s+)?((?:[^\W\d_][\w]*\s+){{0,4}}?)"
                          rf"(?:dùng\s+|lấy\s+|độ\s+|chừng\s+)?({SO})\s*({DON_VI_LUONG})\b(\s*rưỡi)?", re.I)
        chon = None
        for m in sorted(list(rx_a.finditer(nguyen_van)) + list(rx_b.finditer(nguyen_van)), key=lambda m: m.start()):
            if m.re is rx_b:
                chen = m.group(1).lower()
                if chen and any(t != ten.lower() and t not in ten.lower() and re.search(r"(?<!\w)" + re.escape(t) + r"(?!\w)", chen) for t in khac_ten):
                    continue
                if chen and not all(w in TU_MO_TA_VI for w in chen.split()):
                    continue   # only part / state / processing descriptors may stand between name and amount ('Gừng nướng rồi thêm 3 bát' is not Gừng's amount)
                so_g, dv_g, ruoi_g = m.group(2), m.group(3), m.group(4)
            else:
                if rx_truoc.search(nguyen_van[max(0, m.start() - 30):m.start()]):
                    continue   # '3 lát gừng, 1 quả táo': Gừng already has '3 lát' before it, so '1 quả' is the next item's amount
                so_g, dv_g, ruoi_g = m.group(1), m.group(2), m.group(3)
            chon = (m, so_g, dv_g, ruoi_g)
            break
        if chon:
            m, so_g, dv_g, ruoi_g = chon
            so_min, so_max = doc_so(so_g)
            if ruoi_g and so_min is not None:
                so_min, so_max = so_min + 0.5, so_max + 0.5      # "1 bat ruoi"
            ra[ten] = {"gia_tri": m.group(0).strip(), "so_min": so_min, "so_max": so_max,
                       "don_vi": dv_g.lower(), "chung": 0}
    # 01/10/2026 (P24 loi con ton, bug 6): moi cum 'đều …' chi ap cho vi nhac TRUOC no (va sau cum 'đều' lien truoc): 'Ba đậu, Hoàng liên đều 5 đồng cân …,
    # lấy hành và muối …' -> hanh, muoi, la ngai KHONG nhan luong chung; 'A, B đều 3 đồng, C, D đều 4 lạng' -> C, D nhan 4 lang (truoc: ca C, D nhan 3 dong).
    # Vi nhac lan dau sau cum 'đều' cuoi cung -> khong luong chung. Vi khong tim thay trong cau: nhan cum dau tien (cach cu).
    cac = []
    for mc in _LUONG_CHUNG.finditer(nguyen_van):
        if mc.group(2):
            so_min, so_max = doc_so(mc.group(2))
            dv = mc.group(3).lower()
            if mc.group(4) and so_min is not None:
                so_min, so_max = so_min + 0.5, so_max + 0.5
        else:
            so_min = so_max = None
            dv = ""
        cac.append((mc.start(), {"gia_tri": mc.group(0).strip(), "so_min": so_min, "so_max": so_max, "don_vi": dv, "chung": 1}))
    if cac:
        low = _chuan_dau(low_all)
        for ten in ten_vi:
            if not ten or ten in ra: continue
            q = low.find(_chuan_dau(ten.lower()))
            # 03/12/2026 (P24 §0T item 2, pilot A Dm): herb name not found in the passage -> NO shared amount (before: the first shared phrase,
            # e.g. 'mỗi vị 2 lạng rưỡi' given to 'Nước gừng' written 'nước cốt gừng' in the text; 'mỗi vị đều nhau' of a modification sentence
            # given to a base herb).
            if q < 0: continue
            hit = next(((p, d) for p, d in cac if p > q), None)
            if not hit: continue
            # 03/12/2026 (P24 §0T item 2): the shared phrase of a modification sentence ('Phương trên thêm A, B, mỗi vị đều nhau') covers only
            # herbs named in that sentence, not base herbs named earlier.
            s, gia_giam = _cau_gia_giam(low, hit[0])
            if gia_giam and q < s: continue
            ra[ten] = dict(hit[1])
    return ra
