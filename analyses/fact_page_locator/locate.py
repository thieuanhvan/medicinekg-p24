"""Gán trang in cho từng dữ kiện ĐTL trong mục nhiều trang, bằng so khớp nhãn với OCR Tesseract (vie) của từng trang. Tất định, CPU."""
import os
import csv,sys,unicodedata,re,collections,json
REL=(os.environ.get("P24_DIR", "./paper24") + "/release/p24_v1_20261203/csv/")
OCR=(os.environ.get("P24_LOCAL", "./p24_local") + "/p24_tc_out/dtl_full/")
PM=(os.environ.get("MKG_REPO", ".") + "/data/sources/books/dtl/page_map.csv")
def T(n): return list(csv.DictReader(open(REL+n+".csv",encoding="utf-8-sig")))
def strip(s):
    s=unicodedata.normalize("NFD",s.lower().replace("đ","d"))
    s="".join(c for c in s if unicodedata.category(c)!="Mn")
    return re.sub(r"[^a-z0-9]+"," ",s).split()
in2pdf={}
for r in csv.DictReader(open(PM,encoding="utf-8-sig")):
    if r["trang_in"].strip(): in2pdf.setdefault(int(r["trang_in"]),int(r["trang_pdf"]))
cache={}
def page(pin):
    if pin in cache: return cache[pin]
    p=in2pdf.get(pin); t=None
    if p:
        try: t=" "+" ".join(strip(open(OCR+"pdf-%03d.txt"%p,encoding="utf-8",errors="replace").read()))+" "
        except FileNotFoundError: t=None
    cache[pin]=t; return t
lab={}
for n in ("TMSymptom","TMCondition","TMMeridian","TMPattern","TMDiagnosis","TMHerb","TMFormula"):
    try:
        for r in T(n): lab[r["node_id"]]=r.get("name") or ""
    except Exception: pass
def score(words,txt):
    if not words or txt is None: return 0.0
    if " "+" ".join(words)+" " in txt: return 1.0
    if len(words)<2: return 0.0
    bg=[" %s %s "%(a,b) for a,b in zip(words,words[1:])]
    return sum(b in txt for b in bg)/len(bg)
rows=[];stat=collections.Counter()
for rel in ("INDICATED_FOR","ENTERS_MERIDIAN"):
    for e in T(rel):
        if e["edition_id"]!="DTL": continue
        pr=e["page_range"]; m=re.fullmatch(r"(\d+)-(\d+)",pr or "")
        words=strip(lab.get(e["target_id"],""))
        if not m:   # single-page entry: calibration of the locator
            p=int(e["page"]); s=score(words,page(p)); nb=[q for q in (p-1,p+1) if score(words,page(q))>=1.0]
            stat["single_n"]+=1; stat["single_found"]+=s>=1.0; stat["single_found_bigram>=.8"]+=s>=0.8; stat["single_also_neighbour"]+=bool(nb)
            continue
        a,b=int(m[1]),int(m[2]); sc={p:score(words,page(p)) for p in range(a,b+1)}
        stat["multi_n"]+=1; stat["multi_missing_ocr"]+=any(page(p) is None for p in sc)
        strong=[p for p,s in sc.items() if s>=1.0]; weak=[p for p,s in sc.items() if s>=0.8]
        if len(strong)==1: res,pg="exact_unique",strong[0]
        elif len(strong)>1: res,pg="exact_multi",strong[0]
        elif len(weak)==1: res,pg="bigram_unique",weak[0]
        else: res,pg="unresolved",""
        stat[res]+=1; stat["moved_from_start" if pg and pg!=a else "kept_start"]+= bool(pg)
        rows.append(dict(relation=rel,source_id=e["source_id"],target_id=e["target_id"],label=lab.get(e["target_id"],""),page_start=a,page_end=b,fact_page=pg,method=res,cands=";".join(str(p) for p in (strong or weak))))
w=csv.DictWriter(open(sys.argv[1],"w",newline="",encoding="utf-8"),fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
print(json.dumps(stat,ensure_ascii=False,indent=0)); print("labels missing",sum(1 for r in rows if not r["label"]))
