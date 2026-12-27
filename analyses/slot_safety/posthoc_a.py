# Post-hoc sensitivity for pilot A (NOT pre-registered; added 26/10/2026 after inspecting flags, see prereg.md appendix).
# (1) dose binding with tone-mark-insensitive name matching and a stricter shared-dose window;
# (2) A2 leak labels split into fixed classes assigned by the assistant after reading the 9 distinct labels;
# (3) A3b restricted to detoxifying processing codes. Counts and herb names only.
# Run: python -I posthoc_a.py > results_a_posthoc.json
import io, contextlib, importlib.util, json, re, sys, unicodedata
from collections import Counter

spec = importlib.util.spec_from_file_location("a", "slot_safety_pilot_a.py")
buf = io.StringIO()
with contextlib.redirect_stdout(buf):
    a = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(a)
R = json.loads(buf.getvalue())
sys.stdout.reconfigure(encoding="utf-8")


def fold(s):
    s = unicodedata.normalize("NFD", a.nfc(s))
    s = "".join(ch for ch in s if unicodedata.category(ch) != "Mn")
    return s.replace("đ", "d").replace("qủa", "qua")


SHARED_START = re.compile(r"(deu|moi thu|moi vi|cac vi|hai vi|ba vi)\b")
SHARED_EXPR = re.compile(r"(deu|moi thu|moi vi|cac vi|hai vi|ba vi)[^,.;]{0,12}?(\d|mot|hai|ba|bon|nam|sau|bay|tam|chin|muoi|nua|bang nhau)")
out = {"note": "post-hoc, not pre-registered"}

# (1) dose binding, folded
c = Counter()
flag = []
for fid, rows in a.gom_by_fid.items():
    paras = a.para_by_fid.get(fid)
    if not paras:
        continue
    p = fold(" ".join(x["para"] for x in paras))
    names = sorted({fold(a.N.get(r["target"], {}).get("node_name", "")) for r in rows} - {""}, key=len, reverse=True)
    for r in rows:
        if not r["luong"]:
            continue
        herb = fold(a.N.get(r["target"], {}).get("node_name", ""))
        q = fold(r["luong"]).strip()
        hits = [m.start() for m in re.finditer(re.escape(q), p)]
        if not hits:
            c["not_located"] += 1
            continue
        c["located"] += 1
        shared = r["luong_chung"] == "1" or bool(SHARED_START.match(q))
        ok = False
        for pos in hits:
            qstart = pos + len(herb) if herb and q.startswith(herb) else pos
            if shared:
                prev = [m.end() for m in SHARED_EXPR.finditer(p[:pos])]
                lo = prev[-1] if prev else 0
                ok = ok or herb in p[lo:qstart]
            else:
                best = None
                for nm in names:
                    for m in re.finditer(re.escape(nm), p[:qstart]):
                        e = m.end()
                        if best is None or e > best[0] or (e == best[0] and len(nm) > len(best[1])):
                            best = (e, nm)
                ok = ok or (best is not None and best[1] == herb)
        c["shared" if shared else "single"] += 1
        c["ok"] += ok
        if not ok:
            c["flagged"] += 1
            flag.append({"formula": fid, "herb": a.N.get(r["target"], {}).get("node_name", ""), "shared": shared, "toxic": a.is_toxic(herb)})
out["A3a_folded"] = dict(c)
out["A3a_folded_flags"] = flag
# tone-mark mismatches between the herb-name node and the verbatim paragraph (same page record)
mm = 0
for fid, rows in a.gom_by_fid.items():
    paras = a.para_by_fid.get(fid)
    if not paras:
        continue
    pn = " ".join(x["para"] for x in paras)
    pf = fold(pn)
    for r in rows:
        nm = a.nfc(a.N.get(r["target"], {}).get("node_name", ""))
        if nm and nm not in pn and fold(nm) in pf:
            mm += 1
out["herb_name_tone_mark_mismatch_edges"] = mm
out["ndth_gom_edges_with_paragraph"] = sum(len(rows) for fid, rows in a.gom_by_fid.items() if a.para_by_fid.get(fid))

# (2) A2 classes (assigned after reading the 9 distinct labels)
CLASS = {
    "kiêng kỵ": "prohibition_as_indication",
    "(kiêng: người hen)": "prohibition_as_indication",
    "thuốc dùng ngoài — chỉ định": "route_inside_indication_label",
    "thuốc bôi ngoài chữa mụn nhọt (lưu hoàng, đại phong tử, xà sàng tử) — chỉ định": "route_inside_indication_label",
    "giải độc (thuốc) và thuốc có độc": "book_index_group_mixes_toxicity_class",
    "lòng bụng có hơi độc và tỳ vị lạnh đau": "lexicon_false_positive_poisoning_or_toxic_qi",
    "ăn nhầm các thứ chim có độc": "lexicon_false_positive_poisoning_or_toxic_qi",
    "thấy có độc trong bụng mà hạc không ra": "lexicon_false_positive_poisoning_or_toxic_qi",
    "tống hơi độc ra": "lexicon_false_positive_poisoning_or_toxic_qi",
}
cl = Counter()
books = Counter()
for l in R["A2_leaks"]:
    k = CLASS.get(l["label"], "unclassified")
    cl[(l["layer"], k)] += 1
    if l["layer"] == "book":
        books[(k, l["book"])] += 1
out["A2_classes"] = [{"layer": a_, "class": b, "edges": n} for (a_, b), n in sorted(cl.items())]
out["A2_classes_by_book"] = [{"class": a_, "book": b, "edges": n} for (a_, b), n in sorted(books.items())]
out["A2_index_group_herbs"] = sorted({l["herb"] for l in R["A2_leaks"] if l["label"] == "giải độc (thuốc) và thuốc có độc"})

# (3) A3b detoxifying codes only
DETOX = {"sao", "dot", "nuong", "tam", "ngam", "hap", "toi", "u_len_men"}
d = [x for x in R["A3b_cases"] if set(x["codes"]) & DETOX]
out["A3b_detox"] = {"toxic_uses": R["A3b_toxic_processing"]["toxic_uses"], "with_detox_step_in_page_record": len(d),
                    "in_released_graph": sum(x["in_graph"] for x in d),
                    "herbs": dict(Counter(a.nfc(x["herb"]) for x in d).most_common())}
print(json.dumps(out, ensure_ascii=False, indent=1))
