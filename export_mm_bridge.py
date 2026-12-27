"""Bang MM (Modern Medicine) va BRIDGE theo luoc do (schema_spec v3 §4, §5): sinh CSV tieng Anh vao data/tables/ va data/neo4j/,
DU DE dev team thay toan bo luoc do ngay ca khi bang con rong (anh Van, 14/09/2026 22:00).

Nguon co du lieu (pilot P25, bridge/): Correspondence 13 (SSSOM), SourceClaim 14, TargetClaim 30, Item 30, SupportPackage 13,
Assessment (assessments.tsv, 0 cho toi khi co nguoi gan nhan), EvidenceScope (tu cot ext_evidence_scope), MMDisease / TCMHerbConcept (truc xoay Bridge, 16/09)
(ban sao nhe cua object_id trong SSSOM), MMClinicalEvidence (PMID trong goi bo tro vong 2). Cac lop con lai: tep chi co tieu de (planned).
Quan he Bridge: SUBJECT, OBJECT, HAS_CORRESPONDENCE, HAS_SOURCE_CLAIM, HAS_TARGET_CLAIM, ASSERTED_IN, HAS_SCOPE, ABOUT, HAS_SUPPORT,
COUNTER (co du lieu); ASSESSED_BY, BY (rong toi khi co assessment); HAS_LEVEL/HAS_CONDITIONS/HAS_RATIONALE = thuoc tinh (khong tach nut).
Chay: python export_mm_bridge.py   (sau export_tables.py va export_neo4j.py; truoc package_dataset.py)
"""
from __future__ import annotations
import csv, re, sys
from pathlib import Path
G = Path(__file__).parent; P25 = G / "bridge"; BANG = G / "data/tables"; NEO = G / "data/neo4j"
sys.path.insert(0, str(G))
from schema_names import MM_LOP, BRIDGE_LOP, BRIDGE_QUAN_HE, TM_CHUA_CO, GOV_LOP, STD_LOP, STD_QUAN_HE, GOV_QUAN_HE  # noqa: E402
from schema_physical import neo4j_header  # noqa: E402
import hashlib

def tsv(name):
    with (P25 / name).open(encoding="utf-8-sig") as f:
        return list(csv.DictReader([l for l in f if not l.startswith("#")], delimiter="\t"))

def ghi_bang(ten, cols, rows):
    with (BANG / f"{ten}.csv").open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=cols, lineterminator="\n", extrasaction="ignore"); w.writeheader(); w.writerows(rows)

def ghi_neo_nut(ten, cols, rows):
    (NEO / "nodes").mkdir(parents=True, exist_ok=True)
    with (NEO / "nodes" / f"{ten}.csv").open("w", encoding="utf-8", newline="") as f:
        w = csv.writer(f, lineterminator="\n"); w.writerow(["node_id:ID"] + neo4j_header(ten, cols[1:]) + [":LABEL"])
        for r in rows: w.writerow([r.get(c, "") for c in cols] + [f"MKG;{ten}"])   # 16/09: nhan chung MKG + nhan rieng

def ghi_neo_canh(ten, cols, rows):
    (NEO / "rels").mkdir(parents=True, exist_ok=True)
    with (NEO / "rels" / f"{ten}.csv").open("w", encoding="utf-8", newline="") as f:
        w = csv.writer(f, lineterminator="\n"); w.writerow([":START_ID", ":END_ID", ":TYPE"] + neo4j_header(ten, cols[2:]))
        for r in rows: w.writerow([r.get(cols[0], ""), r.get(cols[1], ""), ten] + [r.get(c, "") for c in cols[2:]])

def xuat():
    """Sinh bang MM/Bridge vao data/tables va data/neo4j; tra ve [(mien, loai, ten, so_dong)]."""
    M = tsv("pilot_mappings.sssom.tsv"); S = tsv("pilot_source_claims.tsv"); T = tsv("pilot_target_claims.tsv"); I = tsv("pilot_annotation_sheet.tsv")
    SP = tsv("pilot_round2_support.tsv"); A = tsv("assessments.tsv") if (P25 / "assessments.tsv").exists() else []
    NGAY = "2026-09-14"
    out = {}   # ten bang -> (cols, rows, loai, mien)
    # ---- MM (ban sao nhe cua id ngoai) ----
    icd = {}
    for m in M:
        o = m["object_id"]
        if o.startswith("icd10:"):
            icd[o] = {"node_id": o, "name": m["object_label"], "code_system": "ICD-10 (Vietnamese edition, MoH Decision 4469/QĐ-BYT 2020; icd.kcb.vn)", "code": o.split(":", 1)[1], "source_version": "2020", "accessed_date": NGAY, "note": ""}
    out["MMDisease"] = (["node_id", "name", "aliases", "code_system", "code", "code_marker", "parent_id", "source_version", "accessed_date", "note"], list(icd.values()), "node", "MM")
    herbs = {}
    for m in M:
        o = m["object_id"]
        if o.startswith("symmap:"):
            herbs[o] = {"node_id": o, "name": o.split(":", 1)[1], "latin_name": m["object_label"], "source": "SymMap v2, table SMHB", "source_version": "v2", "accessed_date": NGAY, "note": "TCM herb (Chinese pharmacopoeia id); bridge pivot VN herb <-> TCM herb, not a biomedical class; lightweight copy of an external id"}
    out["TCMHerbConcept"] = (["node_id", "name", "latin_name", "source", "source_version", "accessed_date", "note"], list(herbs.values()), "node", "Bridge")  # 16/09 spec §14 diem 3
    pm = {}
    for s in SP:
        for p in re.findall(r"\d{7,8}", s.get("pharm_pmids", "")):
            pm.setdefault(f"pmid:{p}", {"node_id": f"pmid:{p}", "pmid": p, "source": "PubMed", "accessed_date": s.get("prepared_date", NGAY), "used_for": s["correspondence_id"]})
    out["MMClinicalEvidence"] = (MM_LOP["MMClinicalEvidence"], [dict({c: "" for c in MM_LOP["MMClinicalEvidence"]}, **v) for v in pm.values()], "node", "MM")
    # bang nguon MM nap bang cong cu (load_mm.py -> data/sources/standards/mm/<Lop>_<nguon>.csv): gop vao lop cung ten; id trich tu pilot uu tien (giu nhan pilot)
    for f in sorted((G / "data/sources/standards/mm").glob("*.csv")) if (G / "data/sources/standards/mm").exists() else []:
        lop = f.stem.split("_", 1)[0]
        if lop not in MM_LOP: continue
        cols, rows, loai, mien = out.get(lop, (MM_LOP[lop], [], "node", "MM"))
        with f.open(encoding="utf-8-sig") as fh:
            nguon = {r["node_id"]: r for r in csv.DictReader(fh)}
        if lop == "MMClinicalEvidence":   # ban co tieu de/tom tat (PubMed) de len khung tu pilot
            rows = [nguon.pop(r["node_id"], r) for r in rows]
        if lop == "MMDisease":   # 21/09/2026: dong chinh thuc (kcb.vn: ten, cha, ghi chu) de len nhan pilot; nhan pilot khac ten -> aliases
            moi = []
            for r in rows:
                o = nguon.pop(r["node_id"], None)
                if o is None: moi.append(r); continue
                if r["name"].strip().lower() != o["name"].strip().lower(): o["aliases"] = ";".join(x for x in (o.get("aliases", ""), r["name"]) if x)
                moi.append(o)
            rows = moi
        co = {r["node_id"] for r in rows}
        out[lop] = (cols, rows + [r for k, r in nguon.items() if k not in co], loai, mien)
    for lop, cols in MM_LOP.items():
        if lop not in out: out[lop] = (cols, [], "node", "MM")
    # ---- Bridge nut ----
    out["Correspondence"] = (["node_id", "subject_id", "subject_label", "predicate_id", "object_id", "object_label", "mapping_justification", "confidence", "author_id", "mapping_date", "comment"],
                             [{"node_id": m["mapping_id"], **m} for m in M], "node", "Bridge")
    out["SourceClaim"] = (["node_id", "page", "graph_ref", "text", "evidence_scope"],
                          [{"node_id": s["source_claim_id"], "page": s["page"], "graph_ref": s["graph_ref"], "text": s["text"], "evidence_scope": s["ext_evidence_scope"],
                           "direction": s.get("direction") or "supports", "evidence_level": s.get("evidence_level") or "E", "evidence_basis": s.get("evidence_basis") or "classical_text", "trust_rating": s.get("trust_rating", ""),
                           "edition_id": s.get("edition_id") or "NDTH_TT501", "speaker_layer": s.get("speaker_layer") or "tac_gia", "curation_status": s.get("curation_status") or "accepted"} for s in S], "node", "Bridge")   # 08:55: pilot claims = NDTH author text, accepted by the designer, "node", "Bridge")
    out["TargetClaim"] = (["node_id", "item_id", "mapping_id", "level", "text"], [{"node_id": t["target_claim_id"], **t} for t in T], "node", "Bridge")
    out["Item"] = (["node_id", "mapping_id", "source_claim_id", "target_claim_id", "target_claim_level"],
                   [{"node_id": i["item_id"], "mapping_id": i["mapping_id"], "source_claim_id": i["ext_source_claim_id"], "target_claim_id": i["ext_target_claim_id"], "target_claim_level": i["target_claim_level"]} for i in I], "node", "Bridge")  # 16/09 diem 5: pham vi doc qua SourceClaim
    scopes = {}
    for s in S:
        for sc in s["ext_evidence_scope"].split(";"):
            sc = sc.strip()
            if sc: scopes.setdefault(sc, {"node_id": f"scope:{sc}", "src": "", "pop": "", "out": "", "type": ""})
    for k, v in scopes.items():
        for part in k.split("|"):
            if ":" in part:
                a, b = part.split(":", 1)
                if a in v: v[a] = b
    out["EvidenceScope"] = (["node_id", "src", "pop", "out", "type"], list(scopes.values()), "node", "Bridge")
    out["SupportPackage"] = (["node_id", "correspondence_id", "dtl_page", "dtl_level", "dtl_text", "classical_corroboration", "symmap_row", "pharm_summary_vi", "pharm_pmids", "hongnghia_evidence", "prepared_date", "prepared_by", "round_visibility"],
                             [{"node_id": f"support:{s['correspondence_id']}", **s} for s in SP], "node", "Bridge")
    out["Assessment"] = (["node_id", "item_id", "mapping_id", "author_id", "round", "review_date", "scope_override", "transfer_conditions", "admissibility_verdict", "verdict_rationale", "minutes", "guideline_question", "rule_suggested", "deviates_from_rule"],
                         [{"node_id": a["assessment_id"], "scope_override": a.get("scope_override", ""), "curation_status": a.get("curation_status") or "accepted", "transfer_conditions": a["ext_transfer_conditions"], "admissibility_verdict": a["ext_admissibility_verdict"], "verdict_rationale": a["ext_verdict_rationale"], **{k: a[k] for k in ("item_id", "mapping_id", "author_id", "round", "review_date", "minutes", "guideline_question", "rule_suggested", "deviates_from_rule")}} for a in A], "node", "Bridge")
    import json
    tvd = json.load((P25 / "closed_vocab.json").open(encoding="utf-8-sig"))
    out["ClaimLevel"] = (["node_id", "level", "name", "meaning"], [{"node_id": f"level:{k}", "level": k, "name": v.split(":", 1)[0], "meaning": v.split(":", 1)[-1].strip()} for k, v in tvd["target_claim_level"].items()], "node", "Bridge")
    assert not any("0000-0000-0000-0000" in m["author_id"] for m in M), "author_id placeholder ORCID trong SSSOM - sua bridge/pilot.py"
    for lop, cols in BRIDGE_LOP.items():
        if lop not in out: out[lop] = (cols, [], "node", "Bridge")
    # ---- TM lop con trong (schema §3.1) + quan tri (§6) ----
    for lop, cols in TM_CHUA_CO.items(): out[lop] = (cols, [], "node", "TM")
    seals = []
    f = G / "runs/ndth_thu_mu/KHOA.sha256"
    if f.exists():
        for line in f.read_text(encoding="utf-8").splitlines():
            if line and not line.startswith("#"):
                h, name = line.split(None, 1)
                seals.append({"node_id": f"seal:blind:{Path(name).stem}", "artefact": f"blind-page prediction {name.strip()}", "sha256": h, "sealed_at": "2026-09-11", "opened_at": "", "note": "four withheld pages of NDTH; opened only after human transcription"})
    f = P25 / "pilot_sealed_predictions.tsv"
    if f.exists():
        seals.append({"node_id": "seal:pilot_designer_predictions", "artefact": "designer predictions for the 30 pilot items", "sha256": hashlib.sha256(f.read_bytes()).hexdigest(), "sealed_at": "2026-09-13", "opened_at": "", "note": "opened after annotation round 2"})
    for f in sorted((G / "papers/paper23/llm").glob("SEAL_*.txt")):
        seals.append({"node_id": f"seal:llm:{f.stem}", "artefact": f"LLM baseline predictions {f.stem}", "sha256": f.read_text(encoding="utf-8").split()[0] if f.read_text(encoding="utf-8").split() else "", "sealed_at": "", "opened_at": "", "note": "sealed before human labels exist"})
    # v9 16/09/2026: Actor (gop Contributor + Annotator) - moi *_by, author_id, actor_id tro ve day
    ACTORS = [
        {"node_id": "actor:assistant", "kind": "assistant", "display_name": "Claude (AI assistant)", "group": "designer", "affiliation": "Anthropic model, operated by Thieu Anh Van", "orcid": "", "active_from": "2026-09-08", "note": "reads page images, writes page records, runs every loader under the student's direction; created_by of all book-derived rows"},
        {"node_id": "actor:tav", "kind": "student", "display_name": "Thieu Anh Van", "group": "designer", "affiliation": "UIT - VNU-HCM (MSc student; PhD applicant)", "orcid": "", "active_from": "2026-08-29", "note": "author of the correspondences and the pilot design; ORCID to be added"},
        {"node_id": "actor:designer", "kind": "designer", "display_name": "pilot design team (student + assistant)", "group": "designer", "affiliation": "", "orcid": "", "active_from": "2026-09-13", "note": "created_by of the Bridge pilot rows (Item, TargetClaim, SourceClaim, EvidenceScope, SupportPackage)"},
        {"node_id": "actor:app", "kind": "app", "display_name": "review app (app.yhctvietnam.org)", "group": "app", "affiliation": "", "orcid": "", "active_from": "", "note": "writes on behalf of a logged-in expert; the expert's own actor id goes to *_by, the app to AuditLog.via"},
    ]
    # v12 07:45: Actor / Organization / membership rows are curated CSVs (anh Van edits them; CIViC "Community": contributors + organizations)
    CUR = G / "data/curated"
    def doc_cur(name): return list(csv.DictReader((CUR / name).open(encoding="utf-8-sig"))) if (CUR / name).exists() else []
    ORGS = doc_cur("organizations.csv"); MEMB = doc_cur("memberships.csv"); RELS = doc_cur("releases.csv")   # v12 08:30: Release
    ACTORS = doc_cur("actors.csv") or ACTORS   # the list above is only the fallback / documentation; the CSV is the source
    for lop, cols in GOV_LOP.items(): out[lop] = (cols, seals if lop == "SealedArtefact" else ACTORS if lop == "Actor" else ORGS if lop == "Organization" else RELS if lop == "Release" else [], "node", "Governance")
    # ---- Bridge quan he ----
    rel = {}
    rel["SUBJECT"] = (["source_id", "target_id"], [{"source_id": m["mapping_id"], "target_id": m["subject_id"].split(":", 1)[1] if m["subject_id"].startswith("ndth:") else m["subject_id"]} for m in M])
    rel["OBJECT"] = (["source_id", "target_id"], [{"source_id": m["mapping_id"], "target_id": m["object_id"]} for m in M if m["object_id"] != "sssom:NoTermFound"])
    rel["HAS_CORRESPONDENCE"] = (["source_id", "target_id"], [{"source_id": i["item_id"], "target_id": i["mapping_id"]} for i in I])
    rel["HAS_SOURCE_CLAIM"] = (["source_id", "target_id"], [{"source_id": i["item_id"], "target_id": i["ext_source_claim_id"]} for i in I])
    rel["HAS_TARGET_CLAIM"] = (["source_id", "target_id"], [{"source_id": i["item_id"], "target_id": i["ext_target_claim_id"]} for i in I])
    rel["ASSERTED_IN"] = (["source_id", "target_id", "page"], [{"source_id": s["source_claim_id"], "target_id": s["graph_ref"].split(" ")[0].split(":", 1)[1], "page": s["page"]} for s in S if s["graph_ref"]])
    rel["HAS_SCOPE"] = (["source_id", "target_id"], [{"source_id": s["source_claim_id"], "target_id": f"scope:{sc.strip()}"} for s in S for sc in s["ext_evidence_scope"].split(";") if sc.strip()])
    rel["ABOUT"] = (["source_id", "target_id"], [{"source_id": t["target_claim_id"], "target_id": next((m["object_id"] for m in M if m["mapping_id"] == t["mapping_id"]), "")} for t in T if next((m["object_id"] for m in M if m["mapping_id"] == t["mapping_id"]), "") != "sssom:NoTermFound"])
    rel["HAS_SUPPORT"] = (["source_id", "target_id", "round_visibility"], [{"source_id": i["item_id"], "target_id": f"support:{i['mapping_id']}", "round_visibility": "round2_only"} for i in I if any(s["correspondence_id"] == i["mapping_id"] for s in SP)])
    rel["HAS_LEVEL"] = (["source_id", "target_id"], [{"source_id": t["target_claim_id"], "target_id": "level:" + t["level"]} for t in T])
    rel["CITES"] = (["source_id", "target_id", "note"], [{"source_id": f"support:{s['correspondence_id']}", "target_id": f"pmid:{p}", "note": "pharmacology summary, round-2 support"} for s in SP for p in re.findall(r"\d{7,8}", s.get("pharm_pmids", ""))])
    rel["COUNTER"] = (["source_id", "target_id", "note"], [{"source_id": "C07", "target_id": "C01", "note": "pattern of the same chapter mapped to a different object (E23.2 vs E11)"}, {"source_id": "C12", "target_id": "C01", "note": "pattern of the same chapter mapped to E11.2 vs E11"}])
    rel["ASSESSED_BY"] = (["source_id", "target_id"], [{"source_id": a["item_id"], "target_id": a["assessment_id"]} for a in A])
    rel["BY"] = (["source_id", "target_id"], [{"source_id": a["assessment_id"], "target_id": a["author_id"]} for a in A])
    for q, cols in BRIDGE_QUAN_HE.items():
        if q not in rel: rel[q] = (cols, [])
    rel["MEMBER_OF"] = (GOV_QUAN_HE["MEMBER_OF"], MEMB)   # v12 07:45
    ft = G / "data/sources/standards/mm/rel_TESTED_IN.csv"   # v12 08:15: load_trials.py (ClinicalTrials.gov) - concept -> trial
    if ft.exists(): rel["TESTED_IN"] = (BRIDGE_QUAN_HE["TESTED_IN"], list(csv.DictReader(ft.open(encoding="utf-8-sig"))))
    # ---- Lop chuan quoc gia vi thuoc (schema v8 bo sung 06:55, 16/09/2026): data/sources/standards/moh/<Ten>.csv sinh boi load_standard.py (QD 3080 PL V + GBIF)
    STD = G / "data/sources/standards/moh"; STD_WEB = G / "data/sources/web/tracuuduoclieu"   # v11: TMUseTopic / TAGGED_WITH (load_web_topics.py)
    def doc_std(ten, cols):
        f = STD / f"{ten}.csv"
        if not f.exists(): f = STD_WEB / f"{ten}.csv"
        if not f.exists(): f = G / "data/sources/standards/who_acu" / f"{ten}.csv"   # v12 10:55: load_acupoints.py
        if not f.exists(): f = G / "data/sources/books/dtl" / f"{ten}.csv"   # v13 18/09 11:15: load_book_classes.py (TMUseTopic_dtl / TAGGED_WITH_dtl)
        if not f.exists(): return []
        with f.open(encoding="utf-8-sig") as fh:
            rows = list(csv.DictReader(fh))
        assert rows == [] or list(rows[0]) == cols, f"{f}: cot khac schema_names ({list(rows[0]) if rows else []})"
        return rows
    for lop, cols in STD_LOP.items(): out[lop] = (cols, doc_std(lop, cols), "node", "TM")
    for q, cols in STD_QUAN_HE.items(): rel[q] = (cols, doc_std(q, cols))
    rel["STANDARDISED_AS"] = (rel["STANDARDISED_AS"][0], rel["STANDARDISED_AS"][1] + doc_std("STANDARDISED_AS_cond", rel["STANDARDISED_AS"][0]))
    rel["STANDARDISED_AS"] = (rel["STANDARDISED_AS"][0], rel["STANDARDISED_AS"][1] + doc_std("STANDARDISED_AS_sym", rel["STANDARDISED_AS"][0]))
    rel["STANDARDISED_AS"] = (rel["STANDARDISED_AS"][0], rel["STANDARDISED_AS"][1] + doc_std("STANDARDISED_AS_form", rel["STANDARDISED_AS"][0]))
    rel["STANDARDISED_AS"] = (rel["STANDARDISED_AS"][0], rel["STANDARDISED_AS"][1] + doc_std("STANDARDISED_AS_acu", rel["STANDARDISED_AS"][0]) + doc_std("STANDARDISED_AS_term", rel["STANDARDISED_AS"][0]))   # v17 22/09 08:38: huyet WHO -> PL III QD 2552; luoi/mach, phap tri -> PL II-IV QD 3080   # v17 22/09 08:30: bai thuoc -> PL VI QD 3080 (load_formula_standard.py)   # v17 22/09: khai niem trieu chung -> PL I QD 3080 (load_symptom_standard.py)   # v13 18/09: canh khai niem benh -> ma U (load_condition_standard.py)
    out["TMUseTopic"] = (out["TMUseTopic"][0], out["TMUseTopic"][1] + doc_std("TMUseTopic_dtl", out["TMUseTopic"][0]), "node", "TM")   # v13 18/09 11:15: loai thuoc bang IX Do Tat Loi (load_book_classes.py)
    rel["TAGGED_WITH"] = (rel["TAGGED_WITH"][0], rel["TAGGED_WITH"][1] + doc_std("TAGGED_WITH_dtl", rel["TAGGED_WITH"][0]))
    # ---- v9: dau vet 7 cot tren MOI dong (MM: assistant @ accessed_date; Bridge: designer @ ngay pilot; Gov: tav 16/09; STD: da co) ----
    def prov(rows, by, at_of):
        for r in rows:
            at = at_of(r) if callable(at_of) else at_of
            # cot dau vet co the da co trong tep nguon (loader ghi du cot khai bao) nhung RONG -> coi nhu thieu
            if not r.get("created_by"): r["created_by"] = by
            if not r.get("created_date"): r["created_date"] = at
            if not r.get("updated_by"): r["updated_by"] = r["created_by"]
            if not r.get("updated_date"): r["updated_date"] = r["created_date"]
            if not r.get("record_status"): r["record_status"] = "active"
    for ten, (cols, rows, loai, mien) in out.items():
        if mien == "MM" or ten == "TCMHerbConcept": prov(rows, "actor:assistant", lambda r: r.get("accessed_date") or NGAY)
        elif ten == "Assessment": prov(rows, "actor:app", lambda r: r.get("review_date") or NGAY)
        elif mien == "Bridge": prov(rows, "actor:designer", lambda r: r.get("mapping_date") or r.get("prepared_date") or "2026-09-13")
        elif ten == "SealedArtefact": prov(rows, "actor:assistant", lambda r: r.get("sealed_at") or NGAY)
        elif mien == "Governance": prov(rows, "actor:tav", "2026-09-17" if ten in ("Organization", "Release") else "2026-09-16")
        else: prov(rows, "actor:assistant", NGAY)
    for a in out["Assessment"][1]:   # mot phan quyet la mot lan duyet: updated_* = tac gia phan quyet (AuditLog action review)
        a["created_by"] = a["author_id"]; a["created_date"] = a["review_date"]; a["updated_by"] = a["author_id"]; a["updated_date"] = a["review_date"]
    for ten, (cols, rows) in rel.items():
        by = "actor:assistant" if ten == "TESTED_IN" else "actor:designer" if ten in BRIDGE_QUAN_HE else "actor:tav" if ten in GOV_QUAN_HE else "actor:assistant"
        prov(rows, by, NGAY if ten == "TESTED_IN" else "2026-09-13" if ten in BRIDGE_QUAN_HE else "2026-09-17" if ten in GOV_QUAN_HE else NGAY)
    # ---- v9: AuditLog - nhat ky bat bien: mot dong insert cho moi bang co du lieu (batch, row_id = *), mot dong review cho moi dong DA DUYET
    #      (evidence = reviewer tren NORMALISED_TO / STANDARDISED_AS; moi dong Assessment) - nguoi duyet + luc duyet = updated_by / updated_date ----
    import subprocess, datetime as _dt
    try: commit = subprocess.run(["git", "rev-parse", "--short", "HEAD"], capture_output=True, text=True, cwd=G).stdout.strip()
    except Exception: commit = ""
    now = _dt.datetime.now().astimezone().replace(microsecond=0).isoformat()
    log = []
    def them_log(table, row_id, action, actor, at, via, note="", field="", old="", new=""):
        log.append({"log_id": f"log:{len(log) + 1:06d}", "table_name": table, "row_id": row_id, "action": action, "field": field, "old_value": old, "new_value": new, "actor_id": actor, "at": at, "via": via, "note": note})
    from schema_names import NHAN, QUAN_HE, BANG_CHI_TIET
    tm_tables = list(NHAN.values()) + list(QUAN_HE.values()) + list(BANG_CHI_TIET.values())
    # 07/10/2026 (audit F1): a row the loader soft-deleted (loader_changes: deprecate, field record_status) may still carry an older HUMAN decision
    # stamp (updated_by = actor:tav). The deprecation was not that person's act: log the stamp as 'update' (as while the row was active); the
    # deprecation itself comes from loader_changes with its own actor.
    _loader_dep = {}
    _fnk0 = G / "data" / "graph" / "log" / "loader_changes.csv"
    if _fnk0.exists():
        with _fnk0.open(encoding="utf-8-sig") as fh:
            for r in csv.DictReader(fh):
                if r["action"] == "deprecate" and r["field"] == "record_status" and r["new_value"] == "deprecated": _loader_dep[(r["table_name"], r["row_id"])] = r["actor_id"]
                elif r["field"] == "record_status" and r["new_value"] != "deprecated": _loader_dep.pop((r["table_name"], r["row_id"]), None)
    def _dep_by(ten, rid_, r):   # True when the named actor on the row is the one who deprecated it
        a = _loader_dep.get((ten, rid_))
        return a is None or a == r.get("updated_by")
    for ten in tm_tables:
        f = BANG / f"{ten}.csv"
        if not f.exists(): continue
        with f.open(encoding="utf-8-sig") as fh: rows_tm = list(csv.DictReader(fh))
        if rows_tm: them_log(ten, "*", "insert", "actor:assistant", now, f"load_graph.py + export_tables.py @ {commit}", f"{len(rows_tm)} rows (batch)")
        for r in rows_tm:
            rid_ = r.get("node_id") or r.get("id") or (r.get("source_id", "") + "|" + r.get("target_id", ""))
            if r.get("evidence") == "reviewer": them_log(ten, rid_, "review", r["updated_by"], r["updated_date"], "app" if (r.get("basis") or "").startswith("app:") else "review sheet", "")
            elif r.get("record_status") == "deprecated" and r.get("updated_by") and r.get("updated_by") != r.get("created_by") and _dep_by(ten, rid_, r): them_log(ten, rid_, "deprecate", r["updated_by"], r["updated_date"], "app", "decision by the named actor (vocabulary queue / manual review)")   # 21/09
            elif r.get("updated_by") and r.get("updated_by") != r.get("created_by"): them_log(ten, rid_, "update", r["updated_by"], r["updated_date"], "app", "decision by the named actor (vocabulary queue / manual review)")
    for ten, (cols, rows, loai, mien) in out.items():
        if ten == "AuditLog" or not rows: continue
        them_log(ten, "*", "insert", rows[0]["created_by"], now, f"{'load_mm.py + ' if mien == 'MM' else 'load_category.py + ' if ten == 'TMDiagnosticCategory' else 'load_standard.py + ' if ten in STD_LOP else ''}export_mm_bridge.py @ {commit}", f"{len(rows)} rows (batch)")
        for r in rows:
            if ten == "Assessment": them_log(ten, r["node_id"], "review", r["author_id"], r["review_date"], "app", new=r.get("admissibility_verdict", ""))
            elif r.get("updated_by") and r.get("updated_by") != r.get("created_by"):   # 21/09: dong doi theo phan quyet nguoi (updated_by = actor:tav / chuyen gia); chi tiet o note cua dong
                them_log(ten, r.get("node_id") or r.get("id", ""), "deprecate" if r.get("record_status") == "deprecated" and _dep_by(ten, r.get("node_id") or r.get("id", ""), r) else "update", r["updated_by"], r["updated_date"], "manual review", "content decision by the named actor (proposal: Claude); see the row's note")
    for ten, (cols, rows) in rel.items():
        if not rows: continue
        them_log(ten, "*", "insert", rows[0]["created_by"], now, f"{'load_category.py + ' if ten == 'CLASSIFIED_AS' else 'load_standard.py + ' if ten in STD_QUAN_HE else ''}export_mm_bridge.py @ {commit}", f"{len(rows)} rows (batch)")
        for r in rows:
            if r.get("evidence") == "reviewer": them_log(ten, r["source_id"] + "|" + r["target_id"], "review", r["updated_by"], r["updated_date"], "review sheet")
    # 30/09/2026 (L6): nhat ky o-doi cua bo nap (load_graph.py so hang cu / moi) - append-only (ghi CUOI nhat ky de log_id cu khong troi khi them dong moi), mot dong AuditLog cho moi o doi / hang moi / hang mat
    _fnk = G / "data" / "graph" / "log" / "loader_changes.csv"
    if _fnk.exists():
        with _fnk.open(encoding="utf-8-sig") as fh:
            for r in csv.DictReader(fh): them_log(r["table_name"], r["row_id"], r["action"], r["actor_id"], r["at"], r["via"], r["note"], r["field"], r["old_value"], r["new_value"])
    out["AuditLog"] = (GOV_LOP["AuditLog"], log, "node", "Governance")
    # ---- ghi ----
    tong = []
    KHAI_BAO = {**MM_LOP, **BRIDGE_LOP, **TM_CHUA_CO, **GOV_LOP, **STD_LOP, **BRIDGE_QUAN_HE, **STD_QUAN_HE, **GOV_QUAN_HE}   # v9: bo cot theo khai bao (co 7 cot dau vet), khong theo danh sach cuc bo
    for ten, (cols, rows, loai, mien) in out.items():
        cols = KHAI_BAO[ten]
        if ten == "AuditLog":   # nhat ky: bang chi tiet, khong thanh nut Neo4j (neo4j/detail/)
            ghi_bang(ten, cols, rows)
            (NEO / "detail").mkdir(parents=True, exist_ok=True)
            with (NEO / "detail" / f"{ten}.csv").open("w", encoding="utf-8", newline="") as f:
                w = csv.DictWriter(f, fieldnames=cols, lineterminator=chr(10), extrasaction="ignore"); w.writeheader(); w.writerows(rows)
            tong.append((mien, "detail", ten, len(rows))); continue
        ghi_bang(ten, cols, rows); ghi_neo_nut(ten, cols, rows); tong.append((mien, "node", ten, len(rows)))
    for ten, (cols, rows) in rel.items():
        cols = KHAI_BAO[ten]
        ghi_bang(ten, cols, rows); ghi_neo_canh(ten, cols, rows); tong.append(("TM" if ten in STD_QUAN_HE else "Governance" if ten in GOV_QUAN_HE else "Bridge", "relationship", ten, len(rows)))
    with (BANG / "00_SchemaMapping_MM_Bridge.csv").open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f, lineterminator="\n"); w.writerow(["domain", "kind", "schema_name", "rows", "status", "file"])
        for mien, loai, ten, n in tong: w.writerow([mien, loai, ten, n, "populated (pilot)" if n else "planned (header only)", f"{ten}.csv"])
    return tong

if __name__ == "__main__":
    tong = xuat()
    print(f"MM: {sum(1 for t in tong if t[0]=='MM')} bang, Bridge: {sum(1 for t in tong if t[0]=='Bridge' and t[1]=='node')} nut + {sum(1 for t in tong if t[1]=='relationship')} quan he; co du lieu: {[t[2]+'='+str(t[3]) for t in tong if t[3]]}")
