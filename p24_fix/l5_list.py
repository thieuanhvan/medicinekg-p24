import csv,re,sys,collections
sys.stdout.reconfigure(encoding="utf-8")
T="./data/tables/"
ten={r["node_id"]:r["name"] for r in csv.DictReader(open(T+"TMSymptom.csv",encoding="utf-8-sig"))}
RE=re.compile(r"^(có tác dụng|tác dụng|trừ|giải|tiêu|bổ|lợi|thanh|hút|lên da non|sinh|khu|tán|ôn|dưỡng|hoạt|thông|cầm|chỉ|an thần|sát trùng|giảm)\b",re.I)
for t in ("HAS_SYMPTOM","INDICATED_FOR"):
  c=collections.Counter()
  for e in csv.DictReader(open(T+t+".csv",encoding="utf-8-sig")):
    if e["record_status"]!="active": continue
    n=ten.get(e["target_id"])
    if n and RE.search(n): c[(e["edition_id"],n)]+=1
  print(t, sum(c.values())); print(sorted(c.items()))
g=[e for e in csv.DictReader(open(T+"COMPOSED_OF.csv",encoding="utf-8-sig")) if e["source_id"] in ("PHUONG_HN_TH_10_GG03","PHUONG_HN_TH_12_GG03","PHUONG_HN_TH_16_GG01","PHUONG_HN_TH_17_GG02","PHUONG_HN_TH_36_GG01")]
print("L2 COMPOSED_OF", len(g))
