"""Rà cờ độc ĐTL: so cờ trong TMHerb với dấu hiệu độc in trong OCR khoảng trang của từng mục."""
import os
import csv,re,unicodedata,collections,json,sys
REL=(os.environ.get("P24_DIR", "./paper24") + "/release/p24_v1_20261203/csv/")
MV=(os.environ.get("MKG_REPO", ".") + "/data/sources/books/dtl/muc_vi.csv"); PM=(os.environ.get("MKG_REPO", ".") + "/data/sources/books/dtl/page_map.csv")
def low(s): return unicodedata.normalize("NFC",s.lower())
def bare(s):
    s=unicodedata.normalize("NFD",s.lower().replace("đ","d")); s="".join(c for c in s if unicodedata.category(c)!="Mn"); return " "+" ".join(re.sub(r"[^a-z0-9]+"," ",s).split())+" "
pm={}
for r in csv.DictReader(open(PM,encoding="utf-8-sig")):
    if r["trang_in"].strip(): pm.setdefault(int(r["trang_in"]),int(r["trang_pdf"]))
def txt(p): return open((os.environ.get("P24_LOCAL", "./p24_local") + "/p24_tc_out/dtl_full/pdf-%03d.txt")%pm[p],encoding="utf-8",errors="replace").read() if p in pm else ""
# cue strength: A = dangerous-poison listing; B = explicit toxic wording; C = weak (ngộ độc/chất độc, may be about antidote)
CUES={"A":[" doc bang a "," doc bang b "," bang a "," bang b "],
      "B":[" rat doc "," co doc "," hoi doc "," doc manh "," it doc "," cay doc "," qua doc "," la doc "," vi thuoc doc "],
      "C":[" ngo doc "," trung doc "," chat doc "," gay doc "]}
H={h["node_id"]:h for h in csv.DictReader(open(REL+"TMHerb.csv",encoding="utf-8-sig"))}
rows=[];st=collections.Counter()
for m in csv.DictReader(open(MV,encoding="utf-8-sig")):
    nid="DTL_%03d"%int(m["stt"]); h=H.get(nid)
    if not h: st["no_herb_row"]+=1; continue
    a=int(m["trang_in"]); b=int(m["trang_in_cuoi"] or a); T=bare(" ".join(txt(p) for p in range(a,b+1)))
    hit={k:[c.strip() for c in v if c in T] for k,v in CUES.items()}
    lvl="A" if hit["A"] else "B" if hit["B"] else "C" if hit["C"] else ""
    fl=h["toxicity_flag"]; st[(lvl or "none", fl or "empty")]+=1
    rows.append(dict(node_id=nid,name=h["name"],sci=h["scientific_name"][:60],pages=f"{a}-{b}",flag=fl,tox_text=h["toxicity"],cue_level=lvl,cues=";".join(sum(hit.values(),[])),tinh_vi=m["tinh_vi_quy_kinh"][:80]))
w=csv.DictWriter(open(sys.argv[1],"w",newline="",encoding="utf-8"),fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
for k,v in sorted(st.items(),key=str): print(k,v)
