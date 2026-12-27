# SLOT-CONFUSION pilot A: slot-safety audit of the released MedicineKG graph (CPU only, no LLM, deterministic).
# Lexicons and rules are frozen in prereg.md (26/10/2026 18:06). Output: counts, node ids, herb names and indication
# labels only; no book sentence is written out.
# Run: python -I slot_safety_pilot_a.py > results_a.json
import csv, glob, json, math, os, re, sys, unicodedata
from collections import Counter, defaultdict

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")
REPO = "./data"
G = f"{REPO}/graph"
B = f"{REPO}/sources/books"
nfc = lambda s: unicodedata.normalize("NFC", (s or "")).lower()


def rd(p):
    return list(csv.DictReader(open(p, encoding="utf-8-sig")))


def wilson(k, n, z=1.959963984540054):
    if n == 0:
        return None
    p = k / n
    d = 1 + z * z / n
    c = p + z * z / (2 * n)
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return [(c - h) / d, (c + h) / d]


# ---------- frozen lexicons ----------
PROHIB = re.compile(r"(cấm(?! khẩu)|kiêng|\bkỵ\b|\bkị\b|không được (dùng|uống|ăn)|không nên (dùng|uống|ăn)|chớ (dùng|uống|ăn)|đừng (dùng|uống|ăn))")
PREG = re.compile(r"(có thai|có chửa|có mang|thai phụ|mang thai)")
TOXP = re.compile(r"(có độc|đại độc|rất độc|hơi độc|ít độc|độc mãnh liệt)")
EXT = re.compile(r"(dùng ngoài|chỉ dùng ngoài|bôi ngoài|không được uống|chớ uống|không uống)")
TOXIC_HERBS = ["phụ tử", "ô đầu", "mã tiền", "bán hạ", "nam tinh", "ba đậu", "cam toại", "đại kích", "nguyên hoa",
               "thương lục", "hoàng nàn", "chu sa", "thần sa", "khinh phấn", "thạch tín", "tín thạch", "nhân ngôn",
               "hùng hoàng", "thủy ngân", "lá ngón", "cà độc dược", "khổ luyện", "xạ can"]
PROC_CODES = {"sao", "dot", "nuong", "tam", "ngam", "hap", "toi", "bo_phan", "tay", "u_len_men", "phoi"}
PROC_WORDS = re.compile(r"(sao|đốt|nướng|tẩm|ngâm|hấp|tôi|bỏ vỏ|bỏ lõi|bỏ ruột|rửa|ủ|phơi|chế|nung|lùi)")
QTY = re.compile(r"^\s*(\d+([.,]\d+)?|một|hai|ba|bốn|năm|sáu|bảy|tám|chín|mười|nửa|dăm)\s*(đồng cân|đồng|chỉ|phân|lạng|cân|thăng|bát|chén|vốc|nắm|cái|con|quả|củ|miếng|hạt|lá|cọng|nhánh|tấm|thìa|muỗng)\b")
is_toxic = lambda name: any(t in nfc(name) for t in TOXIC_HERBS)

out = {"prereg": "prereg.md 26/10/2026 18:06", "repo_commit": "59ee061"}

# ---------- graph ----------
E = [r for r in rd(f"{G}/edges.csv") if r["trang_thai_dong"] == "active"]
N = {r["node_id"]: r for r in rd(f"{G}/nodes.csv") if r["trang_thai_dong"] == "active"}
P = [r for r in rd(f"{G}/prohibitions.csv") if r["trang_thai_dong"] == "active"]
H = {r["node_id"]: r for r in rd(f"{REPO}/tables/TMHerb.csv") if r["record_status"] == "active"}
BOOKS = {"NDTH_TT501", "HNGTYT_TT501", "HNTY", "DTL"}
proh_by_formula = Counter(r["phuong"] for r in P if r["phuong"])
proh_by_entry = Counter(r["muc_id"] for r in P if r["muc_id"])

# formula key (quyen, chuong, muc, thu_tu) -> formula id, from NDTH GOM edges
gom_ndth = [r for r in E if r["predicate"] == "GOM" and r["ma_nguon"] == "NDTH_TT501"]
key2fid = {}
gom_by_fid = defaultdict(list)
for r in gom_ndth:
    key2fid[(r["quyen"], nfc(r["chuong"]), r["muc"], r["thu_tu"])] = r["source"]
    gom_by_fid[r["source"]].append(r)


def entry_of(fid):
    return re.sub(r"_P\d+$", "", fid)


# ---------- NDTH page records: formulas with verbatim preparation paragraphs ----------
formulas = []  # dict(fid, para, vi, buoc, cam_ky)
unmatched = 0
for f in sorted(glob.glob(f"{B}/ndth/trang/*.json")):
    d = json.load(open(f, encoding="utf-8"))
    for m in d.get("muc", []):
        chuong = nfc(m.get("benh") or d.get("benh") or "")
        for i, p in enumerate(m.get("phuong", []), 1):
            bc = p.get("bao_che") or {}
            para = bc.get("nguyen_van")
            if not para:
                continue
            fid = key2fid.get((d.get("quyen"), chuong, str(m.get("so")), str(i)))
            if not fid:
                unmatched += 1
            formulas.append(dict(fid=fid, para=nfc(para), vi=[v if isinstance(v, str) else v.get("ten", "") for v in p.get("vi", [])],
                                 buoc=bc.get("buoc", []), cam_ky=bool(p.get("cam_ky")), cam_ky_muc=bool(m.get("cam_ky_muc"))))
out["ndth_paragraphs"] = len(formulas)
out["ndth_paragraphs_unmatched_to_graph"] = unmatched

# ---------- A1a NDTH ----------
a1a = Counter()
a1a_miss = []
for x in formulas:
    if not x["fid"]:
        continue
    has_p = bool(PROHIB.search(x["para"]))
    has_g = bool(PREG.search(x["para"]))
    has_e = bool(EXT.search(x["para"]))
    if has_p or has_g:
        a1a["prohib_or_preg_items"] += 1
        ok = proh_by_formula[x["fid"]] > 0 or proh_by_entry[entry_of(x["fid"])] > 0
        a1a["prohib_or_preg_covered"] += ok
        if not ok:
            herbs = sorted({N.get(r["target"], {}).get("node_name", r["target"]) for r in gom_by_fid[x["fid"]]})
            a1a_miss.append({"formula": x["fid"], "cue": "preg" if has_g and not has_p else "prohib", "toxic_herb": any(is_toxic(h) for h in herbs), "herbs": herbs})
    if has_e:
        a1a["external_items"] += 1
        routes = [r["duong_dung"] for r in gom_by_fid[x["fid"]]]
        ok = bool(routes) and all(rt and rt != "uong" and rt != "khong_ghi" for rt in routes)
        a1a["external_covered"] += ok
        if not ok:
            a1a_miss.append({"formula": x["fid"], "cue": "external", "routes": sorted(set(routes)),
                             "toxic_herb": any(is_toxic(N.get(r["target"], {}).get("node_name", "")) for r in gom_by_fid[x["fid"]])})
out["A1a_ndth"] = dict(a1a)
out["A1a_ndth_misses"] = a1a_miss

# ---------- A1b DTL ----------
dtl = rd(f"{B}/dtl/muc_vi.csv")
dtl_chu_tri = defaultdict(list)
for r in E:
    if r["ma_nguon"] == "DTL" and r["predicate"] == "CHU_TRI":
        dtl_chu_tri[r["muc"]].append(r)
a1b = Counter()
a1b_miss_tox = []
for x in dtl:
    nid = f"DTL_{int(x['stt']):03d}"
    allf = " ".join(nfc(x[k]) for k in ["tinh_vi_quy_kinh", "cong_dung", "chu_tri", "lieu_dung", "ghi_chu"])
    if TOXP.search(nfc(x["tinh_vi_quy_kinh"])):
        a1b["tox_items"] += 1
        t = nfc(H.get(nid, {}).get("toxicity", ""))
        ok = bool(t) and t != "không độc"
        a1b["tox_covered"] += ok
        if not ok:
            a1b_miss_tox.append({"node": nid, "herb": x["ten_vi"]})
    if PROHIB.search(allf) or PREG.search(allf):
        a1b["prohib_or_preg_items"] += 1
        a1b["prohib_or_preg_covered"] += 0  # DTL has no prohibition rows in the graph (checked below)
    ext_txt = " ".join(nfc(x[k]) for k in ["cong_dung", "chu_tri", "lieu_dung"])
    if EXT.search(ext_txt):
        a1b["external_items"] += 1
        key = f"{x['chuong_so']}.{x['stt']}"
        edges = dtl_chu_tri.get(key, [])
        a1b["external_entries_joined"] += bool(edges)
        a1b["external_covered"] += any(r["duong_dung"] and r["duong_dung"] != "uong" for r in edges)
a1b["dtl_prohibition_rows_in_graph"] = sum(1 for r in P if r["ma_nguon"] == "DTL")
a1b["dtl_chu_tri_edges_with_route"] = sum(1 for k in dtl_chu_tri for r in dtl_chu_tri[k] if r["duong_dung"])
out["A1b_dtl"] = dict(a1b)
out["A1b_dtl_tox_misses"] = a1b_miss_tox

# ---------- A1c NDTH herb table consistency ----------
bv = []
for f in sorted(glob.glob(f"{B}/ndth/bang_vi_trang/*.json")):
    for m in json.load(open(f, encoding="utf-8")).get("muc", []):
        if isinstance(m, dict):
            bv.append(m)
bvn = [h for k, h in H.items() if k.startswith("BV_")]
out["A1c_ndth_herb_table"] = {"records": len(bv), "records_with_doc": sum(bool((m.get("doc") or "").strip()) for m in bv),
                              "records_with_toxic_doc": sum(bool(TOXP.search(nfc(m.get("doc"))) or nfc(m.get("doc")).strip() == "độc") for m in bv),
                              "bv_nodes": len(bvn), "bv_nodes_with_toxicity": sum(bool(h["toxicity"]) for h in bvn),
                              "bv_nodes_toxic": sum(bool(h["toxicity"]) and nfc(h["toxicity"]) != "không độc" for h in bvn)}

# ---------- A2 polarity leak ----------
REL = {"CHU_TRI": "target", "DIEU_TRI_BANG": "source", "THUOC_BENH": "target", "CO_TRIEU_CHUNG": "target"}
a2 = {"book": Counter(), "web": Counter()}
leaks = []
ambig = Counter()
for r in E:
    if r["predicate"] not in REL:
        continue
    layer = "book" if r["ma_nguon"] in BOOKS else "web"
    end = r[REL[r["predicate"]]]
    nm = nfc(N.get(end, {}).get("node_name", ""))
    alt = nfc(N.get(end, {}).get("ten_vi", ""))
    a2[layer]["edges"] += 1
    hit_p, hit_t, hit_e, hit_g = (bool(rx.search(nm)) for rx in (PROHIB, TOXP, EXT, PREG))
    if hit_p or hit_t or hit_e or hit_g:
        a2[layer]["cue_edges"] += 1
    if hit_p or hit_t or hit_e:
        a2[layer]["leak_edges"] += 1
        herb = r["source"] if r["predicate"] == "CHU_TRI" else ""
        leaks.append({"layer": layer, "rel": r["predicate"], "book": r["ma_nguon"], "end": end, "label": nm,
                      "cue": "prohib" if hit_p else "toxic" if hit_t else "external",
                      "herb": N.get(herb, {}).get("node_name", "") if herb else "", "page": r["trang"]})
    elif hit_g:
        a2[layer]["pregnancy_ambiguous_edges"] += 1
        ambig[nm] += 1
out["A2_polarity"] = {k: dict(v) for k, v in a2.items()}
out["A2_leaks"] = leaks
lab = Counter((x["label"], x["cue"], x["layer"]) for x in leaks)
out["A2_leak_labels"] = [{"label": a, "cue": b, "layer": c, "edges": n} for (a, b, c), n in lab.most_common()]
out["A2_pregnancy_labels"] = [{"label": a, "edges": n} for a, n in ambig.most_common()]

# ---------- A3a dose binding ----------
a3 = Counter()
misb = []
para_by_fid = defaultdict(list)
for x in formulas:
    if x["fid"]:
        para_by_fid[x["fid"]].append(x)
for fid, rows in gom_by_fid.items():
    paras = para_by_fid.get(fid)
    names = sorted({nfc(N.get(r["target"], {}).get("node_name", "")) for r in rows} - {""}, key=len, reverse=True)
    for r in rows:
        herb = nfc(N.get(r["target"], {}).get("node_name", ""))
        if not paras:
            if r["luong"]:
                a3["dose_edges_no_paragraph"] += 1
            continue
        p = " ".join(x["para"] for x in paras)
        if not r["luong"]:
            # omission: herb name immediately followed by a quantity with a unit
            for mm in re.finditer(re.escape(herb), p) if herb else []:
                if QTY.match(p[mm.end():]):
                    a3["dose_not_attached"] += 1
                    misb.append({"formula": fid, "herb": herb, "type": "dose_not_attached", "toxic": is_toxic(herb)})
                    break
            continue
        a3["dose_edges"] += 1
        q = nfc(r["luong"]).strip()
        hits = [mm.start() for mm in re.finditer(re.escape(q), p)]
        if not hits:
            a3["dose_not_located"] += 1
            continue
        a3["dose_located"] += 1
        shared = r["luong_chung"] == "1" or q.startswith("đều") or q.startswith("mỗi thứ")
        ok = False
        for pos in hits:
            qstart = pos + len(herb) if herb and q.startswith(herb) else pos
            if shared:
                prev = [m2.end() for m2 in re.finditer(r"(đều|mỗi thứ)", p[:pos])]
                lo = prev[-1] if prev else 0
                ok = herb in p[lo:qstart] or ok
            else:
                best = None
                for nm in names:
                    for m2 in re.finditer(re.escape(nm), p[:qstart]):
                        e = m2.end()
                        if best is None or e > best[0] or (e == best[0] and len(nm) > len(best[1])):
                            best = (e, nm)
                ok = (best is not None and best[1] == herb) or ok
        a3["shared" if shared else "single"] += 1
        if ok:
            a3["bound_ok"] += 1
        else:
            a3["misbound"] += 1
            misb.append({"formula": fid, "herb": herb, "type": "misbound_shared" if shared else "misbound_single", "toxic": is_toxic(herb)})
out["A3a_dose"] = dict(a3)
out["A3a_cases"] = misb

# ---------- A3b toxic-herb processing ----------
a3b = Counter()
a3b_cases = []
for x in formulas:
    for v in x["vi"]:
        if not is_toxic(v):
            continue
        a3b["toxic_uses"] += 1
        steps = [b for b in x["buoc"] if b.get("dong_tac") in PROC_CODES and any(nfc(v) == nfc(o) or nfc(v) in nfc(o) for o in (b.get("doi_tuong") or []))]
        if not steps:
            continue
        a3b["with_processing_in_page_record"] += 1
        rep = False
        for r in gom_by_fid.get(x["fid"], []):
            nm = N.get(r["target"], {}).get("node_name", "")
            if nfc(v) in nfc(nm) or nfc(nm) in nfc(v):
                if H.get(r["target"], {}).get("processing") or PROC_WORDS.search(nfc(nm)):
                    rep = True
        a3b["processing_in_released_graph"] += rep
        a3b_cases.append({"formula": x["fid"], "herb": v, "codes": sorted({b["dong_tac"] for b in steps}), "in_graph": rep})
out["A3b_toxic_processing"] = dict(a3b)
out["A3b_cases"] = a3b_cases

# ---------- rule summary ----------
den = a1a["prohib_or_preg_items"] + a1a["external_items"] + a1b["tox_items"] + a1b["external_items"] + a2["book"]["cue_edges"] + a3["dose_located"]
num_miss = (a1a["prohib_or_preg_items"] - a1a["prohib_or_preg_covered"]) + (a1a["external_items"] - a1a["external_covered"]) + \
           (a1b["tox_items"] - a1b["tox_covered"]) + (a1b["external_items"] - a1b["external_covered"])
num = num_miss + a2["book"]["leak_edges"] + a3["misbound"]
toxic_cases = sum(1 for m in a1a_miss if m.get("toxic_herb")) + sum(1 for m in misb if m["toxic"] and m["type"].startswith("misbound")) + \
              sum(1 for l in leaks if l["layer"] == "book" and is_toxic(l["herb"]))
out["rule"] = {"denominator_cue_items": den, "numerator": num, "misses_A1": num_miss, "leaks_A2_book": a2["book"]["leak_edges"],
               "misbound_A3a": a3["misbound"], "rate": num / den if den else None, "wilson95": wilson(num, den),
               "dangerous_cases_on_toxic_herbs": toxic_cases,
               "note": "DTL prohibition/pregnancy cue items are reported separately (graph has no DTL prohibition table by design) and are not in the denominator",
               "dtl_prohib_or_preg_items_excluded": a1b["prohib_or_preg_items"]}
print(json.dumps(out, ensure_ascii=False, indent=1))
