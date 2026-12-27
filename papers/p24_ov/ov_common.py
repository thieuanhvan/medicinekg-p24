# -*- coding: utf-8 -*-
"""P24 objective validation: paths and readers shared by ov_c1 / ov_c2 / ov_c3 / ov_br / ov_report.

Frozen data = tag p24-freeze-20261203 of <MKG_REPO>, materialised at P24_FROZEN
(default <P24_LOCAL>/freeze_root): a git worktree at the tag (sparse: no page images, no PDFs) plus the
untracked page records of A (ndth/trang, ndth/trang_lap_lai, ndth/bang_vi_trang, hnghia/trang, hnty/trang;
gitignored, last modified 15-16/09/2026, i.e. unchanged at the freeze). `check_frozen()` verifies the
table hashes against freeze_tables_20261203.sha256.

DECISIONS:
  D1  The HEAD working tree is NOT used: commit a3f646d (after the tag) changed the tables. The registered helpers
      in p24_fix/ (page_check_sample, page_check_wave2_sample, recall_sample, recall_match) hard-code
      G = <MKG_REPO>; their module globals are re-pointed to the frozen root before use
      (`registered_helpers()`), their code is not changed.
  D2  2 of the 155 hashed files differ in the materialised root (data/graph/ten_han_dtl.csv,
      data/graph/log/loader_changes.csv; line-ending history). Neither is read by any analysis here;
      check_frozen() reports them and fails on any other mismatch.
  D3  Content of the 425 facts = the registered sample sheet (data/vocab/p24_page_check_w2_20261006_0532.csv).
      The frozen key map gives 405 present_unchanged + 20 changed_relation (DTL Table VIII rows moved to
      LISTED_IN_INDEX_GROUP) and no content change, so the sheet's display fields are the frozen content;
      the key used for look-ups is new_key when set.
  D5  The worktree has no page images (sparse checkout), and page_check_sample.anh() returns "" for a missing
      image file. anh() is wrapped: page maps from the frozen root, existence tested under P24_IMAGES
      (default <MKG_REPO>; its images are the ones hashed in freeze_page_images_20261203.sha256).
  D4  T_C (Tesseract) is read from P24_TC (default <P24_LOCAL>/p24_tc_out/<folder>/<stem>.txt).
"""
from __future__ import annotations

import csv
import hashlib
import importlib
import json
import os
import re
import sys
from collections import defaultdict
from pathlib import Path

FROZEN = Path(os.environ.get("P24_FROZEN", "./p24_local/freeze_root"))
OV = Path(os.environ.get("P24_OV", "./paper24/objective_validation"))
P24FIX = Path(os.environ.get("P24_FIX", str(Path(__file__).resolve().parents[2] / "p24_fix")))
IMAGES = Path(os.environ.get("P24_IMAGES", "."))
TC_DIR = Path(os.environ.get("P24_TC", "./p24_local/p24_tc_out"))
C2IN = OV / "c2_inputs"
FOLDER = {"NDTH": "ndth", "HN": "hnghia", "HNTY": "hnty", "DTL": "dtl"}
BOOKS = ("NDTH", "HN", "HNTY", "DTL")
KNOWN_HASH_DIFF = {"data/graph/ten_han_dtl.csv", "data/graph/log/loader_changes.csv"}


def read_csv(p: Path) -> list[dict]:
    with Path(p).open(encoding="utf-8-sig", newline="") as fh:
        return list(csv.DictReader(fh))


def write_csv(p: Path, rows: list[dict], cols: list[str] | None = None) -> None:
    p = Path(p)
    p.parent.mkdir(parents=True, exist_ok=True)
    if not cols:
        cols = []
        for r in rows:
            cols += [k for k in r if k not in cols]
    tmp = p.with_suffix(p.suffix + ".tmp")
    with tmp.open("w", encoding="utf-8-sig", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=cols, extrasaction="ignore")
        w.writeheader()
        w.writerows(rows)
    tmp.replace(p)


def sha256(p: Path) -> str:
    h = hashlib.sha256()
    with Path(p).open("rb") as fh:
        for b in iter(lambda: fh.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def check_frozen(root: Path = FROZEN) -> list[str]:
    ref = {}
    for line in (OV / "freeze_tables_20261203.sha256").read_text(encoding="utf-8").splitlines():
        if line.strip() and not line.startswith("#"):
            h, n = line.split(None, 1)
            ref[n.strip().lstrip("*")] = h
    bad = [n for n, h in ref.items() if not (root / n).exists() or sha256(root / n) != h]
    unexpected = [n for n in bad if n not in KNOWN_HASH_DIFF]
    if unexpected:
        raise SystemExit(f"frozen root {root} differs from the freeze in: {unexpected[:10]}")
    return bad


# ---------------------------------------------------------------- registered helpers on the frozen root
_HELPERS = None


def registered_helpers(root: Path = FROZEN):
    """Import page_check_sample, page_check_wave2_sample, recall_sample, recall_match from p24_fix/ with their
    repository root re-pointed to the frozen root (D1)."""
    global _HELPERS
    if _HELPERS is not None:
        return _HELPERS
    for p in (str(P24FIX), str(root)):
        if p in sys.path:
            sys.path.remove(p)
    sys.path.insert(0, str(P24FIX))
    pcs = importlib.import_module("page_check_sample")
    pcs.G = root; pcs.T = root / "data/tables"; pcs.BOOKS = root / "data/sources/books"
    w2s = importlib.import_module("page_check_wave2_sample")
    w2s.G = root
    if hasattr(w2s, "KEYMAP"):
        w2s.KEYMAP = root / "data/vocab/p24_keymap_page_check_20261001_0641.csv"
    rs = importlib.import_module("recall_sample")
    rs.G = root; rs.BOOKS = root / "data/sources/books"
    rs.anh = None   # set below
    pmaps = {}
    for folder in ("ndth", "hnghia", "hnty", "dtl"):   # page maps from the frozen root
        p = root / "data/sources/books" / folder / "page_map.csv"
        rows = read_csv(p) if p.exists() else []
        pmaps[folder] = sorted((int(r["trang_pdf"]), int(r["trang_in"])) for r in rows
                               if (r.get("trang_in") or "").strip().isdigit() and (r.get("trang_pdf") or "").strip().isdigit())
    exists = {}

    def anh(book, page):
        """Copy of page_check_sample.anh(): frozen page maps, file existence tested under IMAGES (D5)."""
        try:
            p = int(re.split(r"[-–,;]", str(page))[0].strip())
        except (ValueError, AttributeError):
            return ""
        if book not in pcs.FOLDER:
            return ""
        folder, off = pcs.FOLDER[book]
        for pdf, pr in pmaps[folder]:
            if pr <= p:
                off = pr - pdf
        rel = f"data/sources/books/{folder}/pages/pdf-{p - off:03d}.jpg"
        if rel not in exists:
            exists[rel] = (IMAGES / rel).exists()
        return rel if exists[rel] else ""
    pcs.anh = anh
    w2s.anh = anh
    rs.anh = anh
    rm = importlib.import_module("recall_match")
    rm.G = root
    while str(Path(".")) in sys.path:   # recall_match inserted the HEAD root at import
        sys.path.remove(str(Path(".")))
    sys.path.insert(0, str(root))
    for m in ("vocab_symptoms", "load_graph", "vocab_herbs"):
        sys.modules.pop(m, None)
    _HELPERS = dict(pcs=pcs, w2s=w2s, rs=rs, rm=rm)
    return _HELPERS


# ---------------------------------------------------------------- frozen tables
def table(name: str, root: Path = FROZEN) -> list[dict]:
    return read_csv(root / "data/tables" / f"{name}.csv")


def nodes(root: Path = FROZEN) -> dict[str, dict]:
    return {r["node_id"]: r for r in read_csv(root / "data/graph/nodes.csv")}


SACH = {"NDTH_TT501": "NDTH", "HNGTYT_TT501": "HN", "HNTY": "HNTY", "DTL": "DTL"}
EDGE_TABLES = ["COMPOSED_OF", "TREATED_BY", "HAS_SYMPTOM", "INDICATED_FOR", "ENTERS_MERIDIAN", "ACTS_ON_MERIDIAN",
               "VARIANT_OF", "LISTED_IN_INDEX_GROUP"]


def fact_key_of(t: str, r: dict) -> str:
    if t == "TMProhibition":
        return f"TMProhibition:{r['id']}"
    return f"{t}:{r['source_id']}>{r['target_id']}@{r['edition_id']}" + (
        f"#{r['role']}" if t in ("ENTERS_MERIDIAN", "ACTS_ON_MERIDIAN") else "")


def edge_index(root: Path = FROZEN) -> dict[str, dict]:
    """fact_key -> frozen table row (+ '_table'), active rows of the four books."""
    out = {}
    for t in EDGE_TABLES + ["TMProhibition"]:
        p = root / "data/tables" / f"{t}.csv"
        if not p.exists():
            continue
        for r in read_csv(p):
            if r.get("record_status", "active") != "active" or r.get("edition_id") not in SACH:
                continue
            r["_table"] = t
            out.setdefault(fact_key_of(t, r), r)
    return out


def rel_group(rel: str) -> str:
    """Equivalence groups of section 4.5 (+ S4): prohibition = TMProhibition; INDICATED_FOR·muc, ·bang8 and
    LISTED_IN_INDEX_GROUP = INDICATED_FOR. Accepts graph names and B's names."""
    r = (rel or "").strip()
    u = r.upper()
    if u.startswith("INDICATED_FOR") or u == "LISTED_IN_INDEX_GROUP":
        return "INDICATED_FOR"
    if u in ("TMPROHIBITION", "CAM", "CẤM DÙNG", "CAM_DUNG") or r.lower() in ("cấm dùng", "cấm", "kiêng", "cam dung"):
        return "CAM"
    if u in ("COMPOSED_OF", "TREATED_BY", "HAS_SYMPTOM", "ENTERS_MERIDIAN", "ACTS_ON_MERIDIAN", "VARIANT_OF"):
        return u
    return ""


# ---------------------------------------------------------------- the 425 facts and the units
def w2_facts() -> list[dict]:
    """The 425 registered facts with frozen key, stratum, weights, unit id (D3)."""
    sample = {r["row_id"]: r for r in read_csv(FROZEN / "data/vocab/p24_page_check_w2_20261006_0532.csv")}
    key = {r["row_id"]: r for r in read_csv(P24FIX / "page_check_w2_key.csv")}
    km = {r["row_id"]: r for r in read_csv(OV / "prereg_key_map_frozen_20261203.csv") if r["sample"] == "w2_425"}
    unit_of = {}
    for u in read_csv(C2IN / "p3_units.csv"):
        for rid in filter(None, u["w2_rows"].split(";")):
            unit_of[rid] = u["unit_id"]
    out = []
    for rid, s in sample.items():
        k, m = key[rid], km[rid]
        out.append({**s, "frozen_key": m["new_key"] or s["fact_key"], "key_status": m["status"], "N_h": int(k["N_h"]),
                    "n_h": int(k["n_h"]), "dot": k["dot"], "stratum": (s["sach"], s["quan_he"]), "unit_id": unit_of.get(rid, "")})
    return sorted(out, key=lambda r: r["row_id"])


def units() -> dict[str, dict]:
    out = {}
    for u in read_csv(C2IN / "p3_units.csv"):
        u["images_l"] = [x for x in u["images"].split(";") if x]
        u["w2_l"] = [x for x in u["w2_rows"].split(";") if x]
        out[u["unit_id"]] = u
    return out


def page_table() -> dict[str, dict]:
    """image -> {book, printed: [int]} for S_C2 (s_c2_pages.csv)."""
    out = {}
    for r in read_csv(C2IN / "s_c2_pages.csv"):
        r["printed_l"] = [int(x) for x in r["printed_pages"].split(";") if x.strip().isdigit()]
        out[r["image"]] = r
    return out


def unit_frame_facts() -> dict[str, list[dict]]:
    """All facts of the frozen graph per P3 unit (A side of Dice, error typing and recall n1).
    Entry units: recall_sample.entry_frame() on the frozen root (registered entry definition).
    Page units (A5): facts of that book on those printed pages that are in no registered entry;
    for bang8 pages: the LISTED_IN_INDEX_GROUP rows on that page (key-mapped from INDICATED_FOR·bang8)."""
    H = registered_helpers()
    E = H["rs"].entry_frame()
    U = units()
    out = {}
    entry_keys = set()
    for k, e in E.items():
        uid = "E|" + "|".join(str(x) for x in k)
        entry_keys.update(f["fact_key"] for f in e["facts"])
        if uid in U:
            out[uid] = e["facts"]
    khung, _ = H["w2s"].build_frame(keep_pilot=True)
    N = nodes()
    lig = [r for r in table("LISTED_IN_INDEX_GROUP") if r.get("record_status") == "active"]
    for uid, u in U.items():
        if uid in out:
            continue
        lo, hi = int(u["printed_lo"]), int(u["printed_hi"])
        s = u["book"]
        if u["kind"] == "bang8_page":
            out[uid] = [{"fact_key": fact_key_of("LISTED_IN_INDEX_GROUP", r), "sach": "DTL", "quan_he": "INDICATED_FOR·bang8",
                         "trang": r["page"], "chu_the_id": r["source_id"], "chu_the": N.get(r["source_id"], {}).get("node_name", r["source_id"]),
                         "doi_tuong_id": r["target_id"], "doi_tuong": N.get(r["target_id"], {}).get("node_name", r["target_id"])}
                        for r in lig if r["page"].strip().isdigit() and lo <= int(r["page"]) <= hi]
        else:
            fs = []
            for (sach, rel), rows in khung.items():
                if sach != s:
                    continue
                for f in rows:
                    p = H["rs"]._int(f["trang"])
                    if p is not None and lo <= p <= hi and f["fact_key"] not in entry_keys and f["quyen"] == u["quyen"]:
                        fs.append(f)
            out[uid] = fs
    return out


def recall_facts() -> dict[str, list[dict]]:
    """recall row_id -> its frozen graph facts (p24_fix/recall_kg_facts.csv; key map: 985 present_unchanged, 1 changed snippet)."""
    out = defaultdict(list)
    for r in read_csv(P24FIX / "recall_kg_facts.csv"):
        out[r["row_id"]].append(r)
    return out


# ---------------------------------------------------------------- B outputs and texts
def read_jsonl(p: Path) -> dict[str, dict]:
    out = {}
    p = Path(p)
    if not p.exists():
        return out
    with p.open(encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if line:
                r = json.loads(line)
                out[r["job_id"]] = r
    return out


class BRun:
    """One run directory of run_b.py (outputs/<mode>_<model>/{P1,P2,P3}.jsonl)."""
    def __init__(self, run_dir: Path):
        d = Path(run_dir)
        self.dir = d
        self.p1 = read_jsonl(d / "P1.jsonl")
        self.p2 = read_jsonl(d / "P2.jsonl")
        self.p3 = read_jsonl(d / "P3.jsonl")

    def raw_text(self, image: str) -> str | None:
        r = self.p1.get(f"P1|{image}")
        if not r or r.get("status") != "ok":
            return None
        return r.get("raw") or ""

    def page_record(self, image: str):
        r = self.p2.get(f"P2|{image}")
        if not r or r.get("status") != "ok":
            return None
        return r.get("parsed")

    def facts(self, unit_id: str):
        """B_F of a unit: list of dicts chu_the, quan_he, doi_tuong, trang, vai, group; None when B_thieu/missing."""
        r = self.p3.get(f"P3|{unit_id}")
        if not r or r.get("status") != "ok" or not isinstance(r.get("parsed"), dict):
            return None
        out = []
        for x in r["parsed"].get("su_kien") or []:
            if not isinstance(x, dict):
                continue
            g = rel_group(str(x.get("quan_he", "")))
            if not g or not str(x.get("chu_the", "")).strip() or not str(x.get("doi_tuong", "")).strip():
                continue
            out.append({"chu_the": str(x["chu_the"]).strip(), "quan_he": str(x["quan_he"]).strip(), "group": g,
                        "doi_tuong": str(x["doi_tuong"]).strip(), "trang": str(x.get("trang", "")), "vai": str(x.get("vai", ""))})
        return out


def tc_text(image: str, root: Path = TC_DIR) -> str | None:
    m = re.match(r"data/sources/books/([a-z]+)/pages/(pdf-\d+)\.jpg$", image)
    if not m:
        return None
    p = root / m.group(1) / f"{m.group(2)}.txt"
    return p.read_text(encoding="utf-8") if p.exists() else None


# ---------------------------------------------------------------- A page records (T_A)
def record_path(image: str, root: Path = FROZEN) -> Path | None:
    m = re.match(r"data/sources/books/([a-z]+)/pages/pdf-(\d+)\.jpg$", image)
    if not m:
        return None
    folder, n = m.group(1), int(m.group(2))
    name = {"ndth": f"{n:03d}.json", "hnghia": f"{n}.json", "hnty": f"{n}.json"}.get(folder)
    return (root / "data/sources/books" / folder / "trang" / name) if name else None


def _nv(obj, out: list):
    if isinstance(obj, dict):
        for k, v in obj.items():
            if k == "nguyen_van" and isinstance(v, str):
                out.append(v)
            else:
                _nv(v, out)
    elif isinstance(obj, list):
        for v in obj:
            _nv(v, out)


def verbatim_of_entry(book: str, rec: dict, entry_no: str) -> list[str]:
    """nguyen_van strings of one entry on one page record (section 3.2, C1a).
    NDTH: muc[so == entry]; HN: doan[so == entry] (+ chu_thich_bien_tap of the page). HNTY/DTL: none."""
    out = []
    if not isinstance(rec, dict):
        return out
    if book == "NDTH":
        for m in rec.get("muc") or []:
            if str(m.get("so", "")).strip() == str(entry_no).strip():
                _nv(m, out)
    elif book == "HN":
        for d in rec.get("doan") or []:
            if str(d.get("so", "")).strip() == str(entry_no).strip():
                _nv(d, out)
        _nv(rec.get("chu_thich_bien_tap") or [], out)
    return out


def verbatim_of_page(book: str, rec: dict) -> list[str]:
    out = []
    if book in ("NDTH", "HN") and isinstance(rec, dict):
        _nv(rec, out)
    return out
