"""TEN LUOC DO (tieng Anh) cho tung ma tieng Viet trong do thi - nguon duy nhat cua phep anh xa CSV -> Neo4j.

Luoc do (thieuanhvan_medicinekg_schema_spec_vi_v3, bang 3.1 / 3.2) dat ten lop va quan he bang TIENG ANH; do thi
data/graph dung ma tieng Viet khong dau (entity_type, predicate). Ten bang / nhan Neo4j / ten tep CSV theo bang
= ten tieng Anh o day. Hai script xuat (export_tables.py, export_neo4j.py) deu import tu day va DUNG LAI (assert)
neu gap ma chua co trong bang - do la bao dam "mapping dung": khong ma nao roi ra ngoai, moi ma chi co mot ten.
Ma tieng Viet duoc giu lai trong cot / thuoc tinh `ma_vn` de truy nguoc.
"""
from __future__ import annotations

# entity_type -> nhan Neo4j (lop trong luoc do, bang 3.1)
NHAN = {
    "PHUONG": "TMFormula",
    "VI_THUOC": "TMHerb",
    "CHUNG": "TMIndication",
    "PHEP_CHUA": "TMProcedure",
    "CHU_THICH_BIEN_TAP": "TMEditorialNote",
    "BENH": "TMCondition",
    "THE": "TMPattern",
    "TRIEU_CHUNG": "TMSymptom",
    "KHAI_NIEM_TC": "TMSymptomConcept",
    "KHAI_NIEM_VI": "TMHerbConcept",
    "KHAI_NIEM_BENH": "TMConditionConcept",
    "LY_LUAN": "TMTheory",          # v4 pha C 15/09/2026: menh de y luan Hong Nghia (khai thuyet, tang phu, mach, benh co, tri phap...)
    "KINH_LAC": "TMMeridian",       # v4 pha C: 12 kinh mach (duong di, thi dong, so sinh, kieng an)
}
# predicate -> kieu quan he Neo4j (bang 3.2)
QUAN_HE = {
    "GOM": "COMPOSED_OF",
    "DIEU_TRI_BANG": "TREATED_BY",
    "BIEN_THE_CUA": "VARIANT_OF",
    "BAC": "CONTRADICTS",
    "THAM_CHIEU": "REFERS_TO",
    "CHU_THICH_CHO": "ANNOTATES",
    "THEO_PHEP": "FOLLOWS_METHOD",
    "THUOC_BENH": "PART_OF_CHAPTER",
    "THE_CUA": "PATTERN_OF",
    "CHUAN_HOA": "NORMALISED_TO",
    "CO_TRIEU_CHUNG": "HAS_SYMPTOM",
    "THAY_THE": "SUBSTITUTE_FOR",   # v4 15/09/2026: vi Nam dung thay vi Bac (Hong Nghia)
    "QUY_KINH": "ENTERS_MERIDIAN",  # v4 pha C: vi thuoc -> kinh mach (quy kinh), vai_tro = dan_kinh | vao, ly_do = huong (di len / di xuong); v18 30/09/2026: bo/ta/on/luong tach sang TAC_DONG_KINH
    "TAC_DONG_KINH": "ACTS_ON_MERIDIAN",  # v18 30/09/2026 (L3, actor:tav chap nhan phuong an A): Hong Nghia bo/ta/on/luong kinh = tac dong len kinh, KHONG phai quy kinh; cung cot voi QUY_KINH
    # v12 17/09/2026 20:30 (anh Van: lop DUOC LUAN tung vi - Khi vi / Chu dung / Hop dung / Ky dung / Cach che / Nhan xet; header-only cho toi khi co nguon ngoai HTLO):
    "TUONG_TAC": "INTERACTS_WITH",  # vi -> vi: so / o / phan / sat / giai_doc / ky / hop_dung (that tinh hoa hop + cap vi co hieu qua), tuong_tac + hieu_qua + ly_do
    "CHU_TRI": "INDICATED_FOR",     # vi -> trieu chung / benh nhu in (Chu dung cua duoc luan); vai_tro = chu_tri | kiem_tri | don_phuong; TMSymptom chuan hoa qua CHUAN_HOA
    "XEP_CHUONG_SACH": "LISTED_IN_BOOK_CHAPTER",   # v20 03/12/2026 (P24 R1 item 4): muc Do Tat Loi DTL_<stt> -> chuong sach BENH_DTL_CH_* (cau truc, truoc day CHU_TRI)
    "XEP_NHOM_BANG": "LISTED_IN_INDEX_GROUP",   # v20 03/12/2026 (P24 §0W.5 item 4): Do Tat Loi bang VIII - tac gia XEP vi vao mot nhom cua bang tra in (khong phai chu tri); truoc day nam trong CHU_TRI
}
# bang chi tiet data/graph/<ten>.csv -> ten bang tieng Anh (se la nhan neu reify; trung ten goi OSF)
BANG_CHI_TIET = {
    "prohibitions": "TMProhibition",
    "doses": "TMDose",
    "procedure_steps": "TMProcedureStep",
    "editorial_footnotes": "TMEditorialFootnote",
    "corroboration": "TMCorroboration",
    "ten_han_dtl": "TMHerbSinoName",   # v13 18/09/2026 10:05 (anh Van: "nap 213 cap SymMap vao bang rieng, chua dung bridge"): bang VII ten Han cua Do Tat Loi + khop SymMap
    "verification": "Verification",
    "sources": "Source",
    "volumes": "TMText",
    "pages": "TMTextSection",
    "diagnosis": "TMDiagnosis",
    "prevention": "TMPrevention",
    "after_use": "TMAfterUse",
    "treatment_principles": "TMTreatmentPrinciple",
    "plates": "TMPlate",
    "cross_references": "CrossReference",
    "source_sections": "SourceSection",
    "toxic_processing_steps": "TMToxicHerbProcessingStep",   # v20 03/12/2026 (P24 §0W.5 item 5): buoc bao che (ban ghi trang NDTH) cua vi doc   # v12 20:30: tung MUC nguyen van cua mot muc tu (bai thuoc / vi / benh) trong nguon: Thanh phan, Dang bao che, Chi dinh, Lieu dung, Gia giam, Khi vi, Chu dung, Hop dung, Ky dung, Cach che, Nhan xet...
}

# LOP MM (schema_spec v3 §4) va BRIDGE (§5): ten bang + cot tieng Anh; tep sinh ra DU CA KHI RONG de dev team thay tron luoc do.
MM_LOP = {
    "MMDisease": ["node_id", "name", "aliases", "code_system", "code", "code_marker", "parent_id", "source_version", "accessed_date", "note"],   # v16 21/09: code_marker = dagger / asterisk (ICD-10 †/*), truoc day dinh trong code va node_id   # v9 16/09 09:30: parent_id = cay ICD-10 VN / ICD-11 (loc theo chuong, khoi, he tang phu TM1)
    "MMSymptom": ["node_id", "name", "aliases", "code_system", "code", "source_version", "accessed_date", "note"],
    "MMFinding": ["node_id", "name", "code_system", "code", "source_version", "accessed_date", "note"],
    "MMDrug": ["node_id", "name", "aliases", "code_system", "code", "parent_id", "source_version", "accessed_date", "note"],   # v12 08:00: parent_id = cay ATC 5 bac (WHO ATC/DDD qua ChEMBL atc_class)
    "MMChemical": ["node_id", "name", "code_system", "code", "source_version", "accessed_date", "note"],
    "MMGene": ["node_id", "name", "code_system", "code", "source_version", "accessed_date", "note"],
    "MMProtein": ["node_id", "name", "code_system", "code", "source_version", "accessed_date", "note"],
    "MMPathway": ["node_id", "name", "code_system", "code", "source_version", "accessed_date", "note"],
    "MMClinicalEvidence": ["node_id", "pmid", "pmc_id", "title", "journal", "year", "authors", "doi", "pub_type", "open_access", "abstract", "source", "accessed_date", "used_for"],   # v12 15:00: pmc_id + open_access (CIViC Source record)
    # v12 08:15 (CIViC menu Clinical Trials): thu nghiem lam sang dang ky tai ClinicalTrials.gov, nap cho vi thuoc pilot (load_trials.py); truong sao chep tu registry
    "MMClinicalTrial": ["node_id", "nct_id", "title", "status", "phase", "study_type", "conditions", "interventions", "intervention_types", "start_date", "completion_date", "enrollment", "sponsor", "countries", "url", "source", "source_version", "accessed_date", "note"],
}
BRIDGE_LOP = {
    # 16/09/2026 (spec §14 diem 3): SymMap SMHB la vi TRUNG Y -> TCMHerbConcept, truc xoay cua cau noi (VN <-> TCM), khong phai lop MM.
    "TCMHerbConcept": ["node_id", "name", "latin_name", "source", "source_version", "accessed_date", "note"],
    "Correspondence": ["node_id", "subject_id", "subject_label", "predicate_id", "object_id", "object_label", "mapping_justification", "confidence", "author_id", "mapping_date", "comment"],
    # v12 17/09/2026 (main §1.27, theo CIViC Evidence Item): direction = khang dinh nguon UNG HO hay KHONG UNG HO tuong ung; evidence_level A-E (E = thu tich)
    # 07:10 (tai lieu phan tich CIViC cua anh Van, muc 5-6): tach BA thu - evidence_basis = loai nguon/nghien cuu dung sau khang dinh (danh cho YHCT), evidence_level = bac A-E, trust_rating = do tin cay cua chinh khang dinh (1-5, CIViC Evidence Rating; editor cham, de trong toi khi co)
    # 08:55 (docs.civicdb.org/model/evidence): moi Evidence Item PHAI co Source -> edition_id; Variant Origin <-> speaker_layer (ai noi: tac gia / bien tap / doi sau / web); curator se gui khang dinh moi qua app -> curation_status
    # 15:00 (column audit against CIViC): therapy_interaction_type when the claim names >= 2 formulas / herbs; decided_by / decided_at / decision_note = the editor's acceptance or rejection (CIViC: accepted by / rejected by + required comment), as on Revision
    "SourceClaim": ["node_id", "edition_id", "page", "graph_ref", "text", "evidence_scope", "direction", "evidence_level", "evidence_basis", "trust_rating", "speaker_layer", "therapy_interaction_type", "curation_status", "decided_by", "decided_at", "decision_note"],
    "TargetClaim": ["node_id", "item_id", "mapping_id", "level", "text"],
    "Item": ["node_id", "mapping_id", "source_claim_id", "target_claim_id", "target_claim_level"],  # 16/09 diem 5: pham vi chi o SourceClaim
    "EvidenceScope": ["node_id", "src", "pop", "out", "type"],
    "TransferConditions": ["node_id", "relation_type", "evidence_scope", "context", "direction", "purpose", "counter_correspondence"],
    "AdmissibilityVerdict": ["node_id", "verdict", "author_id", "round", "review_date"],
    "Rationale": ["node_id", "text"],
    "Assessment": ["node_id", "item_id", "mapping_id", "author_id", "round", "review_date", "scope_override", "transfer_conditions", "admissibility_verdict", "verdict_rationale", "minutes", "guideline_question", "rule_suggested", "deviates_from_rule", "curation_status", "decided_by", "decided_at", "decision_note"],  # v12: curation_status submitted/accepted/rejected (CIViC)  # 16/09 diem 5: scope_override = pham vi nguoi duyet sua, neu khac SourceClaim
    "SupportPackage": ["node_id", "correspondence_id", "dtl_page", "dtl_level", "dtl_text", "classical_corroboration", "symmap_row", "pharm_summary_vi", "pharm_pmids", "hongnghia_evidence", "prepared_date", "prepared_by", "round_visibility"],
    "ClaimLevel": ["node_id", "level", "name", "meaning"],
    "Phenotype": ["node_id", "name", "code_system", "code", "note"],
    # v12 17/09/2026 (main §1.27, theo CIViC Assertion): ket luan DA DONG THUAN cho mot Correspondence sau khi dong vong, tach khoi tung Assessment ca nhan; editor ky
    # 09:12 (docs.civicdb.org/model/assertions + curating/assertions): summary (1 cau, cho bao cao) + description (rationale); assertion theo (tuong ung, muc khang dinh dich, loai khang dinh) - CIViC theo (MP, disease, type);
    # guideline_ref = huong dan / chuan quoc gia dan ra (CIViC: NCCN guideline + version, FDA approval) ; source_claim_ids = MOI khang dinh lien quan ke ca trai nguoc (CIViC: all relevant EIDs even if they disagree); approving_org_id = hoi dong / khoa ky (CIViC: ClinGen expert panel approval)
    "Assertion": ["node_id", "correspondence_id", "target_claim_level", "claim_type", "summary", "verdict", "direction", "evidence_level", "therapy_interaction_type", "guideline_ref", "regulatory_status", "source_claim_ids", "assessment_ids", "round", "editor_id", "approving_org_id", "decided_at", "rationale", "curation_status"],   # v12 15:00: therapy_interaction_type (CIViC shared field), regulatory_status (CIViC FDA approval / companion test -> MoH lists)
}
# LOP TM CON TRONG (schema §3.1: giu de mo sang sach khac) va LOP QUAN TRI (§6): bang chi co tieu de cho toi khi co du lieu
TM_CHUA_CO = {
    "TMSystem": ["node_id", "name", "country", "note"],
    "TMTradition": ["node_id", "name", "system_id", "note"],
    "TMPractitioner": ["node_id", "name", "period", "note"],
}
GOV_LOP = {   # v9 16/09/2026: Actor gop Contributor + Annotator; AuditLog = ai sua gi luc nao (append-only, khong co cot dau vet rieng)
    "Actor": ["node_id", "kind", "display_name", "group", "affiliation", "orcid", "expertise", "url", "bio", "country", "coi_statement", "coi_date", "active_from", "note"],   # v12 15:00: bio + country (CIViC user profile), coi_statement + coi_date (editor conflict-of-interest statement, contract §3)   # v12 10:00: expertise + url (CIViC user profile: area of expertise, URL)
    "AuditLog": ["log_id", "table_name", "row_id", "action", "field", "old_value", "new_value", "actor_id", "at", "via", "note"],
    "Submission": ["node_id", "actor_id", "date", "scope", "status", "note"],
    "Review": ["node_id", "submission_id", "actor_id", "date", "decision", "note"],
    # v12 17/09/2026 (CIViC revision / flag / comment): Revision = DE XUAT sua mot truong cua mot dong, cho editor accept/reject (khi accept -> dong doi + AuditLog update); Comment = binh luan hoac co (flag) gan dong
    # 09:30 (CIViC curating/general: "Suggested revisions should always include a comment, providing rationale for the change") -> rationale bat buoc; superseded = mot revision khac cua cung truong duoc chap nhan truoc
    "Revision": ["node_id", "change_set", "table_name", "row_id", "field", "old_value", "new_value", "rationale", "proposed_by", "proposed_at", "curation_status", "decided_by", "decided_at", "decision_note"],   # 07:10: change_set = cac truong de xuat cung mot lan (editor accept/reject ca cum, CIViC revision set)
    "Comment": ["node_id", "table_name", "row_id", "kind", "text", "actor_id", "at", "resolved_by", "resolved_at"],
    "SealedArtefact": ["node_id", "artefact", "sha256", "sealed_at", "opened_at", "note"],
    # v12 07:28 (CIViC menu Community > Organizations): to chuc ma Actor thuoc ve (truong, vien, benh vien, du an...); cay cha-con qua parent_id; hang o data/curated/organizations.csv
    "Organization": ["node_id", "name", "kind", "parent_id", "country", "url", "note"],
    # v12 08:30 (CIViC menu Resources > Data Releases): mot dong = mot goi phat hanh (zip) da gui; hang o data/curated/releases.csv (package_dataset.py se tu them dong)
    "Release": ["node_id", "version", "stamp", "released_on", "git_tag", "git_commit", "package", "size_mb", "files", "tables", "rows", "neo4j_nodes", "neo4j_rels", "schema_spec", "data_licence", "code_licence", "distribution", "highlights"],
    # v12 10:00 (CIViC Sources Queue / Source Suggestion): curator goi y mot nguon de nap (sach, web, PubMed, registry) kem ly do; editor accept (= nap thanh Source) / reject
    "SourceSuggestion": ["node_id", "source_type", "external_id", "citation", "rationale", "subject_hint", "condition_hint", "proposed_by", "proposed_at", "curation_status", "decided_by", "decided_at", "decision_note"],
}
# v12 07:28: quan he quan tri - Actor -> Organization (CIViC: contributor belongs to organizations); hang o data/curated/memberships.csv
GOV_QUAN_HE = {"MEMBER_OF": ["source_id", "target_id", "role", "from_date", "to_date"]}
# LOP CHUAN QUOC GIA VI THUOC (schema v8 bo sung 06:55, 16/09/2026; main §1.26): QD 3080/QD-BYT 2025 Phu luc V (442 vi thuoc, ma BYT, Nam/Bac, ten khoa hoc) + GBIF
STD_LOP = {
    "TMHerbStandard": ["node_id", "name", "aliases", "moh_code", "material_code", "origin", "latin_material", "scientific_name", "family", "gbif_key", "gbif_scientific_name", "gbif_match_type", "gbif_confidence",
                       "source", "source_version", "accessed_date", "note"],
    # v9 16/09/2026 09:30 (anh Van): danh muc chan doan YHCT cua nha nuoc = QD 2552/QD-BYT 2025 Phu luc II (106 thuat ngu: bat cuong, nguyen nhan, ve khi dinh huyet,
    # tang phu 12, phu ky hang, 12 kinh chinh / kinh can / kinh biet / bi bo, ky kinh bat mach, 15 biet lac) + ngu hanh 5 (BYT khong ma hoa; anh xa tang<->hanh theo Hong Nghia)
    # -> bang HANG SO de loc "benh / chung / vi thuoc thuoc tang nao"; doi chieu WHO ICD-11 chuong 26 (khoi 'Liver system disorders/patterns (TM1)'...). load_category.py
    "TMDiagnosticCategory": ["node_id", "name", "name_en", "group", "moh_code", "shared_code", "five_phase", "season", "icd11_block", "source", "source_version", "accessed_date", "note"],
    # v12 17/09/2026 10:55 (anh Van): 361 huyet chuan WHO 1993 (Standard Acupuncture Nomenclature) -> du lieu that, load_acupoints.py (bang Wikipedia EN, CC BY-SA, co ten Han-Viet)
    "TMAcupuncturePoint": ["node_id", "name", "meridian_id", "who_code", "sequence", "name_zh", "pinyin", "name_en", "note", "source", "source_version", "accessed_date"],
    # v13 18/09/2026 08:10 (anh Van): danh muc BENH DANH YHCT co ma cua nha nuoc = "Danh muc benh y hoc co truyen" ma U (goc QD 2782/QD-BYT 2015 tam thoi thi diem;
    # Bo ma danh muc dung chung tu QD 5084/QD-BYT 30/11/2015 PL 06 -> QD 7603/QD-BYT 2018 PL 07; QD 2552/2025 PL I van dan "benh danh YHCT theo QD 7603"):
    # 1.113 ma U / 348 ten YHCT / 691 ma ICD-10 / 18 chuong (U50 = ICD-10 chuong I ... U67 = chuong XIX); mot ten YHCT gan nhieu ICD-10 (Tieu khat = U53.231..U53.271 / E10..E14).
    # node_id = moh:U53.231 (cung tien to moh voi TMHerbStandard). in_qd2552_pl1 = 1 khi ma nay co trong PL I QD 2552/2025 (38 ma / 30 benh danh dot 1). load_condition_standard.py
    "TMConditionStandard": ["node_id", "name", "aliases", "needs_review", "u_code", "u_group", "chapter_code", "chapter_name", "icd10_code", "icd10_name", "in_qd2552_pl1", "shared_code", "guideline_name", "source", "source_version", "accessed_date", "note"],
    # v13 18/09/2026 08:45 (anh Van): the lam sang co ma cua QD 2552/QD-BYT 2025 Phu luc I (dot 1: 190 the / 38 ma U / 30 benh danh): ma the = ma U cua benh danh + ".01".."; shared_code = ma dung chung 7 so (6500001);
    # condition_standard_id -> TMConditionStandard. TMPattern (the trong sach) -> STANDARDISED_AS -> TMPatternStandard khi trung. load_condition_standard.py
    "TMPatternStandard": ["node_id", "name", "condition_standard_id", "condition_name", "icd10_code", "pattern_code", "parent_id", "shared_code", "sequence", "source", "source_version", "accessed_date", "note"],
    # v17 22/09/2026 08:30 (Thieu Anh Van gat nap cac phu luc BYT con lai): QD 3080/QD-BYT 26/9/2025 PHU LUC I 'Danh muc trieu chung va ma' - 1.451 dong = mot trieu chung TRONG mot the lam sang
    # (ma trieu chung = ma the + '.Đ'/'.K' + so; Đ = trieu chung cua the, K = trieu chung kem / dieu kien; 'Trieu chung khac' moi the); node_id = moh:<ma dung chung 7 so>; load_symptom_standard.py
    "TMSymptomStandard": ["node_id", "name", "symptom_code", "symptom_class", "pattern_standard_id", "pattern_name", "condition_standard_id", "condition_name", "shared_code", "sequence", "source", "source_version", "accessed_date", "note"],
    # v17 22/09/2026 08:30: QD 3080 PHU LUC VI 'Danh muc bai thuoc va ma' - 522 bai = mot bai thuoc DUOI mot the lam sang (ma bai = ma the + CP co phuong / ĐP doi phap lap phuong / NP nghiem phuong /
    # BT cho trong / DN thuoc dung ngoai / TN thuoc nam + so); thanh phan in kem giu nguyen van (ingredients_printed, ';'); node_id = moh:<ma dung chung 7 so>; load_formula_standard.py
    "TMFormulaStandard": ["node_id", "name", "formula_code", "formula_class", "pattern_standard_id", "pattern_name", "condition_standard_id", "condition_name", "shared_code", "sequence", "ingredients_printed", "n_ingredients", "old_code", "source", "source_version", "accessed_date", "note"],
    # v17 22/09/2026 08:38: QD 2552 PHU LUC III 'Danh muc huyet va ma hoa huyet' - 1.630 dong: 16 nhom (kinh / mach / a thi), 447 huyet goc (ma quoc te LU1, EX-B2.S3, AP1...), moi huyet 3 dong ben trai / phai / hai ben (.L/.R/.B);
    # ma SNOMED CT, ten quoc te, duong kinh; acupoint_id = huyet WHO 1993 (TMAcupuncturePoint) cung ma; load_acupoint_standard.py
    "TMAcupointStandard": ["node_id", "name", "row_kind", "laterality", "base_id", "group_id", "point_code", "snomed_id", "name_intl", "meridian_name", "meridian_name_en", "shared_code", "acupoint_id", "source", "source_version", "accessed_date", "note"],
    # v17 22/09/2026 08:38: QD 3080 PL II (luoi, 39 mo ta trong 4 nhom L01-L04) + PL III (mach, 18 mach M01-M18); PL IV (77 phap dieu tri P001-P077); QD 2552 PL IV (925 ky thuat YHCT theo TT 23/2024/TT-BYT); load_term_standards.py
    "TMExamFindingStandard": ["node_id", "name", "aliases", "finding_kind", "finding_code", "group_code", "group_name", "shared_code", "sequence", "source", "source_version", "accessed_date", "note"],
    "TMTreatmentMethodStandard": ["node_id", "name", "aliases", "method_code", "shared_code", "sequence", "source", "source_version", "accessed_date", "note"],
    "TMTechniqueStandard": ["node_id", "name", "technique_code", "chapter_code", "chapter_name", "circular_sequence", "shared_code", "source", "source_version", "accessed_date", "note"],
    # v11 16/09/2026 19:40: 27 'chu de' cua tracuuduoclieu.vn = nhom cong dung / benh hien dai (tim mach, gan, tieu duong, mun nhot...) gan tren trang duoc lieu (da nhan);
    # KHONG phai benh danh YHCT (0/27 trung TMCondition) -> bang hang so rieng de loc; load_web_topics.py
    "TMUseTopic": ["node_id", "name", "slug", "url", "description", "n_herbs", "source", "source_version", "accessed_date", "note"],
    # v12 10:00 (CIViC Variant Groups): nhom do curator/editor dinh nghia (ten, tom tat, nguon); thanh vien qua IN_GROUP
    "TMGroup": ["node_id", "name", "kind", "summary", "sources", "note"]
}
STD_QUAN_HE = {
    "STANDARDISED_AS": ["source_id", "target_id", "evidence", "basis", "confidence"],   # TMHerbConcept -> TMHerbStandard; v13 18/09: TMConditionConcept -> TMConditionStandard (ma U); TMPattern -> TMPatternStandard (the lam sang PL I)   # v17 22/09: TMSymptomConcept -> TMSymptomStandard (PL I QD 3080); TMFormula -> TMFormulaStandard (PL VI QD 3080); TMAcupuncturePoint -> TMAcupointStandard (PL III QD 2552, who_code); TMSymptomConcept -> TMExamFindingStandard, TMProcedure -> TMTreatmentMethodStandard (PL II-IV QD 3080)
    "CLASSIFIED_AS": ["source_id", "target_id", "evidence", "basis", "confidence"],     # TMMeridian / TMPattern / TMHerb / TMCondition / TMDiagnosticCategory -> TMDiagnosticCategory (v9 09:30)
    "TAGGED_WITH": ["source_id", "target_id", "evidence", "basis", "confidence"],       # TMHerb (web page node) -> TMUseTopic (v11: site tag, evidence site_tag, 1.0),
    "IN_GROUP": ["source_id", "target_id", "note"],   # v12 10:00: thanh vien cua TMGroup
    "HAS_INGREDIENT": ["source_id", "target_id", "name_printed", "sequence", "evidence", "basis", "confidence"]   # v17 22/09 09:15: TMFormulaStandard -> TMHerbStandard (thanh phan in kem PL VI QD 3080 khop ten / bi danh PL V; load_formula_standard.py)
}
BRIDGE_QUAN_HE = {
    "SUBJECT": ["source_id", "target_id"], "OBJECT": ["source_id", "target_id"], "HAS_CORRESPONDENCE": ["source_id", "target_id"],
    "HAS_SOURCE_CLAIM": ["source_id", "target_id"], "HAS_TARGET_CLAIM": ["source_id", "target_id"], "ASSERTED_IN": ["source_id", "target_id", "page"],
    "HAS_SCOPE": ["source_id", "target_id"], "ABOUT": ["source_id", "target_id"], "ASSESSED_BY": ["source_id", "target_id"],
    "HAS_CONDITIONS": ["source_id", "target_id"], "HAS_RATIONALE": ["source_id", "target_id"], "BY": ["source_id", "target_id"],
    "HAS_SUPPORT": ["source_id", "target_id", "round_visibility"], "COUNTER": ["source_id", "target_id", "note"], "HAS_LEVEL": ["source_id", "target_id"], "CITES": ["source_id", "target_id", "note"],
    "CONCLUDES": ["source_id", "target_id"], "DRAWS_ON": ["source_id", "target_id"], "SIGNED_BY": ["source_id", "target_id"],
    "SUPPORTED_BY": ["source_id", "target_id", "agrees"],   # 09:12: Assertion -> SourceClaim (moi khang dinh da xet; agrees 1/0 = ung ho hay trai voi ket luan)
    "TESTED_IN": ["source_id", "target_id", "evidence", "basis", "confidence"],   # v12 08:15: khai niem vi (pilot) -> thu nghiem lam sang tra duoc tren ClinicalTrials.gov (may tra, cho duyet)   # v12 17/09/2026: Assertion -> Correspondence / Assessment / Actor (editor)
}

# ten cot (thuoc tinh) VN -> EN. Noi dung o (gia tri) van tieng Viet; ma phuong phap (cach_lay, lop...) giu ma cu, nghia o 00_CodeLists.
COT = {
    # khoa
    "node_id": "node_id", "source": "source_id", "target": "target_id", "predicate": "relationship_type", "entity_type": "label", "ma_vn": "code_vn",
    # nut
    "node_name": "name", "ten_vi": "full_name", "ten_khoa_hoc": "scientific_name", "ho_thuc_vat": "plant_family", "gbif_khoa": "gbif_key", "gbif_ten": "gbif_scientific_name", "gbif_khop": "gbif_match_type", "muc_khop": "glossary_match",
    "vi_tri_bang_tra": "lookup_position", "can_kiem": "needs_review", "tieu_de": "printed_title", "doi_tuong": "population", "ket_qua_hua": "promised_outcome",
    "benh_id": "condition_id", "ve_khac": "other_clauses", "tac_pham_goc": "origin_work", "ten_chuan": "standard_name", "nhom_tc": "symptom_group", "tang": "zang_organ", "co_che": "mechanism",
    "nguyen_nhan": "cause", "tien_luong": "prognosis", "trang_ly_luan": "doctrine_page", "bo_phan": "part_used", "bo_phan_in": "part_used_text", "dang_dung": "form", "bao_che": "processing",
    "trang_thai": "state", "bang_vi_so": "glossary_no", "loai_tv": "vocab_type",
    # xuat xu tren canh
    "ma_nguon": "edition_id", "quyen": "book", "chuong": "chapter", "muc": "entry_no", "thu_tu": "order_no", "trang": "page",
    "cach_lay": "acquisition", "nhan_goc": "source_label", "ma_tham_dinh": "verification_id", "duong_dung": "route", "vai_tro": "role", "vai_tro_ghi": "role_stated",
    "nguoi_lam": "performer", "nguoi_nhan": "recipient", "ngoi_ghi": "agents_stated", "lop": "speaker_layer", "can_cu": "basis", "ly_do": "reason", "bang_chung": "evidence", "dieu_kien": "condition",
    # v4 pha C (nut TMTheory / TMMeridian)
    "loai_ly_luan": "kind", "thuc_the": "entities", "nguon_ly_luan": "textual_layer", "tang_phu": "organ", "duong_di": "pathway", "thi_dong": "agitation_signs", "so_sinh": "generated_signs", "kieng_an": "dietary_advice",
    # v4 quyen 499 vi NDTH (TMHerb, 15/09): tinh vi cong dung nhu sach in 17-49
    "tinh_td": "nature", "vi_td": "flavour", "khi_td": "qi", "doc_td": "toxicity", "cong_dung_td": "actions", "bao_che_td": "glossary_processing", "trang_td": "glossary_page",
    # dau vet nhap (15/09/2026): tren moi nut, canh, dong bang chi tiet
    "nhap_boi": "created_by", "nhap_luc": "created_date", "sua_boi": "updated_by", "sua_luc": "updated_date", "trang_thai_dong": "record_status",   # v9 16/09: created/updated by-date + record_status tren MOI bang; duyet = mot loai update, ghi o AuditLog
    "toa_do": "coordinate_system", "giai_duoc": "resolved", "luong": "quantity", "luong_so_min": "quantity_min", "luong_so_max": "quantity_max", "luong_gam_min": "quantity_g_min", "luong_gam_max": "quantity_g_max", "so_gam_min": "num_g_min", "so_gam_max": "num_g_max",
    "luong_don_vi": "quantity_unit", "luong_chung": "quantity_shared",
    # bang chi tiet
    "ma": "id", "phuong": "formula_id", "muc_id": "indication_id", "vi": "herb_id", "pham_vi": "scope", "loai": "type", "chu_the": "subject", "chu_the_ghi": "subject_stated",
    "dieu_kien": "condition", "dieu_kien_ghi": "condition_stated", "dieu_kien_nv": "condition_verbatim", "thoi_han": "duration", "danh_sach_mo": "open_list",
    "mo_ta": "description", "nguon_mo_ta": "description_sources", "loai_thay_doi": "change_kind", "nguyen_van": "verbatim", "tom_y": "gist", "gia_tri": "value", "so_min": "num_min", "so_max": "num_max", "don_vi": "unit", "bien": "variable", "quy_tac": "rule",
    "tt": "step_no", "dong_tac": "action", "vi_tri": "location", "so_moi": "moxa_cones", "nguoi_lam_ghi": "performer_stated", "chi_tiet": "detail",
    "ma_benh": "condition_code", "ma_vi": "herb_code", "cach_tra": "lookup_method", "ghi_chu": "note",
    # v13 18/09 10:05 TMHerbSinoName (bang VII Do Tat Loi): ten Han-Viet nhu in, chu Han phon the / gian the, ten Latin, muc 'xem', khop SymMap (id ngoai, KHONG phai khoa toi TCMHerbConcept)
    "ten_han_viet": "sino_vietnamese_name", "chu_han": "han_traditional", "chu_han_gian_the": "han_simplified", "ten_latin": "latin_name", "xem": "see_also",
    "symmap_id": "symmap_herb_id", "symmap_pinyin": "symmap_pinyin", "symmap_chu_han": "symmap_chinese_name", "symmap_latin": "symmap_latin_name", "cach_khop": "match_method", "khai_niem_id": "concept_id", "nguoi_duyet": "reviewer", "ngay": "date", "ket_luan": "conclusion",
    "ten_sach": "title", "tac_gia": "author", "ban_dich": "translation", "nxb": "publisher", "nam": "year", "isbn": "isbn", "doi": "doi", "loai_nguon": "source_type",
    "qua_dich_may": "via_machine_translation", "lan_in": "printing", "lich_su_ban_in": "printing_history", "ngon_ngu": "language", "truy_cap": "access", "url": "url", "ngay_truy_cap": "accessed_date", "benh": "condition_name", "the_thuc": "modality",
    "ten_phep": "method_name", "phap_chuan": "method_standard_id", "so": "no", "so_chuong": "chapter_count", "so_muc": "entry_count", "muc_so": "entry_no_ref", "so_trang": "page_count",
    "trang_pdf": "pdf_page", "trang_in": "printed_page", "loai_trang": "page_type", "doc_duoc": "readable", "nhan_de_quyen": "book_title", "chu_thich": "caption",
    "khong_co_chan_trang": "footnote_missing", "trang_source": "source_page", "trang_target": "target_page", "dich_du_kien": "intended_target",
    "sinh_canh": "generates_edge", "co_canh": "has_edge", "chu_duoc_chu": "annotated_term",
    # v12 20:30 lop duoc luan: TMHerb.huong_khi / am_duong; INTERACTS_WITH.tuong_tac / hieu_qua; SourceSection.chu_the_id / phan_muc / tieu_de_muc; TMFormula.ma_dang
    "loi_dan": "advice", "co_doc": "toxicity_flag", "lieu_g_min": "dose_g_min", "lieu_g_max": "dose_g_max", "lieu_can_xem": "dose_review", "nhan_gan": "tags", "nhom_an_toan": "safety_class", "tac_nhan": "agent",   # v20 03/12/2026 (P24)
    "huong_khi": "qi_direction", "am_duong": "yin_yang", "tuong_tac": "interaction", "hieu_qua": "effect", "chu_the_id": "subject_id", "phan_muc": "section", "tieu_de_muc": "section_title", "ma_dang": "form_code",
}
# Ma gia tri (code) giu nguyen trong du lieu; bang nay giai nghia tieng Anh -> 00_CodeLists.csv
MA_GIA_TRI = {
    "acquisition": {"may_sinh": "machine-derived by the loader from a page record", "trich_tay": "hand-transcribed", "suy_dien": "inferred by a stated rule (re-derived by the checker)", "crawl": "machine-extracted from a web page by the crawler (v11: tracuuduoclieu.vn; coordinates = post id / slug, no printed page)"},
    "record_status": {"active": "current row", "deprecated": "superseded or withdrawn; kept for the audit trail, never deleted"},
    "audit_action": {"insert": "row(s) created", "update": "field changed (old_value -> new_value)", "review": "row reviewed by an expert (updated_by / updated_date = the expert and the time)", "deprecate": "row marked deprecated", "accept": "a Revision or an app-written row was accepted by an editor (v12)", "reject": "a Revision or an app-written row was rejected by an editor (v12)"},
    # v12 17/09/2026 (CIViC): curator = anyone registered who proposes; editor = named expert who accepts / rejects; admin = manages accounts
    "curation_status": {"draft": "saved in the app but not yet submitted; never exported to the dataset (07:10)", "submitted": "proposed by a curator, awaiting an editor (CIViC: Submitted)", "accepted": "accepted by an editor - the change is applied to the row (CIViC: Accepted)", "rejected": "rejected by an editor - nothing applied, kept for the record (CIViC: Rejected)", "withdrawn": "withdrawn by the curator before a decision", "superseded": "another revision of the same field was accepted first, or the row was re-issued; kept for the record (CIViC: Superseded)"},
    "claim_direction": {"supports": "the source claim supports the correspondence / target claim (CIViC: Supports)", "does_not_support": "the source claim contradicts or fails to support it (CIViC: Does Not Support); replaces a separate COUNTER row for claim-level counter-evidence"},
    "evidence_level": {"A": "validated association: national standard, WHO / MoH guideline or consensus states it directly (CIViC A)", "B": "clinical evidence: clinical trial or other primary patient data (CIViC B)", "C": "case study: individual case reports (CIViC C)", "D": "preclinical: in vivo or in vitro models (CIViC D)", "E": "inferential: indirect evidence - classical texts and materia medica that state something similar (CIViC E; where most TM <-> MM claims stand)"},
    # 07:10 (tai lieu phan tich CIViC, muc 5: bac A-E khong sao chep may moc cho YHCT -> loai nguon/nghien cuu dung sau khang dinh, tach khoi bac)
    "evidence_basis": {"guideline_consensus": "national / WHO guideline, MoH standard or professional consensus", "clinical_trial": "clinical trial on humans", "observational": "observational study on humans", "case_report": "case report or small case series",
                       "preclinical": "in vivo or in vitro experiment", "classical_text": "classical medical text (y thu co) - traditional use as stated by the author", "modern_textbook": "modern textbook, curriculum or materia medica reference", "expert_opinion": "stated opinion of a named practitioner (no study)", "inference": "modern inference or interpretation without a primary source"},
    # v12 17/09/2026 11:40 (ra lai theo CIViC SOP, Danos 2019 Genome Med): thang sao 1-5 phai co dinh nghia thanh van, viet cho nguon YHCT (CIViC: 5 = strong, well-supported ... 1 = poor)
    "trust_rating": {"5": "strong: the claim is explicit in the source, corroborated by >= 2 independent classical witnesses or by a national standard, and no contradicting witness is known",
                     "4": "good: explicit in the source and corroborated by one other independent witness or modern textbook; no contradiction known",
                     "3": "average: explicit in one source only (single witness); nothing contradicts it",
                     "2": "weak: implicit - read from a chapter heading, a dosage line or a later editorial layer rather than stated by the author; or witnesses disagree on a detail",
                     "1": "poor: doubtful - machine-derived match awaiting review, ambiguous name, or contradicted by another source"},
    "source_access": {"public_domain": "copyright expired or waived (CC0)", "open_licence": "open licence (CC BY, CC BY-ND, ODbL ...) - see url", "open_government": "official state document, free to reuse with attribution", "site_agreement": "structured extracts used with the site owner's written agreement (text not redistributed)",
                      "copyrighted_excerpt": "copyrighted source: only facts, identifiers and coordinates are shipped, never the text or bulk tables (gist at most)", "restricted": "not distributable at all (kept outside the dataset)"},
    "organization_kind": {"university": "university or national university system", "faculty": "faculty / school / department within a university", "institute": "research institute", "hospital": "hospital or clinic", "company": "company", "project": "research project or consortium (MedicineKG itself)", "community": "practitioner community or association", "government": "ministry or agency", "publisher": "publishing house"},
    "membership_role": {"student": "student of the organization", "staff": "employee / academic staff", "lead": "leads the project or group", "member": "ordinary member", "assistant": "AI assistant operated within the project", "service": "software service run by the project", "supervisor": "academic supervisor"},
    # v12 10:00 (CIViC Variant Groups / Source Suggestions / user profile)
    "group_kind": {"herb_concept": "group of herb concepts", "formula": "group of formulas", "condition": "group of TM conditions", "pattern": "group of patterns", "mixed": "mixed members"},
    "suggested_source_type": {"thu_tich": "classical text", "duoc_lieu": "materia medica reference", "y_an_lam_sang": "clinical case collection", "chuan": "standard / external database", "pubmed": "PubMed-indexed article", "web": "web page / site", "registry": "trial or other registry record"},
    "expertise": {"tm_physician": "traditional-medicine physician", "pharmacognosy": "pharmacognosy / materia medica", "biomedical": "biomedical clinician or researcher", "informatics": "health informatics / knowledge engineering", "philology": "Sino-Nom philology / medical history", "other": "other"},
    # v12 15:00 (column audit against docs.civicdb.org, contract §18)
    "deprecation_reason": {"duplicate": "same thing as another row (AuditLog.note names the surviving row)", "invalid": "wrong: the row should never have existed (misread source, bad match)", "merged": "merged into another row after a vocabulary decision", "superseded": "replaced by a newer row (re-issued edition, new standard)", "other": "other reason, explained in AuditLog.note"},
    "regulatory_status": {"in_moh_list": "the subject herb / formula is in a national list (MoH Decision 3080/QD-BYT 2025 Appendix V or the national formulary)", "not_listed": "checked, not in any national list", "n.a.": "not applicable (the assertion is not about a herb or formula)"},
    "therapy_interaction_type": {"combination": "the therapies are given together (a formula, or two formulas taken together)", "sequential": "one therapy after the other, as the source states (first A, then B)", "substitutes": "either therapy alone, as alternatives"},
    "variant_change_kind": {"add": "adds one or more herbs (gia)", "remove": "removes one or more herbs (giam)", "replace": "replaces a herb by another", "dose": "same herbs, changed quantities", "form": "same herbs, another preparation or route", "other": "other change, stated in reason"},
    "comment_kind": {"comment": "free comment on a row", "flag": "the row is flagged for an editor (suspected error, duplicate, missing source)", "resolve": "an editor resolved an earlier flag on the row"},
    "actor_kind": {"assistant": "AI assistant (Claude) working under the student's direction", "student": "the student (Thieu Anh Van)", "designer": "the pilot design team (student + assistant)", "expert": "TM practitioner or biomedical expert (annotator / reviewer)", "curator": "registered user who proposes rows or revisions in the app; nothing proposed becomes data until an editor accepts (v12, CIViC Curator)", "editor": "named expert with a declared conflict of interest who accepts / rejects what curators propose (v12, CIViC Editor)", "admin": "manages accounts and roles in the app; no data rights beyond editor (v12)", "app": "the review application writing on behalf of a logged-in expert", "script": "an unattended loader run", "demo": "fictitious actor used only in fixtures/"},
    "speaker_layer": {"tac_gia": "the author (Tue Tinh, via the 2007 translation)", "bien_tap_2007": "the 2007 editor", "doi_sau": "later hands (section XXIII of the NDTH glossary, per the 2007 editors' note 15)", "bien_tap_1980": "the 1980 editor / translator of Hoat Nhan Toat Yeu (Le Tran Duc, Vien nghien cuu Dong y)", "trang_web": "the web site's own text (v11: tracuuduoclieu.vn, Institute of Medicinal Materials)"},
    "textual_layer": {"who_1993": "WHO Standard Acupuncture Nomenclature (1993): the two extraordinary vessels with their own points (Governor, Conception) added for the point list; v12 10:55", "ban_1717": "in the 1717 Hong Nghia print (Y vien revision of Tue Tinh's text)", "tang_bo_1723": "added in 1723 ('Tang bo Van kim nhat thong'; matches Van benh hoi xuan) - not Tue Tinh's text",
                      "ban_thao_499": "entry of the 499-item materia medica glossary of Nam duoc than hieu (2007 ed. pp. 17-49)", "thap_di_doi_sau": "section XXIII 'later additions' (87 entries added by later hands; 2007 editors' note 15)",
                      "hnty_1980": "Hoat Nhan Toat Yeu as printed in 1980 (Hoang Don Hoa, 16th c.; recompiled by Trinh Don Phac, 18th c.; 1963 manuscript copy; no autograph survives)"},
    "meridian_role": {"dan_kinh": "meridian guide (conductor) - counted as entering the meridian", "vao": "enters the meridian - affinity stated without an action (Do Tat Loi 'vào kinh …'; v17 22/09)"},   # v18 30/09/2026: ENTERS_MERIDIAN only; bo/ta/on/luong moved to meridian_action
    "meridian_action": {"bo": "tonifying the meridian", "ta": "draining the meridian", "on": "warming the meridian", "luong": "cooling the meridian"},   # v18 30/09/2026: ACTS_ON_MERIDIAN.role (Hong Nghia herb lists per meridian); not an entering (quy kinh) claim
    "evidence": {"heuristic": "assistant's rule (name splitting / matching), unreviewed", "exact_name": "the printed name equals the concept name (case / whitespace / trailing bracket ignored) - machine-verified, no review needed (v16 22/09)", "root_name": "the printed herb name begins or ends with the concept name, the rest being part / state / processing words (Lá dâu tươi -> dâu) - machine-verified (v16 22/09)", "dictionary_499": "matches a head-word or Nom name in the book's own 499-entry glossary", "moh_name": "name (or an alias) of the MoH standard entry (QD 3080 Appendix V) equals the concept name or one of its variant names", "who_code": "the international code printed for the MoH acupoint entry (QD 2552 Appendix III) equals the WHO 1993 code of the point (v17 22/09)",
                 "author_asserted": "the author states the two names are one thing (Hong Nghia, Nam duoc quoc ngu phu; basis = HNGTYT_TT501:cap_id)", "hanviet_synonym": "the MoH (Sino-Vietnamese) disease name is a proposed synonym of the concept name (data/curated/condition_hanviet_synonyms.csv, quan_he = tuong_duong; assistant proposal, unreviewed; v13 18/09)", "reviewer": "confirmed by a TM practitioner review sheet", "site_name": "the web page title or one of its Vietnamese names equals the concept name or a variant name (v11, tracuuduoclieu.vn)", "entry_name": "the printed title of a book monograph or one of its other names equals the concept name or a variant name (v13 18/09 12:40, Do Tat Loi body text)", "scientific_name": "the web page's scientific name (genus + species) equals the scientific name of a MoH standard entry already linked to the concept (v11)", "site_tag": "the web site itself tags the herb page with the use topic (TAGGED_WITH, v11)", "author_table": "the book's own lookup table files the herb under the class (Do Tat Loi table IX 'by Eastern-medicine property' -> TAGGED_WITH, v13 18/09 11:15)", "gbif_key": "the web page and a MoH standard entry linked to the concept resolve to the same GBIF backbone taxon (v11 20:20)", "ct_query": "the trial was returned by a ClinicalTrials.gov query on the herb's English / Latin names as intervention AND diabetes as condition (v12 08:15; machine match, to be confirmed)"},
    "source_label": {"kinh_tri": "Kinh tri (tried and proven)", "truyen_tri": "Truyen tri (transmitted)", "kinh_nghiem": "Kinh nghiem (experience)", "khong_ghi": "not stated"},
    # route = dung 16 gia tri cua bo nap (ndth_page_record.DUONG_DUNG_HOP_LE) + 2 ma dac biet; sua 15/09/2026 (truoc do co boi/xong_hoi/dat/khac khong dung, thieu bo/xoa/chuom/rac/dan/phun)
    "route": {"uong": "oral", "ngam": "soak / gargle / hold in mouth", "dap": "topical (poultice, applied mass)", "bo": "smear wet or sticky preparation on skin", "xoa": "rub / massage in",
              "chuom": "compress (hot or cold)", "thoi": "blow into an orifice", "nhet": "insert into an orifice", "nho": "drops", "xong": "fumigation / steam", "rua": "wash a spot",
              "rac": "sprinkle dry powder on a wound", "dan": "apply and keep a plaster / slice on the skin", "tam": "bathe the whole body in decoction", "phun": "spray (from the mouth) onto body or bedding", "cuu": "moxibustion",
              "ngoai_tu_vung": "route stated but outside the closed list (kept verbatim in the record)", "khong_ghi": "route not stated"},
    "needs_review": {"1": "machine-split or unmatched; reviewer must check", "0": "nothing to review", "tach_tieu_de": "produced by the title-splitting step", "moh_in": "MoH U-code list: name filled or suspected misprint in the official spreadsheet; expert must confirm (v16 21/09/2026)"},
    "*_stated": {"1": "stated in the page record", "0": "default filled by the loader"},
    "vocab_type": {"vi_thuoc": "materia medica", "dung_moi": "vehicle / solvent (water, wine, vinegar)", "tu_dien_499": "glossary entry node (one of the 499 headwords, pp. 17-49)", "thap_di": "section XXIII glossary entry node (later addition)", "hnghia_phu": "Hong Nghia name-pair node (Nam duoc quoc ngu phu: Sino-Vietnamese headword = Nom name, HNGTYT_TT501)", "chuong_2007": "chapter name in the 2007 edition", "ghi_chu_ten": "name gloss in the 2007 edition", "ten_ban_in_khac": "name in the Tan Bien edition", "cung_benh_hai_quyen": "same condition in adult and paediatric books (assistant merge, to review)", "trang_web": "web page node (v11: one page of tracuuduoclieu.vn = one TMHerb node; id WEB_TCDL_<slug>)", "nhom_dtl": "disease / action group of Do Tat Loi table VIII (v13 18/09)", "chuong_dtl": "chapter of Do Tat Loi's book (a section, not a disease name; v13 18/09 12:40)", "muc_dtl": "monograph entry of Do Tat Loi's book (one TMHerb node per printed entry, id DTL_<stt>; v13 18/09 12:40)"},
}

# v9 (16/09/2026 09:05, anh Van): NAM cot tren MOI bang (tru AuditLog - nhat ky bat bien): created_by / created_date / updated_by / updated_date / record_status.
# Duyet (review) la MOT LOAI update: updated_by/updated_date = nguoi duyet + luc duyet, chi tiet o AuditLog (action = review). Khong co cot reviewed_* rieng.
PROV_EN = ["created_by", "created_date", "updated_by", "updated_date", "record_status"]
for _d in (MM_LOP, BRIDGE_LOP, TM_CHUA_CO, STD_LOP, BRIDGE_QUAN_HE, STD_QUAN_HE, GOV_QUAN_HE):
    for _k, _cols in _d.items():
        for _c in PROV_EN:
            if _c not in _cols: _cols.append(_c)
for _k, _cols in GOV_LOP.items():
    if _k != "AuditLog":
        for _c in PROV_EN:
            if _c not in _cols: _cols.append(_c)

def cot_en(cols):
    """Doi danh sach ten cot VN -> EN; dung neu cot chua co ten (bao dam khong cot nao roi ra ngoai)."""
    thieu = [c for c in cols if c not in COT]
    assert not thieu, f"cot chua co ten tieng Anh: {thieu}"
    en = [COT[c] for c in cols]
    assert len(en) == len(set(en)), f"ten cot tieng Anh trung nhau trong cung bang: {cols}"
    return en

# Mien / anh hop le cua tung quan he (theo ma VN, dung check_schema.KIEU_CANH) - de README ghi ro "tu -> den"
def kiem_du(entity_types, predicates, bang_chi_tiet):
    """Dung lai neu do thi co ma ma bang anh xa khong co, hoac nguoc lai co ten trung."""
    thieu_n = sorted(set(entity_types) - set(NHAN)); thieu_q = sorted(set(predicates) - set(QUAN_HE)); thieu_b = sorted(set(bang_chi_tiet) - set(BANG_CHI_TIET))
    assert not thieu_n, f"entity_type chua co ten luoc do: {thieu_n}"
    assert not thieu_q, f"predicate chua co ten luoc do: {thieu_q}"
    assert not thieu_b, f"bang chi tiet chua co ten luoc do: {thieu_b}"
    ten = list(NHAN.values()) + list(QUAN_HE.values()) + list(BANG_CHI_TIET.values()) + list(MM_LOP) + list(BRIDGE_LOP) + list(BRIDGE_QUAN_HE) + list(TM_CHUA_CO) + list(GOV_LOP) + list(STD_LOP) + list(STD_QUAN_HE) + list(GOV_QUAN_HE)
    assert len(ten) == len(set(ten)), "ten luoc do trung nhau"
    return True
