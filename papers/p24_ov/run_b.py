# -*- coding: utf-8 -*-
"""P24 objective validation, C2: run model B (open-weight VLM, another family than A) on the page images.

Runs ON THE RENTED GPU MACHINE (secure cloud only), from the unpacked upload bundle. Protocol section 4.4:
  * vLLM offline inference, greedy decoding (temperature 0), one run per job, no re-runs to pick a nicer output;
  * max_new_tokens 8192; 16384 for P3 of HN entries;
  * images at native resolution (max_pixels set above the largest page; checked at start-up);
  * passes P1 (raw transcription, one page), P2 (page record, NDTH/HN/HNTY only, one page),
    P3 (fact list, all pages of one entry);
  * broken JSON: deterministic repair with json_repair; still broken -> status "B_thieu" (reported apart);
  * resumable: jobs already in the output JSONL are skipped (protocol section 7: an interrupted machine
    continues with the same settings and does not redo finished pages).
Model B never receives A's records, the graph or R1 judgements: the bundle holds only page images, prompts,
page lists and these scripts.

Usage (on the GPU machine, inside the bundle folder):
  python run_b.py --mode calib --model qwen25vl72b --tp 2          # 12 calibration pages, P1+P2+P3
  python run_b.py --mode main  --model qwen25vl72b --tp 2          # S_C2, P1+P2+P3
  python run_b.py --mode calib --model qwen25vl72b --backend mock  # local I/O test, no GPU
Options: --passes P1,P2,P3  --limit N (first N jobs per pass; tests only)  --batch 32  --out DIR
"""
from __future__ import annotations

import argparse
import base64
import csv
import datetime as dt
import hashlib
import json
import os
import platform
import re
import socket
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent

# Candidate order is protocol section 4.1; the first that passes calibration (a) and (b) is model B
# (Amendment 1, S6). Revisions are the Hugging Face commit hashes read on 03/12/2026.
MODELS = {
    "qwen25vl72b": {"hf_id": "Qwen/Qwen2.5-VL-72B-Instruct", "revision": "89c86200743eec961a297729e7990e8f2ddbc4c5",
                    "dtype": "bfloat16", "quantization": None, "patch": 28},
    "qwen3vl32b": {"hf_id": "Qwen/Qwen3-VL-32B-Instruct", "revision": "0cfaf48183f594c314753d30a4c4974bc75f3ccb",
                   "dtype": "bfloat16", "quantization": None, "patch": 32},
    "qwen3vl235b_fp8": {"hf_id": "Qwen/Qwen3-VL-235B-A22B-Instruct-FP8", "revision": "7fbcd8c9e2ad011808ed8a57d64c462605c3e381",
                        "dtype": "auto", "quantization": None, "patch": 32},  # FP8 weights as published
}
PROMPTS = {"P1": "p1_raw_vi.txt", "P2:NDTH": "p2_ndth_vi.txt", "P2:HN": "p2_hn_vi.txt", "P2:HNTY": "p2_hnty_vi.txt", "P3": "p3_facts_vi.txt"}
MAX_NEW = 8192
MAX_NEW_HN_P3 = 16384
# Native resolution: the processor defaults at the pinned revisions already allow far more than the largest page
# (about 1,200 x 1,650 = 2.0 Mpx): Qwen2.5-VL max_pixels 12,845,056; Qwen3-VL size.longest_edge 16,777,216.
# So no processor override is passed; check_native_resolution() verifies it on the largest page at start-up.
MAX_PIXELS = "processor default (Qwen2.5-VL max_pixels 12845056; Qwen3-VL longest_edge 16777216)"
JSON_PASSES = {"P2", "P3"}
CALIB_P3_LABEL = "tất cả các mục in trên trang này (chép sự kiện của mọi mục có trên trang)"


def sha256_file(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def now() -> str:
    return dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")


def read_csv(p: Path) -> list[dict]:
    with p.open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


# ---------------------------------------------------------------- jobs
def build_jobs(bundle: Path, mode: str, passes: list[str]) -> list[dict]:
    """Each job: id, pass, book, images (bundle-relative), prompt key, prompt text args, max_new."""
    jobs = []
    if mode == "calib":
        pages = read_csv(bundle / "lists/calib_pages.csv")
        units = [{"unit_id": f"CAL|{r['image']}", "book": r["book"], "label": CALIB_P3_LABEL, "images": r["image"], "pages_label": "(trang này)"} for r in pages]
    else:
        pages = read_csv(bundle / "lists/s_c2_pages.csv")
        units = []
        for u in read_csv(bundle / "lists/p3_units.csv"):
            lo, hi = int(u["printed_lo"]), int(u["printed_hi"])
            units.append({"unit_id": u["unit_id"], "book": u["book"], "label": u["label"], "images": u["images"],
                          "pages_label": f"{lo}" if lo == hi else f"{lo} đến {hi}"})
    for r in pages:
        img = r["image"]
        if "P1" in passes:
            jobs.append({"id": f"P1|{img}", "pass": "P1", "book": r["book"], "images": [img], "prompt_key": "P1", "fmt": {}, "max_new": MAX_NEW})
        if "P2" in passes and r["book"] in ("NDTH", "HN", "HNTY"):
            jobs.append({"id": f"P2|{img}", "pass": "P2", "book": r["book"], "images": [img], "prompt_key": f"P2:{r['book']}", "fmt": {}, "max_new": MAX_NEW})
    if "P3" in passes:
        for u in units:
            jobs.append({"id": f"P3|{u['unit_id']}", "pass": "P3", "book": u["book"], "images": u["images"].split(";"), "prompt_key": "P3",
                         "fmt": {"label": u["label"], "pages": u["pages_label"]},
                         "max_new": MAX_NEW_HN_P3 if u["book"] == "HN" else MAX_NEW})
    return jobs


# ---------------------------------------------------------------- JSON repair
FENCE = re.compile(r"^\s*```(?:json)?\s*|\s*```\s*$", re.S)


def parse_json(text: str):
    """Deterministic: (1) strip a Markdown fence, json.loads; (2) json_repair.loads; else None.
    Returns (obj, repair) with repair in {"none", "fence", "json_repair", "failed"}."""
    t = text.strip()
    try:
        return json.loads(t), "none"
    except ValueError:
        pass
    t2 = FENCE.sub("", t).strip()
    if t2 != t:
        try:
            return json.loads(t2), "fence"
        except ValueError:
            pass
    try:
        import json_repair  # pinned in requirements_gpu.txt
    except ImportError:
        return None, "failed:json_repair_not_installed"
    try:
        obj = json_repair.loads(t2)
    except Exception:  # noqa: BLE001  the library may raise on pathological input
        return None, "failed"
    if isinstance(obj, dict) and obj:
        return obj, "json_repair"
    return None, "failed"


# ---------------------------------------------------------------- backends
class MockBackend:
    """No GPU. Echoes a deterministic fake answer so the I/O path (jobs, prompts, images, JSONL, resume,
    JSON repair, B_thieu) can be tested. Never used for real outputs."""
    name = "mock"
    version = "mock-0"

    def __init__(self, cfg: dict, args):
        self.cfg = cfg

    def generate(self, batch: list[dict]) -> list[dict]:
        out = []
        for j in batch:
            n_bytes = sum((HERE / i).stat().st_size for i in j["images"])
            if j["pass"] == "P1":
                text = f"MOCK P1 {j['images'][0]} bytes={n_bytes}\nmột hai ba thuốc bắc xyzq"
            elif j["pass"] == "P2":
                text = '```json\n{"trang_in_doc_duoc": null, "mock": true, "muc": []}\n```'   # needs fence stripping
            else:
                text = '{"muc": "mock", "su_kien": [{"chu_the": "a", "quan_he": "COMPOSED_OF", "doi_tuong": "b", "trang": 1},]'  # needs repair
            out.append({"text": text, "finish_reason": "stop", "n_prompt_tokens": None, "n_output_tokens": len(text.split())})
        return out


class VllmBackend:
    name = "vllm"

    def __init__(self, cfg: dict, args):
        import vllm
        from vllm import LLM, SamplingParams
        self.version = vllm.__version__
        self.SamplingParams = SamplingParams
        max_imgs = args.max_images
        self.llm = LLM(model=cfg["hf_id"], revision=cfg["revision"], tokenizer_revision=cfg["revision"], dtype=cfg["dtype"],
                       quantization=cfg["quantization"], tensor_parallel_size=args.tp, max_model_len=args.max_model_len,
                       gpu_memory_utilization=args.gpu_mem, limit_mm_per_prompt={"image": max_imgs},
                       seed=0, trust_remote_code=False,
                       download_dir=args.hf_cache or None)

    def generate(self, batch: list[dict]) -> list[dict]:
        convs = []
        params = []
        for j in batch:
            content = [{"type": "image_url", "image_url": {"url": "data:image/jpeg;base64," + base64.b64encode((HERE / i).read_bytes()).decode()}}
                       for i in j["images"]]
            content.append({"type": "text", "text": j["prompt_text"]})
            convs.append([{"role": "user", "content": content}])
            params.append(self.SamplingParams(temperature=0.0, max_tokens=j["max_new"], seed=0))
        res = self.llm.chat(convs, sampling_params=params, use_tqdm=False)
        out = []
        for r in res:
            o = r.outputs[0]
            out.append({"text": o.text, "finish_reason": o.finish_reason, "n_prompt_tokens": len(r.prompt_token_ids or []),
                        "n_output_tokens": len(o.token_ids)})
        return out


def check_native_resolution(cfg: dict, bundle: Path, images: list[str]) -> dict:
    """Run the model's own image processor on the largest page and verify it is not downscaled."""
    from PIL import Image
    from transformers import AutoProcessor
    proc = AutoProcessor.from_pretrained(cfg["hf_id"], revision=cfg["revision"])
    big = max(images, key=lambda i: (lambda im: im.size[0] * im.size[1])(Image.open(bundle / i)))
    im = Image.open(bundle / big).convert("RGB")
    feat = proc.image_processor(images=[im], return_tensors="np")
    t, gh, gw = [int(x) for x in feat["image_grid_thw"][0]]
    ps = getattr(proc.image_processor, "patch_size", 14)
    rh, rw = gh * ps, gw * ps
    w, h = im.size
    ok = rh >= h - cfg["patch"] and rw >= w - cfg["patch"]   # only rounding to the patch grid is allowed
    info = {"largest_image": big, "orig_wh": [w, h], "processed_wh": [rw, rh], "grid_thw": [t, gh, gw], "native_ok": ok}
    if not ok:
        raise SystemExit(f"image would be downscaled: {info}")
    return info


# ---------------------------------------------------------------- main
def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--mode", choices=["calib", "main"], required=True)
    ap.add_argument("--model", choices=list(MODELS), required=True)
    ap.add_argument("--backend", choices=["vllm", "mock"], default="vllm")
    ap.add_argument("--passes", default="P1,P2,P3")
    ap.add_argument("--tp", type=int, default=1)
    ap.add_argument("--max-model-len", type=int, default=40960)
    ap.add_argument("--max-images", type=int, default=8)
    ap.add_argument("--gpu-mem", type=float, default=0.90)
    ap.add_argument("--batch", type=int, default=32)
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--hf-cache", default=os.environ.get("HF_HOME", ""))
    ap.add_argument("--out", default="")
    args = ap.parse_args()

    cfg = MODELS[args.model]
    passes = [p.strip() for p in args.passes.split(",") if p.strip()]
    out_dir = Path(args.out) if args.out else HERE / "outputs" / f"{args.mode}_{args.model}"
    out_dir.mkdir(parents=True, exist_ok=True)

    prompts = {k: (HERE / "prompts" / v).read_text(encoding="utf-8") for k, v in PROMPTS.items()}
    prompt_hash = {k: hashlib.sha256((HERE / "prompts" / v).read_bytes()).hexdigest() for k, v in PROMPTS.items()}

    jobs = build_jobs(HERE, args.mode, passes)
    if args.limit:
        keep, seen = [], {}
        for j in jobs:
            seen[j["pass"]] = seen.get(j["pass"], 0) + 1
            if seen[j["pass"]] <= args.limit:
                keep.append(j)
        jobs = keep
    imgs = sorted({i for j in jobs for i in j["images"]})
    if max(len(j["images"]) for j in jobs) > args.max_images:
        raise SystemExit(f"a P3 unit has more than --max-images {args.max_images} pages")
    img_hash = {}
    manifest = {r["path"]: r["sha256"] for r in read_csv(HERE / "MANIFEST.csv")}
    for i in imgs:
        h = sha256_file(HERE / i)
        if manifest.get(i) != h:
            raise SystemExit(f"image hash differs from bundle manifest: {i}")
        img_hash[i] = h

    for j in jobs:
        j["prompt_text"] = prompts[j["prompt_key"]].format(**j["fmt"]) if j["fmt"] else prompts[j["prompt_key"]]

    backend = MockBackend(cfg, args) if args.backend == "mock" else VllmBackend(cfg, args)
    res_info = {"native_ok": "not checked (mock)"} if args.backend == "mock" else check_native_resolution(cfg, HERE, imgs)

    run_meta = {"started": now(), "mode": args.mode, "model_key": args.model, "model": cfg["hf_id"], "revision": cfg["revision"],
                "dtype": cfg["dtype"], "quantization": cfg["quantization"], "backend": backend.name, "vllm_version": backend.version,
                "tp": args.tp, "max_model_len": args.max_model_len, "max_pixels": MAX_PIXELS, "resolution_check": res_info,
                "decoding": {"temperature": 0.0, "greedy": True, "seed": 0}, "prompt_sha256": prompt_hash,
                "host": socket.gethostname(), "platform": platform.platform(), "python": sys.version.split()[0],
                "gpu": os.environ.get("NVIDIA_VISIBLE_DEVICES", ""), "n_jobs": len(jobs)}
    with (out_dir / "run_log.jsonl").open("a", encoding="utf-8") as f:
        f.write(json.dumps(run_meta, ensure_ascii=False) + "\n")
    print(json.dumps(run_meta, ensure_ascii=False, indent=1))

    for p in passes:
        fp = out_dir / f"{p}.jsonl"
        done = set()
        if fp.exists():
            for line in fp.read_text(encoding="utf-8").splitlines():
                try:
                    done.add(json.loads(line)["job_id"])
                except (ValueError, KeyError):
                    pass   # a line cut by a crash; that job runs again
        todo = [j for j in jobs if j["pass"] == p and j["id"] not in done]
        print(f"{p}: {len(done)} done, {len(todo)} to run")
        for k in range(0, len(todo), args.batch):
            batch = todo[k:k + args.batch]
            t0 = time.time()
            outs = backend.generate(batch)
            secs = round(time.time() - t0, 2)
            with fp.open("a", encoding="utf-8") as f:
                for j, o in zip(batch, outs):
                    rec = {"job_id": j["id"], "pass": p, "book": j["book"], "images": j["images"],
                           "image_sha256": [img_hash[i] for i in j["images"]], "prompt_file": PROMPTS[j["prompt_key"]],
                           "prompt_sha256": prompt_hash[j["prompt_key"]], "prompt_args": j["fmt"],
                           "model": cfg["hf_id"], "revision": cfg["revision"], "backend": backend.name, "vllm_version": backend.version,
                           "max_new_tokens": j["max_new"], "finish_reason": o["finish_reason"],
                           "n_prompt_tokens": o["n_prompt_tokens"], "n_output_tokens": o["n_output_tokens"],
                           "batch_seconds": secs, "time_utc": now(), "raw": o["text"]}
                    if p in JSON_PASSES:
                        obj, how = parse_json(o["text"])
                        rec["parsed"] = obj
                        rec["repair"] = how
                        rec["status"] = "ok" if obj is not None else "B_thieu"
                    else:
                        rec["status"] = "ok" if o["text"].strip() else "B_thieu"
                    f.write(json.dumps(rec, ensure_ascii=False) + "\n")
                f.flush()
                os.fsync(f.fileno())
            print(f"  {p} {k + len(batch)}/{len(todo)}  {secs}s")
    with (out_dir / "run_log.jsonl").open("a", encoding="utf-8") as f:
        f.write(json.dumps({"finished": now(), "mode": args.mode, "model_key": args.model}) + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
