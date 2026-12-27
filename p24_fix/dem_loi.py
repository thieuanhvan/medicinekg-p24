# -*- coding: utf-8 -*-
"""READ-ONLY: dem canh bi anh huong boi L1-L5 tren data/tables (repo <MKG_REPO>). Khong sua tep nao cua repo."""
import csv, re, sys, json, collections
from pathlib import Path
sys.stdout.reconfigure(encoding="utf-8")
R = Path("."); T = R / "data/tables"; B = R / "data/sources/books"
sys.path.insert(0, str(R))
import load_graph as LG   # chi lay ham ma() va regex; main() khong chay
ma = LG.ma

def doc(p): return list(csv.DictReader(open(p, encoding="utf-8-sig")))
def bang(t): return [r for r in doc(T / f"{t}.csv") if r.get("record_status", "active") == "active"]
E = {t: bang(t) for t in ("COMPOSED_OF", "VARIANT_OF", "TREATED_BY", "HAS_SYMPTOM", "ENTERS_MERIDIAN", "INDICATED_FOR", "NORMALISED_TO")}
out = {}

# ---------- L1 trang: HN / HNTY bien the + thanh phan ----------
def trang_gg(book_dir, prefix_fn):
    gg = collections.defaultdict(list)
    for r in doc(B / book_dir / "modifications.csv"): gg[r["phuong_id"]].append(r)
    m = {}
    for pid, rs in gg.items():
        for k, r in enumerate(rs, 1): m[f"{prefix_fn(pid)}_GG{k:02d}"] = (r["trang_in"].split(";")[0].strip(), r)
    return m
gg_hn = trang_gg("hnghia", lambda p: f"PHUONG_{ma(p)}")
gg_ht = trang_gg("hnty", lambda p: f"PHUONG_{p}")
L1 = collections.Counter(); L1_tong = collections.Counter()
for t, col in (("COMPOSED_OF", "source_id"), ("VARIANT_OF", "source_id"), ("TREATED_BY", "target_id")):
    for e in E[t]:
        for nm, mp in (("HN", gg_hn), ("HNTY", gg_ht)):
            if e[col] in mp:
                L1_tong[(nm, t)] += 1
                if e["page"] != mp[e[col]][0]: L1[(nm, t)] += 1
# thanh phan bai goc: formula_ingredients.trang_in vs page canh
def ing_pages(book_dir, pid_fn, vi_fn):
    m = {}
    for r in doc(B / book_dir / "formula_ingredients.csv"):
        m[(pid_fn(r["phuong_id"]), vi_fn(r))] = (r.get("trang_in") or "").split(";")[0].strip()
    return m
ing_hn = ing_pages("hnghia", lambda p: f"PHUONG_{ma(p)}", lambda r: f"VI_{ma(r['vi'])}")
ing_ht = ing_pages("hnty", lambda p: f"PHUONG_{p}", lambda r: None)
ing_ht_p = collections.defaultdict(set)
for r in doc(B / "hnty" / "formula_ingredients.csv"): ing_ht_p[f"PHUONG_{r['phuong_id']}"].add((r["thu_tu"], (r.get("trang_in") or "").split(";")[0].strip()))
for e in E["COMPOSED_OF"]:
    k = (e["source_id"], e["target_id"])
    if k in ing_hn and ing_hn[k]:
        L1_tong[("HN", "COMPOSED_OF_goc")] += 1
        if e["page"] != ing_hn[k]: L1[("HN", "COMPOSED_OF_goc")] += 1
    if e["source_id"] in ing_ht_p and e["edition_id"] == "HNTY":
        pg = dict(ing_ht_p[e["source_id"]]).get(e["order_no"])
        if pg:
            L1_tong[("HNTY", "COMPOSED_OF_goc")] += 1
            if e["page"] != pg: L1[("HNTY", "COMPOSED_OF_goc")] += 1
# DTL: muc nhieu trang -> trang canh = trang dau muc, khong biet ve nao o trang nao
mv = {f"DTL_{int(r['stt']):03d}": r for r in doc(B / "dtl" / "muc_vi.csv")}
dtl = collections.Counter()
for t in ("INDICATED_FOR", "ENTERS_MERIDIAN"):
    for e in E[t]:
        if e["source_id"] in mv and e["edition_id"] == "DTL":
            r = mv[e["source_id"]]; nhieu = (r["trang_in_cuoi"] or r["trang_in"]) != r["trang_in"]
            if t == "INDICATED_FOR" and e["target_id"].startswith("BENH_DTL_CH_"): continue
            dtl[(t, "tong")] += 1; dtl[(t, "muc_nhieu_trang")] += nhieu
span = collections.Counter(int(r["trang_in_cuoi"] or r["trang_in"]) - int(r["trang_in"]) for r in mv.values())
out["L1"] = {"sai_trang_HN_HNTY": {f"{a}|{b}": v for (a, b), v in L1.items()}, "tong": {f"{a}|{b}": v for (a, b), v in L1_tong.items()},
             "DTL": {f"{a}|{b}": v for (a, b), v in dtl.items()}, "DTL_do_dai_muc(trang_cuoi-trang_dau)": dict(sorted(span.items()))}

# ---------- L2 cam ky nap thanh bien the ----------
RE_CAM = re.compile(r"không dùng|không được dùng|chớ dùng|cấm|kiêng dùng|không nên dùng|không thể dùng", re.I)
cam = {}
for nm, mp in (("HN", gg_hn), ("HNTY", gg_ht)):
    for gid, (_, r) in mp.items():
        txt = " ".join(r.get(c, "") for c in ("dieu_kien", "hop", "ghi", "cach", "ten"))
        if RE_CAM.search(txt): cam[gid] = (nm, r["dieu_kien"], txt[:160])
rong = [gid for gid, (_, r) in gg_hn.items() if not (r["them"] or r["bot"] or r["hop"])]
L2 = collections.Counter()
for t, col in (("COMPOSED_OF", "source_id"), ("VARIANT_OF", "source_id"), ("TREATED_BY", "target_id")):
    for e in E[t]:
        if e[col] in cam: L2[(cam[e[col]][0], t)] += 1
nd_cam = [e for e in E["VARIANT_OF"] if RE_CAM.search((e.get("condition") or "") + " " + (e.get("reason") or ""))]
out["L2"] = {"gg_cam": {k: v for k, v in cam.items()}, "canh": {f"{a}|{b}": v for (a, b), v in L2.items()},
             "VARIANT_OF_moi_nguon_co_chu_cam": len(nd_cam), "vd": [(e["source_id"], e["condition"][:80], e["reason"][:80]) for e in nd_cam[:8]],
             "HN_gg_khong_them_bot_hop": rong}

# ---------- L3 nhom Ôn/Lương/Bổ/Tả nap thanh QUY_KINH ----------
em = collections.Counter((e["edition_id"], e["role"]) for e in E["ENTERS_MERIDIAN"])
out["L3"] = {f"{a}|{b}": v for (a, b), v in em.items()}

# ---------- L4 bien the noi vao chi dinh cua bai goc ----------
L4 = collections.Counter()
for e in E["TREATED_BY"]:
    if re.search(r"_GG\d+$", e["target_id"]): L4[("GG", e["edition_id"])] += 1
    elif re.search(r"_BT\d+$", e["target_id"]): L4[("BT", e["edition_id"])] += 1
out["L4"] = {f"{a}|{b}": v for (a, b), v in L4.items()}

# ---------- L5 cong dung luu thanh trieu chung ----------
ten = {r["node_id"]: r["name"] for r in doc(T / "TMSymptom.csv")}
RE_CD = re.compile(r"^(có tác dụng|tác dụng|trừ|giải|tiêu|bổ|lợi|thanh|hút|lên da non|sinh|khu|tán|ôn|dưỡng|hoạt|thông|cầm|chỉ|an thần|sát trùng|giảm)\b", re.I)
L5 = collections.Counter(); vd5 = collections.defaultdict(list); L5_tong = collections.Counter()
for t in ("HAS_SYMPTOM", "INDICATED_FOR"):
    for e in E[t]:
        n = ten.get(e["target_id"])
        if n is None: continue
        L5_tong[(t, e["edition_id"])] += 1
        a = bool(RE_CD.search(n)); b = bool(LG.RE_BO_VE.match(n))
        if a or b:
            L5[(t, e["edition_id"], "cd_hep" if a else "bo_ve_rong")] += 1
            if len(vd5[(t, e["edition_id"])]) < 12: vd5[(t, e["edition_id"])].append(n)
out["L5"] = {"dem": {"|".join(k): v for k, v in L5.items()}, "tong": {"|".join(k): v for k, v in L5_tong.items()}, "vd": {"|".join(k): v for k, v in vd5.items()}}

json.dump(out, open(Path(__file__).with_name("dem_loi.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print(json.dumps(out, ensure_ascii=False, indent=1)[:9000])
