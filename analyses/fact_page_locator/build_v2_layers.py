"""Dựng 3 bảng lớp mới cho bản phát hành P24 v2 (nháp). KHÔNG sửa bảng v1."""
import os
import csv,json,sys,collections,re
B=(os.environ.get("P24_DIR", "./paper24") + "/"); V=B+"release/_staging_p24_v2_20261227/csv/"
REL=B+"release/p24_v1_20261203/csv/"
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import binomial
# 1) fact pages
fp=list(csv.DictReader(open(B+"fact_page_locator_20261227/fact_pages_v2.csv",encoding="utf-8")))
with open(V+"FactPage_DTL.csv","w",newline="",encoding="utf-8") as f:
    w=csv.writer(f); w.writerow(["relation","source_id","target_id","entry_page_range","fact_page","candidate_pages","method","evidence"])
    for r in fp: w.writerow([r["relation"],r["source_id"],r["target_id"],f'{r["page_start"]}-{r["page_end"]}',r["fact_page"],r["cands"] if not r["fact_page"] else "",r["method"],"OCR Tesseract 5.4 vie, deterministic string match"])
# 2) toxicity stated in entry
J={r["node_id"]:r for r in csv.DictReader(open(B+"toxicity_audit_20261227/judgement_v1.csv",encoding="utf-8"))}
A={r["node_id"]:r for r in csv.DictReader(open(B+"toxicity_audit_20261227/dtl_tox_cues_v2.csv",encoding="utf-8"))}
lab={"TOXIC":"toxic_stated","CHECK":"needs_expert_review","LOW_TOX_PHARMACOLOGY":"low_toxicity_in_experiments","FALSE_CUE":"not_stated"}
with open(V+"ToxicityInEntry_DTL.csv","w",newline="",encoding="utf-8") as f:
    w=csv.writer(f); w.writerow(["node_id","name","entry_page_range","printed_property_flag","toxicity_in_entry","cues","reviewed_by"])
    for nid,a in A.items():
        if nid in J: t=lab[J[nid]["judgement"]]; rv="actor:assistant (context read)"
        elif a["flag"]=="1": t="toxic_stated"; rv="printed property line"
        else: t="not_stated"; rv="automatic (no cue)"
        w.writerow([nid,a["name"],a["pages"],a["flag"],t,(a["strong"]+";"+a["weak"]).strip(";"),rv])
# 3) taxonomy reconciliation
G=json.load(open((os.environ.get("MKG_OUTPUTS", "./outputs") + "/reviews/killtest_plant_name_reconcile_20261227/gbif.json")))
with open(V+"TaxonReconciliation.csv","w",newline="",encoding="utf-8") as f:
    w=csv.writer(f); w.writerow(["node_id","name","book_scientific_name","binomial","gbif_match_type","gbif_status","gbif_rank","accepted_species","backbone","queried"])
    for h in csv.DictReader(open(REL+"TMHerb.csv",encoding="utf-8-sig")):
        b=binomial(h["gbif_scientific_name"]) or binomial(h["scientific_name"])
        if not b: continue
        g=G.get(b,{}); w.writerow([h["node_id"],h["name"],h["scientific_name"],b,g.get("matchType"),g.get("status"),g.get("rank"),g.get("species"),"GBIF Backbone (species/match API)","2026-12-27"])
for n in ("FactPage_DTL","ToxicityInEntry_DTL","TaxonReconciliation"):
    R=list(csv.DictReader(open(V+n+".csv",encoding="utf-8"))); print(n,len(R))
print(collections.Counter(r["toxicity_in_entry"] for r in csv.DictReader(open(V+"ToxicityInEntry_DTL.csv",encoding="utf-8"))))
