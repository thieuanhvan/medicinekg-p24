# -*- coding: utf-8 -*-
"""Kiem trang (Technical Validation): khung mau + mau phan tang (de cuong: page_check_protocol.md, dang ky 30/09/2026 11:32).
Doc do thi DA SUA tu <MKG_REPO>/data/tables; ghi data/vocab/p24_page_check_sample_20260930.csv (mau)
va page_check_frame.csv (dem khung theo tang) canh script nay. Hat 20260930, muc tieu 220, toi thieu 10 / tang."""
import csv, random, re, sys
from collections import Counter, defaultdict
from pathlib import Path

G = Path("."); T = G / "data/tables"; OUT = Path(__file__).parent
SEED, N_TONG, N_MIN = 20260930, 220, 10
SACH = {"NDTH_TT501": "NDTH", "HNGTYT_TT501": "HN", "HNTY": "HNTY", "DTL": "DTL"}
SACH_TEN = {"NDTH": "Nam dược thần hiệu", "HN": "Hồng Nghĩa giác tư y thư", "HNTY": "Hoạt nhân toát yếu", "DTL": "Đỗ Tất Lợi (2004)"}
BANG = ["COMPOSED_OF", "TREATED_BY", "HAS_SYMPTOM", "INDICATED_FOR", "ENTERS_MERIDIAN", "ACTS_ON_MERIDIAN", "VARIANT_OF", "TMProhibition"]

def doc(t): return list(csv.DictReader((T / f"{t}.csv").open(encoding="utf-8-sig")))

# ---- anh trang: cung quy tac voi app.page_image (BOOK_FOLDER + page_map.csv) ----
BOOKS = G / "data/sources/books"
NDTH_Q = ("I", "II", "III", "IV", "V", "VI", "VII", "VIII", "IX", "X", "BT")
FOLDER = {**{b: ("ndth", 5) for b in NDTH_Q}, "HN": ("hnghia", 5), "HNTY": ("hnty", 0), "DTL": ("dtl", -15)}
_pm = {}
def page_map(folder):
    if folder not in _pm:
        p = BOOKS / folder / "page_map.csv"; rows = list(csv.DictReader(p.open(encoding="utf-8-sig", newline=""))) if p.exists() else []
        _pm[folder] = sorted((int(r["trang_pdf"]), int(r["trang_in"])) for r in rows if (r.get("trang_in") or "").strip().isdigit() and (r.get("trang_pdf") or "").strip().isdigit())
    return _pm[folder]
def anh(book, page):
    try: p = int(re.split(r"[-–,;]", str(page))[0].strip())
    except (ValueError, AttributeError): return ""
    if book not in FOLDER: return ""
    folder, off = FOLDER[book]
    for pdf, pr in page_map(folder):
        if pr <= p: off = pr - pdf
    f = BOOKS / folder / "pages" / f"pdf-{p - off:03d}.jpg"
    return f.relative_to(G).as_posix() if f.exists() else ""

def main():
    N = {r["node_id"]: r for r in csv.DictReader((G / "data/graph/nodes.csv").open(encoding="utf-8-sig"))}
    ten = lambda i: (N.get(i, {}).get("node_name") or i)
    pilot = {(r["quan_he"], r["chu_the_id"], r["doi_tuong_id"]) for r in csv.DictReader((G / "data/vocab/p27_page_check_pilot_20260929.csv").open(encoding="utf-8-sig"))}
    khung = defaultdict(list); loai = Counter()
    for t in BANG:
        for r in doc(t):
            s = SACH.get(r["edition_id"])
            if not s: loai[f"{t}: web/khac ({r['edition_id']})"] += 1; continue
            if r["record_status"] != "active": loai[f"{t}: deprecated"] += 1; continue
            if t == "TMProhibition":
                sub = r["formula_id"] or r["indication_id"]; obj = r["herb_id"] or r["full_name"]
                key = f"TMProhibition:{r['id']}"; rel = t
                snip = f"{r['type']} · {r['condition']} · nguyên văn: {r['verbatim']}" + (f" · {r['description']}" if r["description"] else "")
            else:
                sub, obj = r["source_id"], r["target_id"]
                if t == "INDICATED_FOR" and s == "DTL":
                    if sub.startswith("DTL_") and obj.startswith("BENH_DTL_CH"): loai["INDICATED_FOR: DTL xep vi vao chuong (cau truc)"] += 1; continue
                    rel = "INDICATED_FOR·bang8" if sub.startswith("VI_") else "INDICATED_FOR·muc"
                else: rel = t
                if (t, sub, obj) in pilot: loai[f"{t}: su kien mau thu pilot"] += 1; continue
                key = f"{t}:{sub}>{obj}@{r['edition_id']}" + (f"#{r['role']}" if t in ("ENTERS_MERIDIAN", "ACTS_ON_MERIDIAN") else "")
                nut = N.get(sub, {})
                bits = [r.get("quantity", ""), ("vai trò " + r["role"]) if r.get("role") else "", ("điều kiện: " + r["condition"]) if r.get("condition") else "", r.get("reason", ""),
                        nut.get("tieu_de", "") if t in ("HAS_SYMPTOM", "TREATED_BY") else "", nut.get("cong_dung_td", "") if rel == "INDICATED_FOR·muc" else ""]
                snip = " · ".join(b for b in bits if b)
            if (t, sub, obj) in pilot: loai[f"{t}: su kien mau thu pilot"] += 1; continue
            khung[(s, rel)].append({"fact_key": key, "sach": s, "sach_ten": SACH_TEN[s], "quan_he": rel, "quyen": r["book"], "trang": r["page"],
                                    "muc": f"{r['chapter']} · mục {r['entry_no']}" + (f" · gạch {r['order_no']}" if r.get("order_no") else ""),
                                    "chu_the_id": sub, "chu_the": ten(sub), "doi_tuong_id": obj, "doi_tuong": ten(obj) if obj in N else obj,
                                    "doan_luu": snip.replace("\n", " ")[:300], "anh_trang": anh(r["book"], r["page"])})
    tang = sorted(khung); Nh = {k: len(khung[k]) for k in tang}
    n = {k: min(Nh[k], N_MIN) for k in tang}; con = N_TONG - sum(n.values())
    # phan con lai theo ti le N_h, phan du lon nhat, khong vuot N_h
    tong = sum(Nh.values()); q = {k: con * Nh[k] / tong for k in tang}; them = {k: min(int(q[k]), Nh[k] - n[k]) for k in tang}
    du = con - sum(them.values())
    for k in sorted(tang, key=lambda k: -(q[k] - int(q[k]))):
        if du <= 0: break
        if n[k] + them[k] < Nh[k]: them[k] += 1; du -= 1
    for k in tang: n[k] += them[k]
    rng = random.Random(SEED); mau = []
    for k in tang:
        ds = sorted(khung[k], key=lambda r: r["fact_key"]); mau += rng.sample(ds, n[k])
    COT = ["row_id", "fact_key", "sach", "sach_ten", "quan_he", "quyen", "trang", "muc", "chu_the_id", "chu_the", "doi_tuong_id", "doi_tuong", "doan_luu", "anh_trang",
           "muc_dung", "trang_quy_uoc", "trang_thuc", "nghia_dung", "sai_kieu", "quyet", "loai_loi", "ghi_chu", "quyet_boi", "quyet_luc"]
    f = G / "data/vocab/p24_page_check_sample_20260930.csv"
    with f.open("w", newline="", encoding="utf-8-sig") as fh:
        w = csv.DictWriter(fh, fieldnames=COT, extrasaction="ignore"); w.writeheader()
        for i, r in enumerate(mau, 1): w.writerow(dict(r, row_id=f"p24v:{i:03d}"))
    with (OUT / "page_check_frame.csv").open("w", newline="", encoding="utf-8-sig") as fh:
        w = csv.writer(fh); w.writerow(["sach", "quan_he", "N_h", "n_h", "thieu_anh_trong_mau"])
        for k in tang: w.writerow([k[0], k[1], Nh[k], n[k], sum(1 for r in mau if (r["sach"], r["quan_he"]) == k and not r["anh_trang"])])
    print(f"khung {tong} su kien / {len(tang)} tang; mau {len(mau)} -> {f}")
    for k in tang: print(f"  {k[0]:5s} {k[1]:22s} N={Nh[k]:6d} n={n[k]:3d}")
    print("loai khoi khung:", dict(loai))
    print("thieu anh trong mau:", sum(1 for r in mau if not r["anh_trang"]))

if __name__ == "__main__": sys.exit(main())
