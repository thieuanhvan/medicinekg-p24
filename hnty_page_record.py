"""HOAT NHAN TOAT YEU (HNTY; Hoang Don Hoa, TK XVI; Trinh Don Phac bien soan lai TK XVIII; ban chep tay Ngo Quy Tiep 1963;
Le Tran Duc bien dich, Vien nghien cuu Dong y, NXB Y hoc Ha Noi 1980, 76 trang; ma_nguon HNTY - xem data/curated/sources.csv):
dinh dang BAN GHI MOT TRANG + bo kiem + bo xuat CSV.

Ke thua nguyen tac ndth_page_record.py / hn_page_record.py: mot tep JSON / mot trang o data/sources/books/hnty/trang/NN.json (gitignore),
`trang_in_doc_duoc` doc tren anh, kiem khop ban do trang (page_map.csv: PDF 3-61 = in 3-61; in 62-63 KHONG co trong scan; PDF 62-70 = in 64-72).

Sach: 201 phuong danh so LIEN TUC qua 6 khoa (noi 1-103, ngoai 104-124, thuong 125-130, phu 131-141, nhi 142-146, thu y 147-201);
sach in nhay so 122 -> 124 va co mot phuong khong so (Tiep hieu phuong, in 45) -> dat so 123, so_in = "". Ba muc tham chieu o Nhi khoa
(Tiep ung phuong -> 92, Tru can dan -> 87, Lap than hoan -> 52) khong phai phuong moi: chi_tham_chieu = true.
Phan II (in 62-72) = duong sinh (phep tho khi cong, thanh tam tiet duc, thap nhi doan cam): ban ghi `phan` = duong_sinh, doan[] tom y.

Ban ghi phan I:
  {"tac_pham":"HNTY","ma_nguon":"HNTY","trang_pdf":13,"trang_in_doc_duoc":13,"khoa":"noi_khoa","benh":"Trung phong","tiep_muc_truoc":false,
   "phuong":[{"benh":"Trung phong","so":1,"ten":"Than ung hoan","chi_dinh":"...","tiep_trang_sau":false,
              "vi":[{"ten":"Xuong bo","luong":"1 lang","ghi":"","bo_phan":"","ten_khac":"","vai_tro":"","chu_thich":1}],
              "bao_che":"...","dang":"hoan","cach_dung":"...","duong_dung":["uong"],"kieng":"","y_ly":"","cong_dung":"",
              "gia_giam":[{"dieu_kien":"...","them":[...],"bot":[...],"thang":[...],"phuong_rieng":{"vi":[...],"cach":"..."},"ghi":""}],
              "bien_the":[{"ten":"...","vi":[{"ten":..,"luong":..}],"bao_che":"","cach_dung":""}]}],
   "chu_thich_bien_tap":[{"so":1,"tom_y":"..."}], "ghi_chu":""}
  Phuong TIEP tu trang truoc: {"so":N,"ten":...,"tiep":true, "vi":[...them], "bao_che_them"/"cach_dung"/"chi_dinh_them"/"gia_giam"...} -> gop vao phuong cung so.
  Chu thich cua ban 1980 chi giu TOM Y (khong nguyen van) - spec §14 diem 7.
Chay: python hnty_page_record.py kiem | tinh_trang | xuat
  xuat -> data/sources/books/hnty/{chapters,formulas,formula_ingredients,modifications,footnotes,doctrine}.csv (commit; trang/ thi khong).
"""
from __future__ import annotations
import csv, json, sys, collections
from pathlib import Path
for _l in (sys.stdout, sys.stderr):
    try: _l.reconfigure(encoding="utf-8")
    except (AttributeError, ValueError): pass
GOC = Path(__file__).parent; THU_MUC = GOC / "data/sources/books/hnty"; TRANG = THU_MUC / "trang"; BAN_DO = THU_MUC / "page_map.csv"
PDF_DAU, PDF_CUOI = 13, 70
MA_NGUON = "HNTY"
KHOA = {"noi_khoa": "A - Nội khoa", "ngoai_khoa": "B - Ngoại khoa", "thuong_khoa": "C - Thương khoa", "phu_khoa": "D - Phụ khoa", "nhi_khoa": "Đ - Nhi khoa", "thu_y": "E - Thú y"}
DUONG_DUNG = {"uong", "xoa", "nho_mui", "chuom", "boi", "xong", "xat", "bop", "cuu", "diem_mat", "nut_mui", "dan", "dap", "ngam", "an", "boi_huyet",
              "rit", "nho_mat", "thoi_tai", "nho_tai", "phet_hong", "rac", "xong_mui", "thoi_mui"}


def lech(trang_pdf: int) -> int | None:
    moc = sorted((int(r["trang_pdf"]), int(r["trang_in"])) for r in csv.DictReader(BAN_DO.open(encoding="utf-8-sig")) if r["trang_in"])
    truoc = [(p, i) for p, i in moc if p <= trang_pdf]
    return truoc[-1][1] - truoc[-1][0] if truoc else None


def nap() -> list[dict]:
    ra = []
    for p in sorted(TRANG.glob("*.json"), key=lambda p: int(p.stem)):
        d = json.load(p.open(encoding="utf-8")); d["_tep"] = p.name; ra.append(d)
    return ra


def kiem_mot(d: dict) -> list[str]:
    loi = []
    tp = d.get("trang_pdf"); ti = d.get("trang_in_doc_duoc")
    if d["_tep"] != f"{tp}.json": loi.append(f"{d['_tep']}: trang_pdf {tp} khac ten tep")
    if d.get("ma_nguon") != MA_NGUON: loi.append(f"{d['_tep']}: ma_nguon {d.get('ma_nguon')}")
    lc = lech(tp)
    if lc is None or ti != tp + lc: loi.append(f"{d['_tep']}: trang_in_doc_duoc {ti} khong khop ban do (PDF {tp} + {lc})")
    if d.get("phan") == "duong_sinh":
        for dn in d.get("doan", []):
            for k in ("so", "tieu_de", "tom_y", "loai"):
                if not dn.get(k) and dn.get(k) != 0: loi.append(f"{d['_tep']}: doan thieu {k}")
        return loi
    if d.get("khoa") not in KHOA: loi.append(f"{d['_tep']}: khoa {d.get('khoa')}")
    for ph in d.get("phuong", []):
        if not ph.get("benh"): loi.append(f"{d['_tep']}: phuong {ph.get('so')} thieu benh")
        if ph.get("chi_tham_chieu"): continue
        if ph.get("so") in ("", None): loi.append(f"{d['_tep']}: phuong thieu so")
        if not ph.get("tiep") and not ph.get("chi_dinh"): loi.append(f"{d['_tep']}: phuong {ph.get('so')} thieu chi_dinh")
        for v in ph.get("vi", []):
            if not v.get("ten"): loi.append(f"{d['_tep']}: phuong {ph.get('so')} vi thieu ten")
        for dd in ph.get("duong_dung", []):
            if dd not in DUONG_DUNG: loi.append(f"{d['_tep']}: phuong {ph.get('so')} duong_dung la {dd}")
    return loi


def gop_phuong(bg: list[dict]) -> tuple[list[dict], dict]:
    """Gop cac phan 'tiep' vao phuong cung so; tra ve (danh sach phuong theo so, chu thich theo trang)."""
    ph_theo_so: dict = collections.OrderedDict(); tham_chieu = []; khoa_hien = ""
    for d in bg:
        if d.get("phan") == "duong_sinh": continue
        ti = d["trang_in_doc_duoc"]
        for ph in d.get("phuong", []):
            if ph.get("chi_tham_chieu"):
                tham_chieu.append(dict(ph, trang_in=ti, khoa=d["khoa"])); continue
            so = ph["so"]
            if ph.get("tiep"):
                g = ph_theo_so[so]
                g["vi"] += ph.get("vi", []); g["trang"].append(ti)
                for k in ("bao_che", "bao_che_them", "cach_dung", "cach_dung_them", "chi_dinh_them", "dang", "kieng", "y_ly", "cong_dung"):
                    if ph.get(k): g[k] = (g.get(k, "") + ("; " if g.get(k) else "") + ph[k]) if k in ("bao_che_them", "cach_dung_them", "chi_dinh_them", "bao_che", "cach_dung") else ph[k]
                g["duong_dung"] = list(dict.fromkeys(g.get("duong_dung", []) + ph.get("duong_dung", [])))
                g["gia_giam"] += ph.get("gia_giam", []); g["bien_the"] += ph.get("bien_the", [])
                g["vi_them_khi_dung"] += ph.get("vi_them_khi_dung", [])
            else:
                # khoa chi ghi tren phuong DAU cua khoa moi (mo giua trang); cac phuong sau cung trang ke thua khoa ay, khong lay khoa cua trang
                khoa_hien = ph.get("khoa") or khoa_hien or d["khoa"]
                g = dict(ph); g["trang"] = [ti]; g["khoa"] = khoa_hien
                g.setdefault("vi", []); g.setdefault("gia_giam", []); g.setdefault("bien_the", []); g.setdefault("duong_dung", []); g.setdefault("vi_them_khi_dung", [])
                ph_theo_so[so] = g
    return list(ph_theo_so.values()), tham_chieu


def kiem() -> int:
    bg = nap(); loi = []
    for d in bg: loi += kiem_mot(d)
    ph, tc = gop_phuong(bg)
    so = [p["so"] for p in ph]
    if sorted(so) != list(range(1, 202)): loi.append(f"so phuong khong lien tuc 1..201: thieu {sorted(set(range(1, 202)) - set(so))}, thua {sorted(set(so) - set(range(1, 202)))}")
    # tiep_trang_sau o trang truoc <-> tiep o trang sau
    for i, d in enumerate(bg[:-1]):
        if d.get("phan") == "duong_sinh" or bg[i + 1].get("phan") == "duong_sinh": continue
        cuoi = d["phuong"][-1] if d.get("phuong") else None; dau = bg[i + 1]["phuong"][0] if bg[i + 1].get("phuong") else None
        if cuoi and cuoi.get("tiep_trang_sau") and not (dau and dau.get("tiep") and dau["so"] == cuoi["so"]):
            loi.append(f"{d['_tep']}: phuong {cuoi['so']} tiep_trang_sau nhung trang sau khong tiep")
        if dau and dau.get("tiep") and not (cuoi and cuoi.get("tiep_trang_sau")):
            loi.append(f"{bg[i + 1]['_tep']}: phuong {dau['so']} tiep nhung trang truoc khong bao tiep_trang_sau")
    for p in ph:
        if not p["vi"] and not p.get("goc"): loi.append(f"phuong {p['so']} {p.get('ten')} khong co vi")
    print(f"{len(bg)} ban ghi (PDF {bg[0]['trang_pdf']}-{bg[-1]['trang_pdf']}); {len(ph)} phuong; {len(tc)} muc tham chieu; {sum(len(d.get('doan', [])) for d in bg)} doan duong sinh")
    for l in loi: print("  LOI:", l)
    print("DAT" if not loi else f"{len(loi)} loi")
    return 0 if not loi else 1


def tinh_trang() -> int:
    co = {int(p.stem) for p in TRANG.glob("*.json")}
    thieu = [i for i in range(PDF_DAU, PDF_CUOI + 1) if i not in co]
    print(f"da doc {len(co)} / {PDF_CUOI - PDF_DAU + 1} trang PDF ({PDF_DAU}-{PDF_CUOI}); thieu: {thieu or 'khong'}")
    return 0


def _vi_chuoi(x) -> tuple[str, str, str]:
    """Phan tu them/bot/thang/vi: chuoi 'Bach chi 1 dong can' hoac dict {ten,luong,bo_phan,ghi} -> (ten, luong, ghi)."""
    if isinstance(x, dict):
        ten = x.get("ten", ""); bp = x.get("bo_phan", "")
        return (f"{ten} ({bp})" if bp else ten, x.get("luong", ""), x.get("ghi", ""))
    return (x, "", "")


def xuat() -> int:
    bg = nap(); ph, tc = gop_phuong(bg)
    def _w(ten, cot, hang):
        with (THU_MUC / ten).open("w", encoding="utf-8-sig", newline="") as f:
            w = csv.DictWriter(f, fieldnames=cot, extrasaction="ignore"); w.writeheader(); w.writerows(hang)
        print(f"  {ten}: {len(hang)} dong")
    # chapters
    ch = collections.OrderedDict()
    for p in ph:
        k = (p["khoa"], p["benh"]); c = ch.setdefault(k, {"khoa": p["khoa"], "khoa_nhan": KHOA[p["khoa"]], "benh": p["benh"], "so_dau": p["so"], "so_cuoi": p["so"], "trang_in": p["trang"][0], "so_phuong": 0})
        c["so_cuoi"] = max(c["so_cuoi"], p["so"]); c["so_phuong"] += 1
    for i, c in enumerate(ch.values(), 1): c["chuong_id"] = f"HNTY_CH{i:02d}"
    _w("chapters.csv", ["chuong_id", "khoa", "khoa_nhan", "benh", "so_dau", "so_cuoi", "so_phuong", "trang_in"], list(ch.values()))
    chuong_cua = {k: c["chuong_id"] for k, c in ch.items()}
    # formulas + ingredients + modifications
    fh, vh, mh = [], [], []
    for p in ph:
        pid = f"HNTY_{p['so']:03d}"
        bc = "; ".join(x for x in (p.get("bao_che", ""), p.get("bao_che_them", "")) if x)
        cd = "; ".join(x for x in (p.get("cach_dung", ""), p.get("cach_dung_them", "")) if x)
        ci = "; ".join(x for x in (p.get("chi_dinh", ""), p.get("chi_dinh_them", "")) if x)
        fh.append({"phuong_id": pid, "so": p["so"], "so_in": p.get("so_in", str(p["so"])), "chuong_id": chuong_cua[(p["khoa"], p["benh"])], "khoa": p["khoa"], "benh": p["benh"],
                   "ten": p.get("ten", ""), "ghi_ten": p.get("ghi_ten", ""), "vo_danh": "1" if p.get("vo_danh") else "0", "chi_dinh": ci, "cong_dung": p.get("cong_dung", ""),
                   "bao_che": bc, "dang": p.get("dang", ""), "cach_dung": cd, "duong_dung": "|".join(p.get("duong_dung", [])), "kieng": p.get("kieng", ""), "y_ly": p.get("y_ly", ""),
                   "goc": p.get("goc", ""), "xem_them": p.get("xem_them", ""), "trang_in": ";".join(str(t) for t in p["trang"]), "ma_nguon": MA_NGUON,
                   "chu_thich": ";".join(str(x) for x in ([p["chu_thich_ten"]] if p.get("chu_thich_ten") else []) + ([p["chu_thich_bao_che"]] if p.get("chu_thich_bao_che") else []) + ([p["chu_thich_cach_dung"]] if p.get("chu_thich_cach_dung") else []))})
        for j, v in enumerate(p["vi"], 1):
            vh.append({"phuong_id": pid, "thu_tu": j, "vi": v["ten"], "ten_khac": v.get("ten_khac", ""), "bo_phan": v.get("bo_phan", ""), "luong": v.get("luong", ""), "ghi": v.get("ghi", ""),
                       "vai_tro": v.get("vai_tro", ""), "chu_thich": v.get("chu_thich", ""), "trang_in": p["trang"][0]})
        for j, v in enumerate(p.get("vi_them_khi_dung", []), len(p["vi"]) + 1):
            vh.append({"phuong_id": pid, "thu_tu": j, "vi": v["ten"], "ten_khac": "", "bo_phan": "", "luong": v.get("luong", ""), "ghi": "thêm khi dùng; " + v.get("ghi", ""), "vai_tro": "", "chu_thich": "", "trang_in": p["trang"][-1]})
        k = 0
        for gg in p.get("gia_giam", []):
            k += 1; pr = gg.get("phuong_rieng")
            mh.append({"gia_giam_id": f"{pid}_GG{k:02d}", "phuong_id": pid, "loai": "phuong_rieng" if pr else ("thang" if gg.get("thang") else ("boi" if gg.get("boi") else "gia_giam")),
                       "dieu_kien": gg.get("dieu_kien", ""), "ten": gg.get("ten_bien_the", ""), "them": " | ".join(_vi_chuoi(x)[0] + ((" " + _vi_chuoi(x)[1]) if _vi_chuoi(x)[1] else "") for x in gg.get("them", [])),
                       "bot": " | ".join(gg.get("bot", [])), "thang": " | ".join(gg.get("thang", [])), "boi": " | ".join(gg.get("boi", [])),
                       "vi": " | ".join(pr["vi"]) if pr else "", "cach": pr.get("cach", "") if pr else "", "ghi": gg.get("ghi", ""), "trang_in": p["trang"][-1]})
        for bt in p.get("bien_the", []):
            k += 1
            mh.append({"gia_giam_id": f"{pid}_GG{k:02d}", "phuong_id": pid, "loai": "bien_the", "dieu_kien": "", "ten": bt.get("ten", ""), "them": "", "bot": "", "thang": "", "boi": "",
                       "vi": " | ".join(_vi_chuoi(x)[0] + ((" " + _vi_chuoi(x)[1]) if _vi_chuoi(x)[1] else "") + ((" (" + _vi_chuoi(x)[2] + ")") if _vi_chuoi(x)[2] else "") for x in bt.get("vi", [])),
                       "cach": "; ".join(x for x in (bt.get("bao_che", ""), bt.get("cach_dung", "")) if x), "ghi": "; ".join(f"{g['dieu_kien']}: thêm {' | '.join(g.get('them', []))}" for g in bt.get("gia_giam", [])), "trang_in": p["trang"][-1]})
        if p.get("phuong_kem"):
            k += 1; pk = p["phuong_kem"]
            mh.append({"gia_giam_id": f"{pid}_GG{k:02d}", "phuong_id": pid, "loai": "phuong_kem", "dieu_kien": "uống tiếp sau", "ten": pk["ten"], "them": "", "bot": "", "thang": "", "boi": "",
                       "vi": " | ".join(pk["vi"]), "cach": pk.get("lieu", ""), "ghi": "", "trang_in": p["trang"][-1]})
    for t in tc:
        fh.append({"phuong_id": f"HNTY_REF_{t['tham_chieu']:03d}", "so": "", "so_in": "", "chuong_id": chuong_cua.get((t["khoa"], t["benh"]), ""), "khoa": t["khoa"], "benh": t["benh"], "ten": t["ten"], "ghi_ten": "",
                   "vo_danh": "0", "chi_dinh": t["chi_dinh"], "cong_dung": "", "bao_che": "", "dang": "", "cach_dung": "", "duong_dung": "", "kieng": "", "y_ly": "", "goc": f"HNTY_{t['tham_chieu']:03d}",
                   "xem_them": "", "trang_in": str(t["trang_in"]), "ma_nguon": MA_NGUON, "chu_thich": ""})
    _w("formulas.csv", ["phuong_id", "so", "so_in", "chuong_id", "khoa", "benh", "ten", "ghi_ten", "vo_danh", "chi_dinh", "cong_dung", "bao_che", "dang", "cach_dung", "duong_dung", "kieng", "y_ly", "goc", "xem_them", "chu_thich", "trang_in", "ma_nguon"], fh)
    _w("formula_ingredients.csv", ["phuong_id", "thu_tu", "vi", "ten_khac", "bo_phan", "luong", "ghi", "vai_tro", "chu_thich", "trang_in"], vh)
    _w("modifications.csv", ["gia_giam_id", "phuong_id", "loai", "dieu_kien", "ten", "them", "bot", "thang", "boi", "vi", "cach", "ghi", "trang_in"], mh)
    # footnotes (tom y)
    fn = []
    for d in bg:
        for c in d.get("chu_thich_bien_tap", []):
            fn.append({"chu_thich_id": f"HNTY_CT_{d['trang_in_doc_duoc']}_{c['so']}", "trang_pdf": d["trang_pdf"], "trang_in": d["trang_in_doc_duoc"], "so": c["so"], "tom_y": c["tom_y"], "ma_nguon": MA_NGUON})
    _w("footnotes.csv", ["chu_thich_id", "trang_pdf", "trang_in", "so", "tom_y", "ma_nguon"], fn)
    # doctrine (phan II)
    dl = []
    for d in bg:
        if d.get("phan") != "duong_sinh": continue
        for dn in d["doan"]:
            dl.append({"ly_luan_id": f"HNTY_DS_{dn['so']:02d}", "muc": dn.get("muc_cha") or d["muc"], "so": dn["so"], "ten": dn["tieu_de"], "tom_y": dn["tom_y"], "loai": dn["loai"],
                       "nguon_trich": " | ".join(dn.get("nguon_trich", [])), "huyet": " | ".join(dn.get("huyet", [])), "dong_tac": dn.get("dong_tac", ""), "trang_in": d["trang_in_doc_duoc"], "ma_nguon": MA_NGUON})
    _w("doctrine.csv", ["ly_luan_id", "muc", "so", "ten", "tom_y", "loai", "nguon_trich", "huyet", "dong_tac", "trang_in", "ma_nguon"], dl)
    return 0


if __name__ == "__main__":
    lenh = sys.argv[1] if len(sys.argv) > 1 else "kiem"
    sys.exit({"kiem": kiem, "tinh_trang": tinh_trang, "xuat": xuat}[lenh]())
