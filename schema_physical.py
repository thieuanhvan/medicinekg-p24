"""PHYSICAL SCHEMA of the MedicineKG dataset - the single machine-readable declaration for the dev team (16/09/2026).

schema_names.py maps Vietnamese codes to English names; THIS file fixes, for every one of the 88 tables:
    - the exact column list (always exported in full, even when a column is empty in this release),
    - the type of every column (TEXT / INTEGER / REAL / BOOLEAN(0|1) / DATE(ISO) / JSON-free list separators),
    - the primary key, the foreign keys (with polymorphic targets for graph edges), the code list a column draws from,
    - for relationship tables: the allowed domain / range labels,
    - an English meaning for every column.
From it the CLI writes (python schema_physical.py):
    docs/schema/medicinekg_schema.json        the declaration (consumed by check_physical.py and the dev team)
    docs/schema/medicinekg_schema.sql         SQL DDL (SQLite dialect, PostgreSQL-compatible) with PK / FK / CHECK
    docs/schema/medicinekg_neo4j_constraints.cypher   uniqueness constraints + label / relationship-type registry
    docs/schema/medicinekg_data_dictionary_en.md      table-by-table data dictionary in English
    data/tables/00_Tables.csv, 00_Columns.csv, 00_Prefixes.csv   the same as flat CSV next to the data
check_physical.py loads every CSV of data/tables into SQLite with foreign_keys=ON against the DDL: the dataset conforms iff that succeeds.
Rule: a column exported by export_tables.py / export_mm_bridge.py that is NOT declared here stops the export (assert), and vice versa.
"""
from __future__ import annotations
import csv, json, sys
from pathlib import Path

G = Path(__file__).parent
sys.path.insert(0, str(G))
from schema_names import NHAN, QUAN_HE, BANG_CHI_TIET, MM_LOP, BRIDGE_LOP, BRIDGE_QUAN_HE, TM_CHUA_CO, GOV_LOP, MA_GIA_TRI, STD_LOP, STD_QUAN_HE, PROV_EN, GOV_QUAN_HE  # noqa: E402

SCHEMA_VERSION = "v20 (03/12/2026, P24 loader fixes: LISTED_IN_BOOK_CHAPTER (XEP_CHUONG_SACH) = Do Tat Loi monograph to book chapter edges moved out of INDICATED_FOR; LISTED_IN_INDEX_GROUP (XEP_NHOM_BANG) = Do Tat Loi table VIII rows moved out of INDICATED_FOR; TMIndication.advice (title clauses opening with khong nen / cho, no HAS_SYMPTOM edge); TMHerb.toxicity_flag (page-anchored, closed cues); tags (thu_y, ngoac_vuong) on TMFormula / TMHerb / TMIndication / TMCondition; TMProhibition.safety_class (an_uong / co_thai / tuong_ky); TMToxicHerbProcessingStep (NDTH preparation steps of toxic herbs)) - v19 (01/10/2026: code values only - indication_role phi_y_te (non-medical use), needs_review phi_y_te and bo_phan (claim of one part of a Do Tat Loi monograph); no column change) - v18 (30/09/2026: ACTS_ON_MERIDIAN (TAC_DONG_KINH) split from ENTERS_MERIDIAN - Hong Nghia tonify / drain / warm / cool lists are an action on the meridian, not an entering claim; ENTERS_MERIDIAN.role = dan_kinh | vao, ACTS_ON_MERIDIAN.role = code list meridian_action; prohibition_type phep_tri) - v17 (22/09/2026: evidence codes exact_name / root_name on NORMALISED_TO; single-word symptom-synonym rules tightened; creation dates kept across runs) - v16 (21/09/2026: manual review of TMConditionStandard - needs_review column (code moh_in: name filled / suspected misprint of the official xls), name whitespace and initial capital normalised with the printed form kept in note as_printed, aliases = other names of the SAME ICD-10 code (not the U group, which mixes sub-codes since v14), STANDARDISED_AS edges to codes retired by Decision 1978 deprecated; v15 20/09/2026 08:58: TMConditionStandard amended by Decision 1978/QD-BYT 2026 - 4,150 rows / 4,145 active U codes, STANDARDISED_AS 3,149, no structural change; v14 19/09/2026 17:10: TMConditionStandard rebuilt from the official Appendix 07 of Decision 7603/QD-BYT 2018 - 4,143 U codes / 464 TM names, STANDARDISED_AS 3,141, no structural change; v13 18/09/2026: 17:05 Do Tat Loi body text complete, 753 monographs DTL_<no> + 927 prescriptions + table IX TMUseTopic, no structural change; 10:10 TMHerbSinoName = Do Tat Loi table VII Sino-Vietnamese herb names with SymMap matches, separate detail table (bridge untouched); domain Shared; 11 TM-only detail tables renamed with the TM prefix; TMCondition.needs_review; TMConditionStandard = MoH U codes (1,118) and TMPatternStandard = coded clinical patterns of Decision 2552/2025 App. I (190), STANDARDISED_AS extended to condition concepts and patterns; edge provenance inherited from the source node; source DTL (Do Tat Loi 2004) table VIII; v12 17/09/2026 20:30 materia-medica layer, header-only: TMHerb.qi_direction / yin_yang, TMFormula.form_code, INTERACTS_WITH (herb-herb), INDICATED_FOR (herb -> printed symptom / condition), SourceSection (verbatim titled passage of any entry); 15:00 column audit against docs.civicdb.org: decided_by/at/note on SourceClaim + Assessment, therapy_interaction_type, Assertion.regulatory_status, description_sources, VARIANT_OF.change_kind, Actor bio/country/coi, MM aliases, Source.doi, pmc_id/open_access, code lists deprecation_reason etc.; 06:40, CIViC-shaped curation: SourceClaim.direction + evidence_level A-E, Assertion, Revision, Comment, curation_status on app-written rows, Actor.kind curator/editor/admin, audit_action accept/reject; v11 16/09 web source; v10 HNTY; v9 (16/09/2026: created_by/created_date, updated_by/updated_date, record_status on every table, Actor, AuditLog; 09:50 TMDiagnosticCategory + CLASSIFIED_AS (MoH QD 2552 App. II diagnostic lists, five phases), MMDisease.parent_id; 11:00 TMFormula.origin_work + form; v8 05:22 physical schema frozen, 06:55 national herb standard)"
IRI_BASE = "https://medicinebridge.org/id/"

# ---------------------------------------------------------------------------------------------------------------------
# 1. Column groups
# ---------------------------------------------------------------------------------------------------------------------
PROV = list(PROV_EN)   # v9: created_by/date, updated_by/date, record_status on EVERY table (AuditLog excepted); review = an update logged in AuditLog
NODE_HEAD = ["node_id", "code_vn", "name", "full_name"]
EDGE_HEAD = ["source_id", "target_id", "code_vn"]
EDGE_SRC = ["edition_id", "book", "chapter", "entry_no", "order_no", "page", "acquisition", "source_label", "speaker_layer", "verification_id"]   # provenance of the CLAIM (where in the book)
DETAIL_SRC = ["edition_id", "book", "page"]

# ---------------------------------------------------------------------------------------------------------------------
# 2. Tables: columns (in export order), primary key. Domain: TM / MM / Bridge / Governance / Shared (v12 18/09). Kind: node / relationship / detail.
# ---------------------------------------------------------------------------------------------------------------------
TM_NODE = {
    "TMFormula":          NODE_HEAD + ["needs_review", "other_clauses", "origin_work", "form", "form_code", "description", "description_sources", "tags"] + PROV,   # v20 03/12: tags   # v12 20:30: form_code = code list formula_form (form stays verbatim); empty until classified   # v12 15:00: formula = complex Molecular Profile -> description + its sources   # v9 11:00: origin_work = tac pham goc cua bai (web/TCM DB ghi 'source book'), form = dang bao che
    "TMHerb":             NODE_HEAD + ["needs_review", "standard_name", "scientific_name", "plant_family", "gbif_key", "gbif_scientific_name", "gbif_match_type", "part_used", "part_used_text", "form", "processing", "state", "glossary_no", "vocab_type",
                                       "textual_layer", "nature", "flavour", "qi", "qi_direction", "yin_yang", "toxicity", "actions", "glossary_processing", "glossary_page", "toxicity_flag", "dose_g_min", "dose_g_max", "dose_review", "tags"] + PROV,   # v21 09/12: dose_g_* (herb_dose.py, layer 4)   # v20 03/12: toxicity_flag, tags   # v12 20:30: qi_direction (thang/giang/phu/tram), yin_yang (am/duong/am_trong_duong/duong_trong_am) - materia-medica monograph "Khi vi"
    "TMIndication":       NODE_HEAD + ["needs_review", "printed_title", "population", "promised_outcome", "condition_id", "other_clauses", "advice", "tags"] + PROV,   # v20 03/12: advice, tags
    "TMProcedure":        NODE_HEAD + PROV,
    "TMEditorialNote":      NODE_HEAD + PROV,
    "TMCondition":        NODE_HEAD + ["needs_review", "printed_title", "standard_name", "cause", "prognosis", "doctrine_page", "vocab_type", "other_clauses", "tags"] + PROV,   # v20 03/12: tags   # v13 18/09: needs_review (dtl_nhom = nhom benh Do Tat Loi, khai niem de xuat chua duyet)   # v10: other_clauses = section of the book the chapter belongs to (HNTY: A Noi khoa ... E Thu y)
    "TMPattern":          NODE_HEAD + ["printed_title", "condition_id", "zang_organ", "mechanism"] + PROV,
    "TMSymptom":          NODE_HEAD + ["needs_review", "standard_name", "symptom_group"] + PROV,
    # v12 10:00 (CIViC Molecular Profile Description): description = curator-written synthesis of the evidence for the concept (app-written, empty until curated)
    "TMSymptomConcept":   NODE_HEAD + ["symptom_group", "description", "description_sources"] + PROV,
    "TMHerbConcept":      NODE_HEAD + ["needs_review", "description", "description_sources"] + PROV,   # v12 15:00: description_sources = sources cited for the description (CIViC MP description sources)
    "TMConditionConcept": NODE_HEAD + ["needs_review", "description", "description_sources"] + PROV,   # v10 17:20: needs_review = hnty for concepts created only from Hoat Nhan Toat Yeu chapter names (review queue round 5)
    "TMTheory":           NODE_HEAD + ["printed_title", "other_clauses", "doctrine_page", "kind", "entities", "textual_layer"] + PROV,
    "TMMeridian":         NODE_HEAD + ["doctrine_page", "textual_layer", "organ", "pathway", "agitation_signs", "generated_signs", "dietary_advice"] + PROV,
}
TM_REL = {
    "COMPOSED_OF":     EDGE_HEAD + EDGE_SRC + ["route", "role", "role_stated", "performer", "recipient", "agents_stated", "quantity", "quantity_min", "quantity_max", "quantity_unit", "quantity_shared", "quantity_g_min", "quantity_g_max"] + PROV,   # v11 20:45: grams (parse_dose.GAM)
    "TREATED_BY":      EDGE_HEAD + EDGE_SRC + PROV,
    "VARIANT_OF":      EDGE_HEAD + EDGE_SRC + ["change_kind", "reason", "condition"] + PROV,   # v12 15:00: change_kind (code list variant_change_kind) = gia / giam / thay / lieu / dang; empty until classified
    "CONTRADICTS":     EDGE_HEAD + EDGE_SRC + ["basis", "reason"] + PROV,
    "REFERS_TO":       EDGE_HEAD + EDGE_SRC + ["reason", "coordinate_system", "resolved"] + PROV,
    "ANNOTATES":       EDGE_HEAD + EDGE_SRC + PROV,
    "FOLLOWS_METHOD":  EDGE_HEAD + EDGE_SRC + PROV,
    "PART_OF_CHAPTER": EDGE_HEAD + EDGE_SRC + PROV,
    "PATTERN_OF":      EDGE_HEAD + EDGE_SRC + PROV,
    "NORMALISED_TO":   EDGE_HEAD + EDGE_SRC + ["basis", "evidence"] + PROV,
    "HAS_SYMPTOM":     EDGE_HEAD + EDGE_SRC + PROV,
    "SUBSTITUTE_FOR":  EDGE_HEAD + EDGE_SRC + ["basis", "reason"] + PROV,
    "ENTERS_MERIDIAN": EDGE_HEAD + EDGE_SRC + ["role", "role_stated", "reason"] + PROV,
    # v18 30/09/2026 (L3, actor:tav accepted option A): Hong Nghia herb lists per meridian with bo / ta / on / luong = the herb ACTS on the meridian; same columns as ENTERS_MERIDIAN
    "ACTS_ON_MERIDIAN": EDGE_HEAD + EDGE_SRC + ["role", "role_stated", "reason"] + PROV,
    # v12 20:30 (anh Van, materia-medica layer): herb-herb relations stated by a monograph (that tinh hoa hop: so / o / phan / sat / giai_doc / ky; hop_dung = pair with a stated effect)
    "INTERACTS_WITH":  EDGE_HEAD + EDGE_SRC + ["interaction", "effect", "reason"] + PROV,
    # v12 20:30: "Chu dung" of a monograph = herb -> symptom / condition AS PRINTED (TMSymptom / TMCondition), normalised through NORMALISED_TO; role = chu_tri | kiem_tri | don_phuong
    "INDICATED_FOR":   EDGE_HEAD + EDGE_SRC + ["role", "reason"] + PROV,
    # v20 03/12/2026 (P24 §0W.5 item 4): Do Tat Loi table VIII = the author lists the herb under a printed index group; not an indication claim
    "LISTED_IN_INDEX_GROUP": EDGE_HEAD + EDGE_SRC + ["role", "reason"] + PROV,
    # v20 03/12/2026 (P24 R1 item 4): Do Tat Loi monograph -> the book chapter it is printed in (structure, not an indication claim)
    "LISTED_IN_BOOK_CHAPTER": EDGE_HEAD + EDGE_SRC + ["role", "reason"] + PROV,
}
# domain -> range of the TM relationship types (labels); mirrors check_schema.KIEU_CANH
TM_REL_DR = {
    "COMPOSED_OF": (["TMFormula"], ["TMHerb"]), "TREATED_BY": (["TMIndication"], ["TMFormula"]), "VARIANT_OF": (["TMFormula"], ["TMFormula"]),
    "CONTRADICTS": (["TMFormula", "TMEditorialNote"], ["TMFormula", "TMIndication"]), "REFERS_TO": (["TMFormula", "TMIndication", "TMEditorialNote"], ["TMFormula", "TMIndication", "TMEditorialNote"]),
    "ANNOTATES": (["TMEditorialNote"], ["TMHerb"]), "FOLLOWS_METHOD": (["TMIndication"], ["TMProcedure"]), "PART_OF_CHAPTER": (["TMIndication"], ["TMCondition"]),
    "PATTERN_OF": (["TMPattern"], ["TMCondition"]), "NORMALISED_TO": (["TMSymptom", "TMHerb", "TMCondition"], ["TMSymptomConcept", "TMHerbConcept", "TMConditionConcept"]),
    "HAS_SYMPTOM": (["TMIndication", "TMPattern"], ["TMSymptom"]), "SUBSTITUTE_FOR": (["TMHerbConcept"], ["TMHerbConcept"]), "ENTERS_MERIDIAN": (["TMHerb"], ["TMMeridian"]), "ACTS_ON_MERIDIAN": (["TMHerb"], ["TMMeridian"]),
    "INTERACTS_WITH": (["TMHerb"], ["TMHerb"]), "INDICATED_FOR": (["TMHerb"], ["TMSymptom", "TMCondition"]),   # v12 20:30
    "LISTED_IN_INDEX_GROUP": (["TMHerb"], ["TMCondition"]), "LISTED_IN_BOOK_CHAPTER": (["TMHerb"], ["TMCondition"]),   # v20 03/12
}
STD_REL_DR = {"STANDARDISED_AS": (["TMHerbConcept", "TMConditionConcept", "TMPattern", "TMSymptomConcept", "TMFormula", "TMAcupuncturePoint", "TMProcedure"], ["TMHerbStandard", "TMConditionStandard", "TMPatternStandard", "TMSymptomStandard", "TMFormulaStandard", "TMAcupointStandard", "TMExamFindingStandard", "TMTreatmentMethodStandard"]),   # v8 06:55: khai niem vi trong sach -> muc chuan quoc gia (QD 3080 PL V); v13 18/09: khai niem benh -> ma U
              "CLASSIFIED_AS": (["TMMeridian", "TMPattern", "TMHerb", "TMCondition", "TMSymptom", "TMFormula", "TMDiagnosticCategory"], ["TMDiagnosticCategory"]),   # v9 09:50: thuoc tang / hanh / cuong nao
              "TAGGED_WITH": (["TMHerb"], ["TMUseTopic"]),   # v11: web page node -> site use topic
              "IN_GROUP": (["TMHerbConcept", "TMFormula", "TMCondition", "TMPattern"], ["TMGroup"]),
              "HAS_INGREDIENT": (["TMFormulaStandard"], ["TMHerbStandard"])}   # v17 22/09 09:15: printed ingredient of a MoH formula -> MoH herb entry   # v12 10:00: member of a curator-defined group (CIViC Variant Groups)
GOV_REL_DR = {"MEMBER_OF": (["Actor"], ["Organization"])}   # v12 07:28
BRIDGE_REL_DR = {
    "SUBJECT": (["Correspondence"], ["TMHerb", "TMPattern", "TMCondition", "TMSymptomConcept", "TMHerbConcept", "TMConditionConcept"]),
    "OBJECT": (["Correspondence"], ["TCMHerbConcept", "MMDisease", "MMSymptom", "MMFinding", "MMDrug"]),
    "HAS_CORRESPONDENCE": (["Item"], ["Correspondence"]), "HAS_SOURCE_CLAIM": (["Item"], ["SourceClaim"]), "HAS_TARGET_CLAIM": (["Item"], ["TargetClaim"]),
    "ASSERTED_IN": (["SourceClaim"], ["TMFormula", "TMIndication", "TMCondition", "TMPattern", "TMHerb", "TMTheory"]),
    "HAS_SCOPE": (["SourceClaim"], ["EvidenceScope"]), "ABOUT": (["TargetClaim"], ["TCMHerbConcept", "MMDisease", "MMSymptom", "MMFinding", "MMDrug"]),
    "ASSESSED_BY": (["Item"], ["Assessment"]), "HAS_CONDITIONS": (["Assessment"], ["TransferConditions"]), "HAS_RATIONALE": (["Assessment"], ["Rationale"]),
    "BY": (["Assessment"], ["Actor"]), "HAS_SUPPORT": (["Item"], ["SupportPackage"]), "COUNTER": (["Correspondence"], ["Correspondence"]),
    "HAS_LEVEL": (["TargetClaim"], ["ClaimLevel"]), "CITES": (["SupportPackage"], ["MMClinicalEvidence"]),
    "CONCLUDES": (["Assertion"], ["Correspondence"]), "DRAWS_ON": (["Assertion"], ["Assessment"]), "SIGNED_BY": (["Assertion"], ["Actor"]),
    "TESTED_IN": (["TMHerbConcept"], ["MMClinicalTrial"]),   # v12 08:15
    "SUPPORTED_BY": (["Assertion"], ["SourceClaim"]),   # v12 09:12   # v12: assertion = agreed conclusion over the assessments of a correspondence
}
# detail tables (data/graph/<vn>.csv -> BANG_CHI_TIET name): columns in export order (English), primary key
DETAIL = {
    "TMProhibition":        (["id", "formula_id", "indication_id", "herb_id", "full_name", "scope", "type", "safety_class", "subject", "subject_stated", "condition", "condition_stated", "condition_verbatim", "duration", "mechanism", "open_list",
                            "description", "verbatim", "edition_id", "book", "chapter", "entry_no", "order_no", "page"] + PROV, ["id"]),
    "TMDose":               (["id", "formula_id", "type", "value", "num_min", "num_max", "unit", "num_g_min", "num_g_max", "variable", "rule", "acquisition", "edition_id", "book", "chapter", "entry_no", "order_no", "page"] + PROV, ["id"]),
    "TMProcedureStep":      (["id", "formula_id", "step_no", "action", "location", "moxa_cones", "performer", "performer_stated", "condition", "detail", "edition_id", "book", "chapter", "entry_no", "order_no", "page"] + PROV, ["id"]),
    "TMEditorialFootnote":  (["id", "no", "pdf_page", "printed_page", "book", "herb_id", "annotated_term", "footnote_missing", "gist", "edition_id", "speaker_layer"] + PROV, ["id"]),
    "TMCorroboration":      (["id", "condition_code", "herb_code", "edition_id", "location", "lookup_method", "note"] + PROV, ["id"]),
    # v13 18/09/2026 10:05: one row per Sino-Vietnamese herb name of Do Tat Loi table VII (335; pp. 1239-1249): as printed, traditional / simplified Han characters, pharmacopoeial Latin,
    # 'see also' pointer, and the SymMap v2 SMHB herb it matches (external id as text - the bridge tables TCMHerbConcept / Correspondence are NOT touched; the pilot stays 13 / 9).
    "TMHerbSinoName":       (["id", "sino_vietnamese_name", "han_traditional", "han_simplified", "latin_name", "see_also", "symmap_herb_id", "symmap_pinyin", "symmap_chinese_name", "symmap_latin_name", "match_method",
                              "herb_id", "concept_id", "edition_id", "book", "page"] + PROV, ["id"]),
    "Verification":       (["verification_id", "reviewer", "role", "date", "conclusion"] + PROV, ["verification_id"]),
    "Source":             (["edition_id", "title", "author", "translation", "publisher", "year", "isbn", "doi", "source_type", "via_machine_translation", "printing", "printing_history", "role", "language", "access", "url", "accessed_date"] + PROV, ["edition_id"]),   # v12 07:10: source metadata (CIViC analysis doc §13.4)
    "TMText":             (["book", "book_title", "chapter_count", "page_count", "edition_id"] + PROV, ["book"]),
    "TMTextSection":      (["pdf_page", "printed_page", "book", "page_type", "condition_name", "condition_id", "entry_count"] + PROV, ["pdf_page"]),
    "TMDiagnosis":          (["id", "condition_name", "condition_id", "full_name", "description", "edition_id", "book", "page"] + PROV, ["id"]),
    "TMPrevention":         (["id", "condition_name", "condition_id", "full_name", "description", "edition_id", "book", "page"] + PROV, ["id"]),
    "TMAfterUse":           (["id", "condition_name", "condition_id", "full_name", "type", "verbatim", "edition_id", "book", "page"] + PROV, ["id"]),
    "TMTreatmentPrinciple": (["id", "method_name", "method_standard_id", "condition_name", "condition_id", "scope", "entry_no_ref", "modality", "generates_edge", "verbatim", "edition_id", "book", "page"] + PROV, ["id"]),   # v17 22/09 09:15: method_standard_id
    "TMPlate":              (["id", "caption", "readable", "location", "edition_id", "book", "page"] + PROV, ["id"]),
    "CrossReference":     (["source_id", "target_id", "intended_target", "has_edge", "coordinate_system", "resolved", "speaker_layer", "source_page", "target_page", "verbatim", "note", "edition_id"] + PROV, ["source_id"]),
    # v12 20:30: one titled passage of one entry, verbatim, so that no section of a source is lost even when it is not (yet) parsed into a structured table.
    # subject_id = any TM node (formula, herb, condition...); section = code list section_kind; section_title = as printed / on the site
    # v20 03/12/2026 (P24 §0W.5 item 5): one preparation step (NDTH page record bao_che.buoc) per toxic herb it names; toxic = frozen TOXIC_HERBS list or toxicity_flag 1
    "TMToxicHerbProcessingStep": (["id", "formula_id", "herb_id", "full_name", "step_no", "action", "detail", "agent", "edition_id", "book", "chapter", "entry_no", "order_no", "page"] + PROV, ["id"]),
    "SourceSection":      (["id", "subject_id", "section", "section_title", "verbatim", "speaker_layer", "edition_id", "book", "chapter", "entry_no", "order_no", "page"] + PROV, ["id"]),
}

SHARED = ["Source", "SourceSection", "CrossReference", "Verification", "Release"]   # v12 18/09: domain "Shared" (TM + MM); see all_tables()

def all_tables() -> dict[str, dict]:
    """name -> {domain, kind, columns, pk}. Order = TM nodes, TM rels, TM detail, TM planned, MM, Bridge nodes, Bridge rels, Governance. Domain: TM / MM / Bridge / Governance / Shared."""
    T: dict[str, dict] = {}
    for ma, ten in NHAN.items(): T[ten] = {"domain": "TM", "kind": "node", "code_vn": ma, "columns": TM_NODE[ten], "pk": ["node_id"]}
    for ma, ten in QUAN_HE.items():
        pk = ["source_id", "target_id", "role"] if ten in ("ENTERS_MERIDIAN", "ACTS_ON_MERIDIAN") else ["source_id", "target_id", "interaction"] if ten == "INTERACTS_WITH" else ["source_id", "target_id"]   # v12 20:30: a pair may carry several interactions
        T[ten] = {"domain": "TM", "kind": "relationship", "code_vn": ma, "columns": TM_REL[ten], "pk": pk, "from": TM_REL_DR[ten][0], "to": TM_REL_DR[ten][1]}
    for vn, ten in BANG_CHI_TIET.items():
        cols, pk = DETAIL[ten]; T[ten] = {"domain": "TM", "kind": "detail", "code_vn": vn, "columns": cols, "pk": pk}
    for ten, cols in TM_CHUA_CO.items(): T[ten] = {"domain": "TM", "kind": "node", "code_vn": "", "columns": cols, "pk": ["node_id"], "status": "reserved (header only until a second TM system is loaded)"}
    for ten, cols in STD_LOP.items(): T[ten] = {"domain": "TM", "kind": "node", "code_vn": "", "columns": cols, "pk": ["node_id"],
                                                 "status": "national standard (MoH Decision 3080/QD-BYT 2025 Appendix V + GBIF), loaded by load_standard.py" if ten == "TMHerbStandard" else "national list of symptoms by clinical pattern (MoH Decision 3080/QD-BYT 2025 Appendix I), loaded by load_symptom_standard.py" if ten == "TMSymptomStandard" else "national list of formulas by clinical pattern (MoH Decision 3080/QD-BYT 2025 Appendix VI), loaded by load_formula_standard.py" if ten == "TMFormulaStandard" else "national list of acupuncture points with SNOMED CT and side codes (MoH Decision 2552/QD-BYT 2025 Appendix III), loaded by load_acupoint_standard.py" if ten == "TMAcupointStandard" else "national list of tongue and pulse signs (MoH Decision 3080/QD-BYT 2025 Appendices II-III), loaded by load_term_standards.py" if ten == "TMExamFindingStandard" else "national list of treatment methods (MoH Decision 3080/QD-BYT 2025 Appendix IV), loaded by load_term_standards.py" if ten == "TMTreatmentMethodStandard" else "national list of TM techniques (MoH Decision 2552/QD-BYT 2025 Appendix IV), loaded by load_term_standards.py" if ten == "TMTechniqueStandard" else "national list of TM disease names with U codes (MoH common code set: Decision 2782/QD-BYT 2015 pilot -> 5084/QD-BYT 2015 App. 06 -> 7603/QD-BYT 2018 App. 07; referenced by 2552/QD-BYT 2025 App. I), loaded by load_condition_standard.py (v13 18/09/2026)" if ten == "TMConditionStandard" else "coded clinical patterns by TM disease name (MoH Decision 2552/QD-BYT 2025 Appendix I, batch 1: 190 patterns / 38 U codes / 30 disease names), loaded by load_condition_standard.py (v13 18/09/2026 08:45)" if ten == "TMPatternStandard" else "constant list (MoH Decision 2552/QD-BYT 2025 Appendix II + five phases), loaded by load_category.py"}
    for ten, cols in STD_QUAN_HE.items(): T[ten] = {"domain": "TM", "kind": "relationship", "code_vn": "", "columns": cols, "pk": ["source_id", "target_id"], "from": STD_REL_DR[ten][0], "to": STD_REL_DR[ten][1]}
    for ten, cols in MM_LOP.items(): T[ten] = {"domain": "MM", "kind": "node", "code_vn": "", "columns": cols, "pk": ["node_id"]}
    for ten, cols in BRIDGE_LOP.items(): T[ten] = {"domain": "Bridge", "kind": "node", "code_vn": "", "columns": cols, "pk": ["node_id"]}
    for ten, cols in BRIDGE_QUAN_HE.items(): T[ten] = {"domain": "Bridge", "kind": "relationship", "code_vn": "", "columns": cols, "pk": ["source_id", "target_id"], "from": BRIDGE_REL_DR[ten][0], "to": BRIDGE_REL_DR[ten][1]}
    for ten, cols in GOV_QUAN_HE.items(): T[ten] = {"domain": "Governance", "kind": "relationship", "code_vn": "", "columns": cols, "pk": ["source_id", "target_id"], "from": GOV_REL_DR[ten][0], "to": GOV_REL_DR[ten][1]}   # v12 07:28
    for ten, cols in GOV_LOP.items(): T[ten] = {"domain": "Governance", "kind": "log" if ten == "AuditLog" else "node", "code_vn": "", "columns": cols, "pk": ["log_id"] if ten == "AuditLog" else ["node_id"], **({"status": "append-only change log: one row per loader batch (row_id = *) or per expert change / review (row_id = key of the row)"} if ten == "AuditLog" else {"status": "v12 app-written: proposed change to one field of one row, awaiting an editor (header only until the app runs)"} if ten == "Revision" else {"status": "v12 app-written: comment or flag on a row (header only until the app runs)"} if ten == "Comment" else {"status": "v12 08:30: one row per released package (curated; earlier packages back-filled from the session log)"} if ten == "Release" else {})}
    # v12 18/09/2026 (anh Van, structural review step 1): tables that serve BOTH domains carry no TM/MM prefix and are declared domain "Shared"
    # (they were listed under TM detail only because the first loader was the TM one). Names are NOT changed.
    for ten in SHARED:
        T[ten]["domain"] = "Shared"; T[ten]["status"] = (T[ten].get("status", "") + "; " if T[ten].get("status") else "") + "shared by TM and MM (Source: 20 editions of which 9 are MM/standards; SourceSection / CrossReference: subject_id = any node)"
    T["TMEditorialNote"]["status"] = "editorial layer of the 2007 edition (NDTH); renamed EditorialNote -> TMEditorialNote 18/09/2026 with the ten other TM-only detail tables"
    return T

# ---------------------------------------------------------------------------------------------------------------------
# 3. Types. Default TEXT. INTEGER / REAL / BOOLEAN (stored 0|1) / DATE (ISO yyyy-mm-dd, stored TEXT).
# ---------------------------------------------------------------------------------------------------------------------
INT = {"sequence", "page", "order_no", "glossary_no", "glossary_page", "doctrine_page", "pdf_page", "printed_page", "chapter_count", "page_count", "entry_count", "step_no", "no", "year", "pmid", "n_herbs",
       "source_page", "target_page", "entry_no_ref", "round", "minutes"}
BOOL = {"agrees", "role_stated", "agents_stated", "subject_stated", "condition_stated", "performer_stated", "open_list", "resolved", "has_edge", "generates_edge", "readable", "footnote_missing",
        "via_machine_translation", "deviates_from_rule", "quantity_shared", "open_access", "in_qd2552_pl1"}
REAL = {"quantity_min", "quantity_max", "num_min", "num_max", "confidence", "quantity_g_min", "quantity_g_max", "num_g_min", "num_g_max"}
INT |= {"gbif_confidence", "trust_rating", "enrollment", "files", "tables", "rows", "neo4j_nodes", "neo4j_rels"}
REAL |= {"size_mb"}   # v12 07:10: trust_rating 1-5
DATE = {"accessed_date", "mapping_date", "review_date", "prepared_date", "sealed_at", "opened_at", "date", "active_from", "from_date", "to_date", "released_on", "coi_date"}
DATETIME = {"created_date", "updated_date", "at"}   # ISO 8601: yyyy-mm-dd or yyyy-mm-ddThh:mm[:ss](+07:00|Z); rows back-filled from page records carry the date only
NOT_NULL_EXTRA = {("TMText", "edition_id"), ("Source", "title"), ("Correspondence", "subject_id"), ("Correspondence", "predicate_id"), ("Correspondence", "object_id"),
                  ("Item", "mapping_id"), ("Item", "source_claim_id"), ("Item", "target_claim_id"), ("TargetClaim", "item_id"), ("TargetClaim", "level"),
                  ("Assessment", "item_id"), ("Assessment", "author_id"), ("Assessment", "round"), ("TMCorroboration", "condition_code"), ("TMCorroboration", "herb_code"), ("TMCorroboration", "edition_id")}
# 'entered_by' / 'entered_at' are NOT NULL on every table that carries them; edition_id / page NOT NULL on relationship + detail tables (edge-level provenance, spec §3.3)

TYPE_OVERRIDE = {("SourceClaim", "page"): "TEXT", ("ASSERTED_IN", "page"): "TEXT", ("TMCondition", "doctrine_page"): "TEXT"}   # page ranges such as '159-160'

def col_type(table: str, c: str) -> str:
    if (table, c) in TYPE_OVERRIDE: return TYPE_OVERRIDE[(table, c)]
    if c in BOOL: return "BOOLEAN"
    if c in INT: return "INTEGER"
    if c in REAL: return "REAL"
    if c in DATE: return "DATE"
    if c in DATETIME: return "DATETIME"
    return "TEXT"

# ---------------------------------------------------------------------------------------------------------------------
# 4. Foreign keys. Value = target table (single) or list of tables (polymorphic: the id must exist in exactly one of them).
#    "*NODE" = any node table of the dataset (graph edges). Keys in Correspondence are CURIEs (see PREFIXES) - resolved through SUBJECT / OBJECT.
# ---------------------------------------------------------------------------------------------------------------------
FK_BY_COLUMN = {
    "edition_id": "Source", "book": "TMText", "condition_id": "TMCondition", "formula_id": "TMFormula", "indication_id": "TMIndication", "herb_id": "TMHerb",
    "meridian_id": "TMMeridian", "system_id": "TMSystem", "verification_id": "Verification", "item_id": "Item", "mapping_id": "Correspondence", "correspondence_id": "Correspondence",
    "source_claim_id": "SourceClaim", "target_claim_id": "TargetClaim", "author_id": "Actor", "actor_id": "Actor", "submission_id": "Submission",
    "created_by": "Actor", "updated_by": "Actor", "parent_id": "MMDisease",
    "editor_id": "Actor", "proposed_by": "Actor", "decided_by": "Actor", "resolved_by": "Actor", "approving_org_id": "Organization",   # v12
    "condition_code": "TMCondition", "herb_code": "TMHerb",
}
FK_OVERRIDE = {("TMHerbSinoName", "concept_id"): ("TMHerbConcept", "node_id"), ("TMPatternStandard", "condition_standard_id"): ("TMConditionStandard", "node_id"), ("TMPatternStandard", "parent_id"): ("TMPatternStandard", "node_id"), ("TMSymptomStandard", "pattern_standard_id"): ("TMPatternStandard", "node_id"), ("TMSymptomStandard", "condition_standard_id"): ("TMConditionStandard", "node_id"), ("TMFormulaStandard", "pattern_standard_id"): ("TMPatternStandard", "node_id"), ("TMFormulaStandard", "condition_standard_id"): ("TMConditionStandard", "node_id"), ("TMAcupointStandard", "base_id"): ("TMAcupointStandard", "node_id"), ("TMAcupointStandard", "group_id"): ("TMAcupointStandard", "node_id"), ("TMAcupointStandard", "acupoint_id"): ("TMAcupuncturePoint", "node_id"), ("TMTreatmentPrinciple", "method_standard_id"): ("TMTreatmentMethodStandard", "node_id"), ("SourceSection", "subject_id"): "*NODE", ("Organization", "parent_id"): ("Organization", "node_id"), ("MMDrug", "parent_id"): ("MMDrug", "node_id"), ("CrossReference", "source_id"): "*NODE", ("CrossReference", "target_id"): "*NODE", ("Item", "target_claim_level"): ("ClaimLevel", "level"), ("TargetClaim", "level"): ("ClaimLevel", "level")}
NO_FK: set[tuple[str, str]] = set()   # (table, column) pairs excluded from the by-name FK rule

def foreign_keys(T: dict[str, dict]) -> dict[str, list[dict]]:
    out: dict[str, list[dict]] = {}
    for ten, d in T.items():
        fks = []
        if d["kind"] == "relationship":
            fks.append({"column": "source_id", "references": d["from"], "ref_column": "node_id"})
            fks.append({"column": "target_id", "references": d["to"], "ref_column": "node_id"})
        for c in d["columns"]:
            if (ten, c) in FK_OVERRIDE:
                r = FK_OVERRIDE[(ten, c)]
                fks.append({"column": c, "references": "*NODE" if r == "*NODE" else r[0], "ref_column": "node_id" if r == "*NODE" else r[1]})
            elif c in FK_BY_COLUMN and (ten, c) not in NO_FK and ten != FK_BY_COLUMN[c]:
                ref = FK_BY_COLUMN[c]; pk = T[ref]["pk"][0]
                fks.append({"column": c, "references": ref, "ref_column": pk})
        out[ten] = fks
    return out

# ---------------------------------------------------------------------------------------------------------------------
# 5. Code lists: column -> list name in 00_CodeLists.csv (schema_names.MA_GIA_TRI + CODES below). Values outside the list fail check_physical.
# ---------------------------------------------------------------------------------------------------------------------
from herb_vocab_lists import BO_PHAN as _BP, DANG as _DG, TRANG_THAI_LIST as _TT   # 21/09: danh sach dong cua bo tach ten vi (mot nguon cho vocab_herbs va schema)
HERB_PART = {k: k for k in _BP}; HERB_FORM = {k: k for k in _DG}; HERB_STATE = {k: k for k in _TT}; HERB_PROCESSING: dict[str, str] = {}   # processing: values in use, not enforced
CODES = {   # additional code lists (values as they occur in this release; English meaning)
    "icd_marker": {"dagger": "ICD-10 dagger code (aetiology; printed †)", "asterisk": "ICD-10 asterisk code (manifestation; printed *)"},   # v16 21/09: MMDisease.code_marker
    "symptom_class": {"D": "Đ = symptom of the pattern (as printed in Decision 3080 App. I)", "K": "K = accompanying symptom / condition (as printed)"},
    "acupoint_row_kind": {"group": "heading row of a meridian / vessel / Ashi group (SNOMED group concept, no point code)", "point": "the point itself (international code without side suffix)", "side": "left / right / both-sides row of a point (code + .L / .R / .B)"},
    "laterality": {"L": "left side (.L)", "R": "right side (.R)", "B": "both sides (.B)"},
    "finding_kind": {"tongue": "tongue sign (QD 3080 Appendix II, codes L01.01-L04.02)", "pulse": "pulse sign (QD 3080 Appendix III, codes M01-M18)"},
    "formula_class": {"CP": "cổ phương — classical formula with its own name", "DP": "ĐP = đối pháp lập phương — prescription composed against the treatment method (no fixed ingredients)", "NP": "nghiệm phương — empirical formula (ingredients printed, no name)",
                      "BT": "placeholder row 'Bài thuốc' (sequence 000, no formula assigned to the pattern yet)", "DN": "thuốc dùng ngoài — external preparation", "TN": "thuốc nam — Vietnamese herbal (southern) remedy"},
    "formula_role": {"chua_xet": "not yet classified", "hop_thanh": "ingredient of the formula", "tac_nhan": "agent applied directly (single-substance formula)", "thang": "vehicle the medicine is taken with (lam thang: wine, rice water, warm water, ginger juice) - NDTH usage; not a decoction ingredient (meaning corrected 22/09 after the formula-role sample)",
                     "ket_dinh": "binder / excipient (honey, paste)", "do_dung": "vehicle / solvent (water, wine, vinegar)", "nhien_lieu": "fuel or material of a procedure (moxa, paper)",
                     # v10 (16/09/2026, Hoat Nhan Toat Yeu): quan/than/ta/su = the classical sovereign/minister/assistant/courier roles, stated by the book (mostly veterinary formulas)
                     "quan": "sovereign (quan) - stated by the source", "than": "minister (than) - stated by the source", "ta": "assistant (ta) - stated by the source", "su": "courier / guide (su) - stated by the source"},
    "weight_unit": {"cân": "1 can = 16 lang = 600 g", "lạng": "1 lang = 10 dong can = 37.5 g", "đồng cân": "1 dong can = 3.75 g (old Vietnamese scale; the 1980 HNTY edition rounds to ~4 g)", "đồng": "= dong can, 3.75 g", "đ/c": "= dong can, 3.75 g", "phân": "1 phan = 0.375 g", "ly": "1 ly = 0.0375 g", "g": "gram", "gam": "gram", "kg": "kilogram"},
    "performer": {"thay_thuoc": "practitioner", "benh_nhan": "the patient", "nguoi_khac": "another person (relative, helper)", "nhieu_nguoi": "several people"},
    "recipient": {"benh_nhan": "the patient", "me": "the mother (paediatric formulas)", "suc_vat": "an animal", "moi_truong": "the environment (room, bedding)", "nguoi_khac": "another person"},
    "dose_type": {"lieu_lan": "amount per intake", "lieu_ngay": "amount per day (modern sources: 'ngay uong 12-16 g'; 17/09 20:40)", "so_lan": "number of intakes per day", "chia_lan": "divide into n portions", "thoi_diem": "time of intake (before meals, at night)", "thoi_gian": "duration of the course", "quy_tac": "dose rule stated in words (variable-dependent)"},
    "dose_variable": {"tuoi": "age", "suc": "strength of the patient", "chung": "severity / kind of the condition", "nang_nhe": "mild vs severe"},
    "prohibition_scope": {"phuong": "one formula", "muc": "one indication entry", "vi": "one herb"},
    "prohibition_type": {"nguoi_dung": "who must not use it", "phep_tri": "a treatment method must not be used (e.g. no sweating, no tonifying; v18 30/09/2026)", "an_uong": "diet", "dung_cu": "utensils / vessels", "hanh_vi": "behaviour", "vat_lieu": "material", "dong_tac": "action during preparation"},
    "prohibition_subject": {"thay_thuoc": "practitioner", "benh_nhan": "patient", "nguoi_che": "the person preparing", "nguoi_cuu": "the person applying moxa", "nguoi_khac": "another person"},
    "prohibition_condition": {"co_thai": "pregnancy", "dang_dung_thuoc": "while taking the remedy", "khi_che": "during preparation", "nguoi_gia": "old age", "benh_lau_ngay": "chronic illness", "khac": "other (see condition_verbatim)"},
    "after_use_type": {"boi_duong": "nourishing / convalescent advice after the remedy", "chan_tac_dung": "how to stop the remedy's action when it goes too far"},
    "treatment_scope": {"chuong": "the whole chapter", "quyen": "the whole book", "muc": "one indication entry"},
    "treatment_modality": {"chi_dinh": "indicated method", "cam": "forbidden method"},
    "page_type": {"bai_thuoc": "formula page", "bia_quyen": "book cover / title page", "hinh_ve": "plate (illustration) page"},
    "source_type": {"thu_tich": "classical text", "duoc_lieu": "materia medica reference", "y_an_lam_sang": "clinical case collection", "chuan": "reference standard or external database (code system, ontology, taxonomy, bibliographic or herb database) loaded by script"},
    "dx_group": {"bat_cuong": "eight principles (QD 2552 App. II BC.*)", "nguyen_nhan": "causes of disease (NN.*)", "ve_khi_dinh_huyet": "wei-qi-ying-xue levels (VK.*)", "tang_phu": "zang-fu organs (TP.*)",
                 "phu_ky_hang": "extraordinary fu organs (KH.*)", "kinh_chinh": "twelve regular meridians (CK.*)", "kinh_can": "twelve sinew meridians (KC.*)", "kinh_biet": "twelve divergent meridians (KB.*)",
                 "bi_bo": "twelve cutaneous regions (BB.*)", "ky_kinh_bat_mach": "eight extraordinary vessels (BM.*)", "biet_lac": "fifteen collaterals (BL.*)", "ngu_hanh": "five phases (not coded by the MoH; ids dx:NH.01-05)"},
    "five_phase": {"moc": "wood", "hoa": "fire", "tho": "earth", "kim": "metal", "thuy": "water"},
    "classification_evidence": {"book_meridian_organ": "TMMeridian.organ as stated by Hong Nghia (meridian -> organ)", "book_pattern_organ": "TMPattern.zang_organ as stated by the chapter doctrine",
                                "book_organ_phase": "organ -> phase as stated in the Hong Nghia organ morphology passages", "via_meridian": "herb -> meridian (ENTERS_MERIDIAN) -> organ; inferred, confidence 0.8",
                                "moh_pattern_name": "organ named in the MoH clinical pattern (QD 2552 App. I); not loaded yet", "reviewer": "confirmed by an expert (see AuditLog)"},
    "sino_match_method": {"chinese_name": "SymMap Chinese_name equals the simplified form of the printed Han characters", "latin_genus": "genus of the printed Latin name equals the genus of a SymMap Latin_name (no Han match)", "none": "no SymMap herb found by Han characters or Latin genus", "reviewer": "confirmed by a reviewer"},
    "source_role": {"nguon_trich": "the work the graph is transcribed from", "nhan_chung": "independent witness for TMCorroboration", "ban_in_khac": "another printing of the same work (textual comparison only)", "nguon_chuan": "external standard / database whose codes are copied into MM, TCMHerbConcept or TMHerbStandard nodes (see the node's code_system / source / source_version columns)"},
    "coordinate_system": {"ten_bai": "by formula name", "so_phuong": "by formula number", "so_trang": "by page number", "so_muc": "by entry number", "chu_thich": "by footnote", "o_tren": "'above' (relative pointer)"},
    "herb_part": HERB_PART, "herb_form": HERB_FORM, "herb_state": HERB_STATE, "herb_processing": HERB_PROCESSING,   # 21/09: closed lists of the herb-name splitter (herb_vocab_lists) + values in use
    "symptom_group": {"toan_than": "general", "tieu_hoa": "digestive", "than_kinh_y_thuc": "neurological / consciousness", "ho_hap": "respiratory", "da_ngoai": "skin / external", "tiet_nieu": "urinary",
                      "co_xuong_khop": "musculoskeletal", "huyet": "blood / bleeding", "ngu_quan": "five sense organs", "phu_khoa": "gynaecological", "tuan_hoan": "circulatory", "khac": "other - does not fit the 11 organ-system groups (an empty value = not yet classified)"},
    "theory_kind": {"khai_thuyet": "introduction", "tang_phu": "zang-fu organs", "ngu_hanh": "five phases", "kinh_lac": "meridians", "am_duong": "yin-yang", "khieu": "orifices", "tam_tieu": "triple burner",
                    "benh_co": "pathomechanism", "mach": "pulse", "chan_doan": "diagnosis", "thai_san": "pregnancy and childbirth", "tri_phap": "treatment method", "tang_phu_hinh_trang": "zang-fu morphology", "duong_sinh": "nourishing life: breathing (khi cong), restraint of desire, daoyin (Hoat Nhan Toat Yeu part II)", "khac": "other"},
    "needs_review": {"1": "machine-split or unmatched; reviewer must check", "0": "nothing to review", "tach_tieu_de": "produced by the title-splitting step", "tu_vung": "produced by the symptom-vocabulary heuristic",
                     "bang_vi": "concept created from the 499-entry glossary, unmatched to any formula name", "hnghia": "concept created from a Hong Nghia name pair", "hnghia_goc": "Hong Nghia classical formula, ingredients from the original text",
                     "hnghia_qk": "Hong Nghia meridian-entry herb name, unmatched", "hnghia_mau_thuan": "Hong Nghia name pair contradicts the NDTH vocabulary (review sheet round 2)", "hnghia_gg": "Hong Nghia add/remove variant herb name, unmatched",
                     "hnty": "created from Hoat Nhan Toat Yeu (HNTY) with no earlier node of that name", "hnty_gg": "HNTY modification / variant set, herb name resolved by id collision", "hnty_tham_chieu": "HNTY cross-reference entry (paediatric chapter points to an earlier formula)",
                     "tcdl": "created from an ingredient or concept name of tracuuduoclieu.vn with no earlier node of that name (v11); from v16 (21/09) also a herb concept created from a tracuuduoclieu.vn monograph page whose scientific name matched GBIF at species level (block C of load_graph)", "tcdl_khong_khop": "web page node not linked to any concept (no name / scientific-name match; v11)", "dtl_khong_khop": "Do Tat Loi monograph node (DTL_<stt>) not linked to any concept (no name / scientific-name match; v13 18/09 12:40)",
                     "dtl": "created from Do Tat Loi, Nhung cay thuoc va vi thuoc Viet Nam (2004), table VIII 'by disease group', with no earlier node of that name (v13 18/09); from v16 (21/09) also a herb concept created from a Do Tat Loi monograph entry with a scientific name that matched no earlier concept (block C of load_graph)", "dtl_nhom": "disease-group node of Do Tat Loi table VIII (60 groups); concept link proposed in data/sources/books/dtl/nhom_benh_concept.csv, unreviewed (v13 18/09)",
                     "moh_in": "MoH U-code list (TMConditionStandard): name filled from sibling rows or suspected misprint in the official spreadsheet; expert must confirm (v16 21/09)",
                     "phi_y_te": "non-medical use (fish poison, insecticide, pest or insect repellent) printed in the source: kept as printed on TMSymptom / TMIndication, not a disease, symptom or treatment indication (v19 01/10/2026)",
                     "bo_phan": "Do Tat Loi monograph (DTL_<no>) with a meridian-entry or indication sentence stated for ONE part only (e.g. goat meat, lotus leaf); the part is written in the edge reason; reviewer must check (v19 01/10/2026)"},
    "procedure_action": {"cuu": "moxibustion", "tu_the": "posture", "cay": "prise open", "ngoay": "probe / tickle", "thoi_hoi": "blow", "xoa": "rub", "nan": "set / manipulate", "chich": "prick / lance", "can": "bite", "coi": "undress",
                         "keo": "pull", "goi": "call", "buoc": "bind", "bit": "cover / plug", "ep": "press", "lay": "take out", "rut": "withdraw", "ho": "shout", "hut": "suck"},
    "predicate_id": {"skos:exactMatch": "same concept", "skos:closeMatch": "close but not identical", "skos:narrowMatch": "subject is narrower than object", "skos:broadMatch": "subject is broader than object", "skos:relatedMatch": "related"},
    "mapping_justification": {"semapv:ManualMappingCuration": "curated by hand"},
    "round_visibility": {"round2_only": "shown to annotators in round 2 only"},
    "lookup_method": {"theo_benh": "looked up by condition in the witness source"},
    "evidence_scope_type": {"treatment": "treatment claim", "nosology": "disease-naming claim", "diet": "dietary claim", "prevention": "prevention claim", "contraindication": "contraindication claim"},
    "origin": {"N": "Nam - grown or sourced in Vietnam (thuoc Nam)", "B": "Bac - imported, Chinese materia medica (thuoc Bac)"},
    "gbif_match_type": {"EXACT": "exact name match in the GBIF backbone", "FUZZY": "fuzzy (spelling) match", "GENUS": "genus-level entry ('spp.') matched to the GBIF genus", "HIGHERRANK": "only a higher rank matched - no species key kept", "NONE": "no match (mineral, product, or name not in GBIF)"},
    # v12 20:30 (anh Van): materia-medica layer - code lists for the "Khi vi / Chu dung / Hop dung / Ky dung / Cach che / Nhan xet" structure of a herb monograph and the section structure of any source entry
    "qi_direction": {"thang": "ascending (thang)", "giang": "descending (giang)", "phu": "floating (phu)", "tram": "sinking (tram)", "thang_phu": "ascending and floating", "tram_giang": "sinking and descending"},
    "yin_yang": {"am": "yin remedy (am duoc)", "duong": "yang remedy (duong duoc)", "am_trong_duong": "yin within yang (am trong duong duoc)", "duong_trong_am": "yang within yin (duong trong am duoc)"},
    "herb_interaction": {"so": "fears (so) - the other herb weakens it", "o": "dislikes (o) - the other herb blunts it", "phan": "opposes (phan) - toxic together", "sat": "kills (sat) - neutralises the other herb's toxicity",
                         "giai_doc": "detoxifies (giai doc) the other substance", "ky": "avoid together (ky), stated without a classical category", "hop_dung": "used together with a stated effect (hop dung; effect column)", "tuong_su": "mutual assistance (tuong su)", "tuong_tu": "mutual need (tuong tu)"},
    "indication_role": {"chu_tri": "main indication (chu tri)", "kiem_tri": "secondary indication (kiem tri)", "don_phuong": "single-herb remedy stated in the monograph (don phuong)",
                        "phi_y_te": "non-medical use printed in the monograph (fish poison, insecticide, repellent); the target is a printed use, not a symptom or disease - exclude from treatment analyses (v19 01/10/2026)"},
    "section_kind": {"thanh_phan": "ingredients (Thanh phan)", "bao_che": "preparation of the formula / herb (Bao che, Cach che)", "dang": "dosage form (Dang bao che)", "chi_dinh": "indication (Chi dinh, Chu tri, Chu dung)", "lieu_dung": "dose and administration (Lieu dung, Cach dung)",
                     "cong_dung": "actions (Cong dung)", "gia_giam": "modifications (Gia giam)", "kieng_ky": "contraindications (Kieng ky, Ky dung)", "hop_dung": "combinations (Hop dung)", "khi_vi": "nature, flavour, channels (Khi vi)", "nhan_xet": "author's commentary (Nhan xet, Y ly)",
                     "ung_dung_lam_sang": "modern clinical application (Ung dung lam sang)", "xuat_xu": "origin / source work (Xuat xu)", "ten_goi": "name and naming note (Ten goi)", "phu": "appended entry (Phu)", "khac": "other section"},
    "formula_form": {"thang": "decoction (thang / thuoc sac)", "hoan": "pill (hoan)", "tan": "powder (tan)", "cao": "extract / paste (cao)", "ruou": "medicinal wine (ruou)", "nuoc": "juice / infusion (nuoc)", "vien": "tablet (vien)", "dan": "dan (alchemical pill)",
                     "ngoai_dung": "external use (dap, boi, rua)", "an_uong": "food / diet form (an, chao, canh)", "xong": "steam / fumigation (xong)", "cham_cuu": "acupuncture / moxibustion procedure", "khac": "other"},
    "safety_class": {"an_uong": "diet prohibition (prohibition type an_uong)", "co_thai": "pregnancy prohibition (condition co_thai or a pregnancy cue thai / co thai / chua / co mang in the text)",
                     "tuong_ky": "herb-herb incompatibility (closed cues tuong phan / tuong uy / tuong o / tuong sat / thap bat phan / thap cuu uy)"},   # v20 03/12/2026
    "toxicity_flag": {"1": "printed toxicity text states the herb is toxic (co doc / hoi doc / it doc / rat doc / dai doc / doc ...)", "0": "printed text says khong doc (not toxic)"},   # v20; empty = no printed page or not decidable
    "node_tag": {"thu_y": "veterinary section E of Hoat Nhan Toat Yeu (chapter, its indications and formulas)", "ngoac_vuong": "square-bracket insertion in the printed name or title (gloss added to the text)"},   # v20
    "verdict": {},   # filled from bridge/closed_vocab.json at export (admissibility_verdict)
    # v12 17/09/2026: claim_direction / evidence_level / curation_status / comment_kind live in schema_names.MA_GIA_TRI (shared with the Vietnamese-facing spec)
}
ENUM_BY_COLUMN = {  # ("Table"|"*", column) -> code list name
    ("*", "acquisition"): "acquisition", ("*", "entered_by"): "entered_by", ("*", "speaker_layer"): "speaker_layer", ("*", "textual_layer"): "textual_layer", ("*", "source_label"): "source_label",
    ("*", "evidence"): "evidence", ("*", "vocab_type"): "vocab_type", ("*", "needs_review"): "needs_review", ("MMDisease", "code_marker"): "icd_marker", ("TMHerb", "part_used"): "herb_part", ("TMHerb", "form"): "herb_form", ("TMHerb", "state"): "herb_state", ("TMSymptomStandard", "symptom_class"): "symptom_class", ("TMFormulaStandard", "formula_class"): "formula_class", ("TMAcupointStandard", "row_kind"): "acupoint_row_kind", ("TMAcupointStandard", "laterality"): "laterality", ("TMExamFindingStandard", "finding_kind"): "finding_kind", ("*", "symptom_group"): "symptom_group", ("*", "predicate_id"): "predicate_id",
    ("*", "mapping_justification"): "mapping_justification", ("*", "round_visibility"): "round_visibility", ("*", "lookup_method"): "lookup_method", ("*", "coordinate_system"): "coordinate_system",
    ("COMPOSED_OF", "route"): "route", ("COMPOSED_OF", "role"): "formula_role", ("COMPOSED_OF", "performer"): "performer", ("COMPOSED_OF", "recipient"): "recipient",
    ("TMHerbSinoName", "match_method"): "sino_match_method",
    ("ENTERS_MERIDIAN", "role"): "meridian_role", ("ACTS_ON_MERIDIAN", "role"): "meridian_action", ("TMDose", "type"): "dose_type", ("TMDose", "variable"): "dose_variable",
    ("TMProhibition", "scope"): "prohibition_scope", ("TMProhibition", "type"): "prohibition_type", ("TMProhibition", "subject"): "prohibition_subject", ("TMProhibition", "condition"): "prohibition_condition",
    ("TMProcedureStep", "action"): "procedure_action", ("TMProcedureStep", "performer"): "performer", ("TMAfterUse", "type"): "after_use_type",
    ("TMTreatmentPrinciple", "scope"): "treatment_scope", ("TMTreatmentPrinciple", "modality"): "treatment_modality", ("TMTextSection", "page_type"): "page_type",
    ("Source", "source_type"): "source_type", ("Source", "role"): "source_role", ("TMTheory", "kind"): "theory_kind", ("EvidenceScope", "type"): "evidence_scope_type",
    ("Item", "target_claim_level"): "target_claim_level", ("TargetClaim", "level"): "target_claim_level", ("ClaimLevel", "level"): "target_claim_level",
    ("Assessment", "admissibility_verdict"): "admissibility_verdict", ("Assertion", "verdict"): "admissibility_verdict", ("Assertion", "target_claim_level"): "target_claim_level", ("Assertion", "claim_type"): "evidence_scope_type",
    ("*", "direction"): "claim_direction", ("*", "evidence_level"): "evidence_level", ("*", "curation_status"): "curation_status", ("Comment", "kind"): "comment_kind",   # v12
    ("SourceClaim", "evidence_basis"): "evidence_basis", ("Source", "access"): "source_access",   # v12 07:10
    ("*", "trust_rating"): "trust_rating",   # v12 11:40: 1-5 rubric written out (CIViC SOP)
    ("AdmissibilityVerdict", "verdict"): "admissibility_verdict", ("*", "therapy_interaction_type"): "therapy_interaction_type", ("Assertion", "regulatory_status"): "regulatory_status", ("VARIANT_OF", "change_kind"): "variant_change_kind",   # v12 15:00 column audit (contract §18)
    ("Organization", "kind"): "organization_kind", ("MEMBER_OF", "role"): "membership_role",   # v12 07:28
    ("TMGroup", "kind"): "group_kind", ("SourceSuggestion", "source_type"): "suggested_source_type", ("Actor", "expertise"): "expertise",   # v12 10:00
    ("TMHerbStandard", "origin"): "origin", ("TMHerbStandard", "gbif_match_type"): "gbif_match_type",
    ("TMDiagnosticCategory", "group"): "dx_group", ("TMDiagnosticCategory", "five_phase"): "five_phase", ("CLASSIFIED_AS", "evidence"): "classification_evidence",
    ("*", "record_status"): "record_status", ("AuditLog", "action"): "audit_action", ("Actor", "kind"): "actor_kind",
    ("TMProhibition", "safety_class"): "safety_class", ("TMHerb", "toxicity_flag"): "toxicity_flag", ("*", "tags"): "node_tag",   # v20 03/12
    ("TMHerb", "qi_direction"): "qi_direction", ("TMHerb", "yin_yang"): "yin_yang", ("TMFormula", "form_code"): "formula_form", ("INTERACTS_WITH", "interaction"): "herb_interaction", ("INDICATED_FOR", "role"): "indication_role", ("SourceSection", "section"): "section_kind",   # v12 20:30
}
MULTI_VALUED = {("TMProhibition", "safety_class"), ("TMFormula", "tags"), ("TMHerb", "tags"), ("TMIndication", "tags"), ("TMCondition", "tags"),   # v20 03/12
                ("COMPOSED_OF", "route"), ("TMHerb", "part_used"), ("TMHerb", "state"), ("TMHerb", "processing"), ("TMDiagnosticCategory", "icd11_block"), ("TMHerbStandard", "origin"), ("TMHerbStandard", "aliases"), ("MMSymptom", "aliases"), ("MMDisease", "aliases"), ("TMHerbStandard", "scientific_name"), ("TMHerbStandard", "family"), ("COMPOSED_OF", "recipient"), ("TMProhibition", "subject"), ("TMProhibition", "condition"), ("SourceClaim", "evidence_scope"), ("TMTheory", "entities"), ("TMHerb", "state"), ("SupportPackage", "pharm_pmids"), ("Assertion", "assessment_ids"), ("Assertion", "source_claim_ids"), ("TMGroup", "sources"), ("TMFormula", "description_sources"), ("TMHerbConcept", "description_sources"), ("TMConditionConcept", "description_sources"), ("TMSymptomConcept", "description_sources"), ("MMDisease", "aliases"), ("MMSymptom", "aliases"), ("MMDrug", "aliases"), ("MMClinicalTrial", "conditions"), ("MMClinicalTrial", "interventions"), ("MMClinicalTrial", "intervention_types"), ("MMClinicalTrial", "countries")}   # ';' or ' | ' separated

def code_lists() -> dict[str, dict[str, str]]:
    L = {k: dict(v) for k, v in MA_GIA_TRI.items() if k != "*_stated"}
    L.update({k: dict(v) for k, v in CODES.items() if v})
    tvd = json.load((G / "bridge/closed_vocab.json").open(encoding="utf-8-sig"))
    L["admissibility_verdict"] = dict(tvd["ext_admissibility_verdict"])
    L["target_claim_level"] = {k: v.split(":", 1)[0] for k, v in tvd["target_claim_level"].items()}
    for axis in ("src", "pop", "out", "type"):
        L[f"evidence_scope.{axis}"] = dict(tvd["ext_evidence_scope"].get(axis, {}))
    L["transfer_conditions.condition"] = {c: tvd["ext_transfer_conditions"]["cau_hoi"].get(c, "") for c in tvd["ext_transfer_conditions"]["conditions"]}
    L["transfer_conditions.state"] = {s: "" for s in tvd["ext_transfer_conditions"]["states"]}
    return L

def enum_of(table: str, c: str) -> str | None:
    return ENUM_BY_COLUMN.get((table, c)) or ENUM_BY_COLUMN.get(("*", c))

# ---------------------------------------------------------------------------------------------------------------------
# 6. CURIE prefixes used in identifiers (Correspondence.subject_id / object_id / predicate_id / author_id, SourceClaim, EvidenceScope, Item ...)
# ---------------------------------------------------------------------------------------------------------------------
PREFIXES = [
    ("mkg", IRI_BASE, "MedicineKG identifier base (medicinebridge.org); every node_id without a prefix is mkg:<node_id>"),
    ("ndth", IRI_BASE + "ndth/", "TM node of the Nam Duoc Than Hieu / Hong Nghia graph (Correspondence.subject_id = ndth:<node_id>)"),
    ("ndthclaim", IRI_BASE + "ndth/claim/", "SourceClaim id"),
    ("tc", IRI_BASE + "bridge/target-claim/", "TargetClaim id"),
    ("scope", IRI_BASE + "bridge/scope/", "EvidenceScope id (the four axes joined with '|')"),
    ("support", IRI_BASE + "bridge/support/", "SupportPackage id"),
    ("level", IRI_BASE + "bridge/level/", "ClaimLevel id"),
    ("seal", IRI_BASE + "governance/seal/", "SealedArtefact id"),
    ("actor", IRI_BASE + "actor/", "Actor id: who creates / updates / reviews rows (actor:assistant, actor:tav, actor:designer, actor:app; experts as actor:<code>); replaces annotator: of v8"),
    ("log", IRI_BASE + "audit/", "AuditLog id (log:000001)"),
    ("group", IRI_BASE + "group/", "TMGroup id (group:<slug>); v12 10:00"),
    ("sugg", IRI_BASE + "governance/source-suggestion/", "SourceSuggestion id (sugg:000001); v12 10:00"),
    ("release", IRI_BASE + "release/", "Release id = the git tag of the package (release:v12-20260917_0815); v12 08:30"),
    ("nct", "https://clinicaltrials.gov/study/", "MMClinicalTrial id = ClinicalTrials.gov registry number (nct:NCT04054284); v12 08:15"),
    ("atc", "https://www.whocc.no/atc_ddd_index/?code=", "MMDrug id = WHO ATC code at any of the five levels (atc:A10BA02); v12 08:00, loaded from ChEMBL atc_class"),
    ("acu", "https://medicinebridge.org/id/acupoint/", "TMAcupuncturePoint id = WHO standard point code (acu:LU7, acu:GV20); v12 10:55"),
    ("org", IRI_BASE + "organization/", "Organization id (org:uit, org:medicinekg ...; v12 07:28)"),
    ("dtl", IRI_BASE + "dtl/", "classes of Do Tat Loi's own lookup tables: dtl:class:<I-XVIII>[.<A-F>] = TMUseTopic from table IX (v13 18/09 11:15)"),
    ("dtlhan", IRI_BASE + "dtl/han/", "TMHerbSinoName id = row of Do Tat Loi table VII (dtlhan:001[.<SymMap Pinyin>] when matched), v13 18/09 10:05"),
    ("moh", IRI_BASE + "moh/", "TMHerbStandard id = common code of MoH Decision 3080/QD-BYT 2025 Appendix V (moh:6581400); TMConditionStandard id = U code of the MoH TM disease list (moh:U53.231); TMPatternStandard id = pattern code of Decision 2552/2025 App. I (moh:U62.392.5.01), v13 18/09"),
    ("dx", IRI_BASE + "moh/dx/", "TMDiagnosticCategory id = group code of MoH Decision 2552/QD-BYT 2025 Appendix II (dx:TP.01 = Can / liver); dx:NH.01-05 = five phases (not coded by the MoH)"),
    ("gbif", "https://www.gbif.org/species/", "GBIF backbone taxon key (species; genus for 'spp.' entries)"),
    ("icd10", "http://id.who.int/icd/release/10/2019/", "ICD-10 code (Vietnamese edition of the MoH follows the WHO 2019 codes)"),
    ("icd11", "http://id.who.int/icd/release/11/2025-01/mms/", "ICD-11 MMS code"),
    ("hp", "http://purl.obolibrary.org/obo/HP_", "Human Phenotype Ontology term"),
    ("symmap", "http://www.symmap.org/herb/", "SymMap v2 TCM herb (pinyin id of table SMHB)"),
    ("pmid", "https://pubmed.ncbi.nlm.nih.gov/", "PubMed id"),
    ("skos", "http://www.w3.org/2004/02/skos/core#", "SKOS mapping predicates"),
    ("semapv", "https://w3id.org/semapv/vocab/", "Semantic mapping vocabulary (SSSOM justification)"),
    ("sssom", "https://w3id.org/sssom/", "SSSOM (sssom:NoTermFound)"),
    ("orcid", "https://orcid.org/", "ORCID (reserved for author_id when an ORCID is known)"),
]

# ---------------------------------------------------------------------------------------------------------------------
# 7. Column meanings (English). Key = column, or "Table.column" for a table-specific meaning.
# ---------------------------------------------------------------------------------------------------------------------
MEANING = {
    # v12 20:30 materia-medica layer
    "TMHerb.qi_direction": "direction of the herb's qi as stated by a monograph (ascending / descending / floating / sinking; code list qi_direction); empty for glossary-only entries",
    "TMHerb.yin_yang": "yin / yang classification of the remedy as stated by a monograph (code list yin_yang)",
    "TMFormula.form_code": "dosage form as a code (code list formula_form); `form` keeps the wording of the source; empty until classified",
    "INTERACTS_WITH.interaction": "kind of herb-herb relation stated by the source (code list herb_interaction): so / o / phan / sat / giai_doc / ky = the classical incompatibilities, hop_dung = a pair used together for a stated effect",
    "INTERACTS_WITH.effect": "for hop_dung: the effect or indication the source gives for the pair, as printed", "INTERACTS_WITH.reason": "the source's explanation, if any",
    "LISTED_IN_INDEX_GROUP.reason": "monograph page of the herb in the book and the table of contents name when it differs (Do Tat Loi table VIII row)",
    "LISTED_IN_INDEX_GROUP.role": "always empty: the table states membership only",
    "LISTED_IN_BOOK_CHAPTER.reason": "fixed text 'tac gia xep vi vao chuong' plus the scientific-name note of the monograph; the target is a book chapter node BENH_DTL_CH_<no>, not a disease",
    "LISTED_IN_BOOK_CHAPTER.role": "always empty",
    "TMIndication.advice": "title clauses opening with khong nen / cho (advice, not a symptom); no HAS_SYMPTOM edge is made for them (v20 03/12/2026)",
    "TMHerb.toxicity_flag": "1 / 0 from the printed toxicity text (column toxicity) when the herb has a printed page (glossary_page); empty for web pages or undecidable wording",
    "tags": "';'-separated tags (code list node_tag): thu_y = veterinary, ngoac_vuong = bracketed gloss in the printed name",
    "TMProhibition.safety_class": "';'-separated safety classes (code list safety_class) derived by closed rules from type, condition and the verbatim text",
    "TMToxicHerbProcessingStep.agent": "agent named in the step (wine, vinegar, ginger juice ...) as parsed in the page record",
    "INDICATED_FOR.role": "chu_tri = main indication, kiem_tri = secondary, don_phuong = the monograph states a single-herb remedy for it (code list indication_role)",
    "SourceSection.subject_id": "the entry the passage belongs to: any TM node (TMFormula, TMHerb, TMCondition, ...)", "SourceSection.section": "kind of section (code list section_kind)",
    "SourceSection.section_title": "section heading exactly as printed or as on the site (e.g. 'Khi vi', 'Dang bao che', 'Ung dung lam sang')", "SourceSection.verbatim": "the passage verbatim (or a gist when the licence forbids verbatim; then speaker_layer says so)",
    "TMHerb.gbif_key": "GBIF backbone usageKey (gbif:<id>) of the page's scientific name - web page nodes only (v11 20:20; load_web_gbif.py)", "TMHerb.gbif_scientific_name": "scientific name as accepted by GBIF", "TMHerb.gbif_match_type": "EXACT / FUZZY / GENUS / NONE",
    "TMUseTopic.name": "use topic of tracuuduoclieu.vn (modern use / disease group, e.g. 'Benh tieu duong', 'Loi tieu thong mat') or, from v13, a functional class of a book's own herb table (Do Tat Loi table IX: 'Thuoc giai bieu', sub-class 'Phat tan phong han'; the source column says which)", "slug": "URL slug on the site", "url": "URL of the topic page / web page", "TMUseTopic.description": "topic description as shown on the site (short)", "n_herbs": "number of herb pages tagged with this topic",
    "TAGGED_WITH.evidence": "site_tag = the web site itself tags the herb page with the topic (v11); author_table = the book's own lookup table files the herb under the class (v13)",
    "node_id": "primary key of the node; unique across the whole graph; ASCII code that encodes the coordinates of the item in the work (e.g. CHUNG_TIEU_KHAT_QV_M03_P12 = book V, chapter Tieu khat, entry 3, formula 12)",
    "code_vn": "internal Vietnamese code of the label / relationship type (schema_names.py) - for tracing back to the loader",
    "name": "display name, with diacritics, as printed", "full_name": "full name / verbatim heading (for a formula: its name, or a generated name from the indication + number)",
    "source_id": "node_id of the start node", "target_id": "node_id of the end node",
    "edition_id": "Source.edition_id of the edition the row was transcribed from (NDTH_TT501 = Tue Tinh toan tap 2007)",
    "book": "book (quyen) code within the edition: I-X = the ten books of Nam Duoc Than Hieu (IX = paediatrics), BT = its 499-entry materia medica glossary, HN = Hong Nghia Giac Tu Y Thu; references TMText",
    "chapter": "chapter (disease) name as printed", "entry_no": "entry (muc) number within the chapter", "order_no": "position of the formula within the entry (counted across pages) / order of the symptom clause",
    "page": "printed page number of the 2007 edition (read from the page image)", "acquisition": "how the row was obtained: may_sinh (loader, from a page record) / trich_tay (hand transcription) / suy_dien (stated rule)",
    "source_label": "the text's own label of the formula: kinh_tri / truyen_tri / kinh_nghiem / khong_ghi", "speaker_layer": "who speaks: the author (via the 2007 translation), the 2007 editor, or later hands",
    "verification_id": "Verification.verification_id of the practitioner review that confirmed the row (empty until a review is loaded)",
    "created_by": "Actor who created the row (actor:assistant = the AI assistant working under the student's direction; loaders run by it)", "created_date": "when the row was created - ISO 8601; rows back-filled from page records carry the date the page record was written (date precision), rows written by the app carry date-time with +07:00",
    "updated_by": "Actor of the last change - a review by an expert counts as a change (= created_by while unchanged)", "updated_date": "time of the last change / review (= created_date while unchanged); the kind of change (update / review / deprecate) is in AuditLog", "record_status": "active / deprecated (rows are never deleted; code list record_status)",
    "Actor.kind": "kind of actor (code list actor_kind)", "display_name": "name shown in the app / papers (experts pseudonymous)", "Actor.group": "group of the actor (tm / biomed / designer / demo)", "active_from": "ISO date the actor started",
    "log_id": "primary key of the log entry (log:000001)", "table_name": "table the change belongs to", "row_id": "primary key of the changed row (composite keys joined with '|'); * = whole batch", "AuditLog.action": "insert / update / review / deprecate (code list audit_action)", "AuditLog.field": "column changed (update only)", "old_value": "value before the change", "new_value": "value after the change", "AuditLog.actor_id": "Actor who made the change", "at": "when (ISO 8601 date-time +07:00)", "via": "how: script name @ git commit, app, or review sheet file", "AuditLog.note": "free note (row count for a batch); for action = deprecate it starts with a deprecation_reason code (duplicate / invalid / merged / superseded / other) followed by the explanation and, for duplicate / merged, the surviving row id (CIViC: deprecation reason + comment; v12 15:00)",
    "Submission.actor_id": "Actor who submitted", "Review.actor_id": "Actor who reviewed the submission",
    # v12 17/09/2026 - CIViC-shaped curation (main §1.27)
    "direction": "does the source claim support the correspondence / target claim: supports / does_not_support (code list claim_direction; CIViC Evidence Direction)",
    "evidence_level": "strength of the evidence behind the claim, A-E (code list evidence_level; CIViC Evidence Level, E = classical text)",
    "SourceClaim.edition_id": "the source the claim is taken from (Source.edition_id) - CIViC: every Evidence Item has exactly one Source", "SourceClaim.speaker_layer": "who speaks in the source: the author, an editor, later hands, the web site (code list speaker_layer) - the counterpart of CIViC Variant Origin", "SourceClaim.curation_status": "submitted / accepted / rejected / withdrawn (code list curation_status): pilot claims are accepted by the designer; claims proposed through the app start as submitted",
    "evidence_basis": "kind of source or study behind the claim (code list evidence_basis) - separate from the ordinal level and from the trust rating", "trust_rating": "editor's rating of this specific claim, 1 (poor) - 5 (strong) with a written rubric for classical sources (code list trust_rating; CIViC Evidence Rating / SOP); empty until rated",
    "Release.version": "schema version of the package (v8 ... v12; the two first packages carry the date only)", "stamp": "YYYYMMDD_HHMM of the package file", "released_on": "date the package was built", "git_tag": "git tag of the repository state", "git_commit": "short commit id", "package": "zip file name", "size_mb": "zip size in MB", "files": "files in the zip", "tables": "CSV tables in csv/", "rows": "total rows of the tables (00_* excluded)", "neo4j_nodes": "nodes in the shipped dump", "neo4j_rels": "relationships in the shipped dump", "schema_spec": "schema specification shipped in docs/", "data_licence": "licence of the facts in the tables", "code_licence": "licence of the generating code", "distribution": "how the package reached its readers (GitHub Release link / zip sent privately)", "highlights": "what changed, one line",
    "nct_id": "ClinicalTrials.gov registry number", "MMClinicalTrial.status": "overall status as registered (COMPLETED, RECRUITING, ...)", "phase": "trial phase(s) as registered (NA for non-drug studies)", "study_type": "INTERVENTIONAL / OBSERVATIONAL", "conditions": "conditions as registered, ';' separated", "interventions": "intervention names as registered, ';' separated", "intervention_types": "intervention types (DRUG, DIETARY_SUPPLEMENT, ...), ';' separated", "start_date": "start date as registered (yyyy-mm or yyyy-mm-dd)", "completion_date": "completion date as registered", "enrollment": "enrolment count", "sponsor": "lead sponsor", "countries": "countries of the sites, ';' separated", "MMClinicalTrial.url": "https://clinicaltrials.gov/study/<nct_id>", "MMClinicalTrial.note": "the query (concept, terms, condition) that returned the study",
    "TESTED_IN.evidence": "how the concept was linked to the trial (code list evidence: ct_query)", "TESTED_IN.basis": "the query string", "TESTED_IN.confidence": "0.4 = machine query match, unreviewed",
    "MMDrug.parent_id": "parent ATC code (MMDrug.node_id): level 5 substance -> level 4 chemical subgroup -> level 3 pharmacological subgroup -> level 2 therapeutic subgroup -> level 1 anatomical main group", "MMDrug.note": "ATC level 1-5 and, for level 5, the WHO name as distributed by ChEMBL",
    "TMGroup.name": "name of the curator-defined group (CIViC Variant Group), e.g. 'vi ha duong huyet theo duoc ly', 'bai thuoc tieu khat co dien'", "TMGroup.kind": "what the members are: herb_concept / formula / condition / pattern / mixed", "TMGroup.summary": "curator-written rationale for grouping and its clinical relevance (CIViC Variant Group summary)", "TMGroup.sources": "sources supporting the summary (edition_id or pmid), ';' separated",
    "SourceSuggestion.source_type": "kind of source suggested for loading (code list source_type: thu_tich / duoc_lieu / y_an_lam_sang / chuan) or pubmed / web", "external_id": "PubMed id, ISBN, DOI, URL or registry id of the suggested source", "citation": "short citation as the curator wrote it", "SourceSuggestion.rationale": "why the source matters for MedicineKG (required, CIViC: the comment describing relevance)", "subject_hint": "pre-curated subject (concept / formula / condition id) the source is about", "condition_hint": "pre-curated condition (TM or ICD id)", "SourceSuggestion.curation_status": "submitted / accepted (= curated: loaded as a Source) / rejected / withdrawn",
    "expertise": "area of expertise of the actor (code list expertise)", "Actor.url": "profile or institutional page of the actor",
    "description": "curator-written synthesis of the evidence about the concept (CIViC Molecular Profile Description); empty until curated through the app",
    # v12 15:00: column audit against docs.civicdb.org (contract §18)
    "description_sources": "sources cited for the description (Source.edition_id or pmid), ';' separated; required when description is not empty (CIViC: sources of a Molecular Profile / Gene description)",
    "decided_by": "editor (Actor.node_id) who accepted or rejected the row (CIViC: accepted by / rejected by)", "decided_at": "ISO 8601 time of the decision", "decision_note": "the editor's note; required on rejection (CIViC: a comment is required to reject)",
    "therapy_interaction_type": "how the formulas / herbs named by the claim or assertion relate when there are two or more (code list therapy_interaction_type: combination / sequential / substitutes; CIViC shared field); empty for one therapy",
    "regulatory_status": "whether the subject herb / formula stands in a national list at the time of signing (code list regulatory_status; CIViC: FDA regulatory approval / companion test); derived from STANDARDISED_AS and written by the editor",
    "change_kind": "what the variant changes against the base formula (code list variant_change_kind: add / remove / replace / dose / form / other = gia giam of the tradition); empty = not yet classified",
    "aliases": "alternative names, ';' separated (CIViC: aliases of Disease / Therapy; MMDisease: ICD inclusion terms, MMDrug: other names)",
    "pmc_id": "PubMed Central id when the article is in PMC (PMC1234567)", "open_access": "1 if the full text is open access (PMC or publisher), 0 if not, empty if unknown", "Source.doi": "DOI of the edition when it has one (books and standards seldom do)",
    "bio": "short biography of the actor, ideally the qualifications for curating (CIViC user profile)", "Actor.country": "ISO 3166-1 alpha-2 country of residence / work",
    "coi_statement": "conflict-of-interest statement of an editor, as written; empty = not declared (an editor without one may not sign an assertion, contract §3)", "coi_date": "ISO date the statement was made or renewed",
    "Organization.name": "official name of the organization (English or as used internationally)", "Organization.kind": "kind of organization (code list organization_kind)", "Organization.parent_id": "parent organization (Organization.node_id), e.g. a faculty within a university", "country": "ISO 3166-1 alpha-2 country code", "Organization.url": "official web site",
    "MEMBER_OF.role": "role of the actor in the organization (code list membership_role)", "from_date": "ISO date the membership started", "to_date": "ISO date it ended (empty = current)",
    "change_set": "id shared by the Revision rows proposed together (rev-set:<n>); an editor decides the set as a whole",
    "Source.language": "language of the source as used (ISO 639-1: vi, en, zh, la)", "Source.access": "what may be redistributed from this source (code list source_access)", "Source.url": "official URL of the source or its landing page (empty for printed books)", "Source.accessed_date": "ISO date the online source was read / downloaded",
    "curation_status": "submitted / accepted / rejected / withdrawn (code list curation_status): app-written rows and revisions are data only once accepted by an editor",
    "Assertion.verdict": "agreed admissibility verdict for the correspondence (code list admissibility_verdict)", "assessment_ids": "Assessment.node_id rows the assertion draws on, ';' separated (= DRAWS_ON)", "Assertion.round": "annotation round closed by the assertion",
    "Assertion.target_claim_level": "level of the target claims the assertion covers (T1 / T2 / T3; empty = every level of the correspondence)", "claim_type": "kind of claim the assertion concludes on (code list evidence_scope_type) - CIViC Assertion Type", "summary": "one-sentence statement of the conclusion, for reports (CIViC Assertion Summary)", "guideline_ref": "national guideline / standard / decision (and version) that covers the conclusion, e.g. MOH_QD2552_PLII_2025; empty when none (CIViC: NCCN guideline, FDA approval)", "source_claim_ids": "every SourceClaim considered, ';' separated, agreeing or not (= SUPPORTED_BY)", "approving_org_id": "Organization whose panel approved the conclusion (CIViC: expert panel approval)", "SUPPORTED_BY.agrees": "1 = the claim supports the conclusion, 0 = it disagrees and is discussed in the rationale",
    "editor_id": "Actor (kind editor) who signed the assertion", "decided_at": "when the editor decided (ISO 8601 +07:00)", "Assertion.rationale": "editor's summary of why (free text)",
    "Revision.table_name": "table of the row the revision proposes to change", "Revision.row_id": "primary key of that row (composite keys joined with '|')", "Revision.field": "column proposed to change", "Revision.old_value": "current value", "Revision.new_value": "proposed value",
    "Revision.rationale": "the curator's reason for the change - required (CIViC: every suggested revision carries a comment with its rationale); one text per change set, repeated on each row of the set",
    "proposed_by": "Actor (curator) who proposed", "proposed_at": "when proposed (ISO 8601 +07:00)", "decided_by": "Actor (editor) who accepted / rejected", "decision_note": "editor's note on the decision",
    "Comment.table_name": "table of the commented row", "Comment.row_id": "primary key of the commented row", "Comment.kind": "comment / flag / resolve (code list comment_kind)", "Comment.text": "the comment", "Comment.actor_id": "who wrote it", "Comment.at": "when (ISO 8601 +07:00)", "resolved_by": "editor who resolved the flag", "resolved_at": "when resolved",
    "needs_review": "non-empty = produced by a heuristic step that a human must check (code list needs_review)", "other_clauses": "clauses of the heading that are not symptoms (numbers, instructions, prognosis)",
    "standard_name": "normalised name according to the vocabulary (symptom / herb stem / adult-book chapter name)", "scientific_name": "Latin binomial (reserved, not filled in this release)", "plant_family": "botanical family (reserved, not filled)",
    "TMHerb.part_used_text": "part used as printed in a monograph or web page (Đỗ Tất Lợi, tracuuduoclieu.vn): free text with drying / processing and Latin names; part_used holds the coded parts scanned from it (v16 21/09)",
    "part_used": "plant / animal part used (leaf, root, bark, ...) parsed from the name", "form": "preparation form parsed from the name (juice, powder, wine, ...)", "processing": "processing stated in the name (roasted, charred, ground, ...)", "state": "state stated in the name (fresh, dry, raw, old, young, ...; ';' separated)",
    "glossary_no": "entry number in the book's 499-entry glossary (pp. 17-49) when the name matches", "vocab_type": "kind of TMHerb node (code list vocab_type): formula ingredient, vehicle, glossary entry, later addition, Hong Nghia name pair",
    "textual_layer": "textual layer the row belongs to (1717 print, 1723 addition, 499-entry glossary, later additions)", "nature": "nature (tinh) of the herb per the glossary: cold / hot / warm / cool / neutral ...", "flavour": "flavour (vi) per the glossary: pungent / sweet / bitter / sour / salty / astringent ...",
    "qi": "qi (khi) when the glossary states it separately from nature", "toxicity": "toxicity as stated (non-toxic / slightly toxic / toxic ...; empty = not stated)", "actions": "actions and indications, verbatim from the glossary entry", "glossary_processing": "processing / restrictions stated in the glossary entry", "glossary_page": "printed page of the glossary entry", "dose_g_min": "daily dose of a monograph (Do Tat Loi, tracuuduoclieu.vn), lower bound in grams: first oral dry amount in a weight unit of the Lieu dung sentence, converted with parse_dose.GAM (+ chi = 3.75 g); empty = no weight amount (v21 09/12/2026)", "dose_g_max": "upper bound of dose_g_min in grams (same as dose_g_min for a single amount)", "dose_review": "why the dose needs checking (; separated): fresh_weight, external_use, child_dose, per_dose_not_per_day, several_parts, several_amounts, ambiguous_unit_<u>; empty = clean",
    "printed_title": "verbatim heading (indication entry) / chapter title with its note (condition) / symptom clause of the pattern",
    "population": "population named in the heading (children, women, post-partum, ...)", "promised_outcome": "promised result in the heading ('take this and it is cured')", "condition_id": "TMCondition.node_id of the chapter (condition) the row belongs to",
    "cause": "cause per the chapter doctrine (hand-transcribed)", "prognosis": "prognosis per the chapter doctrine", "doctrine_page": "printed page of the doctrine passage", "zang_organ": "zang organ of the pattern (lung, stomach, kidney)", "mechanism": "pathomechanism of the pattern per the book",
    "symptom_group": "coarse symptom group (code list symptom_group)", "kind": "kind of doctrinal proposition (code list theory_kind)", "entities": "entity pairs machine-extracted from the proposition (e.g. 'heart=fire'), ' | ' separated",
    "organ": "zang / fu organ of the meridian", "pathway": "course of the meridian (Nom verse, merged)", "agitation_signs": "'agitated' (thi dong) signs of the meridian", "generated_signs": "'generated' (so sinh) diseases of the meridian", "dietary_advice": "dietary restrictions (Giap At jing)",
    "route": "route of administration (code list route)", "role": "role of the herb in the formula (code list formula_role)", "ENTERS_MERIDIAN.role": "how the entering is stated: dan_kinh = meridian guide (Hong Nghia), vao = enters the meridian (code list meridian_role)", "ACTS_ON_MERIDIAN.role": "action of the herb on the meridian: tonify / drain / warm / cool (code list meridian_action; v18) - NOT a meridian-entering (quy kinh) claim",
    "role_stated": "1 = the page record states the role; 0 = loader default", "performer": "who performs (code list performer)", "recipient": "on whom (code list recipient; ';' separated)", "agents_stated": "1 = the record states performer and recipient; 0 = default",
    "quantity": "quantity of the herb in the formula, verbatim", "quantity_min": "smallest number parsed from quantity", "quantity_max": "largest number parsed", "quantity_unit": "unit (dong can, lang, bat, ...)", "quantity_shared": "1 = one quantity stated for all ingredients together", "quantity_g_min": "quantity_min converted to grams when quantity_unit is a weight unit (code list weight_unit; 1 dong can = 3.75 g, fixed 16 Sep 2026); empty otherwise", "quantity_g_max": "quantity_max in grams (same rule)", "num_g_min": "num_min in grams when unit is a weight unit (code list weight_unit)", "num_g_max": "num_max in grams (same rule)",
    "reason": "reason given (contradiction, cross-reference, substitution, meridian direction)", "condition": "VARIANT_OF: condition for the modification stated by the book ('if the body aches ...'); Prohibition: when the prohibition applies (code list prohibition_condition); ProcedureStep: condition for the step",
    "basis": "basis of the edge: prohibition row id (CONTRADICTS) / rule, glossary entry or Hong Nghia pair (NORMALISED_TO) / footnote or verse (SUBSTITUTE_FOR)", "evidence": "who says the two names are one (code list evidence)",
    "coordinate_system": "how the pointer addresses its target (code list coordinate_system)", "resolved": "1 = the pointer could be resolved in this printing",
    # detail tables
    "id": "primary key of the row (deterministic: <formula>_DOSE01, AU_<book>_<page>_01, CORR_<condition>_<herb>_<edition>_01, ...)", "formula_id": "TMFormula.node_id the row belongs to", "indication_id": "TMIndication.node_id", "herb_id": "TMHerb.node_id",
    "scope": "scope of the row (code list prohibition_scope / treatment_scope)", "type": "kind of row (code list dose_type / prohibition_type / after_use_type)", "subject": "who must observe the prohibition (code list prohibition_subject; ';' separated)", "subject_stated": "1 = stated in the record; 0 = default",
    "condition_stated": "1 = the record states the condition", "condition_verbatim": "the condition, verbatim", "duration": "duration of the prohibition (khong_ghi = not stated)", "open_list": "1 = belongs to the chapter's open prohibition list (not tied to one formula)",
    "description": "short description", "verbatim": "short verbatim quotation for checking against the page", "value": "dose statement, verbatim", "num_min": "smallest number parsed", "num_max": "largest number parsed", "unit": "unit", "variable": "variable of a dose rule (code list dose_variable)", "rule": "dose rule restated by hand",
    "step_no": "step order", "action": "action of the step (code list procedure_action)", "location": "body location / location within the witness source", "moxa_cones": "number of moxa cones", "performer_stated": "1 = the record names the performer", "detail": "detail of the step",
    "no": "footnote number on the page", "pdf_page": "page index in the PDF scan", "printed_page": "printed page number", "annotated_term": "the term the footnote annotates", "footnote_missing": "1 = footnote marker present but no footnote text on the page", "gist": "short summary of the 2007 editors' footnote written by the assistant (the footnote itself is not redistributed)",
    "condition_code": "TMCondition.node_id attested", "herb_code": "TMHerb.node_id attested for that condition in the witness source", "lookup_method": "how the witness source was searched", "note": "free note",
    "reviewer": "practitioner who verified", "date": "ISO date", "conclusion": "verification conclusion", "title": "title of the edition", "author": "author", "translation": "translation / translator", "publisher": "publisher", "year": "year printed", "isbn": "ISBN",
    "source_type": "kind of source (code list source_type)", "via_machine_translation": "1 = consulted through machine translation", "printing": "printing", "printing_history": "printing history and notes on the edition", "Source.role": "role of the edition in this dataset (code list source_role)",
    "book_title": "title of the book as printed", "chapter_count": "number of chapters (counted from TMIndication nodes)", "page_count": "number of pages", "page_type": "kind of page (code list page_type)", "condition_name": "chapter (condition) name as printed on the page / in the row", "entry_count": "number of entries on the page",
    "method_name": "name of the treatment method (sweating, purging, harmonising ...)", "entry_no_ref": "entry number the principle refers to, if any", "modality": "indicated or forbidden (code list treatment_modality)", "generates_edge": "1 = this row produced an edge in the graph",
    "caption": "plate caption", "readable": "1 = the plate is legible", "intended_target": "intended target of an unresolved pointer", "has_edge": "1 = a REFERS_TO edge exists for this pointer", "source_page": "printed page of the pointing side", "target_page": "printed page of the pointed side",
    # MM
    "code_system": "code system the node comes from (ICD-10 VN, ICD-11 MMS, HPO, ...)", "code": "code within that system", "source_version": "version / release of the source", "accessed_date": "ISO date the source was fetched", "MMDisease.note": "parent code(s) and hierarchy notes", "MMSymptom.note": "is_a parents, up to 6 synonyms, shortened definition",
    "pmid": "PubMed id", "journal": "journal", "authors": "authors", "doi": "DOI", "pub_type": "PubMed publication types (';' separated)", "abstract": "abstract", "source": "source database", "used_for": "Correspondence id the paper was retrieved for",
    "latin_name": "pharmacopoeial Latin name of the TCM herb",
    # Bridge
    "subject_id": "CURIE of the TM subject (ndth:<node_id>); resolved node in SUBJECT", "subject_label": "label of the subject", "predicate_id": "SKOS mapping predicate (code list predicate_id)", "object_id": "CURIE of the object (symmap: / icd10: / sssom:NoTermFound); resolved node in OBJECT", "object_label": "label of the object",
    "mapping_justification": "SSSOM justification", "confidence": "0.9 / 0.6 / 0.4 by the three-level identity rule (spec §5.3 constraint 2); empty when no term found", "author_id": "Annotator.node_id of the person who asserted / assessed", "mapping_date": "ISO date of the correspondence", "comment": "free comment (confidence reason first)",
    "graph_ref": "CURIE of the TM node the claim is read from, with page and file pointer", "text": "text of the claim / rationale", "evidence_scope": "evidence scope of the SOURCE claim, four axes src|pop|out|type (';' separated when several); nodes in EvidenceScope via HAS_SCOPE",
    "item_id": "Item.node_id", "mapping_id": "Correspondence.node_id", "level": "target-claim level T1 / T2 / T3 (ClaimLevel)", "source_claim_id": "SourceClaim.node_id", "target_claim_id": "TargetClaim.node_id", "target_claim_level": "denormalised copy of TargetClaim.level",
    "src": "evidence-source axis", "pop": "population axis", "out": "outcome axis", "EvidenceScope.type": "claim-type axis (code list evidence_scope_type)",
    "relation_type": "transfer condition: relation type", "context": "transfer condition: context", "direction": "transfer condition: direction", "purpose": "transfer condition: purpose", "counter_correspondence": "transfer condition: counter-correspondence considered",
    "verdict": "admissibility verdict (code list admissibility_verdict)", "round": "annotation round (0 = fixtures, 1, 2)", "review_date": "ISO date of the assessment", "scope_override": "evidence scope as corrected by the assessor, only when it differs from SourceClaim.evidence_scope",
    "transfer_conditions": "the six transfer conditions with their states (closed vocabulary)", "admissibility_verdict": "verdict (code list admissibility_verdict)", "verdict_rationale": "rationale in the assessor's words", "minutes": "minutes spent", "guideline_question": "question the assessor raised for the guideline",
    "rule_suggested": "verdict suggested by the rule from the transfer conditions", "deviates_from_rule": "1 = the assessor's verdict differs from rule_suggested",
    "correspondence_id": "Correspondence.node_id the package supports", "dtl_page": "page in Do Tat Loi's materia medica", "dtl_level": "how well Do Tat Loi's entry matches (full / partial / not found / wrong part)", "dtl_text": "summary of that entry", "classical_corroboration": "other classical sources that attest the (condition, herb) pair",
    "symmap_row": "matching SymMap row", "pharm_summary_vi": "pharmacology summary in Vietnamese", "pharm_pmids": "PubMed ids cited (';' separated)", "hongnghia_evidence": "what Hong Nghia says about the herb", "prepared_date": "ISO date the package was prepared", "prepared_by": "who prepared it", "round_visibility": "when annotators may see it",
    "group": "group", "meaning": "meaning of the level", "affiliation": "affiliation", "orcid": "ORCID", "status": "status", "decision": "decision",
    "artefact": "what was sealed", "sha256": "SHA-256 of the sealed file", "sealed_at": "ISO date sealed", "opened_at": "ISO date opened (empty = still sealed)",
    "country": "country of the TM system", "period": "period the practitioner lived", "who_code": "WHO standard acupuncture point code (two-letter meridian + number: LU1 ... CV24; Standard Acupuncture Nomenclature 1993)", "sequence": "number of the point along its meridian (1..n) in the WHO order", "name_zh": "name in Chinese characters as tabulated (traditional)", "pinyin": "Hanyu pinyin of the Chinese name", "name_en": "English gloss of the point name (Wikipedia table)", "meridian_id": "TMMeridian.node_id", "system_id": "TMSystem.node_id", "contributor_id": "Contributor.node_id", "submission_id": "Submission.node_id", "reviewer_id": "Contributor.node_id of the reviewer",
    "TMConditionStandard.name": "TM disease name (bệnh danh YHCT) of the MoH U-code list; whitespace and initial capital normalised, the printed form kept in note as as_printed=... when it differs (v16)", "TMConditionStandard.aliases": "other TM names printed for the same ICD-10 code (exact code, sub-codes not merged) in the list (';' separated)", "TMConditionStandard.needs_review": "0 = as printed; moh_in = name filled from sibling rows or suspected misprint of the official spreadsheet, expert must confirm (code list needs_review)",
    "u_code": "MoH U code of the row (U + ICD-10 chapter + sequence + name variant, e.g. U53.231)", "u_group": "U code without the name-variant digit (U53.23) = one three-character ICD-10 code together with its four-character sub-codes (sub-codes since v14)", "chapter_code": "U chapter (U50..U67) = ICD-10 chapter I..XIX", "chapter_name": "chapter title as printed",
    "icd10_code": "ICD-10 code the U code is bound to", "icd10_name": "modern-medicine disease name printed next to the TM name", "in_qd2552_pl1": "1 = this U code also appears in Decision 2552/QD-BYT 2025 Appendix I (clinical patterns by TM disease name, batch 1)",
    "sino_vietnamese_name": "Sino-Vietnamese herb name as printed in Do Tat Loi table VII (upper case in the book)", "han_traditional": "Han characters as printed (traditional)", "han_simplified": "simplified form (zhconv, one-off) used to match SymMap", "TMHerbSinoName.latin_name": "pharmacopoeial Latin / scientific name printed next to the Han name",
    "see_also": "the entry the book points to instead of giving characters ('xem ...')", "symmap_herb_id": "SymMap v2 SMHB herb (symmap:<Pinyin_name>) matched to this name; external id kept as text, not a foreign key", "symmap_pinyin": "SymMap Pinyin_name", "symmap_chinese_name": "SymMap Chinese_name (simplified)",
    "symmap_latin_name": "SymMap Latin_name (first 80 characters)", "match_method": "how the SymMap herb was found (code list sino_match_method)", "TMHerbSinoName.concept_id": "TMHerbConcept the printed name resolves to (via the TMHerb node of the same name and NORMALISED_TO), if any",
    "TMPatternStandard.name": "clinical pattern (thể lâm sàng) of Decision 2552/QD-BYT 2025 Appendix I; Unicode NFC, only the first letter capitalised (the printed form kept in note as as_printed=... when it differs, v16)", "TMPatternStandard.icd10_code": "ICD-10 code printed next to the disease name in Decision 2552 (may differ from the current binding in TMConditionStandard after Decision 1978; noted)", "TMPatternStandard.parent_id": "the pattern this row is a sub-pattern of (nested codes such as U60.471.01.01 under U60.471.01; empty for top-level patterns)", "condition_standard_id": "the TMConditionStandard (U code) the pattern belongs to", "condition_name": "TM disease name printed for the pattern's U code",
    "TMSymptomStandard.name": "symptom as listed under a clinical pattern in Decision 3080/QD-BYT 2025 Appendix I (whitespace collapsed, initial capital; printed form in note as_printed); the row 'Triệu chứng khác' closes every pattern",
    "TMAcupointStandard.name": "Vietnamese point name as printed in Decision 2552/QD-BYT 2025 Appendix III (side rows carry the suffix '(bên trái)' / '(bên phải)' / '(hai bên)'; group rows 'Các huyệt kinh …')", "row_kind": "group / point / side (code list acupoint_row_kind)", "laterality": "side suffix of a side row (code list laterality); empty for point and group rows", "base_id": "the point row a side row belongs to", "group_id": "the meridian / vessel / Ashi heading row the point is listed under",
    "point_code": "international code as printed (WHO code LU1; extra points EX-B2, sub-points EX-B2.S3, auricular AP1; side rows add .L/.R/.B)", "snomed_id": "SNOMED CT concept id printed as reference", "name_intl": "international (pinyin) name as printed", "meridian_name": "meridian / vessel name as printed (Vietnamese)", "meridian_name_en": "meridian / vessel name as printed (English)", "acupoint_id": "WHO 1993 point of the dataset (TMAcupuncturePoint) with the same international code; empty for the 86 extra / auricular / sub-points not in the WHO list",
    "TMExamFindingStandard.name": "tongue or pulse sign as printed in Decision 3080/QD-BYT 2025 Appendix II / III; equivalent signs printed with '/' are kept in name and split into aliases", "finding_kind": "tongue / pulse (code list finding_kind)", "finding_code": "professional code as printed (L01.01 tongue; M01 pulse)", "group_code": "tongue group code (L01 shape, L02 colour, L03 coating, L04 other) — empty for pulse", "group_name": "tongue group name as printed",
    "TMTreatmentMethodStandard.name": "treatment method (pháp điều trị) as printed in Decision 3080/QD-BYT 2025 Appendix IV", "method_code": "professional code as printed (P001-P077)",
    "TMTechniqueStandard.name": "TM technique name as printed in Decision 2552/QD-BYT 2025 Appendix IV (trailing * removed, see note)", "technique_code": "technique code as printed (chapter.sequence, e.g. 8.29; BS_ = supplementary)", "chapter_code": "chapter of Circular 23/2024/TT-BYT (03 paediatrics, 08 traditional medicine)", "chapter_name": "chapter name as printed", "circular_sequence": "sequence number of the technique in Circular 23/2024/TT-BYT",
    "HAS_INGREDIENT.name_printed": "ingredient name as printed under the MoH formula (Decision 3080 Appendix VI)", "HAS_INGREDIENT.sequence": "position of the ingredient in the printed list", "HAS_INGREDIENT.evidence": "moh_name = printed name equals the MoH herb name (0.9) or an alias (0.8), or equals it without diacritics (0.6); root_name = printed name = part / state word + MoH name (Rễ cỏ xước, Sinh hoàng kỳ; 0.7)", "HAS_INGREDIENT.basis": "which name matched", "HAS_INGREDIENT.confidence": "0.9 / 0.8 / 0.7 / 0.6 as under evidence",
    "method_standard_id": "the MoH treatment method (Decision 3080 Appendix IV, TMTreatmentMethodStandard) whose name or printed equivalent equals method_name; empty when the book's method is not in the list",
    "TMFormulaStandard.name": "formula name as printed under a clinical pattern in Decision 3080/QD-BYT 2025 Appendix VI (classical name for CP rows; the class label 'Nghiệm phương', 'Đối pháp lập phương', 'Thuốc dùng ngoài', 'Thuốc nam' or the placeholder 'Bài thuốc' otherwise)",
    "formula_code": "formula code as printed = pattern code + class letters + three-digit sequence (U62.392.5.01.CP001)", "formula_class": "letters of the formula code (code list formula_class)", "ingredients_printed": "ingredient names printed under the formula, in printed order, ';'-separated, verbatim (not linked to TMHerb)", "n_ingredients": "number of printed ingredient rows", "old_code": "formula code before batch 2 renumbering (column 'Mã bài thuốc' cũ), if printed",
    "symptom_code": "symptom code as printed = pattern code + '.Đ' or '.K' + two-digit sequence (U62.392.5.01.Đ01)", "symptom_class": "letter of the symptom code (code list symptom_class)", "pattern_standard_id": "the clinical pattern the symptom is listed under (TMPatternStandard)", "pattern_name": "pattern name as printed",
    "pattern_code": "pattern code as printed = U code of the disease name + '.' + two-digit sequence (U62.392.5.01), one more '.NN' level for sub-patterns", "shared_code": "7-digit common code (mã dùng chung) printed next to the pattern (6500001)", "TMPatternStandard.sequence": "order of the pattern under its parent (its disease name, or its parent pattern for nested codes) = last segment of pattern_code (1..)",
    "TMConditionStandard.shared_code": "7-digit common code (mã dùng chung) printed on the disease-name row of Decision 2552/QD-BYT 2025 Appendix I (6500000); empty when the U code is not in that appendix (v16)", "guideline_name": "disease name per the MoH TM diagnosis and treatment guidelines as printed in Decision 2552 Appendix I column 2, e.g. 'Đau cột sống thắt lưng (Yêu thống)' (v16)",
    "TMHerbStandard.name": "standard name of the medicinal material as printed in the MoH list (first of the '/'-separated names)", "aliases": "other names printed in the same MoH entry (';' separated)",
    "moh_code": "MoH common code (7 digits, Decision 3080/QD-BYT 2025 Appendix V)", "material_code": "MoH medicinal-material code (05V.302, V.350)", "origin": "N = thuoc Nam (Vietnamese), B = thuoc Bac (Chinese); both when listed under both (code list origin, ';' separated)",
    "latin_material": "pharmacopoeial Latin name of the material (part + species), as printed", "TMHerbStandard.scientific_name": "scientific name(s) of the source plant / animal / mineral as printed (';' separated; typographical errors of the source kept)", "TMHerbStandard.family": "family as printed (or from GBIF when missing)",
    "gbif_key": "GBIF backbone taxon key of the first species (gbif:<usageKey>); empty for minerals, products and unmatched names", "gbif_scientific_name": "accepted / matched name returned by GBIF", "gbif_match_type": "kind of GBIF match (code list gbif_match_type)", "gbif_confidence": "GBIF match confidence 0-100",
    "origin_work": "the classical work the formula is attributed to, as the source states it (e.g. 'Tam dac than phuong'); empty for formulas transcribed from the two Tue Tinh works, whose work is the edition_id of their edges; added 16/09/2026 for web / database sources (SymMap, TCMID and TCMBank all carry a 'source book' for formulas)",
    "TMFormula.form": "preparation form of the formula as stated (decoction 'thang', pill 'hoan', powder 'tan', paste 'cao', wine ...); empty when the source does not state it",
    "TMDiagnosticCategory.name": "Vietnamese term as printed in QD 2552 App. II (or the five-phase name)", "TMDiagnosticCategory.name_en": "English gloss (WHO IST on TCM 2022 / ICD-11 TM1 wording)",
    "TMDiagnosticCategory.group": "which list the term belongs to (code list dx_group)", "TMDiagnosticCategory.moh_code": "MoH group code as printed (TP.01, BC.05 ...; empty for the five phases)",
    "shared_code": "MoH 7-digit shared code ('ma dung chung') as printed", "TMDiagnosticCategory.five_phase": "phase of a zang / fu organ per Hong Nghia (code list five_phase); the phase rows carry their own value",
    "season": "season the organ 'flourishes in' per Hong Nghia (organ rows only)", "icd11_block": "ICD-11 MMS chapter 26 (TM1) block id(s) of the matching organ system, ';' separated (e.g. Liver system disorders + Liver system patterns)",
    "TMDiagnosticCategory.note": "free note (source page, remark)",
    "CLASSIFIED_AS.evidence": "how the row was classified (code list classification_evidence)", "CLASSIFIED_AS.basis": "the statement or path the classification rests on", "CLASSIFIED_AS.confidence": "1.0 stated in the book; 0.8 inferred through the meridian",
    "MMDisease.code_marker": "dagger / asterisk when the ICD-10 VN list prints the code with † or * (v16: the marker used to be part of code and node_id, e.g. A18.0†); empty otherwise", "MMDisease.name": "name as in the source; ICD-10 VN: Unicode NFC, line breaks and repeated spaces collapsed, one misprint corrected with as_printed in note (v16)", "MMDisease.aliases": "other labels for the same code (v16: the pilot mapping label when it differs from the official ICD-10 VN name)", "MMSymptom.aliases": "HPO synonyms of the term (up to 6, ';' separated; v16: moved here from note)",
    "parent_id": "parent node in the same code system (ICD-10 VN tree: kcb.vn parent; ICD-11: innermost grouping block or chapter); empty for chapters",
    "STANDARDISED_AS.evidence": "how the concept was linked to the standard entry (code list evidence: moh_name = name or alias equals the concept or a variant name; reviewer = confirmed)", "STANDARDISED_AS.basis": "which name matched", "STANDARDISED_AS.confidence": "0.95 = international code equals the WHO code (acupoints); 0.9 = standard name equals the concept name; 0.6 = equals a variant name only",
    "ASSERTED_IN.page": "printed page where the claim is stated", "Verification.role": "role of the reviewer (TM practitioner, biomedical, ...)", "Submission.scope": "scope of the submission",
    "TMPlate.location": "position of the plate on the page", "TMAfterUse.full_name": "substance or measure named", "TMDiagnosis.full_name": "name of the diagnostic sign or method", "TMPrevention.full_name": "name of the preventive measure",
    "TMProhibition.full_name": "herb or item named in the prohibition, as printed", "TMCondition.doctrine_page": "printed page(s) of the chapter doctrine passage (may be a range)", "SourceClaim.page": "printed page(s) of the claim (may be a range)",
    "TMHerb.state": "state stated in the name (fresh, dry, raw, old, young, ...; ';' separated)", "TransferConditions.evidence_scope": "transfer condition: evidence scope", "HAS_SUPPORT.round_visibility": "round in which the support package is shown", "COUNTER.note": "why the two correspondences counter each other", "CITES.note": "what the citation supports",
}

NEO4J_TYPE = {"INTEGER": "int", "BOOLEAN": "int", "REAL": "float"}   # neo4j-admin header suffixes; TEXT / DATE stay string (BOOLEAN kept as 0|1 int, as in the CSV)

def neo4j_header(table: str, en_cols: list[str]) -> list[str]:
    """Column names for neo4j-admin import: `page:int`, `quantity_min:float` ... per the declared type (16/09/2026)."""
    return [c + (":" + NEO4J_TYPE[col_type(table, c)] if col_type(table, c) in NEO4J_TYPE else "") for c in en_cols]

def cypher_value(table: str, c: str, var: str = "r") -> str:
    """LOAD CSV expression for column c read from row `var` (typed header name, converted)."""
    h = neo4j_header(table, [c])[0]; ref = f"{var}.`{h}`" if ":" in h else f"{var}.{c}"
    t = col_type(table, c)
    return f"toInteger({ref})" if t in ("INTEGER", "BOOLEAN") else f"toFloat({ref})" if t == "REAL" else ref

def meaning(table: str, c: str) -> str:
    return MEANING.get(f"{table}.{c}") or MEANING.get(c) or ""

# ---------------------------------------------------------------------------------------------------------------------
# 8. Assemble
# ---------------------------------------------------------------------------------------------------------------------
def schema() -> dict:
    T = all_tables(); FK = foreign_keys(T); L = code_lists()
    for ten, d in T.items():
        cols = []
        for c in d["columns"]:
            nn = c in d["pk"] or c in ("created_by", "created_date", "updated_by", "updated_date", "record_status") or (ten == "AuditLog" and c in ("table_name", "row_id", "action", "actor_id", "at")) or (d["kind"] in ("relationship", "detail") and c in ("edition_id", "page") and ten not in ("Source", "TMText", "TMTextSection", "Verification", "TMCorroboration", "CrossReference", "TMEditorialFootnote")) or (ten, c) in NOT_NULL_EXTRA
            e = enum_of(ten, c)
            if e and e not in L: raise SystemExit(f"code list '{e}' for {ten}.{c} not defined")
            cols.append({"name": c, "type": col_type(ten, c), "not_null": bool(nn), "code_list": e, "multi_valued": (ten, c) in MULTI_VALUED, "meaning": meaning(ten, c)})
        d["column_defs"] = cols; d["foreign_keys"] = FK[ten]
        # every declared FK target must be a table; polymorphic lists allowed
        for fk in FK[ten]:
            refs = fk["references"] if isinstance(fk["references"], list) else [fk["references"]]
            for r in refs:
                if r != "*NODE" and r not in T: raise SystemExit(f"{ten}.{fk['column']} references unknown table {r}")
    return {"schema_version": SCHEMA_VERSION, "iri_base": IRI_BASE, "prefixes": [{"prefix": p, "iri": i, "note": n} for p, i, n in PREFIXES],
            "conventions": {"encoding": "UTF-8 with BOM (csv/), no BOM (neo4j/)", "boolean": "INTEGER 0|1", "date": "ISO 8601 yyyy-mm-dd as TEXT", "datetime": "ISO 8601 yyyy-mm-ddThh:mm:ss+07:00 as TEXT (date-only allowed for back-filled rows)", "provenance": "every table except AuditLog carries created_by/created_date/updated_by/updated_date/record_status; *_by columns reference Actor; a review is an update (updated_by = the expert) with an AuditLog row of action review; every change by an expert or the app is a row of AuditLog; rows are deprecated, never deleted", "empty_string": "means NULL / not stated",
                            "list_separator": "';' (and ' | ' for TMTheory.entities)", "node_id_scope": "node_id is unique across ALL node tables (one graph); relationship rows are keyed by (source_id, target_id[, role])",
                            "edge_grade": "evidence grade A/B is NOT stored: A = the (condition, herb) pair of a COMPOSED_OF edge is attested in TMCorroboration by another edition, else B (spec §14.6)"},
            "tables": T, "code_lists": L}

# ---------------------------------------------------------------------------------------------------------------------
# 9. Writers
# ---------------------------------------------------------------------------------------------------------------------
SQL_TYPE = {"TEXT": "TEXT", "INTEGER": "INTEGER", "REAL": "REAL", "BOOLEAN": "INTEGER", "DATE": "TEXT", "DATETIME": "TEXT"}

def q(s: str) -> str: return '"' + s + '"'

def write_sql(S: dict, path: Path) -> None:
    out = [f"-- MedicineKG physical schema {S['schema_version']} - generated by schema_physical.py; SQLite dialect (PostgreSQL-compatible except PRAGMA).",
           "-- Load: create all tables, insert every CSV (any order, foreign keys deferred or off), fill _Node (node_id, label) from the node tables, then run PRAGMA foreign_key_check (must be empty). _Node is the registry every relationship table points to.",
           "PRAGMA foreign_keys = ON;", "",
           'CREATE TABLE "_Node" ("node_id" TEXT PRIMARY KEY, "label" TEXT NOT NULL);', ""]
    T = S["tables"]
    order = [t for t, d in T.items() if d["kind"] == "node"] + [t for t, d in T.items() if d["kind"] in ("detail", "log")] + [t for t, d in T.items() if d["kind"] == "relationship"]
    for ten in order:
        d = T[ten]; lines = []
        for c in d["column_defs"]:
            l = f"  {q(c['name'])} {SQL_TYPE[c['type']]}" + (" NOT NULL" if c["not_null"] else "")
            if c["type"] == "BOOLEAN": l += f" CHECK ({q(c['name'])} IN (0, 1) OR {q(c['name'])} IS NULL)"
            lines.append(l)
        lines.append("  PRIMARY KEY (" + ", ".join(q(k) for k in d["pk"]) + ")")
        for fk in d["foreign_keys"]:
            ref = fk["references"]
            if isinstance(ref, list) or ref == "*NODE":
                lines.append(f"  FOREIGN KEY ({q(fk['column'])}) REFERENCES \"_Node\" (\"node_id\")")   # polymorphic: label set checked by check_physical.py
            else:
                lines.append(f"  FOREIGN KEY ({q(fk['column'])}) REFERENCES {q(ref)} ({q(fk['ref_column'])})")
        if ten == "ClaimLevel": lines.append('  UNIQUE ("level")')
        dr = f"  -- {d['domain']} {d['kind']}" + (f": {' | '.join(d['from'])} -> {' | '.join(d['to'])}" if d["kind"] == "relationship" else "") + (f"; {d['status']}" if d.get("status") else "")
        out.append(f"CREATE TABLE {q(ten)} (\n" + ",\n".join(lines) + "\n);" + "\n" + dr + "\n")
    out.append("-- Code lists: see 00_CodeLists.csv / medicinekg_schema.json (code_lists); enforced by check_physical.py, not by the DDL.")
    path.write_text("\n".join(out) + "\n", encoding="utf-8")

def write_cypher(S: dict, path: Path) -> None:
    T = S["tables"]
    out = [f"// MedicineKG Neo4j constraints - {S['schema_version']}. Common label MKG on every node; one specific label per node table.",
           "CREATE CONSTRAINT mkg_node_id_unique IF NOT EXISTS FOR (n:MKG) REQUIRE n.node_id IS UNIQUE;"]
    for ten, d in T.items():
        if d["kind"] == "node": out.append(f"CREATE CONSTRAINT {ten.lower()}_node_id IF NOT EXISTS FOR (n:{ten}) REQUIRE n.node_id IS UNIQUE;")
    out.append("// Relationship types and their allowed end labels (checked by check_physical.py; Neo4j has no relationship-endpoint constraint):")
    for ten, d in T.items():
        if d["kind"] == "relationship": out.append(f"// (:{'|'.join(d['from'])})-[:{ten}]->(:{'|'.join(d['to'])})")
    out.append("// Detail tables (TMProhibition, TMDose, TMProcedureStep, ...) are shipped as CSV (neo4j/detail/) and not loaded as nodes in this release; keys: id / formula_id / condition_id.")
    path.write_text("\n".join(out) + "\n", encoding="utf-8")

def write_dictionary(S: dict, path: Path, counts: dict[str, int] | None = None) -> None:
    T = S["tables"]; L = S["code_lists"]
    md = [f"# MedicineKG data dictionary (English) - {S['schema_version']}", "",
          f"Generated by `schema_physical.py`. One CSV = one table; {len(T)} tables in five domains (TM, MM, Bridge, Governance, Shared). IRI base `{S['iri_base']}` (prefixes below). "
          "Types: TEXT / INTEGER / REAL / BOOLEAN (0|1) / DATE (ISO). Empty cell = not stated. Rows: count in this release.", "",
          "## Tables", "", "| Table | Domain | Kind | Primary key | From -> To | Rows | Note |", "|---|---|---|---|---|---:|---|"]
    for ten, d in T.items():
        dr = f"{' / '.join(d['from'])} -> {' / '.join(d['to'])}" if d["kind"] == "relationship" else ""
        md.append(f"| `{ten}` | {d['domain']} | {d['kind']} | {', '.join(d['pk'])} | {dr} | {counts.get(ten, '') if counts else ''} | {d.get('status', '')} |")
    md += ["", "## Prefixes", "", "| Prefix | IRI | Used for |", "|---|---|---|"] + [f"| `{p['prefix']}` | `{p['iri']}` | {p['note']} |" for p in S["prefixes"]]
    md += ["", "## Columns", ""]
    for ten, d in T.items():
        md += [f"### `{ten}` ({d['domain']} {d['kind']}; PK {', '.join(d['pk'])})", "", "| Column | Type | Null | FK | Code list | Meaning |", "|---|---|---|---|---|---|"]
        fk = {f["column"]: f for f in d["foreign_keys"]}
        for c in d["column_defs"]:
            f = fk.get(c["name"]); ref = ""
            if f: ref = ("any node" if f["references"] == "*NODE" else " / ".join(f["references"]) if isinstance(f["references"], list) else f"{f['references']}.{f['ref_column']}")
            md.append(f"| `{c['name']}` | {c['type']} | {'no' if c['not_null'] else 'yes'} | {ref} | {c['code_list'] or ''}{' (multi)' if c['multi_valued'] else ''} | {c['meaning']} |")
        md.append("")
    md += ["## Code lists", ""]
    for name, codes in L.items():
        md += [f"### `{name}`", "", "| Code | Meaning |", "|---|---|"] + [f"| `{k}` | {v} |" for k, v in codes.items()] + [""]
    path.write_text("\n".join(md) + "\n", encoding="utf-8")

def write_csvs(S: dict, folder: Path, counts: dict[str, int] | None = None) -> None:
    T = S["tables"]
    with (folder / "00_Tables.csv").open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f, lineterminator="\n"); w.writerow(["table", "domain", "kind", "code_vn", "primary_key", "from_labels", "to_labels", "rows", "status", "file"])
        for ten, d in T.items():
            w.writerow([ten, d["domain"], d["kind"], d["code_vn"], "|".join(d["pk"]), "|".join(d.get("from", [])), "|".join(d.get("to", [])), counts.get(ten, "") if counts else "", d.get("status", ""), f"{ten}.csv"])
    with (folder / "00_Columns.csv").open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f, lineterminator="\n"); w.writerow(["table", "position", "column", "type", "not_null", "primary_key", "references", "ref_column", "code_list", "multi_valued", "meaning_en"])
        for ten, d in T.items():
            fk = {x["column"]: x for x in d["foreign_keys"]}
            for i, c in enumerate(d["column_defs"], 1):
                x = fk.get(c["name"]); ref = ("" if not x else "|".join(x["references"]) if isinstance(x["references"], list) else x["references"])
                w.writerow([ten, i, c["name"], c["type"], int(c["not_null"]), int(c["name"] in d["pk"]), ref, x["ref_column"] if x else "", c["code_list"] or "", int(c["multi_valued"]), c["meaning"]])
    # 21/09/2026: 00_CodeLists.csv = MOI danh sach ma cua luoc do (schema_names.MA_GIA_TRI + CODES), khoa = ten danh sach (00_Columns.code_list); truoc day export_tables chi ghi MA_GIA_TRI
    with (folder / "00_CodeLists.csv").open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f, lineterminator=chr(10)); w.writerow(["column_en", "code", "meaning_en"])
        for name, codes in S["code_lists"].items():
            for k, v in codes.items(): w.writerow([name, k, v])
    with (folder / "00_Prefixes.csv").open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f, lineterminator="\n"); w.writerow(["prefix", "iri", "note"])
        for p in S["prefixes"]: w.writerow([p["prefix"], p["iri"], p["note"]])

def row_counts() -> dict[str, int]:
    B = G / "data/tables"; out = {}
    for ten in all_tables():
        p = B / f"{ten}.csv"
        if p.exists():
            with p.open(encoding="utf-8-sig", newline="") as f: out[ten] = sum(1 for _ in csv.DictReader(f))
    return out

if __name__ == "__main__":
    S = schema(); D = G / "docs/schema"; D.mkdir(parents=True, exist_ok=True)
    n = row_counts()
    (D / "medicinekg_schema.json").write_text(json.dumps(S, ensure_ascii=False, indent=1), encoding="utf-8")
    write_sql(S, D / "medicinekg_schema.sql"); write_cypher(S, D / "medicinekg_neo4j_constraints.cypher"); write_dictionary(S, D / "medicinekg_data_dictionary_en.md", n)
    if (G / "data/tables").exists(): write_csvs(S, G / "data/tables", n)
    T = S["tables"]; nc = sum(len(d["columns"]) for d in T.values()); nfk = sum(len(d["foreign_keys"]) for d in T.values())
    thieu = [(t, c["name"]) for t, d in T.items() for c in d["column_defs"] if not c["meaning"]]
    print(f"{len(T)} tables · {nc} columns · {nfk} foreign keys · {len(S['code_lists'])} code lists · {len(S['prefixes'])} prefixes -> {D}" + (f"\nCOLUMNS WITHOUT MEANING: {thieu}" if thieu else ""))
