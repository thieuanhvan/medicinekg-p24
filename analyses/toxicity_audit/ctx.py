import csv,re,unicodedata,sys
exec(open("audit2.py",encoding="utf-8").read().split("rows=[];")[0])
C={r["node_id"]:r for r in csv.DictReader(open("candidates_missing_flag.csv",encoding="utf-8"))}
out=[]
for i,m in enumerate(M):
    nid="DTL_%03d"%int(m["stt"])
    if nid not in C: continue
    a=int(m["trang_in"]); b=int(m["trang_in_cuoi"] or a); T=bare(" ".join(txt(p) for p in range(a,b+1)))
    nm=bare(m["ten_vi"]).strip(); j=max(0,T.find(" "+nm+" "))
    if i+1<len(M):
        k=T.find(" "+bare(M[i+1]["ten_vi"]).strip()+" ",j+len(nm)+1)
        T=T[j:k] if (k>0 and int(M[i+1]["trang_in"])<=b) else T[j:]
    S=T
    for n in NEG: S=S.replace(n," KHONGDOC ")
    snips=[]
    for c in STRONG:
        for mm in re.finditer(re.escape(c),S):
            snips.append(S[max(0,mm.start()-55):mm.end()+35].strip())
            if len(snips)>=2: break
        if len(snips)>=2: break
    out.append(f'{nid} {C[nid]["name"]} [{C[nid]["tier"]}] :: '+" || ".join(snips))
print("\n".join(out))
