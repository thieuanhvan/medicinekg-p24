"""v2.1: replace identifiers built from book text (>=9 underscore tokens) by opaque codes.
Usage: python -I -X utf8 make_release_v2_1_opaque_ids.py <src_dir> <dst_dir> <private_map.csv>
The map file is private and is NOT part of the release."""
import os, re, sys, shutil, csv
src, dst, mapf = sys.argv[1:4]
RUN = re.compile(r"[A-Z0-9][A-Za-z0-9]*(?:_[A-Za-z0-9]+)+")
MIN_TOK = 9
mp, counter = {}, {}
def sub(m):
    s = m.group(0)
    if s.count("_") + 1 < MIN_TOK: return s
    if s not in mp:
        pre = s.split("_")[0]
        counter[pre] = counter.get(pre, 0) + 1
        mp[s] = f"{pre}_X{counter[pre]:06d}"
    return mp[s]
if os.path.exists(dst): shutil.rmtree(dst)
changed = {}
for dp, _, fs in os.walk(src):
    for f in sorted(fs):
        p = os.path.join(dp, f); q = os.path.join(dst, os.path.relpath(p, src))
        os.makedirs(os.path.dirname(q), exist_ok=True)
        if f.endswith((".csv", ".json", ".md", ".txt")) and not f.startswith("MANIFEST"):
            t = open(p, encoding="utf-8", newline="").read()
            t2 = RUN.sub(sub, t)
            if t2 != t: changed[os.path.relpath(p, src)] = sum(1 for _ in RUN.finditer(t) if _.group(0) in mp)
            open(q, "w", encoding="utf-8", newline="").write(t2)
        else:
            shutil.copy2(p, q)
with open(mapf, "w", encoding="utf-8", newline="") as h:
    w = csv.writer(h); w.writerow(["old_id", "new_id"]); w.writerows(sorted(mp.items()))
print("ids_remapped", len(mp)); 
for k, v in sorted(changed.items()): print(" ", k, v)
