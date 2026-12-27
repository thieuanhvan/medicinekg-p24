"""Doi trang PDF sang trang IN, va TU CHOI tra loi o cho chua do.

Vi sao khong dung mot phep cong.

Do lech giua trang PDF va trang in cua "Tue Tinh toan tap" KHONG phai hang so.
Da do duoc ba doan:

    PDF 8            -> in 11     lech +3
    PDF 14 .. 362    -> in 19..367 lech +5
    PDF 366          -> in 373    lech +7
    PDF 368 tro di   -> in 377..  lech +9

Bon trang xe dich nam trong khoang PDF 363..367, cho co may trang trang va mot
trang bia lot khong danh so. Lay `trang_in = trang_pdf + 5` cho ca cuon thi tu
PDF 368 tro di moi so trang deu sai bon don vi, va **khong bo kiem nao bat duoc**
vi khong co gi trong du lieu mau thuan voi gi ca. Do dung la kieu hong ma ca du
an nay ton tai de chong lai.

Nen ham nay chi tra loi trong nhung DOAN DA DO, va nem loi o cho chua do. Mot ban
do noi "toi khong biet" tot hon mot phep cong noi sai mot cach tron tru. Cung
nguyen tac voi `khong_ghi` va `chua_tra`: mot gia tri mac dinh nuot mat mot su
vang mat.

Muon mo rong: chay `ndth_page_map.py` de xuat dai anh, doc so trang bang mat,
roi them dong vao `data/sources/books/ndth/page_map.csv`.
"""

from __future__ import annotations

import csv
from pathlib import Path

BAN_DO = Path(__file__).parent / "data" / "sources" / "books" / "ndth" / "page_map.csv"

# Khoang phan BAI THUOC cua Nam Duoc Than Hieu trong tep PDF, theo trang PDF.
# Truoc do la bang 499 vi thuoc va phan dau sach; sau do la PHU LUC.
# Sua 08/09 chieu: moc dau la 45 chu khong phai 50. PDF 45 = trang in 50 mang
# tieu de "I - TRUNG PHONG", tuc muc benh dau tien. Truoc do doan la 50 vi trang
# 50 la trang dau THAY co bai thuoc trong mot lan lay mau thua. 313 trang, dung
# bang con so sach tu khai.
NDTH_BAI_THUOC = (45, 357)
# Bang 499 vi thuoc: tu dien cua chinh cuon sach, dung lam tu vung khi trich ten.
NDTH_BANG_VI = (14, 44)


def _nap() -> list[tuple[int, int]]:
    with BAN_DO.open(encoding="utf-8-sig") as f:
        return sorted((int(r["trang_pdf"]), int(r["trang_in"])) for r in csv.DictReader(f))


class ChuaDoTrang(Exception):
    """Trang nam ngoai moi doan da do. KHONG duoc doan."""


def doan_da_do() -> list[tuple[int, int, int]]:
    """Gop cac moc lien tiep cung do lech thanh doan (dau, cuoi, lech)."""
    moc = _nap()
    doan, dau, lech = [], None, None
    for pdf, in_ in moc:
        l = in_ - pdf
        if l != lech:
            if dau is not None:
                doan.append((dau, truoc, lech))
            dau, lech = pdf, l
        truoc = pdf
    if dau is not None:
        doan.append((dau, truoc, lech))
    return doan


def trang_in(trang_pdf: int) -> int:
    """Tra so trang IN. Nem ChuaDoTrang neu trang nam ngoai doan da do."""
    for dau, cuoi, lech in doan_da_do():
        if dau <= trang_pdf <= cuoi:
            return trang_pdf + lech
    raise ChuaDoTrang(
        f"trang PDF {trang_pdf} nam ngoai moi doan da do. Do lech o day CHUA BIET; "
        f"dung suy ra bang phep cong. Chay ndth_page_map.py roi bo sung "
        f"data/sources/books/ndth/page_map.csv.")


def trong_phan_bai_thuoc(trang_pdf: int) -> bool:
    return NDTH_BAI_THUOC[0] <= trang_pdf <= NDTH_BAI_THUOC[1]


def main() -> None:
    doan = doan_da_do()
    moc = _nap()
    print(f"Ban do trang: {len(moc)} moc da do, {len(doan)} doan cung do lech.\n")
    print(f"{'doan PDF':>16}  {'trang in':>14}  {'lech':>5}  {'so moc':>6}")
    for dau, cuoi, lech in doan:
        n = sum(1 for p, _ in moc if dau <= p <= cuoi)
        print(f"{dau:>7}..{cuoi:<7}  {dau + lech:>6}..{cuoi + lech:<6}  {lech:>+5}  {n:>6}")
    print()
    do_duoc = sum(c - d + 1 for d, c, _ in doan)
    print(f"Phan bai thuoc NDTH: PDF {NDTH_BAI_THUOC[0]}..{NDTH_BAI_THUOC[1]} "
          f"= in {trang_in(NDTH_BAI_THUOC[0])}..{trang_in(NDTH_BAI_THUOC[1])}, "
          f"{NDTH_BAI_THUOC[1] - NDTH_BAI_THUOC[0] + 1} trang")
    print(f"Bang 499 vi thuoc  : PDF {NDTH_BANG_VI[0]}..{NDTH_BANG_VI[1]} "
          f"= in {trang_in(NDTH_BANG_VI[0])}..{trang_in(NDTH_BANG_VI[1])}")
    print()
    n_bt = NDTH_BAI_THUOC[1] - NDTH_BAI_THUOC[0] + 1
    do_that = sum(1 for p, _ in moc if trong_phan_bai_thuoc(p))
    print(f"Phan bai thuoc: ca {n_bt} trang deu nam trong doan da do, nhung chi "
          f"{do_that} trang duoc DOC THAT SU;")
    print(f"{n_bt - do_that} trang con lai la NOI SUY giua hai moc cung lech +5.")
    print("Rui ro con lai: mot cho chen roi bo trang nam gon giua hai moc thi noi suy")
    print("se sai ma khong ai biet. Cach chan re nhat, va pipeline duoc mien phi:")
    print("khi trich mot trang thi DOC LUON so trang in trang goc duoi anh, roi doi")
    print("chieu voi ham nay. Lech la loi, va la loi bat duoc ngay tai cho.")


if __name__ == "__main__":
    main()
