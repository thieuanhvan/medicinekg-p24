"""HONG NGHIA GIAC TU Y THU (HNGTYT, cung PDF Tue Tinh toan tap 2007, PDF 365-489 = in ~371-498; ma_nguon HNGTYT_TT501 - cung an ban voi NDTH_TT501, khac tac pham; xem data/graph/sources.csv): dinh dang BAN GHI MOT TRANG + bo kiem.

Ke thua nguyen tac ndth_page_record.py: mot tep JSON / mot trang, `trang_in_doc_duoc` doc tren anh, kiem khop ban do trang.
Ba loai phan (`phan`), ba dang ban ghi:
  nam_duoc_quoc_ngu_phu   phu Nom ve TEN VI THUOC: moi cau la mot/nhieu CAP (han_viet <-> nom) + bo_phan + cong_dung + so chu thich
                          -> tu vung vi thuoc (dong nghia do CHINH SACH neu), noi TMHerbConcept; chu thich 2007 -> TMEditorialNote
  y_luan                  ly luan (bat cuong, tang phu, mach, kinh lac, thai san...): moi doan la mot MENH DE co tieu de + nguyen van ngan
                          -> TMTheory / TMMeridian (lop da dat cho, chua co nut)
  duoc_tinh_phu           "Truc giai chi nam duoc tinh phu" (PDF 387-393): moi cau la mot/nhieu PHAT BIEU vi -> cong dung (+ luu y: kieng, lieu, so sanh)
                          -> thuoc tinh cong dung tren TMHerbConcept / quan he TREATS co nguon; luu y -> `note`
  phuong                  13 phuong gia giam + 37 phuong thuong han: chi dinh, cong thuc (vi + luong), GIA GIAM (dieu kien -> them/bot vi)
                          -> TMFormula, COMPOSED_OF, VARIANT_OF co `condition` (luat gia giam tuong minh)
Ban ghi:
  {"tac_pham":"HNGTYT","ma_nguon":"HNGTYT_TT501","phan":..., "trang_pdf":369, "trang_in_doc_duoc":378, "tiep_doan_truoc":false,
   "doan":[{"so":3,"tieu_de":"Truoc sa noi","tiep_trang_sau":true,
            "cau":[{"nguyen_van":"...","cap":[{"han_viet":"Cuu khong","nom":"oc Quyet minh","bo_phan":"","cong_dung":"chua muc hon","chu_thich":""}]}]}],
   "chu_thich_bien_tap":[{"so":4,"nguyen_van":"..."}], "ghi_chu":""}
  (phan = duoc_tinh_phu: cau[] -> {"nguyen_van":"...","tac_dung":[{"vi":"Nhan tran","cong_dung":"chua vang da","luu_y":""}]})
  (phan = phuong: doan[] -> {"so":"VI","ten":"Huyen vu thang","chi_dinh":"...","cong_thuc":[{"vi":"Bach truat","luong":"7 dong can","ghi":"..."}],
                             "cach_dung":"...","gia_giam":[{"dieu_kien":"than minh dau nhuc","them":["Khuong hoat","Que chi","Phong phong"],"bot":[],"ghi":"","hop":[]}],"hoi_dap":"..."})
   (them/bot = vi; hop = HOP PHUONG voi phuong khac; luong/bao che ghi ngay trong chuoi vi: "Thach cao nung 2 dong can")
Chay: python hn_page_record.py kiem | tinh_trang
"""
from __future__ import annotations
import csv, json, sys
from pathlib import Path
for _l in (sys.stdout, sys.stderr):
    try: _l.reconfigure(encoding="utf-8")
    except (AttributeError, ValueError): pass
GOC = Path(__file__).parent; TRANG = GOC / "data/sources/books/hnghia/trang"; BAN_DO = GOC / "data/sources/books/hnghia/page_map.csv"
PDF_DAU, PDF_CUOI = 365, 489
PHAN = {"nam_duoc_quoc_ngu_phu", "duoc_tinh_phu", "y_luan", "duoc_vat", "phuong", "tua", "loi_ket", "muc_luc"}

def lech(trang_pdf: int) -> int | None:
    """Do lech PDF->in tu moc gan nhat truoc do trong ban do (khong noi suy qua moc trang khong so)."""
    moc = sorted((int(r["trang_pdf"]), int(r["trang_in"])) for r in csv.DictReader(BAN_DO.open(encoding="utf-8-sig")) if r["trang_in"])
    truoc = [(p, i) for p, i in moc if p <= trang_pdf]
    return truoc[-1][1] - truoc[-1][0] if truoc else None

def kiem_mot(p: Path) -> list[str]:
    loi = []; d = json.load(p.open(encoding="utf-8"))
    for k in ("tac_pham", "ma_nguon", "phan", "trang_pdf", "trang_in_doc_duoc", "doan"):
        if k not in d: loi.append(f"thieu {k}")
    if loi: return loi
    if d["tac_pham"] != "HNGTYT": loi.append("tac_pham phai la HNGTYT")
    if d["ma_nguon"] != "HNGTYT_TT501": loi.append("ma_nguon phai la HNGTYT_TT501 (cung an ban 2007 voi NDTH_TT501 nhung la TAC PHAM khac)")
    if d["phan"] not in PHAN: loi.append(f"phan la: {d['phan']}")
    if int(p.stem) != d["trang_pdf"]: loi.append(f"ten tep {p.stem} != trang_pdf {d['trang_pdf']}")
    l = lech(d["trang_pdf"])
    if l is not None and d["trang_in_doc_duoc"] != d["trang_pdf"] + l: loi.append(f"trang in doc duoc {d['trang_in_doc_duoc']} != {d['trang_pdf']}+{l} theo ban do; kiem lai anh hoac them moc")
    for i, dn in enumerate(d["doan"]):
        if d["phan"] == "nam_duoc_quoc_ngu_phu":
            for j, c in enumerate(dn.get("cau", [])):
                if not c.get("nguyen_van"): loi.append(f"doan {i} cau {j} thieu nguyen_van")
                for k, cp in enumerate(c.get("cap", [])):
                    if not cp.get("han_viet") or not cp.get("nom"): loi.append(f"doan {i} cau {j} cap {k} thieu han_viet/nom")
        elif d["phan"] == "y_luan":
            for j, m in enumerate(dn.get("menh_de", [])):
                if not m.get("ten") or not m.get("nguyen_van"): loi.append(f"doan {i} menh de {j} thieu ten/nguyen_van")
        elif d["phan"] == "duoc_tinh_phu":
            for j, c in enumerate(dn.get("cau", [])):
                if not c.get("nguyen_van"): loi.append(f"doan {i} cau {j} thieu nguyen_van")
                for k, t in enumerate(c.get("tac_dung", [])):
                    if not t.get("vi") or not t.get("cong_dung"): loi.append(f"doan {i} cau {j} tac_dung {k} thieu vi/cong_dung")
        elif d["phan"] == "phuong":
            for k in ("so", "ten"):
                if not dn.get(k): loi.append(f"doan {i} thieu {k}")
            for g in dn.get("gia_giam", []):
                if not g.get("dieu_kien") or not (g.get("them") or g.get("bot") or g.get("hop")): loi.append(f"doan {i} gia_giam thieu dieu_kien hoac them/bot/hop")
    so_ct = {c["so"] for c in d.get("chu_thich_bien_tap", [])}
    dung = {cp["chu_thich"] for dn in d["doan"] for c in dn.get("cau", []) for cp in c.get("cap", []) if cp.get("chu_thich")}
    for s in dung:
        if int(s) not in so_ct: loi.append(f"cap tro chu thich ({s}) nhung khong co chu thich {s} tren trang")
    return loi

if __name__ == "__main__":
    lenh = sys.argv[1] if len(sys.argv) > 1 else "kiem"
    tep = sorted(TRANG.glob("*.json"))
    if lenh == "kiem":
        tong_cap = 0; tong_td = 0; xau = 0
        for p in tep:
            loi = kiem_mot(p); d = json.load(p.open(encoding="utf-8"))
            n_cap = sum(len(c.get("cap", [])) for dn in d["doan"] for c in dn.get("cau", [])); tong_cap += n_cap
            n_td = sum(len(c.get("tac_dung", [])) for dn in d["doan"] for c in dn.get("cau", [])) + sum(len(dn.get("menh_de", [])) for dn in d["doan"]); tong_td += n_td
            print(f"{p.name}: {'OK' if not loi else 'LOI'} · phan {d['phan']} · in {d['trang_in_doc_duoc']} · {n_cap} cap · {n_td} tac dung" + ("" if not loi else " · " + "; ".join(loi)))
            xau += bool(loi)
        print(f"\n{len(tep)} ban ghi, {xau} loi, {tong_cap} cap han_viet<->nom, {tong_td} phat bieu vi->cong dung")
    elif lenh == "tinh_trang":
        co = {int(p.stem) for p in tep}
        thieu = [p for p in range(PDF_DAU, PDF_CUOI + 1) if p not in co]
        print(f"da doc {len(co)}/{PDF_CUOI - PDF_DAU + 1} trang PDF {PDF_DAU}-{PDF_CUOI}; con thieu {len(thieu)}: {thieu[:10]}{' ...' if len(thieu) > 10 else ''}")
