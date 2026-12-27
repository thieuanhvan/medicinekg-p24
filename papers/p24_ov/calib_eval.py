# -*- coding: utf-8 -*-
"""P24 objective validation, C2: score the calibration run of each candidate model B.

Protocol 4.2 with Amendment 1 S6. Criteria, none of which looks at A's records:
  (a) valid-JSON rate of passes P2 and P3: share of calibration jobs whose RAW output parses with json.loads (a Markdown fence may be stripped, nothing else)
      AND passes the structural schema check below; >= 0.95 (Amendment 2 A4). The rate after the deterministic
      repair used in the main run is printed too, and is not used for the choice.
  (b) valid Vietnamese syllable rate of the raw transcription P1: share of letter tokens found in a fixed public
      syllable list; >= 0.97.
  (c) CER between P1 and the Tesseract text of the same page: REPORTED ONLY (S6), used only for the arbiter
      fallback rule of section 7 (CER > 0.30 in a book). Needs --tesseract DIR = run_tesseract.py output (<book>/<image stem>.txt).
Choice: the first candidate in protocol order (qwen25vl72b, qwen3vl32b) that meets (a) and (b); if none, the
fallback qwen3vl235b_fp8. The script prints the choice; it is written into an amendment with a time stamp.

Syllable list: Ho Ngoc Duc, Viet74K word list (GPL-2.0), pinned to a commit of github.com/duyet/vietnamese-wordlist
(see syllables/SOURCE.txt). Syllables = the word list split on spaces and hyphens, NFC, lower case, with the
protocol's L0 tone-placement rule (section 2, rule 5) applied to both the list and the transcription.
Tokenisation of P1: NFC, lower case, bracket markers such as [?], [hình], [chữ Hán] removed; tokens are maximal runs
of letters; tokens made only of CJK characters and upper-case Roman numerals (I, IV, XII...) are not counted.

Run:
  python calib_eval.py --build-syllables            # writes syllables/syllables_viet74k.txt from Viet74K.txt
  python calib_eval.py --runs outputs/calib_qwen25vl72b outputs/calib_qwen3vl32b [--tesseract tesseract/]
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
import unicodedata
from collections import defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
SYL_DIR = HERE / "syllables"
ORDER = ["qwen25vl72b", "qwen3vl32b", "qwen3vl235b_fp8"]
TH_JSON, TH_SYL = 0.95, 0.97

# protocol section 2, L0 rule 5: old-style tone placement -> new style, nothing else
TONE = {"oà": "òa", "oá": "óa", "oả": "ỏa", "oã": "õa", "oạ": "ọa", "oè": "òe", "oé": "óe", "oẻ": "ỏe", "oẽ": "õe", "oẹ": "ọe",
        "uỳ": "ùy", "uý": "úy", "uỷ": "ủy", "uỹ": "ũy", "uỵ": "ụy"}
TONE_RE = re.compile("|".join(TONE))

LOAI_TRANG = {"bai_thuoc", "hinh_ve", "trong", "bia_quyen", "muc_luc"}
HN_PHAN = {"nam_duoc_quoc_ngu_phu", "duoc_tinh_phu", "y_luan", "duoc_vat", "phuong", "tua", "loi_ket", "muc_luc"}
HNTY_KHOA = {"noi_khoa", "ngoai_khoa", "thuong_khoa", "phu_khoa", "nhi_khoa", "thu_y"}
P3_REL = {"COMPOSED_OF", "TREATED_BY", "HAS_SYMPTOM", "INDICATED_FOR", "ENTERS_MERIDIAN", "ACTS_ON_MERIDIAN", "VARIANT_OF", "cấm dùng"}


def tone_norm(s: str) -> str:
    return TONE_RE.sub(lambda m: TONE[m.group(0)], s)


def norm_text(s: str) -> str:
    return tone_norm(unicodedata.normalize("NFC", s).lower())


# ---------------------------------------------------------------- syllables
def build_syllables() -> None:
    src = SYL_DIR / "Viet74K.txt"
    syl = set()
    for line in src.read_text(encoding="utf-8").splitlines():
        for t in re.split(r"[\s\-]+", norm_text(line)):
            if t and all(c.isalpha() for c in t):
                syl.add(t)
    out = SYL_DIR / "syllables_viet74k.txt"
    out.write_text("\n".join(sorted(syl)) + "\n", encoding="utf-8", newline="\n")
    print(f"{len(syl)} syllables -> {out.name}, sha256 {hashlib.sha256(out.read_bytes()).hexdigest()}")


def load_syllables() -> set[str]:
    return set((SYL_DIR / "syllables_viet74k.txt").read_text(encoding="utf-8").split())


MARKER = re.compile(r"\[[^\]]{0,20}\]")
ROMAN = re.compile(r"^[IVXLCDM]+$")


def is_cjk(t: str) -> bool:
    return all("CJK" in unicodedata.name(c, "") for c in t)


def syllable_counts(text: str, syl: set[str]) -> tuple[int, int]:
    text = MARKER.sub(" ", unicodedata.normalize("NFC", text))
    ok = n = 0
    for t in re.findall(r"[^\W\d_]+", text):
        if is_cjk(t) or ROMAN.match(t):
            continue
        n += 1
        ok += norm_text(t) in syl
    return ok, n


# ---------------------------------------------------------------- schema checks (structure only)
def schema_errors(rec: dict) -> list[str]:
    o = rec.get("parsed")
    if not isinstance(o, dict):
        return ["not an object"]
    e = []
    if rec["pass"] == "P3":
        sk = o.get("su_kien")
        if not isinstance(sk, list):
            return ["su_kien not a list"]
        for x in sk:
            if not isinstance(x, dict) or not all(isinstance(x.get(k), str) and x.get(k) for k in ("chu_the", "quan_he", "doi_tuong")):
                e.append("fact missing chu_the/quan_he/doi_tuong"); break
            if x["quan_he"] not in P3_REL:
                e.append(f"relation {x['quan_he']!r}"); break
        return e
    book = rec["book"]
    if not (o.get("trang_in_doc_duoc") is None or isinstance(o.get("trang_in_doc_duoc"), int)):
        e.append("trang_in_doc_duoc")
    if book == "NDTH":
        if o.get("loai_trang", "bai_thuoc") not in LOAI_TRANG:
            e.append("loai_trang")
        if not isinstance(o.get("muc"), list):
            return e + ["muc not a list"]
        for m in o["muc"]:
            if not isinstance(m, dict) or not isinstance(m.get("phuong", []), list):
                e.append("muc item"); break
            for p in m.get("phuong", []):
                if not isinstance(p, dict) or not isinstance(p.get("vi"), list):
                    e.append("phuong.vi"); break
    elif book == "HN":
        if o.get("phan") not in HN_PHAN:
            e.append("phan")
        if not isinstance(o.get("doan"), list):
            e.append("doan not a list")
    elif book == "HNTY":
        if o.get("phan") == "duong_sinh":
            if not isinstance(o.get("doan"), list):
                e.append("doan not a list")
        else:
            if o.get("khoa") not in HNTY_KHOA:
                e.append("khoa")
            if not isinstance(o.get("phuong"), list):
                e.append("phuong not a list")
            else:
                for p in o["phuong"]:
                    if not isinstance(p, dict) or not isinstance(p.get("vi", []), list):
                        e.append("phuong item"); break
    return e


# ---------------------------------------------------------------- CER
def lev(a: str, b: str) -> int:
    if len(a) < len(b):
        a, b = b, a
    prev = list(range(len(b) + 1))
    for i, ca in enumerate(a, 1):
        cur = [i]
        for j, cb in enumerate(b, 1):
            cur.append(min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + (ca != cb)))
        prev = cur
    return prev[-1]


def cer(hyp: str, ref: str) -> float:
    h = " ".join(norm_text(hyp).split()); r = " ".join(norm_text(ref).split())
    return lev(h, r) / max(1, len(r))


def read_jsonl(p: Path) -> list[dict]:
    return [json.loads(l) for l in p.read_text(encoding="utf-8").splitlines() if l.strip()] if p.exists() else []


def score_run(run: Path, syl: set[str], tess: Path | None) -> dict:
    p1, p2, p3 = (read_jsonl(run / f"{x}.jsonl") for x in ("P1", "P2", "P3"))
    js = p2 + p3
    raw_ok = sum(r.get("repair") in ("none", "fence") and not schema_errors(r) for r in js)   # A4: only a Markdown fence may be stripped
    ok = sum(r.get("status") == "ok" and not schema_errors(r) for r in js)
    by_book = defaultdict(lambda: [0, 0])
    tot_ok = tot_n = 0
    cers = defaultdict(list)
    for r in p1:
        a, n = syllable_counts(r["raw"], syl)
        tot_ok += a; tot_n += n
        by_book[r["book"]][0] += a; by_book[r["book"]][1] += n
        if tess:
            im = Path(r["images"][0])
            t = tess / im.parent.parent.name / f"{im.stem}.txt"   # run_tesseract.py layout, e.g. ndth/pdf-109.txt
            if t.exists():
                cers[r["book"]].append(cer(r["raw"], t.read_text(encoding="utf-8")))
    meta = read_jsonl(run / "run_log.jsonl")
    toks = [r.get("n_output_tokens") or 0 for r in p1 + js]
    return {"run": run.name, "model_key": next((m.get("model_key") for m in meta if m.get("model_key")), run.name.split("_", 1)[-1]),
            "revision": next((m.get("revision") for m in meta if m.get("revision")), ""),
            "json_jobs": len(js), "json_valid": ok, "json_valid_rate": ok / len(js) if js else float("nan"),
            "json_valid_raw_rate": raw_ok / len(js) if js else float("nan"),
            "json_errors": [(r["job_id"], r.get("repair"), schema_errors(r)) for r in js if not (r.get("status") == "ok" and not schema_errors(r))],
            "p1_pages": len(p1), "syllables_ok": tot_ok, "syllables_n": tot_n, "syllable_rate": tot_ok / tot_n if tot_n else float("nan"),
            "syllable_rate_by_book": {b: (v[0] / v[1] if v[1] else None) for b, v in by_book.items()},
            "cer_tesseract_by_book": {b: sum(v) / len(v) for b, v in cers.items()} if cers else "no Tesseract text",
            "output_tokens_total": sum(toks), "finish_length": sum(r.get("finish_reason") == "length" for r in p1 + js)}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--build-syllables", action="store_true")
    ap.add_argument("--runs", nargs="*", default=[])
    ap.add_argument("--tesseract", default="")
    ap.add_argument("--out", default="")
    a = ap.parse_args()
    if a.build_syllables:
        build_syllables()
        return 0
    syl = load_syllables()
    tess = Path(a.tesseract) if a.tesseract else None
    res = [score_run(Path(r), syl, tess) for r in a.runs]
    for s in res:
        s["meets_a"] = s["json_valid_raw_rate"] >= TH_JSON   # Amendment 2 A4: raw output, no repair
        s["meets_b"] = s["syllable_rate"] >= TH_SYL
        print(f"{s['model_key']:16s} rev {s['revision'][:10]}  (a) raw JSON {s['json_valid_raw_rate']:.3f} of {s['json_jobs']} "
              f"(after repair {s['json_valid']} = {s['json_valid_rate']:.3f})  (b) syllables {s['syllables_ok']}/{s['syllables_n']} = {s['syllable_rate']:.4f}  "
              f"(c) CER {s['cer_tesseract_by_book']}  -> a:{s['meets_a']} b:{s['meets_b']}")
    passed = {s["model_key"] for s in res if s["meets_a"] and s["meets_b"]}
    choice = next((m for m in ORDER[:2] if m in passed), None)
    if choice is None:
        choice = "qwen3vl235b_fp8 (fallback; calibrate it too)" if "qwen3vl235b_fp8" not in passed else "qwen3vl235b_fp8"
    scored = {s["model_key"] for s in res}
    for i, m in enumerate(ORDER):
        if choice.startswith(m):
            missing = [x for x in ORDER[:i] if x not in scored]
            if missing:
                print(f"WARNING: {missing} not calibrated; they come before {m} in protocol order")
    print("MODEL B (protocol 4.1 order, Amendment 1 S6):", choice)
    if a.out:
        Path(a.out).write_text(json.dumps({"results": res, "choice": choice}, ensure_ascii=False, indent=1), encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
