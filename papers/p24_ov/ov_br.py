# -*- coding: utf-8 -*-
"""P24 objective validation: graph B_R = model B's page records (pass P2) run through the same deterministic
loader (protocol section 4.4, Amendment 1 S2).

Steps (build_br):
  1. copy the frozen root (without .git) to a work directory;
  2. for every S_C2 image of NDTH / HN / HNTY, replace A's page record by B's parsed P2 record
     (status "ok"); bibliographic constants of the page (trang_pdf; HN/HNTY tac_pham, ma_nguon) are copied from
     A's record, builder notes (ghi_chu) are set to "";
  3. run `hnty_page_record.py xuat`, `hn_name_pairs.py`, `load_graph.py` in the work directory;
  4. read data/graph/edges.csv + prohibitions.csv of the work directory and keep the book facts whose printed page
     is an S_C2 page of that book.

identity_test() runs the same steps with A's own records (step 2 replaced by "ghi_chu" = "") and compares the
book-layer edges with the frozen graph. On 27/12/2026 (before any B output was read) this reproduced every
NDTH/HN/HNTY/DTL edge exactly; the only differences were 462 web-layer (TRACUUDUOCLIEU) meridian edges and 890
web nodes' nature/flavour fields, which the loader derives from a web cache outside the frozen tree; none is a
book fact.

DECISIONS:
  BR-1 Page with no usable B record (B_thieu / missing): A's record is REMOVED in the work tree, so the page
       contributes no B_R fact (conservative, section 7 "B thiếu" = not supported). If the loader then fails,
       B_R is reported as not built and C2 falls back to B_F (ov_c2 C2-1).
  BR-2 data/curated/prohibitions_supplement_20261203.csv (A-side hand additions keyed by page) loses its rows on
       replaced pages, so B_R carries no prohibition that only A's curation added. NDTH edges with
       cach_lay == "trich_tay" (10 hand edges in the frozen graph) are not used as B_R facts.
  BR-3 Pages of S_C2 that hold two printed pages keep both; B_R facts are cut to S_C2 printed pages per book
       (NDTH also by volume).
  BR-4 Fields of A's schema that the P2 prompt does not ask for (NDTH: loai_trang only when needed;
       HN: top-level "chu_tri" on 10 phuong pages) are simply absent from B's records; the loader treats
       absence as "not printed".
  BR-6 (added 27/12/2026 after the first run on the main outputs; the loader stopped on HNTY phuong records
       without "benh", 4 of 188): a missing "benh" is written as "" so that BR-4 (absent = not printed) holds.
       BR-6b: 5 of 188 HNTY phuong have an empty number; they are dropped (not supported).
  BR-7 (post-hoc) HN phuong pages: "nhom" is copied from A's record of the same page. A's value is a builder code
       for the book section (thap_tam_phuong / thuong_han_37), fixed by page position; the P2 prompt asked only
       for an optional printed group name, which B omitted on 39 of 40 phuong pages.
  BR-8 (post-hoc) NDTH: "quyen" empty in B (102 of 107 pages; the prompt said empty if not visible) is copied
       from A's record of the same page, because the volume is fixed by page position, not read from the page.
       Non-empty values of B are kept as written.
  BR-9..BR-11 (post-hoc) see ov_br_harm.py: missing keys that A always has get empty values; type coercion;
       items without a usable number or herb name are dropped.
  BR-12 (post-hoc) NDTH printed footnotes of B whose id has no curated gist are dropped (the loader loads footnotes
       only through gists; footnotes are not among the sampled relations).
  BR-13 (post-hoc) route codes outside the prompt's closed list: diacritics removed if that gives a listed code,
       otherwise the value is removed.
  BR-5 NDTH herb lines that B writes as {"ten": x} are written as the plain string x, which is how A's records
       encode a herb line without a role (the loader's ten_vi() reads both forms).
"""
from __future__ import annotations

import collections
import csv
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import ov_br_harm as H
import ov_common as C  # noqa: E402

PRED = {"GOM": "COMPOSED_OF", "DIEU_TRI_BANG": "TREATED_BY", "CO_TRIEU_CHUNG": "HAS_SYMPTOM", "CHU_TRI": "INDICATED_FOR",
        "QUY_KINH": "ENTERS_MERIDIAN", "TAC_DONG_KINH": "ACTS_ON_MERIDIAN", "BIEN_THE_CUA": "VARIANT_OF",
        "XEP_NHOM_BANG": "LISTED_IN_INDEX_GROUP"}
BOOK_OF_SRC = {"NDTH_TT501": "NDTH", "HNGTYT_TT501": "HN", "HNTY": "HNTY"}
STEPS = [["hnty_page_record.py", "xuat"], ["hn_name_pairs.py"], ["load_graph.py"]]
SUPPLEMENT = "data/curated/prohibitions_supplement_20261203.csv"


def copy_tree(src: Path, dst: Path) -> None:
    if dst.exists():
        shutil.rmtree(dst)
    shutil.copytree(src, dst, ignore=shutil.ignore_patterns(".git"), symlinks=False)
    g = dst / ".git"
    if g.exists() and g.is_file():
        g.unlink()


def run_loader(work: Path, log: Path) -> int:
    env = dict(os.environ, PYTHONIOENCODING="utf-8")
    with log.open("w", encoding="utf-8") as fh:
        for st in STEPS:
            p = subprocess.run([sys.executable, "-X", "utf8", *st], cwd=work, stdout=fh, stderr=subprocess.STDOUT, env=env)
            if p.returncode:
                fh.write(f"\nSTEP FAILED: {st} rc={p.returncode}\n")
                return p.returncode
    return 0


ROUTES_HNTY = {"an", "boi", "boi_huyet", "bop", "chuom", "cuu", "dan", "dap", "diem_mat", "ngam", "nho_mat", "nho_mui", "nho_tai",
               "nut_mui", "phet_hong", "rac", "rit", "thoi_mui", "thoi_tai", "uong", "xat", "xoa", "xong", "xong_mui"}   # p2_hnty prompt
ROUTES_NDTH = {"bo", "chuom", "cuu", "dan", "dap", "ngam", "nhet", "nho", "phun", "rac", "rua", "tam", "thoi", "uong", "xoa", "xong"}  # p2_ndth
HARM: dict = {}   # book -> Counter of post-hoc harmonisations (BR-6 onwards), reported in results


def b_record(book: str, image: str, parsed: dict, a_rec: dict | None) -> dict:
    rec = dict(parsed)
    n = int(Path(image).stem.split("-")[1])
    rec["trang_pdf"] = n
    rec["ghi_chu"] = ""
    if book in ("HN", "HNTY") and a_rec:
        for k in ("tac_pham", "ma_nguon"):
            rec[k] = a_rec.get(k, "")
    HARM.setdefault(book, __import__("collections").Counter())
    if book == "HN" and a_rec and rec.get("phan") == "phuong" and a_rec.get("phan") == "phuong":
        # BR-7: A's "nhom" is a builder code for the book section (thap_tam_phuong / thuong_han_37) fixed by the
        # page position; the P2 prompt asked only for an optional printed group name. Copy the code from A.
        if rec.get("nhom") != a_rec.get("nhom"):
            HARM[book]["BR-7 nhom from A"] += 1
        rec["nhom"] = a_rec.get("nhom")
    if book == "NDTH" and a_rec and not (rec.get("quyen") or "").strip():
        # BR-8: the volume is printed only on volume title pages; the prompt said "empty if not visible", and B
        # left it empty. The volume of a page is fixed by its position, so A's value is copied when B's is empty.
        HARM[book]["BR-8 quyen from A (B empty)"] += 1
        rec["quyen"] = a_rec.get("quyen", "")
    # BR-13: route codes outside the prompt's closed list are mapped by removing diacritics ("uống" -> "uong")
    # when the result is in the list; otherwise the value is removed (route absent).
    def _route(v, allowed):
        import unicodedata
        if not isinstance(v, str):
            return None
        k = "".join(ch for ch in unicodedata.normalize("NFD", v.strip().lower().replace("đ", "d"))
                    if unicodedata.category(ch) != "Mn").replace(" ", "_")
        if v != k and k in allowed:
            HARM[book]["BR-13 route mapped"] += 1
        return k if k in allowed else None
    if book == "HNTY":
        for ph in rec.get("phuong") or []:
            if isinstance(ph, dict) and "duong_dung" in ph:
                vals = ph["duong_dung"] if isinstance(ph["duong_dung"], list) else [ph["duong_dung"]]
                new = [x for x in (_route(v, ROUTES_HNTY) for v in vals) if x]
                HARM[book]["BR-13 route value removed"] += len(vals) - len(new)
                ph["duong_dung"] = new
    if book == "NDTH":
        for m in rec.get("muc") or []:
            for ph in (m.get("phuong") or []) if isinstance(m, dict) else []:
                if isinstance(ph, dict) and "duong_dung" in ph:
                    r_ = _route(ph["duong_dung"], ROUTES_NDTH)
                    if r_:
                        ph["duong_dung"] = r_
                    else:
                        del ph["duong_dung"]; HARM[book]["BR-13 route value removed"] += 1
    if book == "HNTY":   # BR-6 (added 27/12 after the first run, see sua_doi_6): BR-4 applied to "benh"
        for ph in rec.get("phuong") or []:
            if isinstance(ph, dict) and not ph.get("chi_tham_chieu") and "benh" not in ph:
                ph["benh"] = ""
                HARM[book]["BR-6 benh empty"] += 1
        # BR-6b: a phuong whose number is empty or not an integer cannot get an id; it is dropped (its facts count
        # as not supported, the conservative reading of BR-1). Integer strings are read as integers.
        keep = []
        for ph in rec.get("phuong") or []:
            if isinstance(ph, dict) and not ph.get("chi_tham_chieu"):
                s = ph.get("so")
                if isinstance(s, str) and s.strip().isdigit():
                    ph["so"] = int(s.strip()); HARM[book]["BR-6b so str->int"] += 1
                elif not isinstance(s, int):
                    HARM[book]["BR-6b phuong dropped (no number)"] += 1
                    continue
            keep.append(ph)
        if "phuong" in rec:
            rec["phuong"] = keep
    if book == "NDTH":   # BR-5: {"ten": x} -> x, A's encoding of a plain herb line (the loader reads both)
        for m in rec.get("muc") or []:
            for p in (m.get("phuong") or []) if isinstance(m, dict) else []:
                if isinstance(p, dict) and isinstance(p.get("vi"), list):
                    p["vi"] = [v["ten"] if isinstance(v, dict) and set(v) == {"ten"} else v for v in p["vi"]]
    return rec


_GIST: dict = {}


def gists(work: Path) -> set:
    if work not in _GIST:
        f = work / "data/curated/footnote_gists.csv"
        _GIST[work] = {r.get("node_id") or r.get("id") or next(iter(r.values())) for r in C.read_csv(f)} if f.exists() else set()
    return _GIST[work]


def swap_records(work: Path, brun, pages: dict) -> dict:
    """Step 2. Returns counts and the set of replaced pdf pages per book."""
    done = {"replaced": 0, "removed": 0, "pdf": {"NDTH": set(), "HN": set(), "HNTY": set()}}
    schemas: dict = {}
    for img, pr in pages.items():
        book = pr["book"]
        if book not in ("NDTH", "HN", "HNTY"):
            continue
        p = C.record_path(img, work)
        a_rec = json.loads(p.read_text(encoding="utf-8")) if p and p.exists() else None
        parsed = brun.page_record(img) if brun is not None else None
        n = int(Path(img).stem.split("-")[1])
        done["pdf"][book].add(n)
        if parsed is None or not isinstance(parsed, dict):
            if p and p.exists():
                p.unlink()
            done["removed"] += 1
            continue
        p.parent.mkdir(parents=True, exist_ok=True)
        if p.parent not in schemas:   # BR-9..11: schema learned from A's frozen records, before any page is replaced
            schemas[p.parent] = H.learn_book(p.parent)
        rec = b_record(book, img, parsed, a_rec)
        rec = H.harmonise(rec, schemas[p.parent], HARM.setdefault(book, collections.Counter()))
        if rec is None:
            if p.exists():
                p.unlink()
            HARM[book]["BR-11 page dropped"] += 1
            done["removed"] += 1
            continue
        if book == "NDTH" and rec.get("chu_thich_ban_in"):
            # BR-12: printed footnotes are loaded only through the curated gist table (the 2007 editor's footnote
            # text is not redistributed); B's footnotes whose id has no gist cannot be loaded and are dropped.
            # Footnotes are not among the sampled relations.
            gist = gists(work)
            keep = [e for e in rec["chu_thich_ban_in"] if not isinstance(e, dict) or not e.get("nguyen_van")
                    or f"CTBT_{rec.get('trang_pdf')}_{e.get('so')}" in gist]
            HARM[book]["BR-12 footnote without gist dropped"] += len(rec["chu_thich_ban_in"]) - len(keep)
            rec["chu_thich_ban_in"] = keep
        p.write_text(json.dumps(rec, ensure_ascii=False, indent=1), encoding="utf-8")
        done["replaced"] += 1
    sp = work / SUPPLEMENT
    if sp.exists():
        rows = C.read_csv(sp)
        keep = [r for r in rows if int(r["trang_pdf"]) not in done["pdf"]["NDTH"]]
        C.write_csv(sp, keep, list(rows[0].keys()) if rows else None)
        done["supplement_dropped"] = len(rows) - len(keep)
    return done


def strip_notes(work: Path) -> None:
    for folder in ("ndth/trang", "hnghia/trang", "hnty/trang"):
        for p in (work / "data/sources/books" / folder).glob("*.json"):
            d = json.loads(p.read_text(encoding="utf-8"))
            if isinstance(d, dict) and "ghi_chu" in d:
                d["ghi_chu"] = ""
                p.write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")


def graph_facts(root: Path, printed: dict[str, set], ndth_vol: dict[int, set] | None = None) -> list[dict]:
    """Book facts of a loader output (data/graph) on the given printed pages. printed: book -> set of printed pages."""
    nodes = {r["node_id"]: r for r in C.read_csv(root / "data/graph/nodes.csv")}
    name = lambda i: nodes.get(i, {}).get("node_name") or i
    out = []
    for e in C.read_csv(root / "data/graph/edges.csv"):
        t = PRED.get(e["predicate"])
        book = BOOK_OF_SRC.get(e["ma_nguon"])
        if not t or not book or e.get("trang_thai_dong", "active") != "active":
            continue
        if book == "NDTH" and e.get("cach_lay") == "trich_tay":
            continue
        try:
            pg = int(str(e["trang"]).split("-")[0])
        except ValueError:
            continue
        if pg not in printed.get(book, set()):
            continue
        if book == "NDTH" and ndth_vol is not None and e["quyen"] not in ndth_vol.get(pg, {e["quyen"]}):
            continue
        out.append({"sach": book, "table": t, "group": C.rel_group(t), "quan_he": t, "chu_the_id": e["source"], "chu_the": name(e["source"]),
                    "doi_tuong_id": e["target"], "doi_tuong": name(e["target"]), "quyen": e["quyen"], "chuong": e["chuong"],
                    "muc": e["muc"], "trang": pg, "vai_tro": e.get("vai_tro", ""), "luong": e.get("luong", ""), "dieu_kien": e.get("dieu_kien", "")})
    pp = root / "data/graph/prohibitions.csv"
    if pp.exists():
        for r in C.read_csv(pp):
            book = BOOK_OF_SRC.get(r["ma_nguon"])
            try:
                pg = int(str(r["trang"]).split("-")[0])
            except ValueError:
                continue
            if not book or pg not in printed.get(book, set()) or r.get("trang_thai_dong", "active") != "active":
                continue
            obj = name(r["vi"]) if r.get("vi") else (r.get("ten_vi") or r.get("mo_ta") or "")
            out.append({"sach": book, "table": "TMProhibition", "group": "CAM", "quan_he": "TMProhibition",
                        "chu_the_id": r["phuong"], "chu_the": name(r["phuong"]), "doi_tuong_id": "", "doi_tuong": obj,
                        "quyen": r["quyen"], "chuong": r["chuong"], "muc": r["muc"], "trang": pg})
    return out


def s_c2_printed(pages: dict) -> tuple[dict, dict]:
    printed = {"NDTH": set(), "HN": set(), "HNTY": set()}
    for img, pr in pages.items():
        if pr["book"] in printed:
            printed[pr["book"]].update(pr["printed_l"])
    return printed, None


def build_br(brun, work: Path, frozen: Path = C.FROZEN) -> dict:
    pages = C.page_table()
    copy_tree(frozen, work)
    strip_notes(work)
    HARM.clear()
    info = swap_records(work, brun, pages)
    info["harmonisation"] = {k: dict(v) for k, v in HARM.items()}
    rc = run_loader(work, work.parent / (work.name + "_loader.log"))
    info["loader_rc"] = rc
    if rc:
        info["facts"] = None
        return info
    printed, vol = s_c2_printed(pages)
    info["facts"] = graph_facts(work, printed, vol)
    return info


def identity_test(work: Path, frozen: Path = C.FROZEN) -> dict:
    """Loader on A's own records (notes stripped) must give the frozen book-layer edges."""
    copy_tree(frozen, work)
    strip_notes(work)
    rc = run_loader(work, work.parent / (work.name + "_loader.log"))
    if rc:
        return {"loader_rc": rc}
    drop = {"nhap_luc", "sua_luc", "nhap_boi", "sua_boi"}

    def rows(p):
        with p.open(encoding="utf-8-sig", newline="") as fh:
            r = list(csv.reader(fh))
        keep = [i for i, c in enumerate(r[0]) if c not in drop]
        src = r[0].index("ma_nguon")
        from collections import Counter
        return Counter(tuple(x[i] for i in keep) for x in r[1:] if x[src] in ("NDTH_TT501", "HNGTYT_TT501", "HNTY", "DTL"))
    a, b = rows(frozen / "data/graph/edges.csv"), rows(work / "data/graph/edges.csv")
    return {"loader_rc": 0, "book_edges_frozen": sum(a.values()), "book_edges_rerun": sum(b.values()),
            "only_frozen": sum((a - b).values()), "only_rerun": sum((b - a).values())}


def units_of_br(facts: list[dict], A_units: dict[str, dict], align_entries) -> dict[str, list[dict]]:
    """Section 4.5 entry alignment of B_R entries to the registered A units (book, shared printed page, entry no;
    else chapter-name Jaccard at L2 >= 0.5 on a shared page). Page units (A5) take the B_R facts on their pages
    whose entry number is not a number (the registered rule for facts without an entry). Returns unit_id -> facts."""
    from collections import defaultdict
    groups = defaultdict(list)
    for f in facts:
        groups[(f["sach"], f["quyen"], f["chuong"], str(f["muc"]).split(".")[0])].append(f)
    b_entries = [{"id": k, "book": k[0], "pages": {f["trang"] for f in v}, "no": k[3], "title": k[2]} for k, v in groups.items()]
    a_entries = []
    for uid, u in A_units.items():
        if u["book"] not in ("NDTH", "HN", "HNTY"):
            continue
        parts = uid.split("|")
        no = parts[4] if uid.startswith("E|") and len(parts) > 4 else ""
        ch = parts[3] if uid.startswith("E|") and len(parts) > 3 else ""
        a_entries.append({"id": uid, "book": u["book"], "pages": set(range(int(u["printed_lo"]), int(u["printed_hi"]) + 1)),
                          "no": no, "title": ch})
    amap = align_entries(a_entries, b_entries)
    out = {uid: groups[bid] for uid, bid in amap.items()}
    for a in a_entries:   # page units (A5) and unaligned entries: B_R facts on the unit's pages without an entry number
        if a["id"] not in out and not a["no"]:
            out[a["id"]] = [f for f in facts if f["sach"] == a["book"] and f["trang"] in a["pages"]
                            and not (str(f["muc"]).split(".")[0].strip().isdigit())]
    return out


if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--identity", action="store_true")
    ap.add_argument("--work", default="./p24_local/br_work")
    a = ap.parse_args()
    if a.identity:
        print(identity_test(Path(a.work)))
