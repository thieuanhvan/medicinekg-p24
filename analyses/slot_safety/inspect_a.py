# Local inspection of pilot A flags (console only; prints short book contexts for the assistant's post-hoc check,
# nothing is written to disk). Run: python -I inspect_a.py
import json, re, sys, random, importlib.util
sys.stdout.reconfigure(encoding="utf-8")
spec = importlib.util.spec_from_file_location("a", "slot_safety_pilot_a.py")
import io, contextlib
buf = io.StringIO()
with contextlib.redirect_stdout(buf):
    a = importlib.util.module_from_spec(spec); spec.loader.exec_module(a)
R = json.loads(buf.getvalue())
paras = {}
for x in a.formulas:
    if x["fid"]:
        paras.setdefault(x["fid"], []).append(x["para"])
def ctx(fid, rx, w=70):
    p = " ".join(paras.get(fid, []))
    m = rx.search(p)
    return p[max(0, m.start() - w): m.end() + w] if m else p[:150]
print("== A1a misses")
for m in R["A1a_ndth_misses"]:
    rx = a.EXT if m["cue"] == "external" else (a.PREG if m["cue"] == "preg" else a.PROHIB)
    print(m["formula"], m["cue"], "|", ctx(m["formula"], rx))
print("== A1a covered prohib sample")
print("== DTL tox misses")
for m in R["A1b_dtl_tox_misses"]:
    x = [d for d in a.dtl if f"DTL_{int(d['stt']):03d}" == m["node"]][0]
    print(m, "|", x["tinh_vi_quy_kinh"][:120], "| node tox:", a.H.get(m["node"], {}).get("toxicity"))
print("== DTL prohib/preg split")
c = {"prohib": 0, "preg_only": 0}
for x in a.dtl:
    allf = " ".join(a.nfc(x[k]) for k in ["tinh_vi_quy_kinh", "cong_dung", "chu_tri", "lieu_dung", "ghi_chu"])
    if a.PROHIB.search(allf): c["prohib"] += 1
    elif a.PREG.search(allf): c["preg_only"] += 1
print(c)
print("== A3a misbound sample")
mb = [m for m in R["A3a_cases"] if m["type"].startswith("misbound")]
from collections import Counter
print(Counter(m["type"] for m in mb))
random.seed(20261026)
for m in random.sample(mb, 20):
    p = " ".join(paras.get(m["formula"], []))
    i = p.find(m["herb"])
    edge = [r for r in a.gom_by_fid[m["formula"]] if a.nfc(a.N.get(r["target"], {}).get("node_name", "")) == m["herb"]]
    print(m["type"], m["formula"], "| herb:", m["herb"], "| luong:", [r["luong"] for r in edge], "|", p[:260])
print("== dose_not_attached sample")
na = [m for m in R["A3a_cases"] if m["type"] == "dose_not_attached"]
for m in random.sample(na, 10):
    p = " ".join(paras.get(m["formula"], []))
    i = p.find(m["herb"])
    print(m["formula"], "|", m["herb"], "|", p[max(0, i - 20): i + 60])
