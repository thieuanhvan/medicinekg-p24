# -*- coding: utf-8 -*-
"""So sanh hai thu muc bang CSV (data/tables hoac data/graph): so dong moi bang, so o doi theo cot.
Dung: python so_sanh.py <thu_muc_truoc> <thu_muc_sau> [bang1,bang2,...]"""
import csv, sys, collections
from pathlib import Path
sys.stdout.reconfigure(encoding="utf-8")
csv.field_size_limit(10**9)
A, B = Path(sys.argv[1]), Path(sys.argv[2])
chon = set(sys.argv[3].split(",")) if len(sys.argv) > 3 else None

def doc(p):
    with p.open(encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))

def khoa(r, i):
    if r.get("node_id"): return r["node_id"]
    if "source_id" in r: return (r["source_id"], r.get("target_id"), r.get("ma_vn", ""), r.get("fact_id", ""))
    if "source" in r and "predicate" in r: return (r["source"], r["predicate"], r["target"])
    for c in ("log_id", "ma", "id", "prohibition_id", "dose_id"):
        if r.get(c): return r[c]
    return i

for pa in sorted(A.glob("*.csv")):
    if chon and pa.stem not in chon: continue
    pb = B / pa.name
    if not pb.exists(): print(f"{pa.stem}: MAT o sau"); continue
    ra, rb = doc(pa), doc(pb)
    ma = {khoa(r, i): r for i, r in enumerate(ra)}; mb = {khoa(r, i): r for i, r in enumerate(rb)}
    them = len(set(mb) - set(ma)); bot = len(set(ma) - set(mb))
    doi = collections.Counter(); hang = 0
    for k in set(ma) & set(mb):
        x, y = ma[k], mb[k]; d = [c for c in set(x) | set(y) if x.get(c, "") != y.get(c, "")]
        if d: hang += 1
        for c in d: doi[c] += 1
    if len(ra) != len(rb) or them or bot or doi:
        print(f"{pa.stem}: {len(ra)} -> {len(rb)} dong; +{them} -{bot}; {hang} hang doi; o doi: {dict(doi.most_common(8))}")
for pb in sorted(B.glob("*.csv")):
    if not (A / pb.name).exists() and (not chon or pb.stem in chon): print(f"{pb.stem}: MOI o sau")
