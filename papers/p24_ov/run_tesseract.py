"""Run Tesseract (arbiter text T_C, prereg P24 §4.6) on every page image of the C2 bundle.

Usage: python -I -X utf8 run_tesseract.py <bundle_dir> <out_dir> <tesseract_exe> <tessdata_dir>
Writes <out_dir>/<book>/<image stem>.txt and <out_dir>/tesseract_run.json (version, params, per-file sha256).
Resumable: existing non-empty outputs are kept. Output is book text: keep <out_dir> outside Drive-synced folders.
"""
import hashlib
import json
import pathlib
import subprocess
import sys

bundle, out, exe, tessdata = (pathlib.Path(a) for a in sys.argv[1:5])
PARAMS = ["-l", "vie", "--oem", "1", "--psm", "3"]
out.mkdir(parents=True, exist_ok=True)
version = subprocess.run([str(exe), "--version"], capture_output=True, text=True).stdout.splitlines()[0]
vie_sha = hashlib.sha256((tessdata / "vie.traineddata").read_bytes()).hexdigest()
imgs = sorted(p for p in bundle.rglob("*") if p.suffix.lower() in (".jpg", ".jpeg", ".png"))
rows = []
for i, img in enumerate(imgs, 1):
    book = img.parent.parent.name
    dst = out / book / (img.stem + ".txt")
    dst.parent.mkdir(parents=True, exist_ok=True)
    if not (dst.exists() and dst.stat().st_size > 0):
        r = subprocess.run([str(exe), "--tessdata-dir", str(tessdata), str(img), "stdout", *PARAMS],
                           capture_output=True)
        dst.write_bytes(r.stdout)
    rows.append({"image": str(img.relative_to(bundle)).replace("\\", "/"),
                 "image_sha256": hashlib.sha256(img.read_bytes()).hexdigest(),
                 "text_sha256": hashlib.sha256(dst.read_bytes()).hexdigest()})
    if i % 50 == 0:
        print(f"{i}/{len(imgs)}", flush=True)
meta = {"tesseract_version": version, "params": PARAMS, "tessdata": "tesseract-ocr/tessdata tag 4.1.0",
        "vie_traineddata_sha256": vie_sha, "n_images": len(imgs), "files": rows}
(out / "tesseract_run.json").write_text(json.dumps(meta, ensure_ascii=False, indent=1), encoding="utf-8")
print("done", len(imgs), version)
