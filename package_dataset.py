"""Dong goi DATASET NDTH de gui nguoi ngoai (thay, dev team): csv/ + neo4j/ + studio/, KHONG mang ten noi bo (p12, paper12, duong dan may).

Kiem truoc khi ghi: khong tep/tep-text nao trong goi chua "p12_", "bridge", "C:/", "evisyn", "Downloads" (chuoi "_P12" trong id va "(P25, P23" trong ghi chu = phuong 12, hop le).
Chay: python package_dataset.py [YYYYMMDD_HHMM]  ->  data/release/medicinekg_dataset_<YYYYMMDD_HHMM>.zip
"""
from __future__ import annotations
import csv, datetime, io, re, sys, zipfile
from pathlib import Path
K = Path(__file__).parent
BANG = K / "data/tables"; NEO = K / "data/neo4j"
THAY = [("data/tables/", "csv/"), ("data/neo4j/", "neo4j/"), ("data/graph/", "the source graph in the repository"), ("data/graph", "the source graph in the repository"),
        ("`tables.xlsx`", "`medicinekg_tables.xlsx`"), ("(trong `graph`)", "(internal)"), ("`graph`", "the source graph"), ("graph", "the source graph"), ("`neo4j/`", "`neo4j/`"), ("neo4j", "neo4j"), ("tables.xlsx", "medicinekg_tables.xlsx"), ("tables", "csv"), ("export_tables.py", "the table exporter (repository)"),
        ("export_neo4j.py", "the Neo4j exporter (repository)"), ("export_mm_bridge.py", "the MM/Bridge exporter (repository)"), ("schema_names.py", "the schema-name table (repository)"), ("check_tables.py", "the table checker (repository)"),
        ("`bridge/` (`pilot_mappings.sssom.tsv`, `assessments.tsv`)", "the bridge pilot package"), ("bridge/", "bridge/"), ("pilot P25", "the bridge pilot"), (" P25", " the pilot"),
        ("CẤM: ", "")]
CAM = re.compile(r"(?<![_A-Z0-9])p12_|paper12|C:/|C:\\\\|evisyn|Downloads|thieuanhvan_", re.I)          # moi tep   # 16/09: `_P12_DOSE01` = id lieu cua phuong 12, hop le
CAM_DOCS = re.compile(r"(?<![_A-Z0-9])p12_|C:/|C:\\|evisyn|Downloads|thieuanhvan_", re.I)   # docs/: 'Paper11/12/13' la ten bai trong dac ta, cho phep
CAM_VB = re.compile(r"(?<![_A-Z0-9(,\s])P25(?![0-9_,)])")                                      # chi tep van ban / ten tep: "P25" roi = ten bai bao; trong du lieu "P25" = phuong 12

_RE_THAY = re.compile("|".join(re.escape(a) for a, _ in sorted(THAY, key=lambda x: -len(x[0]))))
_THAY = dict(THAY)
def sach(t: str) -> str:
    """Thay ten noi bo trong VAN BAN (README, cypher) - MOT LUOT, khop dai nhat truoc, nen ket qua khong bi thay lai
    (15/09/2026: truoc do thay noi tiep -> 'the source the source graph...', 'medicinekg_medicinekg_csv.xlsx'). Khong dung cho CSV du lieu."""
    return _RE_THAY.sub(lambda m: _THAY[m.group(0)], t)

def kiem(ten: str, t: str, van_ban: bool = False) -> None:
    m = CAM.search(t) or (CAM_VB.search(t) if van_ban else None)
    if m: sys.exit(f"CON TEN NOI BO trong {ten}: '{m.group(0)}' ... {t[max(0, m.start()-60):m.end()+60]!r}")

# ------------------------------------------------------------------------------------------------------------------------------------------
# 03/12/2026 (P24 freeze, anh Van): BOOK-LAYER release = paper 24 Section 3.3 layer 1, CC BY-NC 4.0.
# Run: python package_dataset.py --book-layer <out_dir> [<release_name>]   (folder, not zip; every file listed in MANIFEST.sha256)
# Kept: active rows of the four books (edition codes below) in the TM core (13 node tables, 18 relation tables) and the book detail tables.
# Left out: web layer (TRACUUDUOCLIEU / book TCDL), MM vocabularies (ICD-10 VN, ICD-11, HPO, ATC, PubMed, trials), MoH standard lists,
# bridge and governance tables (except the referenced Actor rows and a value-free AuditLog), Neo4j files, page records, page images,
# and every verbatim / passage column (DROP_* below). SymMap: identifiers only (TMHerbSinoName.symmap_herb_id).
BOOK_EDITIONS = ("NDTH_TT501", "HNGTYT_TT501", "HNTY", "DTL")
BOOK_BOOKS = {"BT", "I", "II", "III", "IV", "V", "VI", "VII", "VIII", "IX", "X", "HN", "HNTY", "DTL"}
WEB_EDITION, WEB_BOOK = "TRACUUDUOCLIEU", "TCDL"
CORE_NODES = ("TMFormula", "TMHerb", "TMIndication", "TMProcedure", "TMEditorialNote", "TMCondition", "TMPattern", "TMSymptom",
              "TMSymptomConcept", "TMHerbConcept", "TMConditionConcept", "TMTheory", "TMMeridian")
CORE_RELS = ("COMPOSED_OF", "TREATED_BY", "VARIANT_OF", "CONTRADICTS", "REFERS_TO", "ANNOTATES", "FOLLOWS_METHOD", "PART_OF_CHAPTER",
             "PATTERN_OF", "NORMALISED_TO", "HAS_SYMPTOM", "SUBSTITUTE_FOR", "ENTERS_MERIDIAN", "ACTS_ON_MERIDIAN", "INTERACTS_WITH",
             "INDICATED_FOR", "LISTED_IN_BOOK_CHAPTER", "LISTED_IN_INDEX_GROUP")
BOOK_DETAIL = ("TMProhibition", "TMDose", "TMProcedureStep", "TMToxicHerbProcessingStep", "TMEditorialFootnote", "TMHerbSinoName",
               "TMDiagnosis", "TMPrevention", "TMAfterUse", "TMTreatmentPrinciple", "TMPlate", "CrossReference", "SourceSection",
               "TMText", "TMTextSection", "Verification")
DROP_ALL = {"verbatim", "condition_verbatim", "gist"}
DROP_COLS = {"TMFormula": {"full_name", "other_clauses", "form"}, "TMHerb": {"part_used_text", "actions", "glossary_processing"},
             "TMIndication": {"full_name", "printed_title", "promised_outcome", "other_clauses", "advice"}, "TMEditorialNote": {"name", "full_name"},
             "TMCondition": {"cause", "prognosis"}, "TMPattern": {"printed_title", "mechanism"}, "TMTheory": {"printed_title", "entities"},
             "TMMeridian": {"pathway", "agitation_signs", "generated_signs", "dietary_advice"}, "TMProhibition": {"mechanism"},
             "TMDose": {"value"}, "TMProcedureStep": {"detail"}, "TMToxicHerbProcessingStep": {"detail"}, "TMEditorialFootnote": {"annotated_term"},
             "TMDiagnosis": {"description"}, "TMPrevention": {"description"}, "TMPlate": {"caption"},
             "TMHerbSinoName": {"symmap_pinyin", "symmap_chinese_name", "symmap_latin_name"}}
KEEP_REASON = {"LISTED_IN_INDEX_GROUP", "LISTED_IN_BOOK_CHAPTER"}   # loader notes (index names, entry page); elsewhere `reason` quotes the entry
ACTOR_COLS = ("node_id", "kind", "display_name", "affiliation", "orcid", "url", "created_by", "created_date", "updated_by", "updated_date", "record_status")
RE_RANGE = re.compile(r"tr\.\s*(\d+)\s*[–-]\s*(\d+)")

def _read(name):
    csv.field_size_limit(10 ** 9)
    with open(BANG / f"{name}.csv", encoding="utf-8-sig", newline="") as f:
        r = csv.DictReader(f); return list(r.fieldnames or []), list(r)

def book_layer_release(out: Path, name: str) -> None:
    import hashlib, shutil, subprocess
    if out.exists() and any(out.iterdir()): sys.exit(f"{out} exists and is not empty")
    (out / "csv").mkdir(parents=True, exist_ok=True)
    act = lambda rs: [r for r in rs if r.get("record_status", "active") != "deprecated"]
    tables, added, dropped, counts = {}, {}, {}, {}
    # relations: book rows kept, web rows only used to find web-only nodes
    book_touch, web_touch = set(), set()
    for t in CORE_RELS:
        cols, rs = _read(t); rs = act(rs)
        bad = {r["edition_id"] for r in rs} - set(BOOK_EDITIONS) - {WEB_EDITION}
        if bad: sys.exit(f"{t}: unknown edition codes {bad}")
        for r in rs: (web_touch if r["edition_id"] == WEB_EDITION else book_touch).update((r["source_id"], r["target_id"]))
        keep = [dict(r) for r in rs if r["edition_id"] in BOOK_EDITIONS]
        cols = [c for c in cols if c not in DROP_ALL]
        for r in keep:
            m = RE_RANGE.search(r.get("reason", "")); r["page_range"] = f"{m.group(1)}-{m.group(2)}" if m else ""
            r["part_specific"] = "1" if "bộ phận" in r.get("reason", "") else "0"
        i = cols.index("page") + 1; cols[i:i] = ["page_range", "part_specific"]; added[t] = ["page_range", "part_specific"]
        if t not in KEEP_REASON and "reason" in cols: cols.remove("reason"); dropped[t] = ["reason"]
        tables[t] = (cols, keep)
    # nodes: touched by a book edge, or isolated and not marked as web
    def web_marked(r):
        return WEB_BOOK in r["node_id"] or r.get("vocab_type") == "trang_web" or r.get("needs_review", "").startswith("tcdl")
    for t in CORE_NODES:
        cols, rs = _read(t)
        keep = [r for r in act(rs) if r["node_id"] in book_touch or (r["node_id"] not in web_touch and not web_marked(r))]
        dropped[t] = sorted(set(cols) & (DROP_ALL | DROP_COLS.get(t, set())))
        tables[t] = ([c for c in cols if c not in dropped[t]], keep)
    # detail tables of the four books
    for t in BOOK_DETAIL:
        cols, rs = _read(t)
        def is_book(r):
            if r.get("edition_id"): return r["edition_id"] in BOOK_EDITIONS
            return r.get("book", "") in BOOK_BOOKS
        keep = [r for r in act(rs) if is_book(r)]
        dropped[t] = sorted(set(cols) & (DROP_ALL | DROP_COLS.get(t, set())))
        tables[t] = ([c for c in cols if c not in dropped[t]], keep)
    released = {r["node_id"] for t in CORE_NODES for r in tables[t][1]}
    blanked = {}
    for c in ("herb_id", "concept_id"):   # DTL table VII rows linked to web-only herb nodes / concepts: keep the row, blank the link
        for r in tables["TMHerbSinoName"][1]:
            if r.get(c) and r[c] not in released: r[c] = ""; blanked[c] = blanked.get(c, 0) + 1
    cols, rs = _read("Source"); herbs = tables["TMHerb"][1]
    src_keep = set(BOOK_EDITIONS) | {"SYMMAP_V2"} | ({"GBIF_BACKBONE"} if any(r.get("gbif_key") for r in herbs) else set())
    tables["Source"] = (cols, [r for r in act(rs) if r["edition_id"] in src_keep])
    cols, rs = _read("AuditLog")
    tables["AuditLog"] = ([c for c in cols if c not in ("old_value", "new_value")],
                          [r for r in rs if r["table_name"] in tables and WEB_BOOK not in r["row_id"] and WEB_EDITION not in r["row_id"]])
    dropped["AuditLog"] = ["old_value", "new_value"]
    ref = {r[c] for _, (cs, rr) in tables.items() for r in rr for c in ("created_by", "updated_by", "actor_id") if c in cs and r.get(c)}
    cols, rs = _read("Actor")
    tables["Actor"] = ([c for c in ACTOR_COLS if c in cols], [r for r in rs if r["node_id"] in ref])
    dropped["Actor"] = sorted(set(cols) - set(ACTOR_COLS))
    for t, (cs, rr) in sorted(tables.items()):
        buf = io.StringIO(); w = csv.DictWriter(buf, fieldnames=cs, lineterminator="\n", extrasaction="ignore"); w.writeheader(); w.writerows(rr)
        kiem(f"csv/{t}.csv", buf.getvalue()); (out / "csv" / f"{t}.csv").write_text("\ufeff" + buf.getvalue(), encoding="utf-8", newline="\n"); counts[t] = len(rr)
    # dictionary: registry rows of the released tables / columns, code lists they use
    _, TT = _read("00_Tables"); _, CC = _read("00_Columns"); ccol, CL = _read("00_CodeLists")
    TT = [dict(r, rows=str(counts[r["table"]])) for r in TT if r["table"] in tables]
    kept_cols = {t: set(cs) for t, (cs, _) in tables.items()}
    CC2 = [r for r in CC if r["table"] in tables and r["column"] in kept_cols[r["table"]]]
    for t, extra in added.items():
        for c in extra:
            CC2.append({"table": t, "column": c, "type": "TEXT" if c == "page_range" else "BOOLEAN", "not_null": "0", "primary_key": "0",
                        "meaning_en": "first-last printed page of the entry, taken from the loader note (release column)" if c == "page_range"
                        else "1 = the loader note says the fact concerns one part of the plant or animal only (release column)"})
    lists = {r["code_list"] for r in CC2 if r.get("code_list")}
    CL2 = [dict(r) for r in CL if r["column_en"] in lists and not re.search(r"tracuuduoclieu|TCDL|web page", r.get("meaning_en", ""), re.I)]
    for r in CL2:
        if r["column_en"] == "acquisition" and r["code"] == "trich_tay":
            r["meaning_en"] = "transcribed by a language model from page images (legacy code name; no fact was transcribed by hand)"
    for fn, (cs, rr) in (("00_Tables", (list(TT[0]), TT)), ("00_Columns", (list(CC[0]), CC2)), ("00_CodeLists", (ccol, CL2))):
        buf = io.StringIO(); w = csv.DictWriter(buf, fieldnames=cs, lineterminator="\n", extrasaction="ignore"); w.writeheader(); w.writerows(rr)
        kiem(f"csv/{fn}.csv", buf.getvalue()); (out / "csv" / f"{fn}.csv").write_text("\ufeff" + buf.getvalue(), encoding="utf-8", newline="\n")
    dd = ["# Data dictionary (book-layer release)", "", "One section per file in `csv/`. Types: TEXT, INTEGER, REAL, BOOLEAN (0/1), DATE (ISO). "
          "Coded columns list their code list; the codes are in `csv/00_CodeLists.csv`.", ""]
    for t in sorted(tables):
        meta = next((r for r in TT if r["table"] == t), {})
        dd += [f"## {t}", "", f"{meta.get('domain', '')} {meta.get('kind', '')}, {counts[t]:,} rows." +
               (f" Columns removed for the release: {', '.join(dropped[t])}." if dropped.get(t) else ""), "",
               "| column | type | code list | meaning |", "|---|---|---|---|"]
        for r in (r for r in CC2 if r["table"] == t):
            dd.append(f"| {r['column']} | {r.get('type', '')} | {r.get('code_list', '') or ''} | {(r.get('meaning_en') or '').replace('|', '/')} |")
        dd.append("")
    commit = subprocess.run(["git", "-C", str(K), "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()
    n_edges = sum(counts[t] for t in CORE_RELS); n_nodes = sum(counts[t] for t in CORE_NODES)
    readme = f"""MedicineKG book layer, release {name}
Van Thieu. Generated from repository commit {commit} by package_dataset.py --book-layer.

WHAT THIS IS
The facts that a multimodal language model transcribed from page images of four printed Vietnamese medical books, loaded by a
deterministic loader into a graph: herbs, formulas, indications, symptoms, diseases and meridians, the relations stated between them,
doses, and the printed coordinates of every fact (edition code, volume, chapter, entry number, order within the entry, page).
Books (edition codes): NDTH_TT501 = Nam Duoc Than Hieu (Tue Tinh; Medical Publishing House, 2007), books BT and I-X;
HNGTYT_TT501 = Hong Nghia Giac Tu Y Thu (same 2007 edition), book HN; HNTY = Hoat Nhan Toat Yeu (Hoang Don Hoa; 1980), book HNTY;
DTL = Do Tat Loi, Nhung cay thuoc va vi thuoc Viet Nam (Medical Publishing House, 2004), book DTL. Full references: csv/Source.csv.
Counts: {n_nodes:,} nodes in {len(CORE_NODES)} node tables, {n_edges:,} edges in {len(CORE_RELS)} relation tables (active rows only),
{sum(counts[t] for t in BOOK_DETAIL):,} rows in {len(BOOK_DETAIL)} detail tables. Per-table counts: csv/00_Tables.csv.

WHAT IS NOT IN THIS RELEASE
- Verbatim text, entry-level excerpts, page records and page images. Every column that holds a passage of the printed text was removed
  (listed per table in DATA_DICTIONARY.md). Names of herbs, formulas, diseases and symptoms, chapter headings and printed dose strings
  (COMPOSED_OF.quantity) are kept: they are the facts.
- The web layer (edition code TRACUUDUOCLIEU): its edges, and nodes reached only through it. No written permission is held.
- Modern-medicine vocabularies (ICD-10 Vietnamese edition, ICD-11, HPO-based symptoms, ATC drugs, PubMed and ClinicalTrials.gov records):
  each has its own terms; download them from the issuing bodies. This package ships no download script for them.
- Ministry of Health lists and the candidate U-code layer, the bridge pilot (correspondences, claims) and the governance tables.
- SymMap content other than its herb identifiers (TMHerbSinoName.symmap_herb_id).
- Links from DTL table VII rows to nodes that exist only in the web layer: TMHerbSinoName herb_id blanked in {blanked.get("herb_id", 0)} rows,
  concept_id in {blanked.get("concept_id", 0)} rows (the rows themselves are kept).
- Rows with record_status = deprecated. Since schema v20 the DTL table VIII rows (herb to disease group) are in LISTED_IN_INDEX_GROUP
  and the herb-to-chapter rows in LISTED_IN_BOOK_CHAPTER; neither is a statement of indication.

COLUMNS ADDED FOR THE RELEASE
- page_range (relation tables): first-last printed page of a multi-page entry, from the loader note that the release drops. In DTL the
  `page` column is the entry-start page; read the whole range.
- part_specific (relation tables): 1 when the fact concerns one part of the plant or animal only (the part name is not released).
- Code acquisition = trich_tay means "transcribed by a language model from page images"; the code name is a legacy label.

FILES
csv/                 one UTF-8 (BOM) file per table; 00_Tables.csv, 00_Columns.csv, 00_CodeLists.csv = registry of what is here
DATA_DICTIONARY.md   every released column with type, code list and meaning
LICENSE.txt          terms (data CC BY-NC 4.0; documentation CC BY 4.0)
CHANGES.txt          changes in this release
MANIFEST.sha256      SHA-256 of every other file (sha256sum -c MANIFEST.sha256)

Code (loader, schema, checks): https://github.com/thieuanhvan/medicinekg (MIT licence), commit {commit}.
"""
    lic = """Data (everything in csv/): Creative Commons Attribution-NonCommercial 4.0 International (CC BY-NC 4.0).
Legal code: https://creativecommons.org/licenses/by-nc/4.0/legalcode
Summary: https://creativecommons.org/licenses/by-nc/4.0/

Documentation written by the authors (README.txt, DATA_DICTIONARY.md, CHANGES.txt, csv/00_*.csv, csv/AuditLog.csv):
Creative Commons Attribution 4.0 International (CC BY 4.0), https://creativecommons.org/licenses/by/4.0/legalcode

Attribution: Van Thieu. MedicineKG book layer, release """ + name + """.
The printed books remain the works of their authors, translators and publishers. This release contains facts and source coordinates
only, no text of the books. Any book will be withdrawn from the release if its rights holders object.
"""
    changes = f"""{name} (frozen 2026-12-03, repository commit {commit}, schema v20)
- First book-layer release, prepared for paper 24 (objective validation runs on this graph version).
- DTL table VIII rows (herb to disease group, 1,449) moved from INDICATED_FOR to LISTED_IN_INDEX_GROUP; DTL herb-to-chapter rows (753)
  to LISTED_IN_BOOK_CHAPTER. Neither is an indication.
- Advice clauses in entry titles (khong nen / cho ...) kept apart from symptoms; dose parser fixes; 11 missing prohibitions added;
  toxicity_flag on herbs, safety_class on prohibitions, TMToxicHerbProcessingStep; veterinary and square-bracket tags.
- Web layer, modern vocabularies, MoH lists, bridge and governance tables, verbatim columns and deprecated rows left out (README.txt).
"""
    for fn, txt in (("README.txt", readme), ("LICENSE.txt", lic), ("CHANGES.txt", changes), ("DATA_DICTIONARY.md", "\n".join(dd) + "\n")):
        kiem(fn, txt); (out / fn).write_text(txt, encoding="utf-8", newline="\n")
    files = sorted(p for p in out.rglob("*") if p.is_file() and p.name != "MANIFEST.sha256")
    man = "".join(f"{hashlib.sha256(p.read_bytes()).hexdigest()}  {p.relative_to(out).as_posix()}\n" for p in files)
    (out / "MANIFEST.sha256").write_text(man, encoding="utf-8", newline="\n")
    size = sum(p.stat().st_size for p in out.rglob("*") if p.is_file())
    print(f"-> {out}: {len(files) + 1} files, {size / 1e6:.1f} MB; nodes {n_nodes:,}, edges {n_edges:,}; "
          f"MANIFEST sha256 {hashlib.sha256(man.encode()).hexdigest()}")

if __name__ == "__main__" and len(sys.argv) > 2 and sys.argv[1] == "--book-layer":
    book_layer_release(Path(sys.argv[2]), sys.argv[3] if len(sys.argv) > 3 else "p24_v1_20261203"); sys.exit(0)

if __name__ == "__main__":
    ngay = sys.argv[1] if len(sys.argv) > 1 else f"{datetime.datetime.now():%Y%m%d_%H%M}"   # 15/09 21:40: ten goi luon co YYYYMMDD_HHMM (gio may); tham so de ghi dau thoi gian khac
    out = K / "data" / "release" / f"medicinekg_dataset_v17_{ngay}.zip"   # 16/09/2026: ten goi mang so phien ban luoc do (v8) + dau gio (general rule §2/§2.1); out.parent.mkdir(exist_ok=True)
    import csv as _csv, collections as _c
    sys.path.insert(0, str(K)); from schema_names import NHAN, QUAN_HE
    def _n(f): return sum(1 for _ in _csv.DictReader(open(f, encoding="utf-8-sig")))
    tm_nut = sum(_n(BANG / f"{x}.csv") for x in NHAN.values()); tm_canh = sum(_n(BANG / f"{x}.csv") for x in QUAN_HE.values())
    tep_bang = sorted(p for p in BANG.glob("*.csv") if not p.stem.startswith("00_")); co_du_lieu = sum(1 for p in tep_bang if _n(p) > 0)
    neo_nut = sum(_n(p) for p in (NEO / "nodes").glob("*.csv")); neo_canh = sum(_n(p) for p in (NEO / "rels").glob("*.csv"))
    neo_nhan = sum(1 for p in (NEO / "nodes").glob("*.csv") if _n(p) > 0); neo_kieu = sum(1 for p in (NEO / "rels").glob("*.csv") if _n(p) > 0)
    mm = {x: _n(BANG / f"{x}.csv") for x in ("MMDisease", "MMSymptom", "MMClinicalEvidence")}
    readme = f"""MedicineKG dataset - one shared dataset in three domains: TM (traditional medicine), MM (modern medicine) and Bridge (correspondences with provenance) - Thieu Anh Van, medicinebridge.org
TM domain, this release: Nam Duoc Than Hieu (Tue Tinh; Medical Publishing House, Hanoi, 2007 reprint) - {tm_nut:,} nodes - {tm_canh:,} relationships - {len(NHAN)} node labels - {len(QUAN_HE)} relationship types - 15 detail tables (populated from the book;
plus the second work in the same edition, Hong Nghia Giac Tu Y Thu, source HNGTYT_TT501: author-asserted name pairs on NORMALISED_TO and 4 SUBSTITUTE_FOR edges;
plus, since v10, the third work Hoat Nhan Toat Yeu (Hoang Don Hoa, 16th c.; Medical Publishing House, Hanoi, 1980), source HNTY, book HNTY: 201 formulas, 57 variants, 64 chapters, 25 nourishing-life propositions;
plus, since v11, the first web source tracuuduoclieu.vn (Institute of Medicinal Materials, MoH; structured extracts with the site's agreement), source TRACUUDUOCLIEU, book TCDL: 1,453 herb pages, 108 formulas, 27 use topics;
plus, since v13, Do Tat Loi, 'Nhung cay thuoc va vi thuoc Viet Nam' (Medical Publishing House, 2004), source DTL, book DTL: 753 monographs as facts (DTL_<no>), 927 printed prescriptions, tables VII (Sino-Vietnamese names), VIII (by disease group) and IX (by TM property)),
plus the MM ontology (MM*.csv, 9 labels; loaded by script from reference standards: MMDisease {mm['MMDisease']:,} = ICD-10 Vietnamese edition 15,826 (MoH Decision
4469/QD-BYT 2020) + ICD-11 MMS 2025-01 36,155 (WHO) + pilot ids; MMSymptom {mm['MMSymptom']:,} = HPO; MMClinicalEvidence {mm['MMClinicalEvidence']} = PubMed abstracts cited by the pilot; codes, labels and
hierarchy only - not clinical knowledge; MMDrug 6,772 = WHO ATC/DDD via ChEMBL atc_class, five levels with parent_id) and the Bridge ontology (Correspondence, TCMHerbConcept = the SymMap TCM herb the Vietnamese herb is matched to (bridge pivot, not a
biomedical class), SourceClaim, TargetClaim, Item, EvidenceScope, Assessment, SupportPackage, ClaimLevel, ... and relationship types SUBJECT, OBJECT, HAS_*, ASSERTED_IN, ABOUT, COUNTER, CITES) as designed in the schema: tables that already have
data come from the 13-correspondence pilot; the others ship with headers only so that every planned table is visible (see csv/00_SchemaMapping_MM_Bridge.csv).
{len(tep_bang)} tables in total ({co_du_lieu} with data, {len(tep_bang) - co_du_lieu} header-only by design). Neo4j store after import: {neo_nut:,} nodes - {neo_canh:,} relationships - {neo_nhan} labels - {neo_kieu} relationship types.
Sort the csv/ folder by name: TM* = traditional medicine, MM* = modern medicine, the rest = bridge and detail tables.
Table and column names are the English schema names; cell content is Vietnamese as printed; method codes are explained in csv/00_CodeLists.csv.

PHYSICAL SCHEMA - FROZEN FOR DEVELOPMENT (16 Sep 2026, schema v9 = v8 physical schema + national herb standard + provenance / audit on every table): start here if you are building on the data.
schema/medicinekg_schema.json        every table: columns in order, type (TEXT / INTEGER / REAL / BOOLEAN 0|1 / DATE ISO), NOT NULL, primary key,
                                     foreign keys (polymorphic ones list the allowed node labels), code list per coded column, from/to labels of every
                                     relationship type, English meaning of every column; plus prefixes and code lists
schema/medicinekg_schema.sql         the same as SQL DDL (SQLite dialect; PostgreSQL-compatible) - _Node(node_id, label) is the registry relationship rows point to
schema/medicinekg_neo4j_constraints.cypher   uniqueness constraints (common label MKG + one label per node table) and the relationship-type registry
schema/medicinekg_data_dictionary_en.md      the data dictionary in English, table by table
csv/00_Tables.csv, csv/00_Columns.csv, csv/00_Prefixes.csv   the same declaration as flat CSV (table registry, column registry, CURIE prefixes)
sqlite/medicinekg.sqlite             all {len(tep_bang)} tables loaded through that DDL, PRAGMA foreign_key_check clean - one file you can query at once
                                     (view _Overview lists tables and row counts). Built and verified by check_physical.py in the repository: header = declaration,
                                     types, NOT NULL, primary keys unique, every foreign key resolves to an allowed label, every coded value in its code list.
fixtures/                            sample Assessment / Actor / ASSESSED_BY / BY / AuditLog rows for building the review app (actor:demo, round 0,
                                     rationale marked DEMO) - NOT data; csv/Assessment.csv stays empty until a real expert round is loaded
Keys: node tables - node_id (unique across ALL node tables; one graph). Relationship tables - (source_id, target_id), ENTERS_MERIDIAN and ACTS_ON_MERIDIAN (source_id, target_id, role).
Detail tables - id (deterministic: <formula>_DOSE01, AU_<book>_<page>_01, CORR_<condition>_<herb>_<edition>_01 ...), or the natural key (Source.edition_id,
TMText.book, TMTextSection.pdf_page, CrossReference.source_id, Verification.verification_id). Detail rows that name a chapter also carry condition_id -> TMCondition.
Every column of every table is present in every release even when empty (scientific_name, plant_family ...); an empty cell means NULL.
Identifiers are CURIEs where they cross the graph boundary (Correspondence.subject_id = ndth:<node_id>, object_id = symmap:/icd10:, author_id = actor:tav);
the prefix table gives the IRI base https://medicinebridge.org/id/ . Node ids themselves are stored without prefix.

csv/         one file = one table (node label / relationship type / detail table), UTF-8 with BOM (opens in Excel);
             00_SchemaMapping.csv (table name <-> internal code), 00_ColumnMapping.csv (column meaning), 00_CodeLists.csv, README.md (data dictionary),
             medicinekg_tables.xlsx (every table as one sheet)
neo4j/nodes/, neo4j/rels/   neo4j-admin import files (:ID/:LABEL/:START_ID/:END_ID/:TYPE headers, no BOM); neo4j/detail/ = the 15 detail tables
neo4j/import.sh             neo4j-admin database import (Neo4j 5 / 2025.x): run inside neo4j/, then CREATE DATABASE medicinekg
neo4j/load_csv.cypher       alternative: LOAD CSV into a running database (put neo4j/ under <NEO4J_HOME>/import)
neo4j/check.cypher          expected counts and check queries after loading (MKG label on every node, TM edge provenance, Bridge cardinality)
neo4j/                       property types follow the schema: headers carry :int / :float (page:int, quantity_min:float, role_stated:int = boolean 0|1); load_csv.cypher converts explicitly
neo4j/dump/medicinekg.dump        ready-made dump (neo4j-admin database load medicinekg --from-path=dump) - ENTERPRISE >= 2025.12 only (block format); Community: use import.sh
csv/witness/  tracuuduoclieu_tieu_duong.csv - a STRUCTURED SAMPLE of one Vietnamese web source (tracuuduoclieu.vn, Institute of Medicinal Materials):
             the herb pages the site files under the topic "Benh tieu duong" (name, other names, scientific name, family, one-sentence uses, dose sentence,
             topics, URL, date). Short factual extracts with attribution; the site states no licence, so no page text is redistributed. The full
             structured inventory of the site (4 sections: 4,059 medicinal plants, 1,453 materia medica, 108 formulas, 27 topics; robots.txt respected)
             is kept in the repository folder data/sources/web/tracuuduoclieu/ and is NOT loaded into the dataset yet (comparison report doi_chieu_*.md there).
             Registered as Source TRACUUDUOCLIEU. Of the diabetes herbs none coincides with the 45 herbs of the NDTH wasting-thirst chapter,
             hence no Corroboration row - the gap between the modern list and the classical chapter is itself a finding.
csv/vocab/    the three heuristic vocabularies behind NORMALISED_TO (variant -> concept, with the rule used and a needs-review flag): symptom_*, herb_*, condition_*;
             in the graph the same information is TMSymptom/TMHerb/TMCondition -[NORMALISED_TO]-> TMSymptomConcept/TMHerbConcept/TMConditionConcept
standards/original/          the official MoH documents behind the national standard tables, unchanged (xlsx + pdf; Decisions 7603/2018, 2552/2025,
                             3080/2025, 4469/2020 and their appendices; SHA256SUMS.txt; README.md lists provenance) - administrative documents of the
                             State are outside copyright (Law on Intellectual Property, Art. 15); WHO / HPO / ChEMBL material is NOT shipped (own licences)
studio/medicinekg_studio_tieu_khat.json   the Tieu khat (wasting-thirst) chapter subgraph, 153 nodes / 165 links, in the MEDICINEKG Studio JSON format
docs/schema_spec_vi_v17.md, docs/schema_en_v17.md   the schema specification (Vietnamese master, English summary) as of this release; docs/review_app_contract.md = data contract v2 for the expert review app (CIViC-shaped lifecycle); docs/schema/ = the physical schema above
Identifiers: node ids carry the coordinates of the item in the work, e.g. CHUNG_TIEU_KHAT_QV_M03_P12 = book V, chapter Tieu khat, entry 3, formula 12 (P = phuong).
Source of truth and generating code: https://github.com/thieuanhvan/medicinekg

PROVENANCE AND AUDIT (schema v9, 16 Sep 2026): EVERY table except AuditLog carries created_by, created_date, updated_by, updated_date and
  record_status (active / deprecated - rows are never deleted). *_by, author_id and actor_id reference csv/Actor.csv (actor:assistant = the AI
  assistant that read the page images, wrote the page records and ran every loader under the direction of Thieu Anh Van; actor:tav = the student;
  actor:designer = the pilot design team; actor:app = the review application; experts will be actor:<code>). created_date of book-derived rows = the
  date the page record was written (date precision - no invented clock time); external standards = access date; Bridge pilot = pilot date; updated_*
  equal created_* until a row is changed. A REVIEW IS AN UPDATE: when an expert confirms a row, updated_by / updated_date become the expert and the
  time, and the kind of change lives in csv/AuditLog.csv (action review / update / deprecate / insert; one row per table per loader run with the git
  commit, one row per expert change). The checker refuses a reviewed row (evidence = reviewer, or any Assessment) without its review log row.
  Edge-level source coordinates (edition_id, book, chapter, entry_no, order_no, page) and the acquisition code are unchanged.

LICENCE (15 Sep 2026): facts in every table (formulas, herbs, indications, doses, prohibitions, correspondences, verdicts) CC BY 4.0; the 2007 edition's
  editorial footnotes are shipped as EditorialFootnote.gist (a short summary written by the assistant) with page coordinates, never verbatim; page
  records, page images and the raw SymMap tables are not distributed. Licence of the generating code: see the repository.

CHANGES (newest first; full log in docs/design_log.md of the repository):
  2026-12-03 - schema v20, P24 loader fixes: Do Tat Loi table VIII rows (herb -> disease group, 1,449) moved from INDICATED_FOR to
             LISTED_IN_INDEX_GROUP, and the herb -> book chapter rows (753) to LISTED_IN_BOOK_CHAPTER; both record that the book lists the
             herb there, not an indication sentence. The old INDICATED_FOR rows stay in the table as record_status = deprecated. The
             INDICATED_FOR counts in older entries below include these rows. Also: advice clauses in titles kept apart (loi_dan), dose
             parsing fixes, 11 missing prohibitions added, toxicity_flag / safety_class on herbs, TMToxicHerbProcessingStep.
  2026-09-18 17:05 - Do Tat Loi body text complete: all 753 monographs of 'Nhung cay thuoc va vi thuoc Viet Nam' (2004; 23 chapters, printed pp. 30-1050)
             read from the scan by the assistant and recorded as facts (never verbatim; sections A-D description / distribution / chemistry / pharmacology
             skipped): TMHerb DTL_<no> = one node per monograph (753: other names, scientific name, family, part used, nature-taste-meridian line, actions,
             printed pages; NORMALISED_TO the herb concept by entry_name / scientific_name 350, several candidates needs_review 225, no match dtl_khong_khop
             178), chapter nodes BENH_DTL_CH_<n> (book sections, not disease names), INDICATED_FOR 6,331 (753 herb -> chapter + 5,578 herb -> printed
             symptom / condition), TMFormula PHUONG_DTL_<no>_<n> 927 printed prescriptions with TMIndication + COMPOSED_OF 2,122 (1,592 with gram quantities,
             multi-valued route), SourceSection short gists. 916 new TMHerb nodes needs_review dtl (prescription ingredients / table IX only). Table IX
             'by TM property' (251 rows) -> TMUseTopic dtl:class:* (18 classes + 23 sub-classes) + TAGGED_WITH 432 (evidence author_table). Scan lacks
             printed p. 1016 (entry 721 description only). Neo4j 106,594 nodes / 52,764 relationships (incl. the new Release node).
  2026-09-18 10:40 - all 58 pending vocabulary proposals decided by the assistant (decided_by actor:assistant, still proposals, not reviewer decisions):
             19 Do Tat Loi disease groups -> concept (14 merged as narrower/equivalent, 5 kept as their own concept -> 237 TMConditionConcept) and 39
             Sino-Vietnamese synonym rows -> MoH U codes (36 accepted, 3 with a corrected MoH name, 3 'no MoH equivalent'). STANDARDISED_AS for condition
             concepts 796 -> 921 edges; 136/233 condition concepts carry a U code. Neo4j 99,512 nodes / 38,448 relationships (incl. the new Release node).
  2026-09-22 10:50 - v17, seventh package (end of day): the 'Bo phan dung' section of 736 tracuuduoclieu.vn pages -> part_used codes + text on
             729 pages (the crawl column had 7); herb names with a part used 38 -> 48 %. Neo4j 117,281 / 67,097.
  2026-09-22 10:25 - v17, sixth package: the 'Tinh vi' / 'Quy kinh' sections of 752 tracuuduoclieu.vn herb pages (sections.csv, unused so far)
             parsed with the same rule as Do Tat Loi: nature / flavour on 705 pages, ENTERS_MERIDIAN +462 (role vao, several quoted sources
             merged), CLASSIFIED_AS via_meridian 1,051 -> 1,532; SourceSection keeps both sections verbatim. Herb names with nature or flavour
             16 -> 26 %. Queue formula_standard_review_<stamp>.csv: 10 MoH-formula / dataset-formula pairs with Jaccard >= 0.75 on Appendix V
             herb ids (Tu vat dao hong thang = Hong Nghia's Tu vat thang kinh be variant applied as heuristic 0.6). Neo4j 117,280 / 67,097.
  2026-09-22 09:55 - v17, fifth package: Do Tat Loi's 'Tinh vi quy kinh' sentence (312 monographs) parsed into TMHerb.nature / flavour / toxicity
             (305 / 307 / 113; the book's own words: on, han, binh, luong, nhiet; Sino-Vietnamese flavour names mapped) and ENTERS_MERIDIAN 551
             edges with the new role 'vao' (affinity stated, no action), from which CLASSIFIED_AS via_meridian grows 500 -> 1,051. Review queue
             formula_ingredient_review_<stamp>.csv for the 16 unmatched Appendix VI ingredient names (13 assistant proposals applied as
             heuristic 0.6 edges -> HAS_INGREDIENT 2,665, 97.5 %; 3 left to the expert). Neo4j 117,279 / 66,134.
  2026-09-22 09:15 - v17, fourth package: HAS_INGREDIENT (TMFormulaStandard -> TMHerbStandard): the 2,577 printed ingredient rows of the 522 MoH
             formulas (Decision 3080 App. VI) matched to the 442 MoH herb entries of App. V by name / alias (moh_name 0.9 / 0.8 / 0.6) or by
             name inside a part / state phrase (root_name 0.7: Re co xuoc -> Co xuoc, Sinh hoang ky -> Hoang ky) - 2,633 edges, 96 % of the rows,
             223 herb entries used; dataset herb concepts reach them through STANDARDISED_AS. TMTreatmentPrinciple.method_standard_id (9 of 223
             book methods equal an App. IV method). App. V entry Duong quy now parsed with its four printed aliases. Neo4j 117,278 / 65,000.
  2026-09-22 08:45 - v17, third package: every remaining appendix of MoH Decisions 2552 and 3080 loaded as a standard table (7 new tables, 121 in all):
             TMSymptomStandard 1,451 (symptoms by clinical pattern, App. I/3080; 259 STANDARDISED_AS edges from 55 symptom concepts), TMFormulaStandard 522
             (formulas by pattern, App. VI/3080: 192 classical, 142 'doi phap lap phuong', 126 empirical, 13 external, 8 thuoc nam, 41 placeholders; printed
             ingredients kept verbatim; 104 edges from 36 dataset formulas to 10 classical names), TMAcupointStandard 1,630 (App. III/2552: 447 points with
             SNOMED CT + left/right/both rows; all 361 WHO points linked by code, evidence who_code 0.95; 86 extra / auricular / Jiaji points beyond WHO),
             TMExamFindingStandard 57 (tongue 39 + pulse 18, App. II-III/3080), TMTreatmentMethodStandard 77 (App. IV/3080), TMTechniqueStandard 925
             (App. IV/2552; 11 starred rows). The original MoH files (xlsx + pdf, 25 files, SHA-256) are now shipped under standards/original/.
             Neo4j 117,276 nodes / 62,366 relationships.
  2026-09-22 06:20 - v17, second package: formula roles re-derived by the rule calibrated on a 100-formula sheet (433 COMPOSED_OF edges scored by the
             assistant against the code-list definitions; machine role right 78.1 %): vehicles (water, wine, vinegar, oil) -> do_dung, binders -> ket_dinh,
             procedure materials -> nhien_lieu, the only substance -> tac_nhan, else hop_thanh (~3,400 edges changed; sheet in data/vocab/, physician
             re-scores on the app). 'thang' = the vehicle the medicine is taken with (lam thang), not a decoction ingredient. Neo4j 112,614 / 61,642.
  2026-09-22 05:50 - v17: evidence codes exact_name (printed name = concept name) and root_name (concept name + part / state / processing
             words) on NORMALISED_TO - machine-verified grades; heuristic edges 7,397 -> 721. Single-word symptom-synonym rules match only the
             word itself, so specific clauses keep their own concept (TMSymptomConcept 3,095 -> 3,446); 23 mis-split herb roots corrected;
             124 new symptom concepts of 21 Sep read (59 grouped, 65 dropped). Indications of Hong Nghia / HNTY / tracuuduoclieu.vn (evening
             21 Sep): HAS_SYMPTOM 2,073, INDICATED_FOR 12,437 (web 4,657); TMDose 2,637 (HN / HNTY / Do Tat Loi usage sentences). Creation
             dates are kept across runs (no drift). Neo4j 112,613 nodes / 61,642 relationships.
  2026-09-21 20:04 - v16, fourth package of the day: the multi-genus herb-concept queue decided (172 concepts whose linked web pages / Do Tat Loi
             entries carried more than one genus: 70 kept as one concept - taxonomic synonyms or one materia medica -, 102 split: 192 NORMALISED_TO
             edges deprecated, the detached pages re-linked by loader block C to species-keyed concepts, e.g. KV_CHIA_VOI_IPOMOEA_TURPETHUM;
             ap_quyet_da_chi runs before block C). TMHerbConcept 3,506 active (dtl 180, tcdl 590), unlinked TMHerb 85. Three condition-synonym
             rows of 18 Sep pointed at names absent from the current Appendix 07 (461 names) -> back to the expert queue. Neo4j 110,319 / 55,455.
  2026-09-21 17:08 - v16, third package of the day: the herb NORMALISED_TO gap closed by scientific name (load_graph block C): web pages and
             Do Tat Loi entries with no concept 919 -> 90. (a) Same genus+species as an already linked page/entry -> same concept, only when that
             concept carries exactly one species (21 edges); (b) remaining Do Tat Loi monographs with a scientific name -> new concept needs_review
             dtl (147); (c) remaining web pages: same species as (b) -> linked (119), else GBIF species-level match -> new concept needs_review
             tcdl (505). TMHerbConcept 2,823 -> 3,454 active; new edges evidence scientific_name, cach_lay suy_dien. Queue of 172 concepts
             whose linked pages carry > 1 genus (homonyms merged by name): data/vocab/herb_concept_multi_genus_20260921_1659.csv.
             App: My Work screen, closed-list columns as comboboxes. Neo4j 110,266 nodes / 55,358 relationships.
  2026-09-21 14:21 - v16, second package: work attribution (updated_by actor:tav + AuditLog update/deprecate/review for every reviewed row);
             symptom_group for all active symptom concepts (155 clause fragments deprecated; 155 printed variants left ungrouped, needs_review 1);
             TMHerb.part_used_text split from part_used, closed lists herb_part / herb_form / herb_state enforced; 00_CodeLists complete (77 lists);
             herb vocabulary queue of 289 items decided (20 merges, 41 concepts deprecated, 350 NORMALISED_TO deprecated, 66 reviewer);
             COMPOSED_OF roles inferred for 9,666 chua_xet edges (hop_thanh / tac_nhan / do_dung / ket_dinh; role_stated 0); Source titles with
             diacritics. Neo4j 109,634 nodes / 54,511 relationships.
  2026-09-21 08:43 - v16: manual review of TMConditionStandard (U codes and TM names). New column needs_review (code moh_in, 9 rows an expert
             must confirm). Names normalised (whitespace, initial capital; printed form kept in note as_printed), two obvious misprints corrected
             (U67.401.2 'Co ttich', U67.242.9 comma), the empty name of U66.402.6 filled ('Phuc chung'), U50.162 'Truong tich' flagged as a suspected
             misprint. Codes issued twice in the official xls resolved by the list's own structure: S13.1-.6 renumbered U67.301.1-.6 (U67.311.1-.3
             returned to S15.1-.3, previously dropped), B70.0 -> U50.781.0. aliases recomputed per exact ICD-10 code (was per U group, which mixes
             sub-codes since v14; 1,934 rows changed). 6 STANDARDISED_AS edges to codes retired by Decision 1978 deprecated. All 4,149 active codes
             resolve to ICD-10 (Vietnamese 2020 edition). 4,154 rows / 4,149 active codes; STANDARDISED_AS 3,150. Release rows v14 and v15 added.
             Same day: TMPatternStandard parent_id (9 nested patterns), sequence = last code segment, names NFC + initial capital
             (as_printed in note); TMConditionStandard shared_code + guideline_name from the disease rows of Decision 2552 App. I (38);
             45 synonym rows (9 proposals for the expert, 36 khong_co) -> STANDARDISED_AS 3,174; TMHerbStandard: duplicated block
             6581830-6581841 noted; check_physical warns on non-NFC strings. MMDisease: ICD-10 dagger/asterisk split off code and
             node_id into code_marker (892), official kcb.vn rows win over pilot labels (-> aliases), names NFC / line breaks collapsed.
             MMSymptom: HPO synonyms moved from note to aliases (11,505). load_graph: web / Do Tat Loi names matched to concepts WITH
             diacritics first (the stripped key made 'Dau' = dau/dau/dau, 'Cay' = cay; 246 wrong NORMALISED_TO edges removed, 94 added ->
             10,311); vocabulary review queue data/vocab/herb_concept_review_20260921_0935.csv (292 items, expert round).
             Neo4j 109,632 nodes / 54,474 relationships.
  2026-09-20 08:58 - v15: TMConditionStandard as AMENDED by Decision 1978/QD-BYT (1 Jul 2026; Appendix 01 amends Appendix 07.1 of Decision 7603 per
             Circular 06/2026/TT-BYT; Appendix 02 lists retired codes). Applied from the public text of the decision (luatvietnam, read 2026-09-20;
             official PDF pending): 23 rows re-targeted to updated ICD-10 codes (e.g. I84 -> K64, A90/A91 -> A97; 4 rows only add dagger/asterisk),
             7 new three-level sub-codes (U50.351.0-2, U54.311.8-9, U63.021.5-6), 5 sub-codes retired (record_status deprecated, kept as rows).
             4,150 rows / 4,145 active codes; 464 TM names unchanged; STANDARDISED_AS 3,149. Table structure unchanged (schema v15 = v14 + this
             addendum). Neo4j 109,627 nodes / 54,604 relationships.
  2026-09-19 17:10 - v14: TMConditionStandard rebuilt from the OFFICIAL Appendix 07 of Decision 7603/QD-BYT (25 Dec 2018; sheets 07.1 list, 07.2 additions,
             07.3 amendment U67.221, 07.4 cancellation U67.222 -> record_status deprecated): 4,143 U codes (1,125 two-level base codes + 3,018 three-level
             sub-codes at ICD-10 four-character level; 464 TM names; ICD dagger/asterisk markers kept in note) instead of the 1,118 codes of the 2016
             spreadsheet used until v13 (139 codes dropped, 107 renamed/re-mapped; 'Nham chung' split into organ-specific names). STANDARDISED_AS (disease
             concepts -> U codes) 3,141 edges. Table structure unchanged (schema v14 = v13 + this addendum). Neo4j 109,620 nodes / 54,596 relationships.
  2026-09-18 10:15 - TMHerbSinoName (new TM detail table, 322 rows): Do Tat Loi table VII 'materia medica by Sino-Vietnamese name' (335 printed names, pp.
             1239-1249) with traditional / simplified Han characters, pharmacopoeial Latin, and the matching SymMap v2 SMHB herb (symmap:<Pinyin> kept as an
             external id in text; match_method chinese_name 213 / latin_genus 11 / none 98); herb_id -> TMHerb (273), concept_id -> TMHerbConcept (264).
             The bridge tables (TCMHerbConcept 9, Correspondence 13) are unchanged. 115 tables. Neo4j graph unchanged except the Release node (99,506 / 38,323).
  2026-09-18 09:45 - schema v13 (structural review before the manual check): domain 'Shared' (Source, SourceSection, CrossReference, Verification, Release);
             11 TM-only detail tables renamed with the TM prefix (TMProhibition, TMDose, TMProcedureStep, TMEditorialFootnote, TMEditorialNote, TMCorroboration,
             TMDiagnosis, TMPrevention, TMAfterUse, TMTreatmentPrinciple, TMPlate; columns unchanged); TMCondition.needs_review. National standards for disease
             names: TMConditionStandard (1,118 MoH U codes = TM disease names bound to ICD-10; Decision 2782/QD-BYT 2015 pilot list, common code set 5084/2015 ->
             7603/2018, referenced by 2552/2025 App. I) and TMPatternStandard (190 coded clinical patterns, 2552/2025 App. I); STANDARDISED_AS now also
             TMConditionConcept -> TMConditionStandard (796 edges: 108 exact names + Sino-Vietnamese synonym proposals, assistant-decided rows at 0.6-0.8, expert
             decisions -> reviewer 0.9) and TMPattern -> TMPatternStandard. New source DTL = Do Tat Loi, 'Nhung cay thuoc va vi thuoc Viet Nam' (2004), table VIII
             'by disease group': 60 TMCondition group nodes, 1,449 INDICATED_FOR edges (herb -> group, page-cited), 266 new TMHerb nodes; group -> concept
             proposals unreviewed (needs_review dtl_nhom). Edge provenance: an edge inherits the work coordinates of its source node (REFERS_TO, ANNOTATES,
             FOLLOWS_METHOD, PATTERN_OF, SUBSTITUTE_FOR, CONTRADICTS now carry book/chapter/entry). 114 tables. Neo4j dump rebuilt in an isolated instance
             (build_neo4j_dump.ps1) and verified (consistency 0; 99,504 nodes / 38,323 relationships).
  2026-09-17 21:00 - materia-medica layer declared (header-only until a monograph source outside the supervisor's corpus is loaded): TMHerb.qi_direction / yin_yang,
             TMFormula.form_code, INTERACTS_WITH (herb-herb: so / o / phan / sat / giai_doc / ky / hop_dung), INDICATED_FOR (herb -> printed symptom / condition),
             SourceSection (every titled passage of an entry, verbatim, subject = any TM node). Web loader fixed: origin_work kept for 63 formulas (bracketed
             source work), 'Lieu dung' parsed into Dose (72 rows; new dose_type lieu_ngay = amount per day; g / ml units; 6 classical rows gained), and the
             108 web formulas' sections stored verbatim in SourceSection (476 rows). Example contributor rows renamed. 112 tables, 136,633 rows.
  2026-09-17 19:40 - data fix from the student's first manual check (kiem_thu_cong.py, 79 tables sampled): 566 NORMALISED_TO rows whose book was HN / HNTY / TCDL
             carried edition_id NDTH_TT501 (loader set ma_nguon per source key and missed the CHUAN_HOA edges of herbs / conditions); the loader now derives
             edition_id from `book` on every edge (load_graph.them_canh). Only edition_id changed on those 566 rows; Neo4j dump rebuilt and verified. 109 tables, 136,071 rows.
  2026-09-17 15:10 - column-level audit against docs.civicdb.org: decided_by / decided_at / decision_note on SourceClaim + Assessment; description_sources; Assertion.regulatory_status;
             therapy_interaction_type; VARIANT_OF.change_kind; Actor bio / country / coi_statement / coi_date; MM aliases; Source.doi; pmc_id / open_access; code lists deprecation_reason etc.; app contract §18. 1,486 columns.
  2026-09-17 11:40 - schema audited against the CIViC model: trust_rating 1-5 rubric (code list), Significance = scope type x direction; review-app domain app.yhctvietnam.org.
  2026-09-17 11:05 - TMAcupuncturePoint: the 361 WHO standard acupuncture points (1993 nomenclature; Sino-Vietnamese, Chinese, pinyin, English names;
             load_acupoints.py, source WHO_ACU_1993, CC BY-SA table); TMMeridian + Governor / Conception vessel (who_1993); fixtures/ holds DEMO rows for every empty table.
  2026-09-17 10:05 - full pass over the CIViC model: concept description, TMGroup + IN_GROUP (reserved), SourceSuggestion (reserved), Actor.expertise / url;
             app contract section 16 coverage map. 109 tables.
  2026-09-17 09:30 - Revision.rationale (required), curation_status superseded; app contract section 15 (Revisions Queue / Revision / AI policy).
  2026-09-17 09:12 - Assertion + target_claim_level / claim_type / summary / guideline_ref / source_claim_ids / approving_org_id; SUPPORTED_BY (agrees);
             app contract §13 Assertion screen. 106 tables.
  2026-09-17 08:55 - SourceClaim.edition_id / speaker_layer / curation_status (CIViC evidence model); app contract §12 Evidence screen.
  2026-09-17 08:30 - Release table (one row per released package, nine rows); Data Releases / Data Licensing screens; app contract §11
             (level-1 list screens after the CIViC menu). 105 tables, 135,698 rows.
  2026-09-17 08:15 - MMClinicalTrial (44 ClinicalTrials.gov studies returned for the pilot herbs with diabetes as condition; API v2, fields verbatim)
             + TESTED_IN (TMHerbConcept -> MMClinicalTrial, evidence ct_query, confidence 0.4, unreviewed); Source CTGOV; prefix nct:. 104 tables, 135,688 rows.
  2026-09-17 08:00 - MMDrug loaded: WHO ATC/DDD classification via ChEMBL atc_class (CC BY-SA 3.0; ChEMBL_37) - 6,772 nodes atc:<code> at all five
             levels with MMDrug.parent_id; Source ATC_WHO_CHEMBL; prefix atc:. 102 tables, 135,597 rows.
  2026-09-17 07:45 - example community rows (Organization 7, Actor 8 incl. placeholder curators / editor, MEMBER_OF 12); curation-lifecycle
             samples in fixtures/ (Revision, Comment, Assertion); dashboard screens Community / Activity / Queues.
  2026-09-17 07:28 - v12 addendum, community layer after CIViC: Organization (org:vnuhcm, org:uit, org:medicinekg) + MEMBER_OF (Actor -> Organization,
             role / from_date / to_date); actors, organizations and memberships are curated CSVs. 102 tables, 128,808 rows.
  2026-09-17 07:10 - v12 addendum after the student's CIViC analysis: SourceClaim.evidence_basis (kind of source, TM-designed code list) and
             trust_rating (1-5, editor's trust in the claim) beside evidence_level; curation_status draft (app-only, never exported);
             Revision.change_set; Source.language / access / url / accessed_date (code list source_access) for all 17 sources.
  2026-09-17 06:40 - schema v12: CIViC-shaped curation layer (no data row changed). SourceClaim.direction (supports / does_not_support) and
             SourceClaim.evidence_level A-E (E = classical text; the 14 pilot claims are supports / E); new Bridge node Assertion (agreed conclusion per
             Correspondence after a round closes; CONCLUDES / DRAWS_ON / SIGNED_BY); new Governance tables Revision (proposed one-field change awaiting
             an editor) and Comment (comment / flag / resolve); curation_status (submitted / accepted / rejected / withdrawn) on Assessment, Assertion,
             Revision; Actor.kind curator / editor / admin; audit_action accept / reject; code lists claim_direction, evidence_level, curation_status,
             comment_kind. The review-app data contract (docs/review_app_contract.md) is version 2 around this lifecycle. 100 tables, 128,798 rows.
  2026-09-16 20:30 - schema v11: first WEB source loaded - tracuuduoclieu.vn (Institute of Medicinal Materials; the site agreed to structured extracts on
             16 Sep 2026). Source TRACUUDUOCLIEU promoted to transcribed source; TMText book TCDL; edge coordinates for a source without printed pages:
             book = TCDL, entry_no = page slug, page = the site's post id, acquisition = crawl, speaker_layer = trang_web. 1,453 herb pages -> TMHerb
             nodes WEB_TCDL_<SLUG> (vocab_type trang_web; short extracts only, HTML not redistributed), linked to concepts with evidence site_name /
             scientific_name (570 pages linked, 883 not: needs_review tcdl_khong_khop); 108 formulas (origin_work, form) + 850 COMPOSED_OF rows in grams;
             TMUseTopic (27 site use topics) + TAGGED_WITH (2,081). Concept ids are now stable under diacritic collisions (54 ids changed once; see
             vocab/concept_id_changes_20260916_2010.csv). 94 tables / 128,799 rows; Neo4j 90,485 nodes / 35,440 relationships.
             20:15 addendum: weights converted to grams (student's decision: 1 dong can = 3.75 g; code list weight_unit): COMPOSED_OF.quantity_g_min/max (1,900 rows),
             Dose.num_g_min/max (528 rows); original number and unit kept. Row count unchanged.
             20:55 addendum: GBIF backbone keys for the web pages' scientific names (load_web_gbif.py): 1,376 / 1,453 pages resolved (1,352 species, 24 genera);
             new TMHerb.gbif_key / gbif_scientific_name / gbif_match_type (web page nodes only); fourth concept-linking path evidence = gbif_key. 128,802 rows.
  2026-09-16 16:45 - schema v10: third work loaded in full - Hoat Nhan Toat Yeu (source HNTY promoted from witness to transcribed source; TMText book HNTY,
             printed pp. 13-72; no autograph survives: 1963 manuscript copy, 18th-c. recompilation, 1980 translation). 201 formulas numbered continuously over
             six sections (internal, external, trauma, gynaecology, paediatrics, veterinary), 57 variants (VARIANT_OF.condition), 64 chapters (13 share a
             TMConditionConcept with Nam Duoc Than Hieu), 825 COMPOSED_OF rows (624 with quantity; 126 with the sovereign/minister/assistant/courier role
             stated by the book: new formula_role values quan|than|ta|su, role_stated = 1), 155 new TMHerb nodes (needs_review = hnty), 25 TMTheory rows
             (kind = duong_sinh, textual_layer = hnty_1980), 41 EditorialFootnote gists of the 1980 editor (speaker_layer = bien_tap_1980).
             New column TMCondition.other_clauses (book section). SupportPackage.classical_corroboration: the HNTY cell of all 13 correspondences now holds
             the real finding (one formula in the tieu khat chapter; none of the C02-C13 herbs). 92 tables / 122,751 rows; Neo4j 88,587 nodes / 31,293 relationships.
             17:00 addendum: load_standard.py re-run on the v10 vocabulary -> STANDARDISED_AS 312 edges (+12 for HNTY herbs). 92 tables / 122,761 rows; Neo4j 88,587 / 31,303.
             17:15 addendum: review queue round 5 for the online tool - concepts created only from HNTY names carry needs_review = hnty (103 herb + 51 condition
             concepts; new column TMConditionConcept.needs_review); see vocab/review_queue_dot5_*.csv in the repository.
  2026-09-16 09:30 - schema v9 addendum (same day, same number): TMDiagnosticCategory (111 rows: the 106 diagnostic terms of MoH Decision 2552/QD-BYT 2025
             Appendix II - eight principles, causes, wei-qi-ying-xue, twelve zang-fu organs, extraordinary fu, meridians of every kind, eight extraordinary
             vessels, fifteen collaterals, each with the MoH shared code; plus the five phases, organ <-> phase <-> season from Hong Nghia; icd11_block links
             the five zang to the ICD-11 chapter 26 organ-system blocks) and CLASSIFIED_AS (500 rows: meridian -> organ 12, pattern -> organ 3,
             organ -> phase 5 as stated in the books; herb -> organ 480 INFERRED through ENTERS_MERIDIAN, confidence 0.8) - constants for filtering by
             TM doctrine; MMDisease.parent_id (ICD-10 VN tree, ICD-11 grouping blocks); prefix dx:; code lists dx_group, five_phase, classification_evidence.
             The structured inventory of tracuuduoclieu.vn (4 sections) now lives in the repository folder data/sources/web/tracuuduoclieu/ (not loaded).
             92 tables / 119,916 rows; Neo4j 87,695 nodes / 29,392 relationships.
  2026-09-16 09:10 - schema v9: created_by / created_date / updated_by / updated_date / record_status on every table (entered_* -> created_*; a review is an update logged in AuditLog), Actor (merges Contributor + Annotator;
             prefix actor: replaces annotator:), AuditLog (append-only change log, 67 rows), DATETIME type, FKs *_by -> Actor. 90 tables / 119,297 rows.
  2026-09-16 08:26 - Source is now the registry of EVERY source of the dataset: 7 rows added for the external standards / databases loaded by
             script (ICD10_VN_2020, ICD11_MMS_2025_01, HPO_2026_09_01, PUBMED, SYMMAP_V2, MOH_QD3080_PLV_2025, GBIF_BACKBONE; source_type chuan,
             role nguon_chuan) - 15 rows; MM / standard nodes keep code_system / source / source_version / accessed_date (no edition_id link yet).
  2026-09-16 06:55 - schema v8 addendum (same day, same number): TMHerbStandard (442 entries of MoH Decision 3080/QD-BYT 2025 Appendix V - common code, aliases, origin N/B, Latin and
             scientific names, family, GBIF backbone key for 430 - 403 species + 27 genera; 12 minerals/products have none by design; 13 misprints corrected for the query only) and STANDARDISED_AS (TMHerbConcept -> TMHerbStandard, 302 name-matched edges, evidence moh_name,
             unreviewed); prefixes moh:, gbif:; loaded by load_standard.py. 90 tables / 119,220 rows.
  2026-09-16 - PHYSICAL SCHEMA FROZEN (schema v8, one number for the Vietnamese master and the English summary; schema/ folder, csv/00_Tables|00_Columns|00_Prefixes, sqlite/): fixed column set per table
             (scientific_name, plant_family, verification_id now always present); row key `id` added to AfterUse, Corroboration,
             Diagnosis, Dose, Plate, Prevention, ProcedureStep, TreatmentPrinciple; condition_id added next to condition_name in AfterUse, Diagnosis,
             Prevention, TreatmentPrinciple, TMTextSection; TMText gained edition_id and the rows BT (499-entry glossary) and HN (Hong Nghia) so that `book`
             is a foreign key everywhere; Annotator has its first row (annotator:tav) and Correspondence.author_id / SSSOM author_id use it instead of a
             placeholder ORCID; SSSOM curie_map moved to https://medicinebridge.org/id/ ; Neo4j common label NDTH renamed MKG (import.sh, load_csv.cypher,
             check.cypher, dump rebuilt). Row total 118,476 (+1 Annotator, +2 TMText). Data content otherwise unchanged.
  2026-09-16 06:12 - dump verified by restore into an isolated Neo4j instance (consistency check 0, check.cypher counts; a wrong array delimiter
             that had merged the labels was caught and fixed); Neo4j properties typed (:int / :float); check.cypher gained MKG-label, TM-provenance and
             Bridge-cardinality queries; check_physical.py gained domain/range and cardinality sections.
  2026-09-15 20:30 - schema v5/en v7 (docs/): MMHerbConcept renamed TCMHerbConcept and moved to the Bridge (9 rows; csv/00_SchemaMapping_MM_Bridge.csv);
             evidence_grade column REMOVED from all 13 relationship tables (it was 'B' on every row) - grade A/B is derived at query time from
             Corroboration, now populated (18 rows: nine herbs of the wasting-thirst chapter attested in KQYL / DTL / NYNP / TGDP);
             EditorialFootnote.verbatim -> gist; Item.evidence_scope dropped (read it via SourceClaim), Assessment.scope_override added;
             Correspondence.confidence re-assigned on a three-level rule, reason prefixed in comment (SSSOM header #confidence_scale);
             COUNTER redefined over PATTERN_OF subjects. Row total 118,473.
  2026-09-15 late - repository scripts and source data files renamed to English (RENAMES.md in the repository); table contents unchanged except
             00_SchemaMapping.csv code_vn of the 15 detail tables and SourceClaim graph_ref file pointers.
  2026-09-15 night - docs/ added to the package: the schema specification (schema_spec_vi_v4.md, schema_en_v6.md) as of this release.
  2026-09-15 evening - provenance columns on every row (above); TMHerb now also holds the 585 glossary entries of Nam Duoc Than Hieu (ids BV_*, vocab_type
             tu_dien_499 / thap_di, with nature, flavour, qi, toxicity, actions, glossary_processing, glossary_page) and the 683 Sino-Vietnamese = Nom name pairs
             of Hong Nghia (ids HN_C*, vocab_type hnghia_phu): filter vocab_type IN ('vi_thuoc','dung_moi') for formula ingredients; 550 new TMHerbConcept rows
             carry needs_review = bang_vi / hnghia; NORMALISED_TO grew to 5,176 with evidence dictionary_499 / author_asserted; no INCOMPATIBLE_WITH relation:
             neither work states herb-herb antagonisms (checked 15 Sep).
  2026-09-15 afternoon - SupportPackage.hongnghia_evidence; TMTheory (108, textual_layer 1717/1723), TMMeridian (12), ENTERS_MERIDIAN (516); VARIANT_OF.condition;
             SUBSTITUTE_FOR; NORMALISED_TO.evidence; accent-safe ids for colliding names (Telex suffix, e.g. KV_BAACS vs KV_BACJ).
  2026-09-14 - English table/column names; MM layer (ICD-10 VN, ICD-11, HPO, PubMed); Bridge pilot tables; first package.
"""
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        kiem("README.txt", readme, True); z.writestr("README.txt", readme)
        # docs/: dac ta luoc do (ban sao trong kho, docs/README.md) - van ban nguyen ven, chi kiem ten noi bo (khong ap CAM_VB: 'P25' = ten bai)
        for f in sorted((K / "docs").glob("schema_*.md")) + [K / "docs/review_app_contract.md"]:   # chi dac ta + hop dong app (v12: dev doc); design_log.md la nhat ky noi bo, khong dong goi
            t = f.read_text(encoding="utf-8")
            m = CAM_DOCS.search(t)
            if m: sys.exit(f"CON TEN NOI BO trong docs/{f.name}: '{m.group(0)}' ... {t[max(0, m.start()-60):m.end()+60]!r}")
            z.writestr(f"docs/{f.name}", f.read_bytes())
        # 16/09/2026: luoc do vat ly (schema_physical.py) + SQLite da kiem (check_physical.py)
        for f in sorted((K / "docs/schema").glob("medicinekg_*")):
            t = f.read_text(encoding="utf-8"); kiem(f"schema/{f.name}", t); z.writestr(f"schema/{f.name}", t)
        z.write(K / "data/sqlite/medicinekg.sqlite", "sqlite/medicinekg.sqlite")
        fdl = K / "data/sources/web/tracuuduoclieu/duoc_lieu.csv"   # 16/09: mau co cau truc tu mot nguon web (tracuuduoclieu.vn): cac trang duoc lieu gan chu de tieu duong, trich ngan co dan nguon
        if fdl.exists():
            import io
            with fdl.open(encoding="utf-8-sig", newline="") as fh: rows = [r for r in csv.DictReader(fh) if "benh-tieu-duong" in r["topics"].split(";")]
            cols = ["slug", "name", "vn_names", "scientific_name", "family_latin", "family_vn", "uses_summary", "dose_sentence", "topics", "mentions_diabetes", "url", "lastmod", "fetched_at"]
            buf = io.StringIO(); w = csv.DictWriter(buf, fieldnames=cols, lineterminator="\n", extrasaction="ignore"); w.writeheader(); w.writerows(rows)
            kiem("csv/witness/tracuuduoclieu_tieu_duong.csv", buf.getvalue()); z.writestr("csv/witness/tracuuduoclieu_tieu_duong.csv", "\ufeff" + buf.getvalue())
        for f in sorted((K / "fixtures").glob("*")):   # 16/09: mau Assessment cho app (khong phai du lieu), kiem boi check_physical §4d
            t = f.read_text(encoding="utf-8-sig"); kiem(f"fixtures/{f.name}", t, f.suffix == ".md"); z.writestr(f"fixtures/{f.name}", ("\ufeff" if f.suffix == ".csv" else "") + t)
        for f in sorted(BANG.glob("*")):
            if not f.is_file(): continue
            ten = "medicinekg_tables.xlsx" if f.name == "tables.xlsx" else f.name
            if f.suffix == ".md":
                t = sach(f.read_text(encoding="utf-8-sig")); kiem(f"csv/{ten}", t, True); z.writestr(f"csv/{ten}", t)
            elif f.suffix == ".csv":
                # DU LIEU: KHONG qua sach() (15/09/2026: sach() tung thay 'graph' -> 'the source graph', 'tables' -> 'csv' ngay trong
                # noi dung o - 'Geographic tongue' thanh 'Geothe source graphic tongue', header 'graph_ref' hong, 692 dong HPO). Chi kiem ten noi bo.
                t = f.read_text(encoding="utf-8-sig"); kiem(f"csv/{ten}", t); z.writestr(f"csv/{ten}", "\ufeff" + t)
            else:
                z.write(f, f"csv/{ten}")
        VOC = {"symptom_variants.csv": "symptom_variants.csv", "symptom_concepts.csv": "symptom_concepts.csv", "herb_variants.csv": "herb_variants.csv",
               "herb_concepts.csv": "herb_concepts.csv", "condition_variants.csv": "condition_variants.csv", "condition_concepts.csv": "condition_concepts.csv"}
        for src, dst in VOC.items():
            t = (K / "data/vocab" / src).read_text(encoding="utf-8-sig"); kiem(f"csv/vocab/{dst}", t); z.writestr(f"csv/vocab/{dst}", "\ufeff" + t)
        for sub in ("nodes", "rels", "detail"):
            for f in sorted((NEO / sub).glob("*.csv")):
                t = f.read_text(encoding="utf-8"); kiem(f"neo4j/{sub}/{f.name}", t); z.writestr(f"neo4j/{sub}/{f.name}", t)
        for n in ("import.sh", "load_csv.cypher", "check.cypher", "README.md"):
            t = sach((NEO / n).read_text(encoding="utf-8")); kiem(f"neo4j/{n}", t, True); z.writestr(f"neo4j/{n}", t)
        z.write(NEO / "dump/medicinekg.dump", "neo4j/dump/medicinekg.dump")
        # 22/09/2026 08:45 (Thieu Anh Van: tai phan phoi khi phap luat cho phep): van ban goc cua Bo Y te (Dieu 15 Luat SHTT - van ban hanh chinh khong duoc bao ho) + SHA256SUMS + README
        for f in sorted((K / "data/sources/standards/original").glob("*")):
            if f.suffix in (".md", ".txt"): t = f.read_text(encoding="utf-8"); kiem(f"standards/original/{f.name}", t, True); z.writestr(f"standards/original/{f.name}", t)
            else: z.write(f, f"standards/original/{f.name}")
        t = (NEO / "studio/medicinekg_studio_tieu_khat.json").read_text(encoding="utf-8"); kiem("studio json", t); z.writestr("studio/medicinekg_studio_tieu_khat.json", t)
    n = zipfile.ZipFile(out).namelist()
    for ten in n: kiem(f"ten tep {ten}", ten, True)
    print(f"-> {out} ({out.stat().st_size / 1e6:.1f} MB, {len(n)} tep); kiem ten noi bo: sach")
