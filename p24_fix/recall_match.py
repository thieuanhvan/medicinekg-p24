# -*- coding: utf-8 -*-
"""Do recall P24 (de cuong page_check_protocol_wave2.md muc 7): khop su kien NGUOI chep mu voi su kien DO THI cua 30 muc.

Vao:
  --kg       p24_fix/recall_kg_facts.csv (mac dinh)  su kien do thi cua 30 muc (recall_sample.py)
  --key      p24_fix/recall_key.csv (mac dinh)       muc -> sach
  --human    CSV nguoi chep. Hai dang:
             (a) xuat kho duyet: app_Revision_blind.csv (CS.export_blind) - lay Revision field = su_kien cua bang p24_recall_*, ban moi nhat moi (nguoi, muc);
             (b) tep phang co cot row_id, su_kien, rater (vd. tep thu tong hop).
  --phan-xu  (tuy chon) recall_phan_xu.csv da dien cot phan_xu = khop | khong (sinh boi lan chay truoc); 'khop' duoc tinh vao recall chinh.
  --out      thu muc ra (mac dinh p24_fix/recall_out/)
Ra: recall_results.md, recall_pairs.csv (cap khop), recall_phan_xu.csv (can phan xu: su kien nguoi chua khop + ung vien gan; su kien do thi khong co trong danh sach nguoi).

Khop (mot-mot, tham lam theo diem, trong cung muc): cung quan he (nhom tuong duong) + doi tuong cung KHAI NIEM sau chuan hoa cua chinh do thi:
  vi        : load_graph.ma() + data/vocab/herb_variants.csv (ten_goc / ten_chuan -> KV_*) + NORMALISED_TO cua nut do thi;
  trieu chung / benh: vocab_symptoms.chuan_hoa() + symptom_variants.csv (-> KTC_*) + NORMALISED_TO;
  kinh      : theo tang / phu (TMMeridian.organ);
  bai / chi dinh (doi tuong TREATED_BY, VARIANT_OF): Jaccard am tiet bo dau >= 0,5 hoac chua nhau.
Diem = 1 + Jaccard chu the (chu the chi de tach hoa). Cap khong khop ma cung quan he va Jaccard doi tuong >= 0,3 -> danh sach phan xu."""
import argparse, csv, math, re, sys, unicodedata
from collections import Counter, defaultdict
from pathlib import Path

HERE = Path(__file__).parent; G = Path(".")
sys.path.insert(0, str(G))
Z = 1.959964
REL = {"composed_of": "COMPOSED_OF", "treated_by": "TREATED_BY", "has_symptom": "HAS_SYMPTOM", "indicated_for": "INDICATED_FOR", "enters_meridian": "ENTERS_MERIDIAN",
       "acts_on_meridian": "ACTS_ON_MERIDIAN", "variant_of": "VARIANT_OF", "cam_dung": "CAM", "cam": "CAM", "tmprohibition": "CAM", "cam_ky": "CAM", "kieng": "CAM"}
LOAI_DOI_TUONG = {"COMPOSED_OF": "vi", "CAM": "vi", "HAS_SYMPTOM": "tc", "INDICATED_FOR": "tc", "ENTERS_MERIDIAN": "kinh", "ACTS_ON_MERIDIAN": "kinh", "TREATED_BY": "chuoi", "VARIANT_OF": "chuoi"}


def ma(s):
    """Giong load_graph.ma(): bo dau, chu hoa, ky tu la -> '_'."""
    s = (s or "").lower().replace("đ", "d")
    s = "".join(c for c in unicodedata.normalize("NFD", s) if not unicodedata.combining(c))
    return re.sub(r"_+", "_", re.sub(r"[^a-z0-9]+", "_", s)).strip("_").upper()


def am_tiet(s): return {t for t in ma(s).split("_") if t}


def jac(a, b):
    A, B = am_tiet(a), am_tiet(b)
    return len(A & B) / len(A | B) if A and B else 0.0


def rel_chuan(r):
    k = ma(r).lower()
    if k.startswith("indicated_for"): return "INDICATED_FOR"
    return REL.get(k, "")


def wilson(x, n, z=Z):
    if n <= 0: return (float("nan"),) * 3
    p = x / n; d = 1 + z * z / n; c = (p + z * z / (2 * n)) / d; h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return p, max(0.0, c - h), min(1.0, c + h)


class ChuanHoa:
    """Chuan hoa doi tuong ve tap khoa khai niem, dung tu vung + NORMALISED_TO cua chinh do thi."""
    def __init__(self):
        rd = lambda p: list(csv.DictReader(p.open(encoding="utf-8-sig")))
        self.nt = defaultdict(set)
        for r in rd(G / "data/tables/NORMALISED_TO.csv"):
            if r["record_status"] == "active": self.nt[r["source_id"]].add(r["target_id"])
        self.vi = defaultdict(set); self.tc = defaultdict(set)
        for r in rd(G / "data/vocab/herb_variants.csv"):
            if r["khai_niem_id"]:
                for t in (r["ten_goc"], r["ten_chuan"]): self.vi[ma(t)].add(r["khai_niem_id"])
        for r in rd(G / "data/vocab/symptom_variants.csv"):
            if r["khai_niem_id"]:
                for t in (r["ten_goc"], r["ten_chuan"]): self.tc[ma(t)].add(r["khai_niem_id"])
        try:
            import vocab_symptoms; self._ch = vocab_symptoms.chuan_hoa
        except Exception as e:   # khong import duoc thi bo buoc chuan_hoa (ghi ro trong bao cao)
            print("canh bao: khong import duoc vocab_symptoms.chuan_hoa:", e); self._ch = None
        self.organ = {}
        for r in rd(G / "data/tables/TMMeridian.csv"):
            o = ma(r["organ"].split("(")[0]).lower()
            if o and not o.startswith("governor") and not o.startswith("conception"): self.organ[o] = r["node_id"]
        self.organ.update({"tam_bao": "KINH_THU_QUYET_AM_TAM_BAO_LAC", "doc": "KINH_DOC_MACH", "nham": "KINH_NHAM_MACH", "dom": "KINH_TUC_THIEU_DUONG_DOM"})

    def kinh(self, text):
        t = "_" + ma(text).lower() + "_"
        for o in sorted(self.organ, key=len, reverse=True):
            if f"_{o}_" in t: return {self.organ[o]}
        return set()

    def nguoi(self, loai, text):
        """Tap khoa cua doi tuong do nguoi ghi."""
        text = (text or "").strip()
        if loai == "kinh": return self.kinh(text)
        k = {"S:" + ma(text)}
        if loai == "vi": k |= self.vi.get(ma(text), set())
        if loai == "tc":
            k |= self.tc.get(ma(text), set())
            if self._ch:
                try:
                    ten = self._ch(text)[0]; k |= {"S:" + ma(ten)} | self.tc.get(ma(ten), set())
                except Exception: pass
        return k

    def do_thi(self, loai, node_id, name):
        if loai == "kinh": return {node_id} if node_id.startswith("KINH_") else self.kinh(name)
        k = {"S:" + ma(name)} | self.nt.get(node_id, set())
        if loai == "vi": k |= self.vi.get(ma(name), set())
        if loai == "tc":
            k |= self.tc.get(ma(name), set())
            if self._ch:
                try:
                    ten = self._ch(name)[0]; k |= {"S:" + ma(ten)} | self.tc.get(ma(ten), set())
                except Exception: pass
        return k


def doc_nguoi(path):
    """-> {(rater, row_id): [(idx, chu_the, rel_goc, rel, doi_tuong, dong_goc)]}, danh sach dong hong."""
    rows = list(csv.DictReader(Path(path).open(encoding="utf-8-sig")))
    texts = {}
    if rows and "table_name" in rows[0]:   # (a) xuat kho duyet
        rv = [r for r in rows if str(r["table_name"]).startswith("p24_recall") and r["field"] == "su_kien" and r.get("curation_status", "") in ("submitted", "accepted", "")]
        for r in sorted(rv, key=lambda r: r["proposed_at"]): texts[(r["proposed_by"], r["row_id"])] = r["new_value"]
    else:   # (b) tep phang
        for r in rows: texts[(r.get("rater", "rater"), r["row_id"])] = r["su_kien"]
    out, hong = {}, []
    for k, t in texts.items():
        ds = []
        for i, line in enumerate(x.strip() for x in re.split(r"[;\n]", t or "")):
            if not line: continue
            p = [x.strip() for x in line.split("|")]
            rc = rel_chuan(p[1]) if len(p) == 3 else ""
            if len(p) != 3 or not rc or not p[0] or not p[2]: hong.append((k[0], k[1], line)); continue
            ds.append((len(ds), p[0], p[1], rc, p[2], line))
        out[k] = ds
    return out, hong


def khop_muc(H, K, ch):
    """H: su kien nguoi cua mot muc; K: su kien do thi cua muc. -> (cap [(h, k, diem)], ung vien gan {h_idx: [(k, jac)]})."""
    cand = []; gan = defaultdict(list)
    for h in H:
        _, hs, _, hr, ho, _ = h; loai = LOAI_DOI_TUONG[hr]
        kh = ch.nguoi(loai, ho)
        for j, k in enumerate(K):
            if k["_rel"] != hr: continue
            if loai == "chuoi":
                jo = jac(ho, k["doi_tuong"]); a, b = ma(ho), ma(k["doi_tuong"])
                ok = jo >= 0.5 or (a and b and (a in b or b in a))
            else:
                ok = bool(kh & k["_khoa"]); jo = jac(ho, k["doi_tuong"])
            if ok: cand.append((1 + jac(hs, k["chu_the"]), h[0], j))
            elif jo >= 0.3: gan[h[0]].append((j, round(jo, 2)))
    cand.sort(key=lambda x: -x[0]); dung_h, dung_k, cap = set(), set(), []
    for d, hi, kj in cand:
        if hi in dung_h or kj in dung_k: continue
        dung_h.add(hi); dung_k.add(kj); cap.append((hi, kj, round(d, 3)))
    return cap, gan


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--kg", default=str(HERE / "recall_kg_facts.csv")); ap.add_argument("--key", default=str(HERE / "recall_key.csv"))
    ap.add_argument("--human", required=True); ap.add_argument("--phan-xu", default=""); ap.add_argument("--out", default=str(HERE / "recall_out"))
    a = ap.parse_args(argv)
    out = Path(a.out); out.mkdir(parents=True, exist_ok=True)
    ch = ChuanHoa()
    key = {r["row_id"]: r for r in csv.DictReader(Path(a.key).open(encoding="utf-8-sig"))}
    KG = defaultdict(list)
    for r in csv.DictReader(Path(a.kg).open(encoding="utf-8-sig")):
        r["_rel"] = "CAM" if r["quan_he"] == "TMProhibition" else r["quan_he"].split("·")[0]
        r["_khoa"] = ch.do_thi(LOAI_DOI_TUONG[r["_rel"]], r["doi_tuong_id"], r["doi_tuong"])
        KG[r["row_id"]].append(r)
    HUM, hong = doc_nguoi(a.human)
    px = {}
    if a.phan_xu and Path(a.phan_xu).exists():
        for r in csv.DictReader(Path(a.phan_xu).open(encoding="utf-8-sig")):
            if r.get("phan_xu", "").strip() in ("khop", "khong"): px[(r["rater"], r["row_id"], r["loai"], r["dong"], r.get("fact_key", ""))] = r["phan_xu"].strip()
    raters = sorted({k[0] for k in HUM})
    pairs, adj, stat = [], [], defaultdict(lambda: Counter())
    for (rt, rid), H in sorted(HUM.items()):
        if rid not in KG and rid not in key: hong.append((rt, rid, "(muc la)")); continue
        K = KG.get(rid, []); s = key[rid]["sach"]
        cap, gan = khop_muc(H, K, ch)
        hk = {hi for hi, _, _ in cap}; kk = {kj for _, kj, _ in cap}
        for hi, kj, d in cap: pairs.append([rt, rid, s, H[hi][5], K[kj]["fact_key"], K[kj]["chu_the"], K[kj]["doi_tuong"], d])
        n_px = 0; kk_px = set()
        for h in H:
            if h[0] in hk: continue
            near = [(K[j]["fact_key"], K[j]["chu_the"], K[j]["doi_tuong"], jj) for j, jj in sorted(gan.get(h[0], []), key=lambda x: -x[1])[:3] if j not in kk]
            dec = next((px.get((rt, rid, "nguoi_chua_khop", h[5], fk)) for fk, *_ in near if px.get((rt, rid, "nguoi_chua_khop", h[5], fk)) == "khop"), "")
            if dec == "khop":
                n_px += 1
                kk_px |= {fk for fk, *_ in near if px.get((rt, rid, "nguoi_chua_khop", h[5], fk)) == "khop"}
            if not near: adj.append([rt, rid, s, "nguoi_chua_khop", h[5], "", "", "", "", dec])
            for fk, cs, do, jj in near: adj.append([rt, rid, s, "nguoi_chua_khop", h[5], fk, f"{cs} | {do}", jj, "", px.get((rt, rid, "nguoi_chua_khop", h[5], fk), "")])
        for j, k in enumerate(K):
            if j not in kk and k["fact_key"] not in kk_px: adj.append([rt, rid, s, "do_thi_khong_co_trong_nguoi", "", k["fact_key"], f"{k['chu_the']} | {k['quan_he']} | {k['doi_tuong']}", "", "", px.get((rt, rid, "do_thi_khong_co_trong_nguoi", "", k["fact_key"]), "")])
        st = stat[(rt, s)]; st["muc"] += 1; st["nguoi"] += len(H); st["khop_tu_dong"] += len(cap); st["khop_phan_xu"] += n_px
        st["do_thi"] += len(K); st["do_thi_khop"] += len(kk) + len(kk_px)
    with (out / "recall_pairs.csv").open("w", newline="", encoding="utf-8-sig") as fh:
        w = csv.writer(fh); w.writerow(["rater", "row_id", "sach", "su_kien_nguoi", "fact_key", "chu_the_do_thi", "doi_tuong_do_thi", "diem"]); w.writerows(pairs)
    with (out / "recall_phan_xu.csv").open("w", newline="", encoding="utf-8-sig") as fh:
        w = csv.writer(fh); w.writerow(["rater", "row_id", "sach", "loai", "dong", "fact_key", "su_kien_do_thi", "jaccard_doi_tuong", "ghi_chu", "phan_xu"]); w.writerows(adj)
    L = [f"# Đo recall P24 — kết quả `recall_match.py`\n", f"Người chép: {', '.join(raters) or '(không có)'}; tệp người: `{a.human}`; phân xử: `{a.phan_xu or '(chưa)'}`. "
         f"Dòng sai định dạng (bỏ qua, phải sửa): {len(hong)}.\n",
         "Recall = sự kiện người khớp / mọi sự kiện người (Wilson 95 %); chính = khớp tự động + khớp sau phân xử; cận dưới = chỉ khớp tự động. "
         "Kiểm chéo: tỉ lệ sự kiện đồ thị của các mục đã chép có trong danh sách người.\n",
         "| Người | Sách | Mục | Sự kiện người | Khớp tự động | + phân xử | Recall chính [CI] | Cận dưới (tự động) [CI] | Sự kiện đồ thị | ĐT có trong người |", "|---|---|---:|---:|---:|---:|---|---|---:|---|"]
    def dong(rt, s, st):
        x = st["khop_tu_dong"] + st["khop_phan_xu"]; n = st["nguoi"]; p = wilson(x, n); q = wilson(st["khop_tu_dong"], n); r = wilson(st["do_thi_khop"], st["do_thi"])
        f = lambda t: "—" if t != t else f"{100 * t:.1f}"
        L.append(f"| {rt} | {s} | {st['muc']} | {n} | {st['khop_tu_dong']} | {st['khop_phan_xu']} | {f(p[0])} % [{f(p[1])}; {f(p[2])}] | {f(q[0])} % [{f(q[1])}; {f(q[2])}] | {st['do_thi']} | {f(r[0])} % |")
        return p
    ket = {}
    for rt in raters:
        tong = Counter()
        for s in ("NDTH", "HN", "HNTY", "DTL"):
            if (rt, s) in stat: dong(rt, s, stat[(rt, s)]); tong.update(stat[(rt, s)])
        ket[rt] = dong(rt, "**gộp**", tong)
    L.append("\n## Điều kiện giết (đề cương mục 6)\n")
    for rt, p in ket.items():
        v = "CHẾT (< 60 %)" if p[0] < 0.60 else "VÙNG XÁM 60–70 % (anh Vân quyết)" if p[0] < 0.70 else "qua (≥ 70 %)"
        L.append(f"- {rt}: recall chính gộp {100 * p[0]:.1f} % → **{v}**")
    if hong:
        L.append("\n## Dòng sai định dạng\n"); L += [f"- {rt} {rid}: `{line}`" for rt, rid, line in hong[:200]]
    L.append(f"\nTệp: `recall_pairs.csv` ({len(pairs)} cặp), `recall_phan_xu.csv` ({len(adj)} dòng; điền cột `phan_xu` = khop / khong rồi chạy lại với `--phan-xu`).")
    (out / "recall_results.md").write_text("\n".join(L) + "\n", encoding="utf-8")
    print(f"raters {raters}; cap {len(pairs)}; phan xu {len(adj)}; hong {len(hong)} -> {out}")
    return ket

if __name__ == "__main__": main()
