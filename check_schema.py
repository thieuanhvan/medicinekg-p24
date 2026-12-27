"""Kiem toan bo rang buoc luoc do tren ba tep CSV. Chay truoc moi lan nop hay xuat ban.

Vi sao de o day chu khong de trong co so du lieu:

  - Rang buoc "moi canh phai co ma_nguon va trang" trong Neo4j la existence constraint,
    ma existence constraint chi co o ban Enterprise. Ban Community khong lam duoc.

  - Rang buoc "canh hang A phai neu ten it nhat mot thu tich khac xac nhan" thi khong
    co so du lieu nao dien ta duoc. Do la luat cua mien, khong phai luat cua luoc do.

  - Rang buoc "canh DIEU_TRI_BANG phai di tu CHUNG sang PHUONG" thi Neo4j Community
    cung khong ep duoc.

Vay nen noi CSV khong co rang buoc la khong dung. Rang buoc nam o day, va o day thi
manh hon nhung gi mot co so du lieu mien phi cho duoc.

Chay:  python check_schema.py
Ra:    ma thoat 0 neu sach, 1 neu co loi.
"""

from __future__ import annotations

import csv
import sys

for _luong in (sys.stdout, sys.stderr):
    try:
        _luong.reconfigure(encoding="utf-8-sig")
    except (AttributeError, ValueError):
        pass
import unicodedata
from collections import Counter
from pathlib import Path

# Mac dinh kiem bo trich tay. Truyen ten thu muc con de kiem bo khac:
#     python check_schema.py may_trich
import sys as _sys
_BO = _sys.argv[1] if len(_sys.argv) > 1 else "curated"
GOC = Path(__file__).parent / ("legacy/data" if _BO in ("may_trich", "thu_nghiem") else "data") / _BO   # bo P21 doi vao legacy/ 15/09/2026

HANG_HOP_LE = {"A", "B", "C", "D"}
CACH_LAY_HOP_LE = {"trich_tay", "suy_dien", "may_sinh", "crawl"}   # crawl: v11 nguon web tracuuduoclieu.vn
# Nhan goc: nhan do CHINH VAN BAN GOC dat, khong phai nhan nguoi bien tap gan.
# Chot tu vung 08/09/2026 sau khi doc 99 tieu de muc chung cua ca hai bo. Truoc
# do tep nay nhan {kinh_tri, kinh_nghiem} con schema.sql nhan {kinh_tri,
# truyen_tri}: HAI BO KIEM KHONG DONG Y VOI NHAU, va sach thi dung it nhat ba
# kieu mo dau. Chua ben nao dung.
#
# Sach tu dinh nghia o "Cach trinh bay va su dung", muc 3: kinh tri la phuong DA
# KINH NGHIEM, truyen tri la phuong THU THAP TU TRUYEN MIENG.
#
#   kinh_tri     tieu de co chu "kinh tri"
#   truyen_tri   tieu de co chu "truyen tri" hoac "truyen phuong"
#   kinh_nghiem  tieu de co chu "kinh nghiem"
#   khong_ghi    tieu de KHONG mang nhan nao
#
# Gia tri thu tu la quan trong nhat va la thu vua sua duoc: truoc 08/09 bo may
# trich gan cung "kinh_tri" cho ca 579 canh, tuc lay mot nhan lam mac dinh roi
# nuot mat truong hop van ban khong dat nhan. Van ban IM LANG khac han van ban
# NOI "kinh tri", va lech nay cung loai voi `chua_tra` so voi `nhan_chung`.
#
# Chuyen "kinh nghiem" co phai la mot voi "kinh tri" khong la cau hoi cua nguoi
# bien tap. Ghi dung chu sach viet; muon gop thi ghi lai thanh mot thay doi du
# lieu, dung gop ngam.
NHAN_GOC_HOP_LE = {"kinh_tri", "truyen_tri", "kinh_nghiem", "khong_ghi"}

DAU_HIEU_NHAN = (
    ("kinh nghiem", "kinh_nghiem"),
    ("truyen phuong", "truyen_tri"),
    ("truyen tri", "truyen_tri"),
    ("kinh tri", "kinh_tri"),
)
# Bang chung thuc doc lap, tach ra khoi edges.csv ngay 08/09/2026.
CACH_TRA_HOP_LE = {"theo_benh", "theo_chung"}
VAI_TRO_HOP_LE = {"nguon_trich", "nhan_chung", "ban_in_khac", "chua_tra", "nguon_chuan"}   # nguon_chuan: chuan/kho ngoai nap bang script (16/09/2026)
# Duong dung, them 08/09/2026.
# Ly do them: chuong Tieu khat toan thuoc uong nen quy tac cu khong lo ra cho hong.
# Doc them bon chuong khac thay co thuoc thoi vao mui, nhet bang lua, dap, bo, xoa,
# chuom. Quy tac cu "vat lieu nao di vao nguoi benh thi la vi thuoc" khong phan xu
# duoc nhung truong hop ay. Xem docs_chon_ngu_lieu.md.
# Tu vung duong dung LAY TU BO KIEM BAN GHI (ndth_page_record.DUONG_DUNG_HOP_LE), cong
# mot token khoa tu choi: "ngoai_tu_vung" = da doc, co duong dung, tap gia tri
# khong chua (bo nap ghi token nay tu co `duong_dung_ngoai_tu_vung`). Dong bo
# 12/09/2026 - truoc do bo kiem nay giu mot ban sao cu (11 gia tri) va bao sai
# 35 canh voi cac gia tri them sau (cuu, dan, tam, rac, phun).
try:
    from ndth_page_record import VAI_TRO_VI_HOP_LE
except ImportError:  # pragma: no cover
    VAI_TRO_VI_HOP_LE = set()
try:
    from ndth_page_record import DONG_TAC_THU_THUAT_HOP_LE
except ImportError:  # pragma: no cover
    DONG_TAC_THU_THUAT_HOP_LE = set()
try:
    from ndth_page_record import CAM_KY_HOP_LE, CHU_THE_HOP_LE, DIEU_KIEN_HOP_LE
except ImportError:  # pragma: no cover
    CAM_KY_HOP_LE = CHU_THE_HOP_LE = DIEU_KIEN_HOP_LE = set()
try:
    from ndth_page_record import NGUOI_LAM_HOP_LE, NGUOI_NHAN_HOP_LE
except ImportError:
    NGUOI_LAM_HOP_LE = NGUOI_NHAN_HOP_LE = set()
try:
    from ndth_page_record import DUONG_DUNG_HOP_LE as _DD_BAN_GHI
    DUONG_DUNG_HOP_LE = set(_DD_BAN_GHI) | {"ngoai_tu_vung", "khong_ghi"}
except ImportError:
    DUONG_DUNG_HOP_LE = {"uong", "ngam", "dap", "bo", "xoa", "chuom", "thoi", "nhet",
                         "nho", "xong", "rua", "rac", "dan", "tam", "phun", "cuu",
                         "ngoai_tu_vung", "khong_ghi"}

# (predicate, loai nut nguon, loai nut dich)
KIEU_CANH = {
    # TACH TIEU DE MUC (14/09/2026): muc thuoc chuong/benh; muc co trieu chung
    # (tach tu tieu de bang dau phay, cach_lay = suy_dien, nguyen van o cot tieu_de).
    "THUOC_BENH": ("CHUNG", "BENH"),
    "CO_TRIEU_CHUNG": (("CHUNG", "THE"), ("TRIEU_CHUNG",)),
    "THE_CUA": ("THE", "BENH"),   # the (thuong/trung/ha tieu) cua chuong, trich tay (14/09/2026)
    "CHUAN_HOA": (("TRIEU_CHUNG", "VI_THUOC", "BENH"), ("KHAI_NIEM_TC", "KHAI_NIEM_VI", "KHAI_NIEM_BENH")),   # tu vung trieu chung / vi thuoc / benh (14/09/2026)
    "THAY_THE": ("KHAI_NIEM_VI", "KHAI_NIEM_VI"),   # vi Nam dung thay vi Bac, sach tu neu (Hong Nghia, v4 15/09/2026)
    "QUY_KINH": ("VI_THUOC", "KINH_LAC"),           # vi thuoc -> kinh mach (quy kinh), vai_tro dan_kinh / vao (v18 30/09/2026)
    "TAC_DONG_KINH": ("VI_THUOC", "KINH_LAC"),      # v18 30/09/2026 (L3): vi bo / ta / on / luong kinh (Hong Nghia) - tac dong len kinh, khong phai quy kinh
    "TUONG_TAC": ("VI_THUOC", "VI_THUOC"),          # v12 20:30 lop duoc luan: vi -> vi (so / o / phan / sat / giai_doc / ky / hop_dung)
    "CHU_TRI": ("VI_THUOC", ("TRIEU_CHUNG", "BENH")),   # v12 20:30: Chu dung cua duoc luan, vi -> trieu chung / benh nhu in
    "XEP_CHUONG_SACH": ("VI_THUOC", "BENH"),   # v20 03/12/2026 (P24 R1 item 4): muc DTL -> chuong sach BENH_DTL_CH_* (truoc day CHU_TRI)
    "XEP_NHOM_BANG": ("VI_THUOC", "BENH"),   # v20 03/12/2026 (P24 §0W.5 item 4): Do Tat Loi bang VIII, vi -> nhom bang tra in (truoc day CHU_TRI)
    "DIEU_TRI_BANG": ("CHUNG", "PHUONG"),
    "GOM": ("PHUONG", "VI_THUOC"),
    # Hai loai canh phuong toi phuong, them 08/09/2026.
    # Ly do: sach co cho mot phuong DAN TOI mot phuong khac. Truoc khi co hai
    # loai nay thi khong co cach nao ghi lai, ngoai viec bia ra mot vi thuoc gia
    # mang ten phuong kia, tuc gan sai loai thuc the.
    #   DUNG_KEM_PHUONG  phuong A bao dung kem phuong B
    #                    vd Dau bung muc 14: "lien uong thang Tu nghich thi yen"
    #   BIEN_THE_CUA     phuong A la bien the cua phuong B, sach noi thang
    #                    vd Benh mui muc 9: "Y phuong tren, nhung khong dung Luu hoang"
    "DUNG_KEM_PHUONG": ("PHUONG", "PHUONG"),
    "BIEN_THE_CUA": ("PHUONG", "PHUONG"),
    # Lop PHEP CHUA, them 09/09/2026.
    #
    # Ly do: chuoi suy luan trong cac demo cua thay Phuc di Trieu chung -> Bat
    # cuong -> PHEP CHUA -> Bai thuoc, con luoc do nay chi co Chung -> Phuong ->
    # Vi. Bat cuong thi KHONG duoc them: sach khong noi, them vao la bia. Nhung
    # phep chua thi sach CO noi - trang in 88 chuong Uon van: "Phep tri nen theo
    # cach tri chung phong khong ngoai 3 phep han, ha va hoa giai". Cho toi truoc
    # hom nay nhung cau ay bi nem vao `ghi_chu` dang van xuoi vi luoc do khong co
    # cho, tuc mat du lieu co that o dung cai lop dang can.
    #
    # Chi ghi KHI SACH NOI RA. Khong suy tu bai thuoc ra phep chua.
    "THEO_PHEP": ("CHUNG", "PHEP_CHUA"),
    # Lop BIEN TAP 2007 (12/09/2026): chan trang cua nguoi bien tap noi ve mot
    # vi. Nguon la nut CHU_THICH_BIEN_TAP, KHONG phai CHUNG hay PHUONG - de
    # khong ai doc "Ban mieu cam uong" thanh loi cua Tue Tinh.
    "CHU_THICH_CHO": ("CHU_THICH_BIEN_TAP", "VI_THUOC"),
    # BAC (12/09/2026): source NOI NGUOC target. Nguon la PHUONG (bai dung thu
    # bi cam) hoac CHU_THICH_BIEN_TAP (chan trang phu nhan bai); dich la PHUONG
    # (bai giu loi cam) hoac CHUNG (muc giu danh sach cam). Nhieu cap loai, nen
    # kiem rieng ben duoi chu khong qua bang nay.
    "BAC": (("PHUONG", "CHU_THICH_BIEN_TAP"), ("PHUONG", "CHUNG")),
    # THAM_CHIEU (12/09/2026): source TRO toi target. Nguon: bai, muc chi co loi
    # tro, hay chan trang; dich: bai, muc, hay chan trang (thang Tu nghich chi
    # co cong thuc o chan trang cua nguoi bien tap).
    "THAM_CHIEU": (("PHUONG", "CHUNG", "CHU_THICH_BIEN_TAP"), ("PHUONG", "CHUNG", "CHU_THICH_BIEN_TAP")),
}
TOA_DO_HOP_LE = {"so_muc", "so_phuong", "so_trang", "ten_bai", "chu_thich", "o_tren"}

LOP_HOP_LE = {"tac_gia", "bien_tap_2007", "doi_sau", "bien_tap_1980", "trang_web"}   # bien_tap_1980: chu thich ban HNTY 1980 (Le Tran Duc), v10 16/09/2026   # doi_sau: muc XXIII cua tu dien NDTH (nguoi doi sau chep them, chu 15 ban 2007)
QUY_KINH_VAI_TRO = {"dan_kinh", "vao"}   # ENTERS_MERIDIAN.role (v4 pha C 15/09/2026; vao = chi noi "vao kinh", Do Tat Loi 22/09); v18 30/09/2026: bo/ta/on/luong -> TAC_DONG_KINH
TAC_DONG_KINH_VAI_TRO = {"bo", "ta", "on", "luong"}   # ACTS_ON_MERIDIAN.role (code list meridian_action)
BANG_CHUNG_HOP_LE = {"heuristic", "dictionary_499", "author_asserted", "reviewer", "site_name", "scientific_name", "gbif_key"}   # site_name / scientific_name: v11 web   # NORMALISED_TO.evidence (v4 15/09/2026)


def bo_dau(t: str) -> str:
    """Bo dau tieng Viet. Bo curated ghi co dau, bo may_trich ghi khong dau."""
    t = unicodedata.normalize("NFD", t)
    t = "".join(c for c in t if unicodedata.category(c) != "Mn")
    return t.replace("\u0111", "d").replace("\u0110", "D").lower()


def nhan_goc_tu_tieu_de(ten: str) -> str:
    t = bo_dau(ten)
    for dau, gia_tri in DAU_HIEU_NHAN:
        if dau in t:
            return gia_tri
    return "khong_ghi"


def tien_to(nid: str) -> str:
    """Ma benh lay tu tien to node_id cua nut CHUNG.
    curated: CHUNG_TK_M01 -> TK ; may_trich: BM_C01 -> BM
    """
    phan = nid.split("_")
    if phan[0] == "CHUNG" and len(phan) >= 3:
        return phan[1]
    return phan[0]


def main() -> None:
    N = {r["node_id"]: r for r in csv.DictReader((GOC / "nodes.csv").open(encoding="utf-8-sig"))}
    E = list(csv.DictReader((GOC / "edges.csv").open(encoding="utf-8-sig")))
    NG = {r["ma_nguon"]: r for r in csv.DictReader((GOC / "sources.csv").open(encoding="utf-8-sig"))}
    TD = {r["ma_tham_dinh"] for r in csv.DictReader((GOC / "verification.csv").open(encoding="utf-8-sig"))}

    loi: list[str] = []

    def bat(dieu_kien: bool, thong_bao: str) -> None:
        if not dieu_kien:
            loi.append(thong_bao)

    # --- nut ---------------------------------------------------------------
    dem_id = Counter(r["node_id"] for r in
                     csv.DictReader((GOC / "nodes.csv").open(encoding="utf-8-sig")))
    for nid, n in dem_id.items():
        bat(n == 1, f"node_id trung {n} lan: {nid}")
    for nid, r in N.items():
        bat(bool(r.get("ten_vi")), f"nut thieu ten_vi: {nid}")
        bat(r["entity_type"] in {"CHUNG", "PHUONG", "VI_THUOC", "PHEP_CHUA",
                                 "CHU_THICH_BIEN_TAP", "BENH", "TRIEU_CHUNG", "KHAI_NIEM_TC", "THE", "KHAI_NIEM_VI", "KHAI_NIEM_BENH",
                                 "LY_LUAN", "KINH_LAC"},   # v4 pha C (Hong Nghia y luan, 12 kinh)
            f"entity_type la: {nid} = {r['entity_type']}")

    # --- canh --------------------------------------------------------------
    thay = set()
    for i, e in enumerate(E, 1):
        # BAC phan biet theo can_cu (mot bai bac hai loi cam); QUY_KINH theo vai_tro (Dai hoang vua ta vua luong cung mot kinh) - v4 pha C
        khoa = (e["source"], e["predicate"], e["target"]) + ((e.get("can_cu", ""),) if e["predicate"] == "BAC" else (e.get("vai_tro", ""),) if e["predicate"] in ("QUY_KINH", "TAC_DONG_KINH") else ())
        bat(khoa not in thay, f"canh {i}: trung lap {khoa}")
        thay.add(khoa)

        bat(e["source"] in N, f"canh {i}: source khong co trong nodes.csv: {e['source']}")
        bat(e["target"] in N, f"canh {i}: target khong co trong nodes.csv: {e['target']}")
        bat(e["predicate"] in KIEU_CANH, f"canh {i}: predicate la: {e['predicate']}")

        # Kieu hai dau canh phai dung. Day la thu Neo4j Community khong ep duoc.
        if e["predicate"] in KIEU_CANH and e["source"] in N and e["target"] in N:
            can_s, can_t = KIEU_CANH[e["predicate"]]
            if isinstance(can_s, tuple):
                bat(N[e["source"]]["entity_type"] in can_s,
                    f"canh {i}: {e['predicate']} phai di tu {can_s}")
                bat(N[e["target"]]["entity_type"] in can_t,
                    f"canh {i}: {e['predicate']} phai toi {can_t}")
                if e["predicate"] == "CHUAN_HOA":   # tung lop di voi dung lop khai niem cua no
                    cap = {"TRIEU_CHUNG": "KHAI_NIEM_TC", "VI_THUOC": "KHAI_NIEM_VI", "BENH": "KHAI_NIEM_BENH"}
                    bat(cap.get(N[e["source"]]["entity_type"]) == N[e["target"]]["entity_type"],
                        f"canh {i}: CHUAN_HOA {N[e['source']]['entity_type']} phai toi {cap.get(N[e['source']]['entity_type'])}")
                continue
            bat(N[e["source"]]["entity_type"] == can_s,
                f"canh {i}: {e['predicate']} phai di tu {can_s}, dang tu "
                f"{N[e['source']]['entity_type']}")
            bat(N[e["target"]]["entity_type"] in (can_t if isinstance(can_t, tuple) else (can_t,)),   # 18/09: dich co the la bo (CHU_TRI -> TRIEU_CHUNG | BENH)
                f"canh {i}: {e['predicate']} phai toi {can_t}, dang toi "
                f"{N[e['target']]['entity_type']}")

        # Lop xuat xu. Day la ly do bai ton tai, nen thieu mot truong la loi nang.
        for truong in ("ma_nguon", "quyen", "trang", "cach_lay", "nhan_goc"):
            bat(bool(e.get(truong)), f"canh {i}: thieu {truong}")

        bat(e["ma_nguon"] in NG, f"canh {i}: ma_nguon khong co trong sources.csv: {e['ma_nguon']}")
        bat("hang_bc" not in e, f"canh {i}: cot hang_bc da bo 16/09/2026 (hang suy dan tu corroboration.csv)")
        bat(e["cach_lay"] in CACH_LAY_HOP_LE, f"canh {i}: cach_lay la: {e['cach_lay']}")
        bat(e["nhan_goc"] in NHAN_GOC_HOP_LE, f"canh {i}: nhan_goc la: {e['nhan_goc']}")

        # Lop noi (12/09/2026): moi canh phai khai; canh tu chan trang la
        # bien_tap_2007, moi canh khac la tac_gia. Khong co canh nao "khong ro".
        lop = e.get("lop") or ""
        bat(lop in LOP_HOP_LE, f"canh {i}: lop la: {lop!r}")
        if e["predicate"] == "BAC":
            bat(lop == ("bien_tap_2007" if N[e["source"]]["entity_type"] == "CHU_THICH_BIEN_TAP" else "tac_gia"),
                f"canh {i}: BAC tu {N[e['source']]['entity_type']} mang lop {lop!r}")
            bat(e.get("can_cu", "") != "" and e.get("ly_do", "").strip() != "",
                f"canh {i}: BAC thieu can_cu / ly_do")
            bat(e["cach_lay"] in ("trich_tay", "suy_dien"), f"canh {i}: BAC cach_lay {e['cach_lay']!r}")
        elif e["predicate"] == "THAM_CHIEU":
            bat(lop == ("bien_tap_2007" if N[e["source"]]["entity_type"] == "CHU_THICH_BIEN_TAP" else "tac_gia"),
                f"canh {i}: THAM_CHIEU tu {N[e['source']]['entity_type']} mang lop {lop!r}")
            bat(e.get("toa_do") in TOA_DO_HOP_LE, f"canh {i}: THAM_CHIEU toa_do {e.get('toa_do')!r}")
            bat(e.get("giai_duoc") in ("0", "1"), f"canh {i}: THAM_CHIEU giai_duoc {e.get('giai_duoc')!r}")
            # Con tro khong giai duoc thi dich la DU KIEN -> phai la suy_dien; giai
            # duoc thi la trich_tay. Hai cot khong duoc noi nguoc nhau.
            bat((e.get("giai_duoc") == "1") == (e["cach_lay"] == "trich_tay"),
                f"canh {i}: THAM_CHIEU giai_duoc={e.get('giai_duoc')} nhung cach_lay={e['cach_lay']}")
            bat(e.get("ly_do", "").strip() != "", f"canh {i}: THAM_CHIEU thieu ly_do (ghi chu)")
        elif e["predicate"] == "CHUAN_HOA":
            # v4 (15/09/2026): moi canh chuan hoa khai bang_chung; author_asserted phai chi ra cap Hong Nghia trong can_cu
            bat(e.get("bang_chung") in BANG_CHUNG_HOP_LE, f"canh {i}: CHUAN_HOA bang_chung {e.get('bang_chung')!r}")
            bat(e.get("bang_chung") != "author_asserted" or "HNGTYT_TT501:HN_C" in e.get("can_cu", ""),
                f"canh {i}: CHUAN_HOA author_asserted nhung can_cu khong tro cap Hong Nghia")
            bat(not e.get("ly_do") and not e.get("toa_do") and not e.get("giai_duoc"), f"canh {i}: CHUAN_HOA khong duoc mang ly_do / toa_do / giai_duoc")
        elif e["predicate"] == "BIEN_THE_CUA":
            # v4 pha B: bien the co dieu kien (NDTH: dieu_kien_bien_the; Hong Nghia: gia_giam) va ly_do (muc dich / 'tuc X gia giam'); khong mang can_cu / toa_do / giai_duoc
            bat(not e.get("can_cu") and not e.get("toa_do") and not e.get("giai_duoc") and not e.get("bang_chung"), f"canh {i}: BIEN_THE_CUA khong duoc mang can_cu / toa_do / giai_duoc / bang_chung")
        elif e["predicate"] in ("QUY_KINH", "TAC_DONG_KINH"):
            bat(not e.get("can_cu") and not e.get("toa_do") and not e.get("giai_duoc") and not e.get("bang_chung") and not e.get("dieu_kien"), f"canh {i}: QUY_KINH khong duoc mang can_cu / toa_do / giai_duoc / bang_chung / dieu_kien")
        elif e["predicate"] == "CHU_TRI":
            # v13 18/09 (Do Tat Loi bang VIII): vi -> nhom benh; ly_do = trang muc sach cua vi + doi chieu Muc luc (INDICATED_FOR.reason); vai_tro rong khi bang khong noi chu tri / kiem tri
            # 21/09 21:10: trang tracuuduoclieu.vn -> trieu chung / benh in tach tu dong 'Cong dung' (load_graph.tach_chi_dinh): lop trang_web, cach_lay suy_dien, ly_do ghi nguon cau
            bat(lop == ("trang_web" if e["quyen"] == "TCDL" else "tac_gia"), f"canh {i}: CHU_TRI mang lop {lop!r}")
            bat(not e.get("can_cu") and not e.get("toa_do") and not e.get("giai_duoc") and not e.get("bang_chung"), f"canh {i}: CHU_TRI khong duoc mang can_cu / toa_do / giai_duoc / bang_chung")
            bat(e["cach_lay"] == ("suy_dien" if e["quyen"] == "TCDL" else "trich_tay"), f"canh {i}: CHU_TRI cach_lay {e['cach_lay']!r}")
            bat(not e["target"].startswith("BENH_DTL_CH_") or e.get("trang_thai_dong", "active") != "active", f"canh {i}: CHU_TRI toi chuong sach {e['target']} - dung XEP_CHUONG_SACH (v20 03/12/2026)")
        elif e["predicate"] == "XEP_CHUONG_SACH":
            bat(lop == "tac_gia" and e["quyen"] == "DTL" and e["cach_lay"] == "trich_tay", f"canh {i}: XEP_CHUONG_SACH lop / quyen / cach_lay {lop!r} {e['quyen']!r} {e['cach_lay']!r}")
            bat(e["source"].startswith("DTL_") and e["target"].startswith("BENH_DTL_CH_"), f"canh {i}: XEP_CHUONG_SACH phai la muc DTL_ -> chuong BENH_DTL_CH_: {e['source']} -> {e['target']}")
            bat(not e.get("can_cu") and not e.get("toa_do") and not e.get("giai_duoc") and not e.get("bang_chung"), f"canh {i}: XEP_CHUONG_SACH khong duoc mang can_cu / toa_do / giai_duoc / bang_chung")
        elif e["predicate"] == "XEP_NHOM_BANG":
            # v20 03/12/2026: bang VIII Do Tat Loi chi noi vi THUOC nhom bang tra (khong noi chu tri); trich tay, lop tac_gia, dich la nhom BENH_DTL_*
            bat(lop == "tac_gia" and e["quyen"] == "DTL" and e["cach_lay"] == "trich_tay", f"canh {i}: XEP_NHOM_BANG lop / quyen / cach_lay {lop!r} {e['quyen']!r} {e['cach_lay']!r}")
            bat(e["target"].startswith("BENH_DTL_"), f"canh {i}: XEP_NHOM_BANG dich khong phai nhom bang VIII: {e['target']}")
            bat(not e.get("can_cu") and not e.get("toa_do") and not e.get("giai_duoc") and not e.get("bang_chung"), f"canh {i}: XEP_NHOM_BANG khong duoc mang can_cu / toa_do / giai_duoc / bang_chung")
        elif e["predicate"] == "THAY_THE":
            # v4: lop theo ai noi (chu thich 2007 hay cau phu); phai co can_cu (cho neu) va ly_do (nguyen van tom tat); nguon Hong Nghia
            bat(e.get("can_cu", "").startswith("HNGTYT_TT501:") and e.get("ly_do", "").strip() != "", f"canh {i}: THAY_THE thieu can_cu HNGTYT / ly_do")
            bat(e["cach_lay"] == "trich_tay", f"canh {i}: THAY_THE cach_lay {e['cach_lay']!r}")
            bat(e["source"] != e["target"], f"canh {i}: THAY_THE tro ve chinh no")
        else:
            bat(lop == ("bien_tap_2007" if e["predicate"] == "CHU_THICH_CHO" else ("trang_web" if e["ma_nguon"] == "TRACUUDUOCLIEU" else "tac_gia")),
                f"canh {i}: {e['predicate']} mang lop {lop!r}")
            bat(not e.get("can_cu") and not e.get("ly_do") and not e.get("toa_do") and not e.get("giai_duoc"),
                f"canh {i}: {e['predicate']} khong duoc mang can_cu / ly_do / toa_do / giai_duoc")
            bat(not e.get("bang_chung"), f"canh {i}: {e['predicate']} khong duoc mang bang_chung")
            bat(not e.get("dieu_kien"), f"canh {i}: {e['predicate']} khong duoc mang dieu_kien")

        # Canh phuong toi phuong khong duoc tro ve chinh no.
        if e["predicate"] in ("DUNG_KEM_PHUONG", "BIEN_THE_CUA"):
            bat(e["source"] != e["target"],
                f"canh {i}: {e['predicate']} tro ve chinh no: {e['source']}")

        # Duong dung: bat buoc va phai thuoc tu vung tren voi canh GOM,
        # phai de trong voi canh DIEU_TRI_BANG vi duong dung thuoc ve quan he
        # phuong voi vi thuoc, khong thuoc ve quan he chung voi phuong.
        dd = (e.get("duong_dung") or "").strip()
        if e["predicate"] == "GOM":
            bat(dd != "", f"canh {i}: canh GOM thieu duong_dung")
            if dd:
                bat(all(x in DUONG_DUNG_HOP_LE for x in dd.split(";")),
                    f"canh {i}: duong_dung la: {dd}")
        else:
            bat(dd == "", f"canh {i}: canh {e['predicate']} khong duoc co duong_dung")
        # Hai ngoi cua hanh dong (12/09/2026): tren canh GOM, bat buoc va thuoc
        # tu vung cua bo kiem ban ghi; ngoi_ghi la '0' hoac '1'.
        if e["predicate"] == "GOM":
            for cot, hl in (("nguoi_lam", NGUOI_LAM_HOP_LE), ("nguoi_nhan", NGUOI_NHAN_HOP_LE)):
                gt = (e.get(cot) or "").strip()
                bat(gt != "", f"canh {i}: canh GOM thieu {cot}")
                if gt and hl:
                    bat(all(x in hl for x in gt.split(";")), f"canh {i}: {cot} la: {gt}")
            bat((e.get("ngoi_ghi") or "") in ("0", "1"), f"canh {i}: ngoi_ghi la: {e.get('ngoi_ghi')}")
        # Luong vat lieu (12/09/2026): chi tren GOM; co luong thi luong_chung
        # phai la 0/1; khong luong thi bon cot kia trong.
        lq = e.get("luong", "")
        if e["predicate"] == "GOM":
            if lq:
                bat(e.get("luong_chung") in ("0", "1"), f"canh {i}: luong_chung {e.get('luong_chung')!r}")
            else:
                bat(not any(e.get(c) for c in ("luong_so_min", "luong_so_max", "luong_don_vi", "luong_chung")),
                    f"canh {i}: khong co luong ma co so/don vi")
        else:
            bat(not lq, f"canh {i}: {e['predicate']} khong duoc mang luong")
        # Vai tro cua lan nhac (12/09/2026): tren canh GOM bat buoc, thuoc tu vung
        # cua bo kiem ban ghi (ke ca `chua_xet`); vai_tro_ghi la '0' (suy) hay '1'
        # (ghi tay). Canh khac khong duoc mang.
        vt = (e.get("vai_tro") or "").strip()
        if e["predicate"] == "QUY_KINH":
            bat(vt in QUY_KINH_VAI_TRO, f"canh {i}: QUY_KINH vai_tro {vt!r}")
        elif e["predicate"] == "TAC_DONG_KINH":
            bat(vt in TAC_DONG_KINH_VAI_TRO, f"canh {i}: TAC_DONG_KINH vai_tro {vt!r}")
        elif e["predicate"] == "GOM":
            bat(vt != "", f"canh {i}: canh GOM thieu vai_tro")
            if vt and VAI_TRO_VI_HOP_LE:
                bat(vt in VAI_TRO_VI_HOP_LE, f"canh {i}: vai_tro la: {vt}")
            bat((e.get("vai_tro_ghi") or "") in ("0", "1"),
                f"canh {i}: vai_tro_ghi la: {e.get('vai_tro_ghi')}")
        elif e["predicate"] == "CHU_TRI":
            # 01/10/2026 (v19, P24 loi con ton bug 4): INDICATED_FOR.role = code list indication_role (schema_physical); 'phi_y_te' = cong dung phi y te (duoc ca, tru sau)
            bat(vt in ("", "chu_tri", "kiem_tri", "don_phuong", "phi_y_te"), f"canh {i}: CHU_TRI vai_tro {vt!r}")
        else:
            bat(vt == "", f"canh {i}: canh {e['predicate']} khong duoc co vai_tro")

        # Cot ma_nguon_chung_thuc da ra bang rieng ngay 08/09/2026. Xem
        # di_tru_chung_thuc.py. Con sot lai tren canh la loi di tru.
        for bo_roi in ("ma_nguon_chung_thuc", "vi_tri_chung_thuc"):
            bat(bo_roi not in e,
                f"canh {i}: cot {bo_roi} da chuyen sang corroboration.csv, khong duoc de lai")

        # Hang A muc CANH: hien KHONG khang dinh duoc, va day la mot KET QUA chu
        # khong phai mot han che ky thuat. Thu tich khac chung thuc duoc mot VI THUOC
        # cho mot BENH; khong thu tich nao chung thuc duoc mot bai thuoc vo danh mang
        # ma do chinh nhom dat. Khi nao ngu lieu co phuong CO TEN, vi du thang Tu
        # nghich trong bo may_trich, thi dung bang chung thuc muc canh rieng roi mo
        # lai luat nay.

        if e.get("ma_tham_dinh"):
            bat(e["ma_tham_dinh"] in TD,
                f"canh {i}: ma_tham_dinh khong co trong verification.csv: {e['ma_tham_dinh']}")

    # --- nhan goc phai KHOP voi tieu de muc chung -------------------------
    # Day la luat manh nhat co the dat cho truong nay, va no bat duoc dung loi
    # vua sua ngay 08/09: bo trich gan cung mot gia tri cho moi canh. Suy lai
    # nhan tu ten muc chung roi so voi gia tri da luu; lech la loi.
    #
    # Khong he quan tri nao ep duoc luat nay: no doi doc MOT COT CHU o BANG KHAC
    # roi ap mot quy tac chuoi len do.
    # Mot phuong CO THE thuoc NHIEU muc chung. Truoc 08/09/2026 dong duoi day la
    # mot dict, tuc AM THAM lay muc ghi sau cung lam chu - va no chi khong lo ra
    # vi trong bo trich tay moi phuong deu co dung mot muc. Bo nap P25 lam lo ra
    # ngay: phuong CO TEN "Huong to am" duoc sach chep o hai chuong khac nhau,
    # nen no co HAI muc chu, moi muc mot nhan goc.
    #
    # Do la mot cau hoi cua LUOC DO chu khong phai loi du lieu: `nhan_goc` la
    # nhan cua loi KE DON (muc noi "kinh tri" hay "truyen tri"), con canh GOM lai
    # phat bieu mot su that ve BAI THUOC ("phuong nay gom vi kia") - thu khong
    # thuoc ve muc nao ca. Chua sua luoc do; o day chi thoi khong noi doi nua:
    # phuong nhieu chu thi BAO CAO, va khong ap luat nhan goc len canh cua no.
    muc_cua_phuong: dict[str, set[str]] = {}
    for e in E:
        if e["predicate"] == "DIEU_TRI_BANG":
            muc_cua_phuong.setdefault(e["target"], set()).add(e["source"])
    nhieu_chu = {p: m for p, m in muc_cua_phuong.items() if len(m) > 1}
    if nhieu_chu:
        print(f"  {len(nhieu_chu)} phuong thuoc NHIEU MUC CHUNG "
              f"(luat nhan_goc khong ap duoc, xem ghi chu trong ma):")
        for p, m in sorted(nhieu_chu.items()):
            print(f"    {p}  <-  {', '.join(sorted(m))}")
    for i, e in enumerate(E, 1):
        if e["predicate"] in ("BAC", "CHU_THICH_CHO", "THAM_CHIEU"):
            continue          # khong phai canh ke don: nhan_goc = khong_ghi la dung
        if e["predicate"] == "DIEU_TRI_BANG":
            mc = e["source"]
        else:
            chu = muc_cua_phuong.get(e["source"]) or set()
            if len(chu) != 1:
                continue
            mc = next(iter(chu))
        if not mc or mc not in N:
            continue
        can = nhan_goc_tu_tieu_de(N[mc].get("ten_vi") or N[mc]["node_name"])
        bat(e["nhan_goc"] == can,
            f"canh {i}: nhan_goc luu {e['nhan_goc']!r} nhung tieu de muc {mc} "
            f"cho ra {can!r}")

    # --- chung thuc doc lap, bang rieng -----------------------------------
    # Khoa (ma_benh, ma_vi, ma_nguon). Truoc 08/09/2026 phan nay la hai cot tren
    # edges.csv, phu thuoc vao (benh, vi thuoc) chu khong vao khoa cua canh, tuc
    # vi pham dang chuan 3. Luat "cung vi thuoc cung thu tich thi vi tri phai giong
    # nhau o moi canh" tung nam o day da BO: bang rieng lam no vo nghia.
    CT = list(csv.DictReader((GOC / "corroboration.csv").open(encoding="utf-8-sig")))
    # 16/09/2026: ma benh = nut BENH qua canh THUOC_BENH (id da co ten day du); tien_to() chi con cho bo cu.
    benh_cua_chung = {e["source"]: e["target"] for e in E if e["predicate"] == "THUOC_BENH"}
    benh_cua_phuong = {e["target"]: benh_cua_chung.get(e["source"], tien_to(e["source"]))
                       for e in E if e["predicate"] == "DIEU_TRI_BANG"}
    vi_cua_benh: dict[str, set[str]] = {}
    for e in E:
        if e["predicate"] == "GOM":
            b = benh_cua_phuong.get(e["source"])
            if b:
                vi_cua_benh.setdefault(b, set()).add(e["target"])

    thay_ct = set()
    for j, r in enumerate(CT, 1):
        b, vi, ma = r["ma_benh"], r["ma_vi"], r["ma_nguon"]

        # 1. hai dau cua cap phai co that
        bat(b in vi_cua_benh, f"chung_thuc {j}: ma_benh khong co canh nao: {b}")
        bat(vi in N, f"chung_thuc {j}: ma_vi khong co trong nodes.csv: {vi}")
        if vi in N:
            bat(N[vi]["entity_type"] == "VI_THUOC",
                f"chung_thuc {j}: {vi} khong phai VI_THUOC ma la {N[vi]['entity_type']}")

        # 2. thu tich phai co that, va 3. phai dung vai tro nhan chung.
        #    NDTH_TB la BAN IN KHAC cua CUNG tac pham: dem no lam nhan chung thi
        #    hai lan in cua mot cuon sach hoa ra hai nguon doc lap, tuc la sai.
        bat(ma in NG, f"chung_thuc {j}: ma_nguon khong co trong sources.csv: {ma}")
        if ma in NG:
            vt = NG[ma].get("vai_tro", "")
            bat(vt == "nhan_chung",
                f"chung_thuc {j}: {ma} co vai_tro {vt!r}, chi thu tich vai_tro "
                f"'nhan_chung' moi duoc lam nhan chung doc lap")

        # 4. khong trung bo ba
        khoa_ct = (b, vi, ma)
        bat(khoa_ct not in thay_ct, f"chung_thuc {j}: trung lap {khoa_ct}")
        thay_ct.add(khoa_ct)

        # 5. cach tra thuoc tu vung dong
        bat(r["cach_tra"] in CACH_TRA_HOP_LE,
            f"chung_thuc {j}: cach_tra la: {r['cach_tra']}")

        # 6. vi thuoc duoc chung thuc phai that su co mat trong chuong benh ay.
        #    Luat LIEN BANG, khong he quan tri nao ep duoc.
        if b in vi_cua_benh:
            bat(vi in vi_cua_benh[b],
                f"chung_thuc {j}: {vi} khong co trong chuong benh {b}")

    # Vai tro trong sources.csv phai thuoc tu vung dong.
    for ma, r in NG.items():
        bat(r.get("vai_tro") in VAI_TRO_HOP_LE,
            f"nguon {ma}: vai_tro la: {r.get('vai_tro')!r}")

    # --- nut mo coi --------------------------------------------------------
    # Nut CHUNG mo coi la HOP LE: sach co muc DANH SO ma thuan ban luan, khong ke
    # phuong nao (trang in 76 muc 28 "Ban ve ruou"). Bo no di thi mat mot muc co
    # that trong day so cua sach. Nhung phai DEM va BAO CAO, vi mot muc khong ke
    # thuoc cung la mot du kien. Nut PHUONG hay VI_THUOC mo coi thi van la loi:
    # chung khong co ly do ton tai neu khong noi vao dau.
    dung = {e["source"] for e in E} | {e["target"] for e in E}
    mo_coi = [nid for nid in N if nid not in dung]
    mo_coi_chung = [n for n in mo_coi if N[n]["entity_type"] == "CHUNG"]
    for nid in mo_coi:
        # CHU_THICH_BIEN_TAP khong can canh: chan trang noi ve mot benh, mot
        # thuat ngu, hay la marker treo thi khong tro toi vi nao - no neo vao
        # TRANG IN qua bang editorial_footnotes.csv, va bia mot canh de "co
        # canh" la gan loi nguoi bien tap cho mot thuc the sach khong noi.
        # LY_LUAN (v4 pha C): menh de y luan neo vao trang in (trang_ly_luan) va lop van ban (nguon_ly_luan); thuc the noi
        # trong menh de ghi o cot thuc_the, KHONG bia canh toi nut vi/benh khi sach khong noi ro.
        # WEB_TCDL_* (v11): trang duoc lieu web chua noi duoc khai niem (khong khop ten / ten khoa hoc) van la nut co toa do (slug = URL) va
        # co canh TAGGED_WITH -> TMUseTopic o lop chuan (export_mm_bridge), bo kiem do thi khong thay; khong bia khai niem moi tu trang web (can_kiem = tcdl_khong_khop).
        # v12 10:55: Doc mach / Nham mach (nguon_ly_luan = who_1993) khong co vi quy kinh trong Hong Nghia; 52 huyet WHO tro toi qua TMAcupuncturePoint.meridian_id (lop chuan, ngoai do thi sach)
        # v13 18/09 11:15: vi chi co o bang IX Do Tat Loi (can_kiem = dtl, khong canh do thi) -> canh TAGGED_WITH -> TMUseTopic dtl:class:* o lop chuan (load_book_classes.py), nhu WEB_TCDL_*
        if N[nid]["entity_type"] not in ("CHUNG", "CHU_THICH_BIEN_TAP", "BENH", "LY_LUAN") and not nid.startswith("WEB_TCDL_") and N[nid].get("nguon_ly_luan") != "who_1993" and N[nid].get("can_kiem") != "dtl":
            bat(False, f"nut {N[nid]['entity_type']} khong nam tren canh nao: {nid}")
    if mo_coi_chung:
        print(f"  {len(mo_coi_chung)} muc chung KHONG ke phuong nao (hop le): "
              + ", ".join(sorted(mo_coi_chung)))

    # --- bao cao -----------------------------------------------------------
    print(f"nodes {len(N)} · edges {len(E)} · nguon {len(NG)} · tham_dinh {len(TD)}")
    print(f"chung thuc doc lap: {len(CT)} dong (hang A suy dan theo cap benh-vi)")
    print(f"bo du lieu: data/{_BO}")
    print(f"predicate: {dict(Counter(e['predicate'] for e in E))}")
    print(f"nhan goc: {dict(sorted(Counter(e['nhan_goc'] for e in E).items()))}")
    _km = sorted({mc for mc, r in N.items() if r["entity_type"] == "CHUNG"
                  and nhan_goc_tu_tieu_de(r.get("ten_vi") or r["node_name"]) == "khong_ghi"})
    if _km:
        print(f"  {len(_km)} muc chung KHONG mang nhan nao: {', '.join(_km)}")
    # Chung thuc: bao SO NHAN CHUNG chu khong bao chu cai. Thang A/B/C/D duoc dinh
    # nghia bang mot phep dem roi lai vut mat chinh con so ay: mot vi bon sach xac
    # nhan va mot vi mot sach xac nhan deu ra chu A. So dem thi giu duoc.
    nhan_chung: dict[tuple[str, str], set[str]] = {}
    for r in CT:
        nhan_chung.setdefault((r["ma_benh"], r["ma_vi"]), set()).add(r["ma_nguon"])
    tong_vi = sum(len(v) for v in vi_cua_benh.values())
    print(f"chung thuc: {len(CT)} dong · {len(nhan_chung)}/{tong_vi} cap (benh, vi) "
          f"co it nhat mot nhan chung")
    if nhan_chung:
        pb = Counter(len(v) for v in nhan_chung.values())
        print("  so nhan chung: " + " · ".join(f"{k} thu tich: {pb[k]} vi"
                                               for k in sorted(pb, reverse=True)))
    n_vt = sum(1 for r in CT if r["vi_tri"].strip())
    print(f"  vi tri trong sach chung thuc: {n_vt}/{len(CT)} dong da ghi")
    for ma, r in sorted(NG.items()):
        if r.get("vai_tro") == "nhan_chung" and not any(x["ma_nguon"] == ma for x in CT):
            print(f"  {ma}: da tra, KHONG thay vi nao. Day la ket qua, khong phai thieu sot.")
    # BANG CHU THICH BIEN TAP (12/09/2026): moi dong co nut cung ma, loai
    # CHU_THICH_BIEN_TAP; co `vi` thi phai co dung mot canh CHU_THICH_CHO tu nut
    # ay toi vi ay; marker treo thi nguyen_van trong va nguoc lai.
    tep_ct = GOC / "editorial_footnotes.csv"
    if tep_ct.exists():
        CTB = list(csv.DictReader(tep_ct.open(encoding="utf-8-sig")))
        ctc = {(e["source"], e["target"]) for e in E if e["predicate"] == "CHU_THICH_CHO"}
        for r in CTB:
            bat(r["ma"] in N and N[r["ma"]]["entity_type"] == "CHU_THICH_BIEN_TAP",
                f"chu thich {r['ma']}: khong co nut CHU_THICH_BIEN_TAP cung ma")
            if r["vi"]:
                bat((r["ma"], r["vi"]) in ctc, f"chu thich {r['ma']}: thieu canh CHU_THICH_CHO toi {r['vi']}")
            bat((r["khong_co_chan_trang"] == "1") == (r["tom_y"].strip() == ""),
                f"chu thich {r['ma']}: marker treo va tom_y khong khop")
            bat(r["lop"] == ("bien_tap_1980" if r["ma"].startswith("CTBT_HNTY_") else "bien_tap_2007"), f"chu thich {r['ma']}: lop la {r['lop']!r}")
        n_ct_nut = sum(1 for r in N.values() if r["entity_type"] == "CHU_THICH_BIEN_TAP")
        bat(n_ct_nut == len(CTB), f"nut CHU_THICH_BIEN_TAP {n_ct_nut} != dong bang {len(CTB)}")
        print(f"chu thich bien tap: {len(CTB)} nut · {len(ctc)} canh CHU_THICH_CHO · "
              f"{sum(1 for r in CTB if r['khong_co_chan_trang'] == '1')} marker treo")

    # BANG LIEU (12/09/2026): moi dong tro ve PHUONG co that, loai trong tu
    # vung, gia_tri khong trong, cach_lay ∈ {may_sinh, trich_tay}; dong quy_tac
    # ghi tay phai co `bien`; so dong may_sinh phai BANG so dong parse_dose
    # tach lai tu ban ghi (khong nhieu hon, khong it hon).
    tep_li = GOC / "doses.csv"
    if tep_li.exists():
        LI = list(csv.DictReader(tep_li.open(encoding="utf-8-sig")))
        for r in LI:
            bat(r["phuong"] in N and N[r["phuong"]]["entity_type"] == "PHUONG",
                f"lieu {r['phuong']}: phuong khong co trong nodes")
            bat(r["loai"] in {"lieu_lan", "lieu_ngay", "so_lan", "chia_lan", "thoi_diem", "thoi_gian", "quy_tac"},
                f"lieu {r['phuong']}: loai {r['loai']!r}")
            bat(r["gia_tri"].strip() != "", f"lieu {r['phuong']}: gia_tri trong")
            bat(r["cach_lay"] in ("may_sinh", "trich_tay"), f"lieu {r['phuong']}: cach_lay {r['cach_lay']!r}")
            if r["cach_lay"] == "trich_tay" and r["loai"] == "quy_tac":
                bat(r["bien"] != "" and r["quy_tac"] != "", f"lieu {r['phuong']}: quy_tac ghi tay thieu bien / quy_tac")
        try:
            sys.path.insert(0, str(Path(__file__).parent))
            import parse_dose as _tl
            n_may = sum(len(v) for v in _tl.tach_bo().values())
            n_csv = sum(1 for r in LI if r["cach_lay"] == "may_sinh" and r["quyen"] not in ("TCDL", "HN", "HNTY", "DTL"))   # 17/09 20:50: dong web (TCDL) tach tu cau lieu cua trang, khong tu ban ghi -> kiem rieng duoi; 21/09 20:45: HN / HNTY / DTL tach tu cot cach_dung cua sach (load_graph._them_lieu), cung khong tu ban ghi
            bat(n_may == n_csv, f"lieu: may_sinh trong csv {n_csv} != tach lai {n_may}")
            n_web = sum(1 for r in LI if r["quyen"] == "TCDL"); print(f"lieu web (TCDL): {n_web} dong may_sinh tu cau Lieu dung cua 108 bai")
        except ImportError:
            pass
        print(f"lieu: {len(LI)} dong · {len({r['phuong'] for r in LI})} bai · ghi tay "
              f"{sum(1 for r in LI if r['cach_lay'] == 'trich_tay')} · "
              f"{dict(Counter(r['loai'] for r in LI).most_common())}")

    # BANG THU THUAT (12/09/2026): moi buoc tro ve mot PHUONG co that; dong tac
    # trong tu vung; nguoi_lam trong tu vung; chi_tiet (nguyen van) khong trong;
    # tt trong mot bai tang dan.
    tep_tt = GOC / "procedure_steps.csv"
    if tep_tt.exists():
        TT = list(csv.DictReader(tep_tt.open(encoding="utf-8-sig")))
        theo_bai: dict[str, list[int]] = {}
        for r in TT:
            bat(r["phuong"] in N and N[r["phuong"]]["entity_type"] == "PHUONG",
                f"thu_thuat {r['phuong']} tt {r['tt']}: phuong khong co trong nodes")
            if DONG_TAC_THU_THUAT_HOP_LE:
                bat(r["dong_tac"] in DONG_TAC_THU_THUAT_HOP_LE,
                    f"thu_thuat {r['phuong']} tt {r['tt']}: dong_tac la {r['dong_tac']!r}")
            if NGUOI_LAM_HOP_LE:
                bat(all(x in NGUOI_LAM_HOP_LE for x in r["nguoi_lam"].split(";")),
                    f"thu_thuat {r['phuong']} tt {r['tt']}: nguoi_lam la {r['nguoi_lam']!r}")
            bat(r["nguoi_lam_ghi"] in ("0", "1"), f"thu_thuat {r['phuong']}: nguoi_lam_ghi")
            bat(r["chi_tiet"].strip() != "", f"thu_thuat {r['phuong']} tt {r['tt']}: chi_tiet trong")
            theo_bai.setdefault(r["phuong"], []).append(int(r["tt"]))
        for pid_, ds in theo_bai.items():
            bat(ds == sorted(ds) and len(set(ds)) == len(ds),
                f"thu_thuat {pid_}: tt khong tang dan / trung: {ds}")
        print(f"thu thuat: {len(TT)} buoc tren benh nhan · {len(theo_bai)} bai · "
              f"dong tac: {dict(Counter(r['dong_tac'] for r in TT).most_common())}")

    # CANH BAC (12/09/2026): can_cu phai la dong cam_ky co that hoac nut chu
    # thich; canh suy_dien phai TRUNG KHOP voi check_pregnancy_prohibitions.py chay lai
    # tren chinh edges.csv nay (cung ham giai_doan_bai) - khong nhieu hon,
    # khong it hon.
    BAC = [e for e in E if e["predicate"] == "BAC"]
    if BAC:
        CKm = {r["ma"] for r in csv.DictReader((GOC / "prohibitions.csv").open(encoding="utf-8-sig"))}
        for e in BAC:
            bat(e["can_cu"] in CKm or (e["can_cu"] in N and N[e["can_cu"]]["entity_type"] == "CHU_THICH_BIEN_TAP"),
                f"BAC {e['source']} -> {e['target']}: can_cu {e['can_cu']!r} khong co")
        try:
            sys.path.insert(0, str(Path(__file__).parent))
            import check_pregnancy_prohibitions as _dc
            qh = _dc.main(tra=True)
            can = {(x[4], ) for x in qh.get("co_thai", [])}
            co = {(e["source"], ) for e in BAC if e["cach_lay"] == "suy_dien"}
            bat(can == co, f"BAC suy_dien lech voi check_pregnancy_prohibitions: thieu {can - co}, thua {co - can}")
        except ImportError:
            pass
        print(f"bac: {len(BAC)} canh · suy dien {sum(1 for e in BAC if e['cach_lay'] == 'suy_dien')} "
              f"· trich tay {sum(1 for e in BAC if e['cach_lay'] == 'trich_tay')} "
              f"· tu chan trang {sum(1 for e in BAC if N[e['source']]['entity_type'] == 'CHU_THICH_BIEN_TAP')}")
    # BANG THAM CHIEU (12/09/2026): moi dong co canh (co_canh = 1) phai co dung
    # mot canh THAM_CHIEU tu source toi target (hoac dich_du_kien); dong khong
    # co canh phai la con tro khong co dich (bai ngoai sach).
    tep_tc = GOC / "cross_references.csv"
    if tep_tc.exists():
        TC = list(csv.DictReader(tep_tc.open(encoding="utf-8-sig")))
        tc_canh = {(e["source"], e["target"]) for e in E if e["predicate"] == "THAM_CHIEU"}
        for r in TC:
            dich = r["target"] or r["dich_du_kien"]
            if r["co_canh"] == "1":
                bat((r["source"], dich) in tc_canh, f"tham_chieu {r['source']}: thieu canh toi {dich}")
            else:
                bat(dich == "", f"tham_chieu {r['source']}: co dich {dich} ma khong co canh")
            bat(r["toa_do"] in TOA_DO_HOP_LE, f"tham_chieu {r['source']}: toa_do {r['toa_do']!r}")
        bat(len(tc_canh) == sum(1 for r in TC if r["co_canh"] == "1"),
            f"tham_chieu: {len(tc_canh)} canh nhung bang noi {sum(1 for r in TC if r['co_canh'] == '1')}")
        print(f"tham chieu: {len(TC)} con tro · {len(tc_canh)} canh · giai duoc "
              f"{sum(1 for r in TC if r['giai_duoc'] == '1')} · khong giai duoc "
              f"{sum(1 for r in TC if r['giai_duoc'] == '0')} · toa do: "
              f"{dict(Counter(r['toa_do'] for r in TC))}")

    # cam_ky: ma phai duy nhat (12/09: tung trung 27 ma vi dem lai tu 1 moi trang)
    _ck_all = [r["ma"] for r in csv.DictReader((GOC / "prohibitions.csv").open(encoding="utf-8-sig"))]
    bat(len(_ck_all) == len(set(_ck_all)), f"cam_ky: ma trung {len(_ck_all) - len(set(_ck_all))}")

    # BANG CAM KY (12/09/2026): moi dong tro ve mot PHUONG co that, `vi` (neu
    # co) la mot VI_THUOC co that VA co canh GOM tu chinh phuong ay; loai va
    # chu the trong tu vung; pham_vi khop voi viec co `vi` hay khong; thoi_han
    # va co_che khong bao gio trong (token `khong_ghi`).
    tep_ck = GOC / "prohibitions.csv"
    if tep_ck.exists():
        CK = list(csv.DictReader(tep_ck.open(encoding="utf-8-sig")))
        gom = {(e["source"], e["target"]) for e in E if e["predicate"] == "GOM"}
        for r in CK:
            m_ = r["ma"]
            bat(r["muc_id"] in N and N[r["muc_id"]]["entity_type"] == "CHUNG",
                f"cam_ky {m_}: muc_id khong co trong nodes: {r['muc_id']}")
            if r["pham_vi"] == "muc":
                # Cap muc (12/09/2026): khong co phuong; `vi` chi khi nut co that;
                # `ten_vi` bat buoc; dieu kien phai co (mot danh sach cam toan
                # cuc ma khong noi cam cho ai thi vo nghia).
                bat(r["phuong"] == "", f"cam_ky {m_}: cap muc ma co phuong")
                bat(r["ten_vi"].strip() != "" or r["loai"] != "nguoi_dung",
                    f"cam_ky {m_}: cap muc thieu ten_vi")
                if r["vi"]:
                    bat(r["vi"] in N, f"cam_ky {m_}: vi khong co trong nodes: {r['vi']}")
                bat(r["dieu_kien"] != "khong_ghi", f"cam_ky {m_}: cam cap muc phai co dieu_kien")
            else:
                bat(r["phuong"] in N and N[r["phuong"]]["entity_type"] == "PHUONG",
                    f"cam_ky {m_}: phuong khong co trong nodes: {r['phuong']}")
                if r["vi"]:
                    bat(r["vi"] in N, f"cam_ky {m_}: vi khong co trong nodes: {r['vi']}")
                    bat((r["phuong"], r["vi"]) in gom,
                        f"cam_ky {m_}: {r['vi']} khong co canh GOM tu {r['phuong']}")
                bat(r["pham_vi"] == ("vi" if r["vi"] else "phuong"),
                    f"cam_ky {m_}: pham_vi {r['pham_vi']!r} khong khop voi cot vi")
            bat(r["dieu_kien"] != "" and (r["dieu_kien"] == "khong_ghi" or not DIEU_KIEN_HOP_LE
                or all(x in DIEU_KIEN_HOP_LE for x in r["dieu_kien"].split(";"))),
                f"cam_ky {m_}: dieu_kien la {r['dieu_kien']!r}")
            bat(r["danh_sach_mo"] in ("0", "1"), f"cam_ky {m_}: danh_sach_mo")
            bat(r["dieu_kien_ghi"] in ("0", "1"), f"cam_ky {m_}: dieu_kien_ghi")
            # 12/09: khong dong nao con 'khong_ghi' - mac dinh duoc viet ra.
            bat(r["dieu_kien"] != "khong_ghi", f"cam_ky {m_}: dieu_kien con khong_ghi")
            if r["loai"] == "nguoi_dung":
                bat(r["dieu_kien"] != "khong_ghi",
                    f"cam_ky {m_}: cam theo hang nguoi dung ma khong co dieu_kien")
            if CAM_KY_HOP_LE:
                bat(r["loai"] in CAM_KY_HOP_LE, f"cam_ky {m_}: loai la {r['loai']!r}")
            if CHU_THE_HOP_LE:
                bat(r["chu_the"] != "" and all(x in CHU_THE_HOP_LE for x in r["chu_the"].split(";")),
                    f"cam_ky {m_}: chu_the la {r['chu_the']!r}")
            bat(r["chu_the_ghi"] in ("0", "1"), f"cam_ky {m_}: chu_the_ghi la {r['chu_the_ghi']!r}")
            for c in ("thoi_han", "co_che", "nguyen_van"):
                bat(r[c].strip() != "", f"cam_ky {m_}: {c} trong")
        print(f"cam ky: {len(CK)} dong ({sum(1 for r in CK if r['pham_vi'] == 'muc')} cap muc, "
              f"{sum(1 for r in CK if r['danh_sach_mo'] == '1')} trong danh sach mo) "
              f"· chu the ghi ro {sum(1 for r in CK if r['chu_the_ghi'] == '1')} "
              f"· co thoi han {sum(1 for r in CK if r['thoi_han'] != 'khong_ghi')} "
              f"· co co che {sum(1 for r in CK if r['co_che'] != 'khong_ghi')} "
              f"· dieu kien: {dict(Counter(r['dieu_kien'] for r in CK))}")

    if loi:
        print(f"\n{len(loi)} LOI:")
        for x in loi[:40]:
            print("  -", x)
        if len(loi) > 40:
            print(f"  ... con {len(loi) - 40} loi nua")
        sys.exit(1)
    print("\nDat het rang buoc luoc do.")


if __name__ == "__main__":
    main()
