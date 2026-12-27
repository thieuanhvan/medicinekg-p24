"""Rà cờ độc ĐTL v2: cắt đúng đoạn văn của từng mục (từ tên mục đến tên mục kế), bỏ cụm phủ định."""
import os
import csv,re,unicodedata,collections,sys
REL=(os.environ.get("P24_DIR", "./paper24") + "/release/p24_v1_20261203/csv/")
MV=(os.environ.get("MKG_REPO", ".") + "/data/sources/books/dtl/muc_vi.csv"); PM=(os.environ.get("MKG_REPO", ".") + "/data/sources/books/dtl/page_map.csv")
def bare(s):
    s=unicodedata.normalize("NFD",s.lower().replace("đ","d")); s="".join(c for c in s if unicodedata.category(c)!="Mn"); return " "+" ".join(re.sub(r"[^a-z0-9]+"," ",s).split())+" "
pm={}
for r in csv.DictReader(open(PM,encoding="utf-8-sig")):
    if r["trang_in"].strip(): pm.setdefault(int(r["trang_in"]),int(r["trang_pdf"]))
def txt(p): return open((os.environ.get("P24_LOCAL", "./p24_local") + "/p24_tc_out/dtl_full/pdf-%03d.txt")%pm[p],encoding="utf-8",errors="replace").read() if p in pm else ""
M=list(csv.DictReader(open(MV,encoding="utf-8-sig")))
H={h["node_id"]:h for h in csv.DictReader(open(REL+"TMHerb.csv",encoding="utf-8-sig"))}
NEG=[" khong doc "," khong co doc "," khong thay doc "," khong doc lam "," khong co chat doc "]
STRONG=[" doc bang a "," doc bang b "," rat doc "," co doc "," hoi doc "," doc manh "," cay doc "," qua doc "," la doc "," doc tinh "," it doc "]
WEAK=[" ngo doc "," trung doc "," chat doc "]
rows=[];st=collections.Counter();seg_fail=0
for i,m in enumerate(M):
    nid="DTL_%03d"%int(m["stt"]); h=H.get(nid)
    if not h: continue
    a=int(m["trang_in"]); b=int(m["trang_in_cuoi"] or a); T=bare(" ".join(txt(p) for p in range(a,b+1)))
    nm=bare(m["ten_vi"]).strip(); j=T.find(" "+nm+" ")
    if j<0: seg_fail+=1; j=0
    if i+1<len(M):
        nx=bare(M[i+1]["ten_vi"]).strip(); k=T.find(" "+nx+" ",j+len(nm)+1)
        if k>0 and int(M[i+1]["trang_in"])<=b: T=T[j:k]
        else: T=T[j:]
    else: T=T[j:]
    S=T
    for n in NEG: S=S.replace(n," ¬ ")
    s=[c.strip() for c in STRONG if c in S]; w=[c.strip() for c in WEAK if c in S]; neg=sum(T.count(n) for n in NEG)
    lvl="strong" if s else "weak" if w else "none"
    fl=h["toxicity_flag"] or "empty"; st[(lvl,fl)]+=1
    rows.append(dict(node_id=nid,name=h["name"],sci=h["scientific_name"][:50],pages=f"{a}-{b}",flag=fl,tox_text=h["toxicity"],level=lvl,strong=";".join(s),weak=";".join(w),neg_count=neg))
w=csv.DictWriter(open(sys.argv[1],"w",newline="",encoding="utf-8"),fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
print("heading not found",seg_fail)
for k,v in sorted(st.items()): print(k,v)
