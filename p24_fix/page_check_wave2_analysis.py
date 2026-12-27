# -*- coding: utf-8 -*-
"""Kiem trang P24 dot 2 - phan tich theo de cuong bo sung page_check_protocol_wave2.md (dang ky 06/10/2026 05:31).

Vao:
  p24_fix/page_check_w2_key.csv, page_check_w2_frame.csv          (page_check_wave2_sample.py)
  R1 (actor:assistant): rater1_w2/out_*.csv (su kien moi + dot 1 doi noi dung) + page_check_rater1_assistant.csv (dot 1, qua row_id_w1)
  R2, R3 (nguoi): mot trong hai
     --revisions data/app/export/app_Revision_blind.csv  (CS.export_blind; MOI trang thai)  [+ --traces app_decision_trace_blind.csv]
     --db        data/app/curation.sqlite (doc thang kho duyet: bang Revision + app_decision_trace)
  --r2 / --r3  actor id cua hai nguoi (mac dinh: hai nguoi co nhieu dong nhat, xep theo id)
Ra: --out (mac dinh p24_fix/page_check_w2_results.md) + page_check_w2_labels.csv (nhan gop moi nguoi cham).
Chi so (de cuong muc 4-6): uoc luong co trong so (W_h = N_h/N, = Hajek theo 1/pi) va khong trong so; n_eff theo cong thuc GOC (p^(1-p^)/V)
va cong thuc SUA (p~(1-p~)/V, chan boi n); Cohen kappa, Gwet AC1, PABAK, bang 2x2 moi muc nhi phan, moi cap nguoi cham (R2-R3 chinh; R1-R2, R1-R3 phu),
CI bootstrap 2.000 lan (hat 20261006); dieu kien giet."""
import argparse, csv, datetime, math, random, sqlite3, sys
from collections import Counter, defaultdict
from pathlib import Path

HERE = Path(__file__).parent; G = Path(".")
Z = 1.959964; SEED = 20261006; NBOOT = 2000
FIELDS = ["muc_dung", "trang_quy_uoc", "trang_thuc", "trang_thuc_so", "nghia_dung", "quyet", "loai_loi", "ghi_chu", "sai_kieu"]
BIN = {"nghĩa đúng (yes vs không)": lambda r: _yn(r.get("nghia_dung"), ("yes",), ("partly", "no")),
       "nghĩa lỏng (yes/partly vs no)": lambda r: _yn(r.get("nghia_dung"), ("yes", "partly"), ("no",)),
       "đúng mục": lambda r: _yn(r.get("muc_dung"), ("yes",), ("no",)),
       "đúng trang quy ước": lambda r: _yn(r.get("trang_quy_uoc"), ("yes",), ("no",)),
       "in trên trang trích": lambda r: _yn(r.get("trang_thuc"), ("yes",), ("no",)),
       "quyết (dung vs sai)": lambda r: _yn(r.get("quyet"), ("dung",), ("sai",))}
LOI = ["phu_dinh_cam_ky", "ke_thua_bien_the", "cong_dung_thanh_trieu_chung", "tieu_de_nhom_thanh_quan_he", "sai_trang", "sai_muc", "ocr_sai_chu", "chuan_hoa_sai", "khac"]


def _yn(v, yes, no):
    v = (v or "").strip().lower()
    return 1 if v in yes else 0 if v in no else None


def wilson(x, n, z=Z):
    if n <= 0: return (float("nan"),) * 3
    p = min(max(x / n, 0.0), 1.0); d = 1 + z * z / n; c = (p + z * z / (2 * n)) / d; h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return p, max(0.0, c - h), min(1.0, c + h)


def weighted(cells):
    """cells: (N_h, n_h, x_h), x_h co the le (diem trung binh hai nguoi). Tra dict: p, V, n, neff_goc, ci_goc, neff_sua, ci_sua, wald."""
    cells = [c for c in cells if c[1] > 0]; Nt = sum(c[0] for c in cells); n = sum(c[1] for c in cells)
    if not Nt: return None
    p = sum(N / Nt * x / k for N, k, x in cells)
    V = sum((N / Nt) ** 2 * (1 - k / N) * ((x + .5) / (k + 1)) * (1 - (x + .5) / (k + 1)) / k for N, k, x in cells)
    pt = sum(N / Nt * (x + .5) / (k + 1) for N, k, x in cells)
    if V <= 0: return dict(p=p, V=0, n=n, neff_goc=float("inf"), ci_goc=(p, p), neff_sua=float("inf"), ci_sua=(p, p), wald=(p, p))
    neff_goc = p * (1 - p) / V                       # cong thuc dang ky goc 30/09 11:32
    neff_sua = min(pt * (1 - pt) / V, n)             # sua doi sau dang ky 30/09 11:40
    ci = lambda ne: wilson(p * ne, ne)[1:] if ne > 0 else (0.0, 1.0)
    se = math.sqrt(V)
    return dict(p=p, V=V, n=n, neff_goc=neff_goc, ci_goc=ci(neff_goc), neff_sua=neff_sua, ci_sua=ci(neff_sua), wald=(max(0, p - Z * se), min(1, p + Z * se)))


def agree(a, b):
    """a, b: list 0/1 cung do dai. -> dict n, po, kappa, ac1, pabak, bang 2x2."""
    n = len(a)
    if not n: return None
    t = Counter(zip(a, b)); po = (t[(1, 1)] + t[(0, 0)]) / n
    pa, pb = sum(a) / n, sum(b) / n
    pe = pa * pb + (1 - pa) * (1 - pb)
    kappa = (po - pe) / (1 - pe) if pe < 1 else float("nan")
    pi = (pa + pb) / 2; pe1 = 2 * pi * (1 - pi)
    ac1 = (po - pe1) / (1 - pe1) if pe1 < 1 else float("nan")
    return dict(n=n, po=po, kappa=kappa, ac1=ac1, pabak=2 * po - 1, t=t)


def boot(a, b, key):
    rng = random.Random(SEED); n = len(a); vals = []
    for _ in range(NBOOT):
        idx = [rng.randrange(n) for _ in range(n)]
        r = agree([a[i] for i in idx], [b[i] for i in idx])[key]
        if r == r: vals.append(r)
    vals.sort()
    return (vals[int(.025 * len(vals))], vals[int(.975 * len(vals)) - 1]) if vals else (float("nan"),) * 2


def pct(v): return "—" if v is None or v != v else f"{100 * v:.1f}"
def f2(v): return "—" if v is None or v != v else f"{v:.3f}"


def read_csv(p): return list(csv.DictReader(Path(p).open(encoding="utf-8-sig")))


def human_labels(rev_rows, trace_rows):
    """Revision cua bang p24_page_check_w2_* -> {rater: {row_id: {field: value}}} (ban moi nhat moi o), + giay / su kien tu vet."""
    lab = defaultdict(lambda: defaultdict(dict))
    rv = [r for r in rev_rows if str(r["table_name"]).startswith("p24_page_check_w2") and r.get("curation_status", "") not in ("withdrawn", "rejected")]
    for r in sorted(rv, key=lambda r: r["proposed_at"]): lab[r["proposed_by"]][r["row_id"]][r["field"]] = r["new_value"]
    sec = defaultdict(list)
    for t in trace_rows:
        if str(t.get("table_name", "")).startswith("p24_page_check_w2") and str(t.get("seconds", "")).replace(".", "", 1).isdigit(): sec[t["actor"]].append(float(t["seconds"]))
    return lab, sec


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--revisions"); ap.add_argument("--traces"); ap.add_argument("--db")
    ap.add_argument("--r2"); ap.add_argument("--r3"); ap.add_argument("--key", default=str(HERE / "page_check_w2_key.csv")); ap.add_argument("--frame", default=str(HERE / "page_check_w2_frame.csv"))
    ap.add_argument("--r1-dir", default=str(HERE / "rater1_w2")); ap.add_argument("--r1-w1", default=str(HERE / "page_check_rater1_assistant.csv"))
    ap.add_argument("--out", default=str(HERE / "page_check_w2_results.md"))
    a = ap.parse_args(argv)
    KEY = {r["row_id"]: r for r in read_csv(a.key)}; FR = read_csv(a.frame)
    Nh = {(f["sach"], f["quan_he"]): int(f["N_h"]) for f in FR}
    # ---- R1 ----
    R1 = {}
    w1 = {r["row_id"]: r for r in read_csv(a.r1_w1)} if Path(a.r1_w1).exists() else {}
    new = {}
    for f in sorted(Path(a.r1_dir).glob("out_*.csv")):
        for r in read_csv(f): new[r["row_id"].strip()] = {k.strip(): (v or "").strip() for k, v in r.items() if k}
    for rid, k in KEY.items():
        if rid in new: R1[rid] = new[rid]
        elif k["dot"] == "1" and not k["r1_stale"] and k["row_id_w1"] in w1:
            o = dict(w1[k["row_id_w1"]]); o["trang_thuc_so"] = o.get("trang_that") or (k["trang"] if o.get("trang_thuc") == "yes" else ""); R1[rid] = o
        if rid in R1 and not R1[rid].get("quyet") and R1[rid].get("nghia_dung"):
            r = R1[rid]; R1[rid]["quyet"] = "dung" if (r.get("muc_dung") == "yes" and r.get("trang_quy_uoc") == "yes" and r.get("nghia_dung") == "yes") else "sai"
    # ---- nguoi ----
    rev, tr = [], []
    if a.db:
        con = sqlite3.connect(a.db); con.row_factory = sqlite3.Row
        rev = [dict(r) for r in con.execute("SELECT * FROM Revision")]
        try: tr = [dict(r) for r in con.execute("SELECT * FROM app_decision_trace")]
        except sqlite3.Error: tr = []
    elif a.revisions:
        rev = read_csv(a.revisions); tr = read_csv(a.traces) if a.traces and Path(a.traces).exists() else []
    lab, sec = human_labels(rev, tr)
    ids = sorted(lab, key=lambda k: (-len(lab[k]), k))
    r2 = a.r2 or (sorted(ids[:2])[0] if len(ids) >= 1 else ""); r3 = a.r3 or (sorted(ids[:2])[1] if len(ids) >= 2 else "")
    RAT = {"R1 (trợ lý)": R1, f"R2 ({r2 or '—'})": dict(lab.get(r2, {})), f"R3 ({r3 or '—'})": dict(lab.get(r3, {}))}
    names = list(RAT)
    # ---- nhan gop ----
    with (Path(a.out).with_name("page_check_w2_labels.csv")).open("w", newline="", encoding="utf-8-sig") as fh:
        w = csv.writer(fh); w.writerow(["row_id", "sach", "quan_he", "dot", "pi_h"] + [f"{x}_{f}" for x in ("R1", "R2", "R3") for f in FIELDS])
        for rid, k in KEY.items(): w.writerow([rid, k["sach"], k["quan_he"], k["dot"], k["pi_h"]] + [RAT[n].get(rid, {}).get(f, "") for n in names for f in FIELDS])
    L = []; ap_ = L.append
    now = datetime.datetime.now().strftime("%d/%m/%Y %H:%M")
    ap_(f"# Kiểm trang P24 đợt 2 — kết quả\n\nSinh bởi `page_check_wave2_analysis.py` lúc {now} (giờ máy). Đề cương: `page_check_protocol_wave2.md` (06/10/2026 05:31). "
        f"Nguồn phán quyết người: `{a.db or a.revisions or '(không có)'}`. R2 = `{r2 or '—'}`, R3 = `{r3 or '—'}`.\n")
    for n_ in names: ap_(f"- {n_}: {sum(1 for rid in KEY if RAT[n_].get(rid, {}).get('nghia_dung'))} / {len(KEY)} sự kiện có `nghia_dung`.")
    for who, s in sec.items():
        if s: s = sorted(s); ap_(f"- Thời gian ({who}, từ vết quyết định): trung vị {s[len(s) // 2]:.0f} giây / sự kiện, n = {len(s)}.")
    others = [x for x in ids if x not in (r2, r3)]
    if others: ap_(f"- Người khác trong kho (không phân tích): {', '.join(others)}")
    # ---- uoc luong ----
    def score(rid, who):
        if who == "chinh (TB R2, R3)":
            v = [BIN["nghĩa đúng (yes vs không)"](RAT[n_].get(rid, {})) for n_ in names[1:]]
            return None if None in v else sum(v) / 2
        if who == "chat (R2 ∧ R3)":
            v = [BIN["nghĩa đúng (yes vs không)"](RAT[n_].get(rid, {})) for n_ in names[1:]]
            return None if None in v else float(all(v))
        return BIN["nghĩa đúng (yes vs không)"](RAT[who].get(rid, {}))
    def est(who, keys_filter=lambda k: True, fn=None):
        cells = defaultdict(lambda: [0, 0.0])
        for rid, k in KEY.items():
            if not keys_filter(k): continue
            s = fn(rid) if fn else score(rid, who)
            if s is None: continue
            c = cells[(k["sach"], k["quan_he"])]; c[0] += 1; c[1] += s
        cl = [(Nh[h], c[0], c[1]) for h, c in cells.items()]
        n = sum(c[1] for c in cl); x = sum(c[2] for c in cl)
        return weighted(cl), (x, n)
    ap_("\n## 1. Độ chính xác nghĩa (chính) — có trọng số và không trọng số\n")
    ap_("n_eff gốc = p̂(1 − p̂)/V (đăng ký 30/09 11:32); n_eff sửa = p̃(1 − p̃)/V, chặn bởi n (sửa 30/09 11:40). Trọng số W_h = N_h/N (= Hájek theo 1/π_h).\n")
    ap_("| Nhóm | Người | n | có trọng số | CI (n_eff sửa) | n_eff sửa | CI (n_eff gốc) | n_eff gốc | Wald | không trọng số [Wilson] |\n|---|---|---:|---:|---|---:|---|---:|---|---|")
    ROWS = [("Toàn khung", lambda k: True)] + [(s, (lambda s: lambda k: k["sach"] == s)(s)) for s in ("NDTH", "HN", "HNTY", "DTL")] + \
           [(q, (lambda q: lambda k: k["quan_he"].split("·")[0] == q)(q)) for q in sorted({k["quan_he"].split("·")[0] for k in KEY.values()})]
    WHO = ["chinh (TB R2, R3)", "chat (R2 ∧ R3)"] + names
    chinh = None
    for g, flt in ROWS:
        for who in (WHO if g == "Toàn khung" else ["chinh (TB R2, R3)"] + names[:1]):
            e, (x, n) = est(who, flt)
            if not e: ap_(f"| {g} | {who} | 0 | — | | | | | | |"); continue
            u = wilson(x, n)
            ap_(f"| {g} | {who} | {n} | {pct(e['p'])} % | [{pct(e['ci_sua'][0])}; {pct(e['ci_sua'][1])}] | {e['neff_sua']:.0f} | [{pct(e['ci_goc'][0])}; {pct(e['ci_goc'][1])}] | {e['neff_goc']:.0f} | [{pct(e['wald'][0])}; {pct(e['wald'][1])}] | {pct(u[0])} % [{pct(u[1])}; {pct(u[2])}] |")
            if g == "Toàn khung" and who.startswith("chinh"): chinh = e
    ap_("\n## 2. Theo tầng (không trọng số trong tầng, Wilson)\n")
    ap_("| Sách | Quan hệ | N_h | n_h | " + " | ".join(f"{n_} nghĩa yes" for n_ in names) + " | TB R2,R3 |\n|---|---|---:|---:|" + "---|" * (len(names) + 1))
    for f in FR:
        ks = [rid for rid, k in KEY.items() if (k["sach"], k["quan_he"]) == (f["sach"], f["quan_he"])]
        cols = []
        for n_ in names:
            v = [BIN["nghĩa đúng (yes vs không)"](RAT[n_].get(r, {})) for r in ks]; v = [x for x in v if x is not None]
            p = wilson(sum(v), len(v)); cols.append(f"{sum(v)}/{len(v)} [{pct(p[1])}; {pct(p[2])}]" if v else "—")
        m = [score(r, "chinh (TB R2, R3)") for r in ks]; m = [x for x in m if x is not None]
        ap_(f"| {f['sach']} | {f['quan_he']} | {f['N_h']} | {f['n_h']} | " + " | ".join(cols) + f" | {pct(sum(m) / len(m)) if m else '—'} |")
    ap_("\n## 3. Chỉ số phụ (có trọng số, toàn khung)\n\n| Chỉ số | " + " | ".join(names) + " |\n|---|" + "---|" * len(names))
    for nm, fn in BIN.items():
        cells = []
        for n_ in names:
            e, _ = est(None, fn=lambda rid, n_=n_, fn=fn: fn(RAT[n_].get(rid, {})))
            cells.append(f"{pct(e['p'])} % [{pct(e['ci_sua'][0])}; {pct(e['ci_sua'][1])}]" if e else "—")
        ap_(f"| {nm} | " + " | ".join(cells) + " |")
    # ---- dong thuan ----
    ap_("\n## 4. Đồng thuận giữa người chấm (trên mẫu, không trọng số; CI bootstrap 2.000, hạt 20261006)\n")
    PAIRS = [(names[1], names[2], "chính"), (names[0], names[1], "phụ"), (names[0], names[2], "phụ")]
    ap_("| Cặp | Mục | n | đồng ý quan sát | κ Cohen [CI] | Gwet AC1 [CI] | PABAK | 2×2 (a=1,b=1 / 1,0 / 0,1 / 0,0) |\n|---|---|---:|---:|---|---|---:|---|")
    kill_k = None
    for x, y, vai in PAIRS:
        for nm, fn in BIN.items():
            A, B = [], []
            for rid in KEY:
                u, v = fn(RAT[x].get(rid, {})), fn(RAT[y].get(rid, {}))
                if u is not None and v is not None: A.append(u); B.append(v)
            g = agree(A, B)
            if not g: ap_(f"| {x} – {y} ({vai}) | {nm} | 0 | — | | | | |"); continue
            kc, ac = boot(A, B, "kappa"), boot(A, B, "ac1")
            t = g["t"]
            ap_(f"| {x} – {y} ({vai}) | {nm} | {g['n']} | {pct(g['po'])} % | {f2(g['kappa'])} [{f2(kc[0])}; {f2(kc[1])}] | {f2(g['ac1'])} [{f2(ac[0])}; {f2(ac[1])}] | {f2(g['pabak'])} | {t[(1, 1)]} / {t[(1, 0)]} / {t[(0, 1)]} / {t[(0, 0)]} |")
            if vai == "chính" and nm.startswith("nghĩa đúng"): kill_k = g
    ap_("\n### Bảng 3×3 `nghia_dung` (hàng R2, cột R3)\n\n| R2 \\ R3 | yes | partly | no |\n|---|---:|---:|---:|")
    t3 = Counter((RAT[names[1]].get(r, {}).get("nghia_dung", ""), RAT[names[2]].get(r, {}).get("nghia_dung", "")) for r in KEY)
    for u in ("yes", "partly", "no"): ap_(f"| {u} | " + " | ".join(str(t3[(u, v)]) for v in ("yes", "partly", "no")) + " |")
    # ---- loi, trang ----
    ap_("\n## 5. Loại lỗi (lượt) theo người chấm\n\n| Loại lỗi | " + " | ".join(names) + " |\n|---|" + "---:|" * len(names))
    cnt = {n_: Counter(l.strip() for r in RAT[n_].values() for l in (r.get("loai_loi") or "").split(";") if l.strip()) for n_ in names}
    for l in LOI + sorted(set().union(*cnt.values()) - set(LOI)): ap_(f"| {l}{'' if l in LOI else ' (ngoài danh sách)'} | " + " | ".join(str(cnt[n_][l]) for n_ in names) + " |")
    ap_("\n## 6. Trang thật (`trang_thuc_so` − `trang`) theo sách\n\n| Sách | Người | n có số | = trang | +1 | +2 | ≥ +3 | âm |\n|---|---|---:|---:|---:|---:|---:|---:|")
    for s in ("NDTH", "HN", "HNTY", "DTL"):
        for n_ in names:
            d = []
            for rid, k in KEY.items():
                if k["sach"] != s: continue
                v = RAT[n_].get(rid, {}).get("trang_thuc_so", "")
                try: d.append(int(str(v).split("-")[0]) - int(str(k["trang"]).split("-")[0]))
                except ValueError: pass
            c = Counter(min(x, 3) if x >= 0 else -1 for x in d)
            ap_(f"| {s} | {n_} | {len(d)} | {c[0]} | {c[1]} | {c[2]} | {c[3]} | {c[-1]} |")
    # ---- dieu kien giet ----
    ap_("\n## 7. Điều kiện giết (đề cương mục 6)\n")
    if chinh:
        v = "CHẾT" if (chinh["p"] < .80 or chinh["ci_sua"][0] < .75) else "qua"
        ap_(f"- Độ chính xác nghĩa chính (TB R2, R3, có trọng số) {pct(chinh['p'])} %, cận dưới (n_eff sửa) {pct(chinh['ci_sua'][0])} %, (n_eff gốc) {pct(chinh['ci_goc'][0])} % → **{v}** (ngưỡng < 80 % hoặc cận dưới < 75 %).")
    else: ap_("- Độ chính xác nghĩa chính: chưa có đủ phán quyết của R2 và R3.")
    if kill_k:
        k_, a_ = kill_k["kappa"], kill_k["ac1"]
        v = "CHẾT" if (k_ < .6 and a_ < .6) else "không chết tự động — một trong hai < 0,6, anh Vân quyết" if (k_ < .6 or a_ < .6) else "qua"
        ap_(f"- Đồng thuận R2–R3 `nghia_dung`: κ = {f2(k_)}, AC1 = {f2(a_)} → **{v}**.")
    else: ap_("- Đồng thuận R2–R3: chưa có cặp phán quyết.")
    ap_("- Recall: xem `recall_match.py` (recall_out/recall_results.md).")
    Path(a.out).write_text("\n".join(L) + "\n", encoding="utf-8")
    print(f"R1 {len(R1)}; R2 {r2} {len(lab.get(r2, {}))}; R3 {r3} {len(lab.get(r3, {}))} -> {a.out}")
    return chinh, kill_k

if __name__ == "__main__": main()
