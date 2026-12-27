"""Doi chieu danh sach VI THUOC KY THAI (cam ky cap muc, dieu_kien = co_thai) voi
cac bai thuoc DUNG nhung vi ay - va noi ro moi lan dung dung o QUAN HE nao voi
loi cam, thay vi keu "vi pham" o moi lan.

Vi sao. Ban thao P25 muc 7.5: cung mot vi vua bi cam khi co thai, vua duoc dung
de DAY THAI CHET ra (nhat quan voi loi cam), vua duoc dung SAU KHI DE (ngoai
pham vi loi cam), vua duoc dung cho thai phu de GIU THAI (mau thuan that). Mot
canh phang "X ky thai" keu o ca ba - tuc bi tat di. Cot `dieu_kien` cua bang
cam_ky (12/09/2026) cho phep hoi dung: loi cam ap cho giai doan nao, bai thuoc
o giai doan nao.

Giai doan cua BAI suy tu CHUONG (Duong thai, Dong thai -> dang co thai; Thai
tien -> dang chuyen da; San hau -> sau de) va sua bang TIEU DE MUC khi tieu de
noi ro muc dich la day thai chet / sot nhau (-> day_thai). Day la phep suy, in
ra de doc lai, khong ghi vao do thi.

    python check_pregnancy_prohibitions.py
"""
from __future__ import annotations

import csv
import sys
from collections import defaultdict
from pathlib import Path

for _l in (sys.stdout, sys.stderr):
    try:
        _l.reconfigure(encoding="utf-8-sig")
    except (AttributeError, ValueError):
        pass

G = Path(__file__).parent / "data" / "graph"

GIAI_DOAN_CHUONG = {"Dưỡng thai": "co_thai", "Động thai": "co_thai",
                    "Thai tiền": "chuyen_da", "Sản hậu": "hau_san"}
DAY_THAI = ("con chết trong bụng", "sót nhau", "thai chết", "nhau không xuống")
CO_THAI_TRONG_TIEU_DE = ("lúc có thai", "khi có thai", "có thai")


def giai_doan_bai(chuong: str, tieu_de_muc: str) -> str:
    """Giai doan benh nhan cua mot bai, suy tu CHUONG roi sua theo TIEU DE MUC.

    Dung chung cho bao cao nay VA cho bo nap (sinh canh BAC cach_lay=suy_dien),
    de hai ben khong bao gio lech nhau.
    """
    gd = GIAI_DOAN_CHUONG.get(chuong, "khong_ro")
    td = (tieu_de_muc or "").lower()
    if any(k in td for k in DAY_THAI):
        return "day_thai"
    # 'sau khi de HOAC luc co thai' (in 254): tieu de tu noi bai ap ca cho thai
    # phu -> loi cam co hieu luc, du chuong la San hau.
    if gd == "hau_san" and any(k in td for k in CO_THAI_TRONG_TIEU_DE):
        return "co_thai"
    return gd


def dem() -> dict:
    """Tra ve {giai_doan: (so lan nhac, so ten)} - dung cho bo soat ban thao."""
    import io, contextlib
    with contextlib.redirect_stdout(io.StringIO()):
        qh = main(tra=True)
    return {k: (len(v), len({x[0] for x in v})) for k, v in qh.items()}


def main(tra: bool = False):
    N = {r["node_id"]: r for r in csv.DictReader((G / "nodes.csv").open(encoding="utf-8-sig"))}
    E = [e for e in csv.DictReader((G / "edges.csv").open(encoding="utf-8-sig")) if e["predicate"] == "GOM"]
    CK = list(csv.DictReader((G / "prohibitions.csv").open(encoding="utf-8-sig")))
    # Ca hai danh sach cap muc co dieu kien co_thai: VI THUOC ky thai (nguoi_dung)
    # va DO AN kieng khi co thai (an_uong) - gung song nam o danh sach thu hai va
    # duoc ke cho thai phu 4 lan (in 239-243). Bo nap sinh canh BAC tu cung tap.
    ds = [r for r in CK if r["pham_vi"] == "muc" and r["loai"] in ("nguoi_dung", "an_uong")
          and "co_thai" in r["dieu_kien"].split(";")]
    vids = {r["vi"]: r["ten_vi"] for r in ds if r["vi"]}
    mo = any(r["danh_sach_mo"] == "1" for r in ds)
    print(f"Danh sach ky thai (vi thuoc {sum(1 for r in ds if r['loai'] == 'nguoi_dung')} + "
          f"do an {sum(1 for r in ds if r['loai'] == 'an_uong')}): {len(ds)} dong, {len(vids)} ten co nut VI_THUOC"
          f"{' - DANH SACH MO (sach tu khai chua ke het)' if mo else ''}")

    muc_cua = {}
    for n in N.values():
        if n["entity_type"] == "CHUNG":
            muc_cua[n["node_id"]] = n["ten_vi"]

    def muc_id(pid: str) -> str:
        # PHUONG vo danh: <CHUNG>_P.. ; bien the: ..._BT ; co ten: khong suy duoc
        for cid in muc_cua:
            if pid.startswith(cid + "_"):
                return cid
        return ""

    quan_he: dict[str, list] = defaultdict(list)
    for e in E:
        if e["target"] not in vids:
            continue
        cid = muc_id(e["source"])
        td = muc_cua.get(cid, "")
        gd = giai_doan_bai(e["chuong"], td)
        quan_he[gd].append((vids[e["target"]], e["chuong"], td[:60], e["trang"], e["source"], e["target"]))

    nhan = {"co_thai": "MAU THUAN: dung cho thai phu (loi cam dang co hieu luc) -> canh BAC",
            "day_thai": "NHAT QUAN: dung de DAY thai chet / sot nhau (loi cam giai thich duoc)",
            "chuyen_da": "DANG CHUYEN DA: ngoai hai truong hop tren, can doc tung bai",
            "hau_san": "NGOAI PHAM VI: sau khi de, loi cam khong con ap",
            "khong_ro": "CHUONG KHAC (khong phai san phu khoa): loi cam khong lien quan"}
    for gd in ("co_thai", "day_thai", "chuyen_da", "hau_san", "khong_ro"):
        ds_ = quan_he.get(gd, [])
        ten = sorted({x[0] for x in ds_})
        print(f"\n[{gd}] {nhan[gd]}\n  {len(ds_)} lan nhac · {len(ten)} ten: {', '.join(ten)}")
        if gd != "khong_ro":
            for x in sorted(set(ds_), key=lambda x: (int(x[3]), x[0])):
                print(f"    in {x[3]:>3}  {x[0]:<14} {x[1]:<10} {x[2]}")
    trong = {x[0] for gd in ("co_thai", "day_thai", "chuyen_da", "hau_san") for x in quan_he.get(gd, [])}
    print(f"\nTen trong danh sach xuat hien lai o bon chuong san phu khoa: {len(trong)}")
    return quan_he if tra else 0


if __name__ == "__main__":
    sys.exit(main())
