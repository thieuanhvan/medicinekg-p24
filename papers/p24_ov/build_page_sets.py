# -*- coding: utf-8 -*-
"""P24 objective validation, C2: build the page set S_C2, the P3 entry units and the 12 calibration pages.

Protocol: paper24/objective_validation/prereg_objective_validation_vi_v3_20261203_0757.md
  section 4.3 (S_C2), 4.2 (calibration), 4.4 (passes), Amendment 1 (S3: S_C2 only, no full-book run).

S_C2 = union of
  (a) the cited page of each of the 425 sample facts (data/vocab/p24_page_check_w2_20261006_0532.csv);
  (b) every page of the entries that hold those facts. Entry = recall_sample.entry_frame() definition:
      NDTH (quyen, chuong, so muc), HN (chuong, so muc), HNTY (chuong, so bai), DTL muc vi (stt of muc_vi.csv,
      range trang_in..trang_in_cuoi). DTL table VIII facts (INDICATED_FOR.bang8, now LISTED_IN_INDEX_GROUP) have
      no entry: their unit is the cited table page. A fact whose entry number is not a digit (NDTH/HNTY) or is
      empty (HN) also falls back to its cited page; the count is printed;
  (c) every page of the 30 recall entries (p24_fix/recall_key.csv, trang..trang_cuoi).
Printed pages map to images with the same rule as the app (page_check_sample.anh, page_map.csv per book).
Each image sha256 is recomputed and checked against freeze_page_images_20261203.sha256.

Calibration: 3 pages per book, random.Random(20261105), books in the order NDTH, HN, HNTY, DTL, from the
content images of the book (images that hold at least one book-layer graph fact of the frozen frame, i.e. the
page range of some entry or fact) that are NOT in S_C2 (S_C2 already holds every recall page). Candidates are
sorted by image path before rng.sample.

Inputs are read only. Outputs go to paper24/objective_validation/c2_inputs/ (no book text, only ids, labels,
paths and hashes).

Run:  python -I -X utf8 build_page_sets.py
"""
from __future__ import annotations

import csv
import hashlib
import random
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

REPO = Path(".")
OV = Path("./paper24/objective_validation")
P24FIX = Path("./outputs/reviews/ra_toan_bo_20260929/p24_fix")
OUT = OV / "c2_inputs"

SAMPLE = REPO / "data/vocab/p24_page_check_w2_20261006_0532.csv"
KEYMAP = OV / "prereg_key_map_frozen_20261203.csv"
RECALL_FROZEN = OV / "prereg_recall_entries_frozen_20261203.csv"
RECALL_KEY = P24FIX / "recall_key.csv"
RECALL_SHEET = REPO / "data/vocab/p24_recall_20261006_0532.csv"
IMG_HASHES = OV / "freeze_page_images_20261203.sha256"
TABLE_HASHES = OV / "freeze_tables_20261203.sha256"

CALIB_SEED = 20261105
CALIB_PER_BOOK = 3
BOOK_ORDER = ("NDTH", "HN", "HNTY", "DTL")
FOLDER_OF = {"NDTH": "ndth", "HN": "hnghia", "HNTY": "hnty", "DTL": "dtl"}

sys.path.insert(0, str(P24FIX))
from page_check_sample import anh  # noqa: E402  same image rule as the app and the registered sampler
from recall_sample import entry_frame  # noqa: E402  registered entry definition (06/10/2026)


def ints(s) -> list[int]:
    return [int(x) for x in re.findall(r"\d+", str(s or ""))]


def sha256(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def read_hash_file(p: Path) -> dict[str, str]:
    out = {}
    for line in p.read_text(encoding="utf-8").splitlines():
        if not line or line.startswith("#"):
            continue
        h, name = line.split(" ", 1)
        out[name.lstrip("*").strip()] = h
    return out


def book_of_quyen(sach: str, quyen: str) -> str:
    """anh() takes the NDTH quyen code (I..X, BT) or HN / HNTY / DTL."""
    return quyen if sach == "NDTH" else sach


def images_for(sach: str, quyen: str, lo: int, hi: int) -> tuple[list[str], list[int]]:
    """Images for printed pages lo..hi. Returns (image paths, printed pages without an image)."""
    imgs, missing = [], []
    for p in range(lo, hi + 1):
        a = anh(book_of_quyen(sach, quyen), p)
        if a:
            if a not in imgs:
                imgs.append(a)
        else:
            missing.append(p)
    return imgs, missing


def check_tables() -> None:
    ref = read_hash_file(TABLE_HASHES)
    bad = [n for n, h in ref.items() if (REPO / n).exists() and sha256(REPO / n) != h]
    gone = [n for n in ref if not (REPO / n).exists()]
    if bad or gone:
        raise SystemExit(f"frozen tables differ from freeze_tables_20261203.sha256: changed {bad[:5]}, missing {gone[:5]}")
    print(f"tables: {len(ref)} files match freeze_tables_20261203.sha256")


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    check_tables()
    img_ref = read_hash_file(IMG_HASHES)

    # ---- the 425 sample, frozen keys ----
    km = {r["row_id"]: r for r in csv.DictReader(KEYMAP.open(encoding="utf-8-sig")) if r["sample"] == "w2_425"}
    sample = list(csv.DictReader(SAMPLE.open(encoding="utf-8-sig")))
    assert len(sample) == 425, len(sample)
    st = Counter(km[r["row_id"]]["status"] for r in sample)
    print("425 sample key status on the frozen graph:", dict(st))

    # ---- registered entry frame on the frozen tables ----
    E = entry_frame()  # {(sach, book, chapter, entry): {"facts", "lo", "hi", "quyen", "nhan"}}
    key2entry = {}
    for k, e in E.items():
        for f in e["facts"]:
            key2entry.setdefault(f["fact_key"], k)

    pages = {}  # image -> {"sach", "reasons": set, "printed": set}

    def add(img: str, sach: str, reason: str, printed: int | None) -> None:
        d = pages.setdefault(img, {"sach": sach, "reasons": set(), "printed": set()})
        assert d["sach"] == sach, (img, sach, d["sach"])
        d["reasons"].add(reason)
        if printed is not None:
            d["printed"].add(printed)

    units = {}  # P3 units: unit_id -> dict
    missing_rows = []
    fallback = Counter()
    for r in sample:
        s, q = r["sach"], r["quyen"]
        ps = ints(r["trang"])
        lo, hi = min(ps), max(ps)
        imgs, miss = images_for(s, q, lo, hi)
        for p in range(lo, hi + 1):
            a = anh(book_of_quyen(s, q), p)
            if a:
                add(a, s, "a", p)
        if miss:
            missing_rows.append((r["row_id"], s, q, miss, "cited page"))
        key = km[r["row_id"]]["new_key"] or r["fact_key"]
        ek = key2entry.get(key) or key2entry.get(r["fact_key"])
        if ek is not None:
            e = E[ek]
            uid = "E|" + "|".join(str(x) for x in ek)
            imgs_e, miss_e = images_for(s, e["quyen"], e["lo"], e["hi"])
            for p in range(e["lo"], e["hi"] + 1):
                a = anh(book_of_quyen(s, e["quyen"]), p)
                if a:
                    add(a, s, "b", p)
            if miss_e:
                missing_rows.append((r["row_id"], s, e["quyen"], miss_e, f"entry {e['nhan']}"))
            u = units.setdefault(uid, {"unit_id": uid, "sach": s, "kind": "entry", "label": e["nhan"], "quyen": e["quyen"],
                                       "lo": e["lo"], "hi": e["hi"], "images": imgs_e, "missing": miss_e,
                                       "w2_rows": [], "recall_row": ""})
            u["w2_rows"].append(r["row_id"])
        else:
            why = "bang8" if (s == "DTL" and r["quan_he"] == "INDICATED_FOR·bang8") else "no_entry_number"
            fallback[(s, r["quan_he"], why)] += 1
            uid = f"P|{s}|{q}|{lo}-{hi}"
            label = (f"Bảng VIII, trang in {lo}" if why == "bang8" else f"{r['muc'].split(' · gạch')[0]} (trang in {lo}" + (f"–{hi}" if hi != lo else "") + ")")
            u = units.setdefault(uid, {"unit_id": uid, "sach": s, "kind": "bang8_page" if why == "bang8" else "page", "label": label,
                                       "quyen": q, "lo": lo, "hi": hi, "images": imgs, "missing": miss,
                                       "w2_rows": [], "recall_row": ""})
            u["w2_rows"].append(r["row_id"])

    # ---- the 30 recall entries ----
    rk = list(csv.DictReader(RECALL_KEY.open(encoding="utf-8-sig")))
    sheet = {r["row_id"]: r for r in csv.DictReader(RECALL_SHEET.open(encoding="utf-8-sig"))}
    frozen = {r["row_id"]: r for r in csv.DictReader(RECALL_FROZEN.open(encoding="utf-8-sig"))}
    assert len(rk) == 30 and all(frozen[r["row_id"]]["status"] == "present" for r in rk)
    for r in rk:
        s = r["sach"]; q = sheet[r["row_id"]]["quyen"]
        lo, hi = int(r["trang"]), int(r["trang_cuoi"])
        imgs, miss = images_for(s, q, lo, hi)
        for p in range(lo, hi + 1):
            a = anh(book_of_quyen(s, q), p)
            if a:
                add(a, s, "c", p)
        if miss:
            missing_rows.append((r["row_id"], s, q, miss, "recall entry"))
        # recall entry = same key as entry_frame; merge with a 425 unit when it is the same entry
        ek = next((k for k, e in E.items() if k[0] == s and e["nhan"] == r["muc"] and e["lo"] == lo and e["hi"] == hi), None)
        uid = "E|" + "|".join(str(x) for x in ek) if ek else f"R|{r['row_id']}"
        u = units.setdefault(uid, {"unit_id": uid, "sach": s, "kind": "entry", "label": r["muc"], "quyen": q, "lo": lo, "hi": hi,
                                   "images": imgs, "missing": miss, "w2_rows": [], "recall_row": ""})
        u["recall_row"] = r["row_id"]

    # ---- hashes ----
    rows = []
    bad = []
    for img in sorted(pages, key=lambda x: (BOOK_ORDER.index(pages[x]["sach"]), x)):
        h = sha256(REPO / img)
        ok = img_ref.get(img) == h
        if not ok:
            bad.append(img)
        d = pages[img]
        rows.append({"book": d["sach"], "image": img, "sha256": h, "sha256_matches_freeze": int(ok),
                     "printed_pages": ";".join(str(p) for p in sorted(d["printed"])),
                     "in_a_cited": int("a" in d["reasons"]), "in_b_entry": int("b" in d["reasons"]), "in_c_recall": int("c" in d["reasons"])})
    if bad:
        raise SystemExit(f"{len(bad)} images differ from the freeze hash list: {bad[:5]}")

    s_c2 = {r["image"] for r in rows}
    with (OUT / "s_c2_pages.csv").open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)

    # ---- P3 units ----
    urows = []
    for u in sorted(units.values(), key=lambda u: (BOOK_ORDER.index(u["sach"]), u["quyen"], u["lo"], u["unit_id"])):
        assert all(i in s_c2 for i in u["images"])
        urows.append({"unit_id": u["unit_id"], "book": u["sach"], "kind": u["kind"], "label": u["label"], "quyen": u["quyen"],
                      "printed_lo": u["lo"], "printed_hi": u["hi"], "images": ";".join(u["images"]),
                      "printed_without_image": ";".join(str(p) for p in u["missing"]),
                      "w2_rows": ";".join(u["w2_rows"]), "recall_row": u["recall_row"]})
    with (OUT / "p3_units.csv").open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(urows[0])); w.writeheader(); w.writerows(urows)

    # ---- calibration ----
    content = defaultdict(set)
    for k, e in E.items():
        s = k[0]
        for p in range(e["lo"], e["hi"] + 1):
            a = anh(book_of_quyen(s, e["quyen"]), p)
            if a:
                content[s].add(a)
    # table VIII and other page-only facts of the full frame also count as content
    from page_check_wave2_sample import build_frame  # noqa: E402
    khung, _ = build_frame(keep_pilot=True)
    for (s, rel), fs in khung.items():
        for f in fs:
            if f["anh_trang"]:
                content[s].add(f["anh_trang"])
    rng = random.Random(CALIB_SEED)
    calib = []
    for s in BOOK_ORDER:
        cand = sorted(i for i in content[s] if i not in s_c2)
        pick = rng.sample(cand, CALIB_PER_BOOK)
        for i in pick:
            h = sha256(REPO / i)
            if img_ref.get(i) != h:
                raise SystemExit(f"calibration image hash mismatch: {i}")
            calib.append({"book": s, "image": i, "sha256": h, "sha256_matches_freeze": 1, "candidates_in_book": len(cand)})
    with (OUT / "calib_pages.csv").open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(calib[0])); w.writeheader(); w.writerows(calib)

    # ---- report ----
    log = []
    by = Counter(r["book"] for r in rows)
    log.append(f"S_C2 images: {len(rows)} total; " + ", ".join(f"{b} {by[b]}" for b in BOOK_ORDER))
    for b in BOOK_ORDER:
        sub = [r for r in rows if r["book"] == b]
        log.append(f"  {b}: cited (a) {sum(r['in_a_cited'] for r in sub)}, entry pages (b) {sum(r['in_b_entry'] for r in sub)}, "
                   f"recall (c) {sum(r['in_c_recall'] for r in sub)}, union {len(sub)}")
    ku = Counter((u["book"], u["kind"]) for u in urows)
    log.append("P3 units: " + ", ".join(f"{b}/{k} {n}" for (b, k), n in sorted(ku.items())) + f"; total {len(urows)}")
    log.append("425 facts without a registered entry (unit = cited page): " + (", ".join(f"{s} {rel} [{why}] {n}" for (s, rel, why), n in sorted(fallback.items())) or "none"))
    log.append(f"printed pages without an image: {len(missing_rows)} rows")
    for m in missing_rows:
        log.append(f"  {m}")
    log.append(f"calibration (random.Random({CALIB_SEED}), {CALIB_PER_BOOK} per book, order {BOOK_ORDER}):")
    for c in calib:
        log.append(f"  {c['book']:5s} {c['image']}  (from {c['candidates_in_book']} content images outside S_C2)")
    log.append(f"all {len(rows) + len(calib)} image hashes match freeze_page_images_20261203.sha256")
    txt = "\n".join(log)
    print(txt)
    (OUT / "build_page_sets_log.txt").write_text(txt + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
