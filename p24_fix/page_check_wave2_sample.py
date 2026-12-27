# -*- coding: utf-8 -*-
"""Kiem trang P24 - DOT 2 (de cuong bo sung: page_check_protocol_wave2.md, dang ky 06/10/2026 truoc khi rut).
Khung = do thi hien tai (schema v19, <MKG_REPO>/data/tables/*.csv), CUNG dinh nghia su kien / loai tru nhu dot 1
(page_check_sample.py, 30/09). Mau dot 2 = 220 su kien dot 1 (qua keymap) + su kien moi, hat 20261006.

  python page_check_wave2_sample.py --frame-only   # chi dem khung + phan bo (khong rut) - dung truoc khi dang ky
  python page_check_wave2_sample.py                # rut mau, ghi tep

Ra:
  repo  data/vocab/p24_page_check_w2_<YYYYMMDD_HHMM>.csv  (tep cho nguoi cham MU: khong co phan quyet nao, khong co cot dot/trong so)
  evisyn p24_fix/page_check_w2_key.csv     (row_id -> fact_key, dot, row_id dot 1, tang, pi, trong so, r1_stale)
  evisyn p24_fix/page_check_w2_frame.csv   (tang: N_h, n carry, n moi, n_h, pi_h)
  evisyn p24_fix/rater1_w2/input_*.csv     (lo cho nguoi cham 1 = actor:assistant: su kien moi + su kien dot 1 da doi noi dung)
"""
import csv, datetime, random, sys
from collections import Counter, defaultdict
from pathlib import Path

HERE = Path(__file__).parent
sys.path.insert(0, str(HERE))
from page_check_sample import G, T, SACH, SACH_TEN, BANG, anh, doc   # dung chung quy tac anh trang va dinh nghia sach voi dot 1

SEED, N_TONG = 20261006, 400
SAN, SAN_YEU = 20, 30
YEU = {("NDTH", "HAS_SYMPTOM"), ("NDTH", "TREATED_BY")}   # hai tang yeu nhat dot 1 (7/11, 9/12)
W1 = G / "data/vocab/p24_page_check_sample_20260930.csv"
KEYMAP = G / "data/vocab/p24_keymap_page_check_20261001_0641.csv"
COT = ["row_id", "fact_key", "sach", "sach_ten", "quan_he", "quyen", "trang", "muc", "chu_the_id", "chu_the", "doi_tuong_id", "doi_tuong", "doan_luu", "anh_trang",
       "muc_dung", "trang_quy_uoc", "trang_thuc", "trang_thuc_so", "nghia_dung", "sai_kieu", "quyet", "loai_loi", "ghi_chu", "quyet_boi", "quyet_luc"]
NOIDUNG = ("quan_he", "quyen", "trang", "muc", "chu_the_id", "chu_the", "doi_tuong_id", "doi_tuong", "doan_luu")   # so de biet su kien dot 1 da doi noi dung chua


def build_frame(keep_pilot=False):
    """Khung su kien - CHEP NGUYEN logic page_check_sample.main() (dot 1), chi tach thanh ham. Tra (khung, loai).
    keep_pilot=True chi dung cho do recall (recall_sample.py): giu 29 su kien mau thu P27 vi chung van la noi dung cua do thi."""
    N = {r["node_id"]: r for r in csv.DictReader((G / "data/graph/nodes.csv").open(encoding="utf-8-sig"))}
    ten = lambda i: (N.get(i, {}).get("node_name") or i)
    pilot = set() if keep_pilot else {(r["quan_he"], r["chu_the_id"], r["doi_tuong_id"]) for r in csv.DictReader((G / "data/vocab/p27_page_check_pilot_20260929.csv").open(encoding="utf-8-sig"))}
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
                if (t, sub, obj) in pilot: loai[f"{t}: su kien mau thu P27"] += 1; continue
                key = f"{t}:{sub}>{obj}@{r['edition_id']}" + (f"#{r['role']}" if t in ("ENTERS_MERIDIAN", "ACTS_ON_MERIDIAN") else "")
                nut = N.get(sub, {})
                bits = [r.get("quantity", ""), ("vai trò " + r["role"]) if r.get("role") else "", ("điều kiện: " + r["condition"]) if r.get("condition") else "", r.get("reason", ""),
                        nut.get("tieu_de", "") if t in ("HAS_SYMPTOM", "TREATED_BY") else "", nut.get("cong_dung_td", "") if rel == "INDICATED_FOR·muc" else ""]
                snip = " · ".join(b for b in bits if b)
            if (t, sub, obj) in pilot: loai[f"{t}: su kien mau thu P27"] += 1; continue
            khung[(s, rel)].append({"fact_key": key, "sach": s, "sach_ten": SACH_TEN[s], "quan_he": rel, "quyen": r["book"], "trang": r["page"],
                                    "muc": f"{r['chapter']} · mục {r['entry_no']}" + (f" · gạch {r['order_no']}" if r.get("order_no") else ""),
                                    "chu_the_id": sub, "chu_the": ten(sub), "doi_tuong_id": obj, "doi_tuong": ten(obj) if obj in N else obj,
                                    "doan_luu": snip.replace("\n", " ")[:300], "anh_trang": anh(r["book"], r["page"]),
                                    "_chapter": r["chapter"], "_entry": r["entry_no"], "_book": r["book"]})
    return khung, loai


def wave1(khung):
    """220 hang dot 1 -> (carry: list (row_w1, fact hien tai, stale), mat: list (row_w1, ly do)). Tep mau dot 1 da mang khoa moi (01/10); keymap chi de doi chieu."""
    by_key = {f["fact_key"]: (k, f) for k, rows in khung.items() for f in rows}
    km = {r["row_id"]: r for r in csv.DictReader(KEYMAP.open(encoding="utf-8-sig"))}
    carry, mat = [], []
    for r in csv.DictReader(W1.open(encoding="utf-8-sig")):
        m = km.get(r["row_id"])
        key = (m["fact_key_moi"] if m else r["fact_key"])
        if m and m["trang_thai"] == "da_go": mat.append((r, f"keymap: {m['trang_thai']} ({m['ly_do']})")); continue
        if key not in by_key: mat.append((r, "khong con trong khung hien tai")); continue
        k, f = by_key[key]
        if k != (r["sach"], r["quan_he"]): mat.append((r, f"doi tang {r['sach']}×{r['quan_he']} -> {k[0]}×{k[1]}")); continue
        stale = [c for c in NOIDUNG if str(f[c]) != str(r[c])]
        carry.append((r, f, stale))
    return carry, mat


def allocate(Nh, n1):
    """n_h = max(n1_h, min(N_h, san_h)); san_h = 30 cho hai tang yeu, 20 cho tang khac; neu tong < 400 thi phan con lai chia theo N_h (phan du lon nhat, khong vuot N_h).
    Neu tong san > 400: giu san, co mau = tong san (de cuong muc 2.3)."""
    tang = sorted(Nh)
    n = {k: max(n1.get(k, 0), min(Nh[k], SAN_YEU if k in YEU else SAN)) for k in tang}
    con = N_TONG - sum(n.values())
    if con > 0:
        tong = sum(Nh.values()); q = {k: con * Nh[k] / tong for k in tang}; them = {k: min(int(q[k]), Nh[k] - n[k]) for k in tang}
        du = con - sum(them.values())
        for k in sorted(tang, key=lambda k: -(q[k] - int(q[k]))):
            if du <= 0: break
            if n[k] + them[k] < Nh[k]: them[k] += 1; du -= 1
        for k in tang: n[k] += them[k]
    return n


def main():
    frame_only = "--frame-only" in sys.argv
    khung, loai = build_frame()
    Nh = {k: len(v) for k, v in khung.items()}
    carry, mat = wave1(khung)
    n1 = Counter((f["sach"], f["quan_he"]) for _, f, _ in carry)
    n = allocate(Nh, n1)
    print(f"khung {sum(Nh.values())} su kien / {len(Nh)} tang; dot 1 mang sang {len(carry)}, mat {len(mat)}; tong co mau {sum(n.values())}")
    for k in sorted(Nh): print(f"  {k[0]:5s} {k[1]:22s} N={Nh[k]:6d} carry={n1.get(k, 0):3d} n={n[k]:3d} moi={n[k] - n1.get(k, 0):3d}")
    for r, why in mat: print("  MAT", r["row_id"], r["sach"], r["quan_he"], r["fact_key"], "|", why)
    print("  dot 1 doi noi dung (r1_stale):", sum(1 for _, _, s in carry if s), [(r["row_id"], s) for r, _, s in carry if s])
    print("loai khoi khung:", dict(loai))
    if frame_only: return 0
    # ---- rut: moi tang, cac su kien chua co trong mau (khong tinh khoa dot 1 da mat), xep theo fact_key, rng.sample ----
    rng = random.Random(SEED)
    dung = {f["fact_key"] for _, f, _ in carry} | {r["fact_key"] for r, _ in mat}
    moi = []
    for k in sorted(Nh):
        ds = sorted((f for f in khung[k] if f["fact_key"] not in dung), key=lambda f: f["fact_key"])
        moi += [(k, f) for f in rng.sample(ds, n[k] - n1.get(k, 0))]
    rows = [dict(f, _dot="1", _w1=r["row_id"], _stale=";".join(s)) for r, f, s in carry] + [dict(f, _dot="2", _w1="", _stale="") for _, f in moi]
    rows.sort(key=lambda f: (f["sach"], f["quan_he"], f["fact_key"]))
    stamp = datetime.datetime.now().strftime("%Y%m%d_%H%M")
    out = G / f"data/vocab/p24_page_check_w2_{stamp}.csv"
    with out.open("w", newline="", encoding="utf-8-sig") as fh:
        w = csv.DictWriter(fh, fieldnames=COT, extrasaction="ignore"); w.writeheader()
        for i, f in enumerate(rows, 1): f["row_id"] = f"p24w2:{i:03d}"; w.writerow(f)
    with (HERE / "page_check_w2_key.csv").open("w", newline="", encoding="utf-8-sig") as fh:
        w = csv.writer(fh); w.writerow(["row_id", "fact_key", "sach", "quan_he", "dot", "row_id_w1", "N_h", "n_h", "pi_h", "trong_so", "r1_stale", "anh_trang", "trang", "quyen"])
        for f in rows:
            k = (f["sach"], f["quan_he"]); w.writerow([f["row_id"], f["fact_key"], f["sach"], f["quan_he"], f["_dot"], f["_w1"], Nh[k], n[k], f"{n[k] / Nh[k]:.6f}", f"{Nh[k] / n[k]:.4f}", f["_stale"], f["anh_trang"], f["trang"], f["quyen"]])
    with (HERE / "page_check_w2_frame.csv").open("w", newline="", encoding="utf-8-sig") as fh:
        w = csv.writer(fh); w.writerow(["sach", "quan_he", "N_h", "n_carry_w1", "n_moi", "n_h", "pi_h", "thieu_anh_trong_mau"])
        for k in sorted(Nh): w.writerow([k[0], k[1], Nh[k], n1.get(k, 0), n[k] - n1.get(k, 0), n[k], f"{n[k] / Nh[k]:.6f}", sum(1 for f in rows if (f["sach"], f["quan_he"]) == k and not f["anh_trang"])])
    with (HERE / "page_check_w2_mat.csv").open("w", newline="", encoding="utf-8-sig") as fh:
        w = csv.writer(fh); w.writerow(["row_id_w1", "sach", "quan_he", "fact_key", "ly_do"])
        for r, why in mat: w.writerow([r["row_id"], r["sach"], r["quan_he"], r["fact_key"], why])
    # ---- lo cho nguoi cham 1 (actor:assistant): su kien moi + su kien dot 1 doi noi dung ----
    r1 = [f for f in rows if f["_dot"] == "2" or f["_stale"]]
    d = HERE / "rater1_w2"; d.mkdir(exist_ok=True)
    IN = ["row_id", "fact_key", "sach", "quan_he", "quyen", "trang", "muc", "chu_the_id", "chu_the", "doi_tuong_id", "doi_tuong", "doan_luu", "anh_trang"]
    lo = [r1[i::7] for i in range(7)]
    for c, part in zip("ABCDEFG", lo):
        with (d / f"input_{c}.csv").open("w", newline="", encoding="utf-8-sig") as fh:
            w = csv.DictWriter(fh, fieldnames=IN, extrasaction="ignore"); w.writeheader(); w.writerows(sorted(part, key=lambda f: f["row_id"]))
    print(f"mau {len(rows)} -> {out}; nguoi cham 1 can cham {len(r1)} (moi {sum(f['_dot'] == '2' for f in rows)}, dot 1 doi noi dung {sum(1 for f in rows if f['_stale'])})")
    print("thieu anh:", sum(1 for f in rows if not f["anh_trang"]))
    return 0

if __name__ == "__main__": sys.exit(main())
