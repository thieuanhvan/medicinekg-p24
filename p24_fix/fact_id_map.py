# -*- coding: utf-8 -*-
"""30/09/2026 (P24 fix L1): bang anh xa fact_id cu -> moi cho moi canh doi `page` (dang fact_id cua pilot p27: TABLE:src>tgt@edition:page).
Khoa canh trong repo (source, predicate, target) KHONG doi; chi chuoi fact_id (nhung trang) doi. Ghi data/vocab/fact_id_map_20260930.csv (KHONG de o data/tables: export_tables xoa ca thu muc, check_spec_files / check_tables / check_physical bao tep la)
(+ ban sao canh script nay) va liet ke hang doi / mau trong repo con tro toi fact_id cu hoac id da mat (L2/L4/L5)."""
import csv, sys, re, collections
from pathlib import Path
sys.stdout.reconfigure(encoding="utf-8")
R = Path("."); T = R / "data/tables"
def doc(p): return list(csv.DictReader(open(p, encoding="utf-8-sig")))
log = doc(R / "data/graph/log/loader_changes.csv")
ed = {}; song = set()
for t in ("COMPOSED_OF", "VARIANT_OF", "TREATED_BY", "NORMALISED_TO", "HAS_SYMPTOM", "INDICATED_FOR", "ENTERS_MERIDIAN"):
    for e in doc(T / f"{t}.csv"): ed[(t, e["source_id"], e["target_id"])] = e["edition_id"]; song.add((t, e["source_id"], e["target_id"]))
# edition cua canh da mat: lay tu ban chup L1 (canh con song sau L1)
S1 = Path("./l1/tables")
if S1.exists():
    for t in ("COMPOSED_OF", "VARIANT_OF", "TREATED_BY"):
        for e in doc(S1 / f"{t}.csv"): ed.setdefault((t, e["source_id"], e["target_id"]), e["edition_id"])
mat = {(r["table_name"], *r["row_id"].split("|")[:2]) for r in log if r["action"] == "deprecate" and not r["field"]}
out = []
for r in log:
    if r["field"] != "page" or r["action"] != "update": continue
    s, t_ = r["row_id"].split("|")[:2]; k = (r["table_name"], s, t_); e_ = ed.get(k, "?")
    st = "active" if k in song else ("removed_L2_L4" if k in mat else "?")
    out.append({"old_fact_id": f"{r['table_name']}:{s}>{t_}@{e_}:{r['old_value']}", "new_fact_id": f"{r['table_name']}:{s}>{t_}@{e_}:{r['new_value']}" if st == "active" else "",
                "table_name": r["table_name"], "source_id": s, "target_id": t_, "edition_id": e_, "old_page": r["old_value"], "new_page": r["new_value"], "status": st, "fix": "L1"})
for r in log:   # canh mat han (L2/L4/L5): fact_id cu khong con dich
    if r["action"] == "deprecate" and not r["field"] and "|" in r["row_id"]:
        s, t_ = r["row_id"].split("|")[:2]
        out.append({"old_fact_id": f"{r['table_name']}:{s}>{t_}@*", "new_fact_id": "", "table_name": r["table_name"], "source_id": s, "target_id": t_, "edition_id": "", "old_page": "", "new_page": "", "status": "removed", "fix": "L2/L4/L5"})
cols = list(out[0])
for dich in (R / "data/vocab/fact_id_map_20260930.csv", Path(__file__).with_name("fact_id_map_20260930.csv")):
    with open(dich, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=cols, lineterminator="\n"); w.writeheader(); w.writerows(out)
print("dong:", len(out), collections.Counter((o["fix"], o["table_name"], o["status"]) for o in out))
# ai tro toi fact_id cu / id da mat
cu = {o["old_fact_id"] for o in out if o["fix"] == "L1"}
mat_canh = {(o["table_name"], o["source_id"], o["target_id"]) for o in out if o["status"] != "active"}
mat_nut = {r["row_id"] for r in log if r["action"] == "deprecate" and not r["field"] and "|" not in r["row_id"]}
print("nut mat:", len(mat_nut))
for p in sorted(list((R / "data/vocab").glob("*.csv")) + list((R / "data/app").rglob("*.csv")) + list((R / "data/curated").glob("*.csv")) + list((R / "bridge").rglob("*.csv"))):
    if p.name.startswith("symptom_variants") or p.name.startswith("symptom_concepts"): continue
    try: txt = p.read_text(encoding="utf-8-sig")
    except Exception: continue
    h1 = [f for f in cu if f in txt]
    h2 = sorted({n for n in mat_nut if re.search(r"(?<![A-Z0-9_])" + re.escape(n) + r"(?![A-Z0-9_])", txt)})
    fi = re.findall(r"(\w+):(\w+)>(\w+)@", txt)
    h3 = sorted({f"{a}:{b}>{c}" for a, b, c in fi if (a, b, c) in mat_canh})
    if h1 or h2 or h3: print(f"{p.relative_to(R)}: fact_id cu {len(h1)} {sorted(h1)[:8]} | nut mat {len(h2)} {h2[:8]} | canh mat {h3[:8]}")
