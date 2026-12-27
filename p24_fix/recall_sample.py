# -*- coding: utf-8 -*-
"""Do recall P24 - rut 30 muc (de cuong bo sung page_check_protocol_wave2.md muc 5, dang ky 06/10/2026 truoc khi rut).

  python recall_sample.py --frame-only   # dem khung muc theo sach (khong rut)
  python recall_sample.py                # rut 30 muc, ghi tep

Don vi = MUC (entry) theo tung sach:
  NDTH : (quyen, chuong, so muc) - so muc la so in (chi chu so);
  HN   : (chuong, so muc) - Thap tam phuong (I..XIII), Thuong han 37 chuy (1..37), Tang phu kinh lac (01..12);
  HNTY : (chuong, so bai) - chi so bai in (chu so; bo tham chieu HNTY_REF_*);
  DTL  : muc vi (stt trong muc_vi.csv) - gom quy kinh, chu tri (INDICATED_FOR·muc) va don thuoc stt.k; KHONG gom Bang VIII.
Khoang trang: NDTH/HN/HNTY = [min, max] trang cua moi su kien do thi trong muc (HNTY them trang_in cua formulas.csv);
DTL = [trang_in, trang_in_cuoi] cua muc_vi.csv. Chi nhan muc co khoang <= 2 trang in.
Ra: repo data/vocab/p24_recall_<YYYYMMDD_HHMM>.csv (MU: khong co su kien do thi), evisyn p24_fix/recall_key.csv + recall_kg_facts.csv."""
import csv, datetime, random, sys
from collections import defaultdict
from pathlib import Path

HERE = Path(__file__).parent
sys.path.insert(0, str(HERE))
from page_check_sample import G, SACH_TEN, anh
from page_check_wave2_sample import build_frame

SEED = 20261006
QUOTA = [("NDTH", 8), ("HN", 8), ("HNTY", 7), ("DTL", 7)]
TRANG_MIN, TRANG_MAX = 20, 50
BOOKS = G / "data/sources/books"


def _int(p):
    try: return int(str(p).split("-")[0].split("–")[0].strip())
    except ValueError: return None


def entry_frame():
    """{(sach, khoa muc): {"facts": [...], "lo": int, "hi": int, "quyen": str, "nhan": str}} cho moi muc hop le (chua loc khoang trang)."""
    khung, _ = build_frame(keep_pilot=True)
    muc_vi = {r["stt"]: r for r in csv.DictReader((BOOKS / "dtl/muc_vi.csv").open(encoding="utf-8-sig"))}
    ht_trang = {r["so_in"] or r["so"]: _int(r["trang_in"]) for r in csv.DictReader((BOOKS / "hnty/formulas.csv").open(encoding="utf-8-sig"))}
    E = defaultdict(lambda: {"facts": [], "pages": set()})
    for (s, rel), rows in khung.items():
        for f in rows:
            b, ch, en = f["_book"], f["_chapter"], str(f["_entry"]).strip()
            if s == "NDTH":
                if not en.isdigit(): continue
                k = (s, b, ch, en)
            elif s == "HN":
                if not en: continue
                k = (s, b, ch, en)
            elif s == "HNTY":
                if not en.isdigit(): continue
                k = (s, b, ch, en)
            else:   # DTL
                if rel == "INDICATED_FOR·bang8": continue
                stt = en.split(".")[0] if rel in ("COMPOSED_OF", "TREATED_BY") else en
                if stt not in muc_vi: continue
                k = (s, "DTL", "", stt)
            E[k]["facts"].append(f)
            p = _int(f["trang"])
            if p is not None: E[k]["pages"].add(p)
    out = {}
    for k, e in E.items():
        s, b, ch, en = k
        if s == "DTL":
            m = muc_vi[en]; lo, hi = _int(m["trang_in"]), _int(m["trang_in_cuoi"]) or _int(m["trang_in"])
            nhan = f"mục {en}. {m['ten_vi']} (chương {m['chuong_so']})"
        else:
            ps = set(e["pages"])
            if s == "HNTY" and ht_trang.get(en): ps.add(ht_trang[en])
            if not ps: continue
            lo, hi = min(ps), max(ps)
            nhan = {"NDTH": f"Quyển {b} · {ch} · mục {en}", "HN": f"{ch} · mục {en}", "HNTY": f"{ch} · bài số {en}"}[s]
        if lo is None or hi is None: continue
        out[k] = {"facts": e["facts"], "lo": lo, "hi": hi, "quyen": b if s != "HNTY" else "HNTY", "nhan": nhan}
    return out


def main():
    frame_only = "--frame-only" in sys.argv
    F = entry_frame()
    ok = {k: v for k, v in F.items() if v["hi"] - v["lo"] + 1 <= 2}
    for s, q in QUOTA:
        tat = [k for k in F if k[0] == s]; du = [k for k in ok if k[0] == s]
        print(f"{s:5s} muc {len(tat):5d}; khoang <= 2 trang {len(du):5d}; can {q}; so su kien do thi/muc (<=2 tr): trung binh {sum(len(ok[k]['facts']) for k in du) / max(1, len(du)):.1f}, max {max((len(ok[k]['facts']) for k in du), default=0)}")
    if frame_only: return 0
    for kk in range(0, 100):
        rng = random.Random(SEED + kk); chon = []
        for s, q in QUOTA:
            ds = sorted(k for k in ok if k[0] == s)
            chon += rng.sample(ds, q)
        tong = sum(ok[k]["hi"] - ok[k]["lo"] + 1 for k in chon)
        if TRANG_MIN <= tong <= TRANG_MAX: break
        print(f"hat {SEED + kk}: tong trang {tong} ngoai [{TRANG_MIN}; {TRANG_MAX}] -> rut lai")
    phan_biet = len({(ok[k]["quyen"], p) for k in chon for p in range(ok[k]["lo"], ok[k]["hi"] + 1)})
    stamp = datetime.datetime.now().strftime("%Y%m%d_%H%M")
    out = G / f"data/vocab/p24_recall_{stamp}.csv"
    COT = ["row_id", "sach", "sach_ten", "quyen", "trang", "trang_cuoi", "muc", "anh_trang", "su_kien", "xong", "ghi_chu", "quyet_boi", "quyet_luc"]
    with out.open("w", newline="", encoding="utf-8-sig") as fh, (HERE / "recall_key.csv").open("w", newline="", encoding="utf-8-sig") as fk, \
         (HERE / "recall_kg_facts.csv").open("w", newline="", encoding="utf-8-sig") as ff:
        w = csv.DictWriter(fh, fieldnames=COT); w.writeheader()
        wk = csv.writer(fk); wk.writerow(["row_id", "sach", "quyen", "chuong", "muc_so", "trang", "trang_cuoi", "so_trang", "n_su_kien_do_thi", "muc", "hat"])
        wf = csv.writer(ff); wf.writerow(["row_id", "fact_key", "quan_he", "chu_the_id", "chu_the", "doi_tuong_id", "doi_tuong", "trang", "doan_luu"])
        for i, k in enumerate(chon, 1):
            e = ok[k]; rid = f"p24r:{i:02d}"
            w.writerow({"row_id": rid, "sach": k[0], "sach_ten": SACH_TEN[k[0]], "quyen": e["quyen"], "trang": e["lo"], "trang_cuoi": e["hi"], "muc": e["nhan"],
                        "anh_trang": anh(e["quyen"], e["lo"]), "su_kien": "", "xong": "", "ghi_chu": "", "quyet_boi": "", "quyet_luc": ""})
            wk.writerow([rid, k[0], e["quyen"], k[2], k[3], e["lo"], e["hi"], e["hi"] - e["lo"] + 1, len(e["facts"]), e["nhan"], SEED + kk])
            for f in sorted(e["facts"], key=lambda f: f["fact_key"]):
                wf.writerow([rid, f["fact_key"], f["quan_he"], f["chu_the_id"], f["chu_the"], f["doi_tuong_id"], f["doi_tuong"], f["trang"], f["doan_luu"]])
    print(f"hat dung {SEED + kk} (k = {kk}); 30 muc; tong trang (cong do dai muc) {tong}; trang phan biet {phan_biet}; su kien do thi {sum(len(ok[k]['facts']) for k in chon)} -> {out}")
    for k in chon: print("  ", k[0], ok[k]["nhan"], f"tr. {ok[k]['lo']}–{ok[k]['hi']}", len(ok[k]["facts"]), "su kien")
    return 0

if __name__ == "__main__": sys.exit(main())
