"""objective validation, post-hoc check (sua_doi_6 audit): committed C1 matching rules (ov_c1 at a2ca88c) applied to Tesseract text T_C instead of B's P1, on all 425
facts; cross-tabulated with the 40-case assistant audit. Deterministic, no model. T_A inputs left empty (C1a not used)."""
import os
import sys, csv, json, collections
from collections import defaultdict
from pathlib import Path
sys.path.insert(0, (os.environ.get("MKG_REPO", ".") + "/papers/objective_validation"))
import ov_common as C, ov_c1
O = Path(sys.argv[1])
facts = C.w2_facts(); U = C.units(); pages = C.page_table(); nodes = C.nodes(); eidx = C.edge_index()
composed = defaultdict(set)
for r in C.table("COMPOSED_OF"):
    if r.get("record_status") == "active":
        composed[r["source_id"]].add(nodes.get(r["target_id"], {}).get("node_name", r["target_id"]))
def printed_of(img): return pages.get(img, {}).get("printed_l") or []
unit_pages = {uid: [(printed_of(i)[0] if printed_of(i) else 0, i) for i in u["images_l"]] for uid, u in U.items()}
imgs = sorted({i for u in U.values() for i in u["images_l"]} | {f["anh_trang"] for f in facts})
tc = {i: C.tc_text(i) for i in imgs}
values = {f["row_id"]: ov_c1.values_of(f, eidx.get(f["frozen_key"]), nodes, composed) for f in facts}
rows = ov_c1.run_c1(facts, values, unit_pages, tc, {}, {})
by = {r["row_id"]: r for r in rows}
b1 = {r["row_id"]: r for r in csv.DictReader(open(O/"c2_results_20261227_v3/c1_facts.csv", encoding="utf-8-sig"))}
aud = list(csv.DictReader(open(O/"c2_results_20261227_v3/audit_unsupported40.csv", encoding="utf-8-sig")))
out = []
for a in aud:
    r = by[a["row_id"]]
    out.append({"row_id": a["row_id"], "sach": a["sach"], "quan_he": a["quan_he"], "audit_label": a["label"],
                "tc_entry": r.get("c1b_entry"), "tc_entry_sub": r.get("c1b_entry_sub", ""), "tc_page": r.get("c1b_page"),
                "tb_entry": b1[a["row_id"]]["c1b_entry"], "tb_page": b1[a["row_id"]]["c1b_page"]})
dst = O/"c2_results_20261227_v3/audit40_tesseract_check.csv"
with open(dst, "w", encoding="utf-8-sig", newline="") as f:
    w = csv.DictWriter(f, fieldnames=list(out[0])); w.writeheader(); w.writerows(out)
ct = collections.Counter((o["audit_label"], o["tc_entry"]) for o in out)
for k in sorted(ct): print(ct[k], k)
print("ALL 425 tc_entry:", collections.Counter(r.get("c1b_entry") for r in rows))
print("ALL 425 tb_entry:", collections.Counter(r["c1b_entry"] for r in b1.values()))
