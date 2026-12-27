# -*- coding: utf-8 -*-
"""P24 objective validation, C2: build the upload bundle for the rented GPU machine.

The bundle holds only what model B needs: the page images of S_C2 and the 12 calibration pages (copyrighted:
never put the bundle on Drive, GitHub or a shared link), the fixed prompts, the page lists, the syllable list,
and the scripts run_b.py and calib_eval.py. It holds NO record of A, no graph table, no R1 judgement and no
page-record spec module (the spec comments quote book pages; the prompts and calib_eval.py carry the schema).

Destination <P24_LOCAL>/p24_gpu_bundle/ is outside the Drive-synced folders (<EXCLUDED_DIR_1>, <EXCLUDED_DIR_2>).
Images keep their repository-relative paths (data/sources/books/<book>/pages/pdf-NNN.jpg), which run_b.py uses.

Run:  python -I -X utf8 make_bundle.py [--force]    (--force deletes and rebuilds an existing bundle)
Writes <P24_LOCAL>/p24_gpu_bundle/ (folder), MANIFEST.csv (path, bytes, sha256 of every file) and <P24_LOCAL>/p24_gpu_bundle.tar.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import shutil
import sys
import tarfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
INPUTS = Path("./paper24/objective_validation/c2_inputs")
DEST = Path("./p24_local/p24_gpu_bundle")
TAR = Path("./p24_local/p24_gpu_bundle.tar")
FORBIDDEN_PARENTS = (Path("<EXCLUDED_DIR_1>"), Path("<EXCLUDED_DIR_2>"))

REQUIREMENTS = """# pinned for P24 C2 (03/12/2026); install in a fresh venv on the GPU machine
vllm==0.34.0
json-repair==0.64.9
pillow
"""


def sha256(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--force", action="store_true")
    a = ap.parse_args()
    for fp in FORBIDDEN_PARENTS:
        if fp in DEST.parents or DEST == fp:
            raise SystemExit(f"bundle must not be under {fp}")
    if DEST.exists():
        if not a.force:
            raise SystemExit(f"{DEST} exists; use --force to rebuild")
        shutil.rmtree(DEST)
    DEST.mkdir(parents=True)

    lists = {n: list(csv.DictReader((INPUTS / n).open(encoding="utf-8", newline=""))) for n in ("s_c2_pages.csv", "calib_pages.csv", "p3_units.csv")}
    want = {}
    for n in ("s_c2_pages.csv", "calib_pages.csv"):
        for r in lists[n]:
            want[r["image"]] = r["sha256"]
    for img, h in sorted(want.items()):
        src = REPO / img
        if sha256(src) != h:
            raise SystemExit(f"hash mismatch {img}")
        dst = DEST / img
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, dst)

    (DEST / "lists").mkdir()
    for n in lists:
        shutil.copy2(INPUTS / n, DEST / "lists" / n)
    shutil.copytree(HERE / "prompts", DEST / "prompts")
    shutil.copytree(INPUTS / "syllables", DEST / "syllables")
    for s in ("run_b.py", "calib_eval.py"):
        shutil.copy2(HERE / s, DEST / s)
    (DEST / "requirements_gpu.txt").write_text(REQUIREMENTS, encoding="utf-8", newline="\n")
    (DEST / "README_bundle.txt").write_text(
        "P24 C2 upload bundle. Copyrighted page images: private use on a secure-cloud GPU only; delete the pod and its\n"
        "volume after downloading outputs/. See gpu_runbook_c2_vi_v1_*.md in paper24/objective_validation/.\n"
        f"Images: {len(want)} ({len(lists['s_c2_pages.csv'])} S_C2 + {len(lists['calib_pages.csv'])} calibration).\n",
        encoding="utf-8", newline="\n")

    rows = []
    for p in sorted(DEST.rglob("*")):
        if p.is_file():
            rel = p.relative_to(DEST).as_posix()
            if rel != "MANIFEST.csv":
                rows.append({"path": rel, "bytes": p.stat().st_size, "sha256": sha256(p)})
    with (DEST / "MANIFEST.csv").open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=["path", "bytes", "sha256"]); w.writeheader(); w.writerows(rows)

    if TAR.exists():
        TAR.unlink()
    with tarfile.open(TAR, "w") as t:
        t.add(DEST, arcname="p24_gpu_bundle")
    total = sum(r["bytes"] for r in rows)
    imgs = sum(r["bytes"] for r in rows if r["path"].endswith(".jpg"))
    print(f"bundle {DEST}: {len(rows)} files, {total / 1e6:.1f} MB (images {imgs / 1e6:.1f} MB); tar {TAR} {TAR.stat().st_size / 1e6:.1f} MB, sha256 {sha256(TAR)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
