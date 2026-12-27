"""Kiem doc lap phep anh xa CSV -> bang lucoc do -> Neo4j (14/09/2026).

Doc lai data/tables/*.csv va data/neo4j/{nodes,rels}/*.csv, so voi data/graph (nguon su that) va voi
check_schema.KIEU_CANH (mien / anh hop le). Khong dung lai ket qua cua hai script xuat; doc tep that tren dia.
Dat = moi dong deu in "ok". Chay: python check_tables.py
"""
from __future__ import annotations
import csv, sys
from collections import Counter
from pathlib import Path

G = Path(__file__).parent
sys.path.insert(0, str(G))
from schema_names import NHAN, QUAN_HE, BANG_CHI_TIET, COT, MM_LOP, BRIDGE_LOP, BRIDGE_QUAN_HE, TM_CHUA_CO, GOV_LOP, STD_LOP, STD_QUAN_HE, GOV_QUAN_HE  # noqa: E402
DAO = {v: k for k, v in COT.items()}
_argv = sys.argv[:]; sys.argv = [sys.argv[0]]
from check_schema import KIEU_CANH  # noqa: E402
from schema_physical import TM_NODE, TM_REL  # noqa: E402
sys.argv = _argv

def doc(p, enc="utf-8-sig"):
    with open(p, encoding=enc) as f:
        rows = list(csv.DictReader(f))
    if enc == "utf-8":   # tep neo4j: tieu de co hau to kieu (page:int, quantity_min:float) tu 16/09 -> bo hau to de so voi bang
        rows = [{(k.rsplit(":", 1)[0] if ":" in k and not k.startswith(":") and k not in ("node_id:ID",) else k): v for k, v in r.items()} for r in rows]
    return rows

loi = 0
def bat(dk, msg):
    global loi
    print(("ok   " if dk else "LOI  ") + msg)
    if not dk: loi += 1

N = doc(G / "data/graph/nodes.csv"); E = doc(G / "data/graph/edges.csv")
cn = Counter(r["entity_type"] for r in N); ce = Counter(r["predicate"] for r in E)
loai = {r["node_id"]: r["entity_type"] for r in N}
B = G / "data/tables"; X = G / "data/neo4j"
# 1. Phu kin: moi ma co ten, moi ten co tep, khong tep la
bat(set(cn) == set(NHAN) - {k for k in NHAN if cn[k] == 0} and set(cn) <= set(NHAN), f"moi entity_type ({len(cn)}) co ten luoc do")
bat(set(ce) <= set(QUAN_HE), f"moi predicate ({len(ce)}) co ten luoc do")
tep_bang = {p.stem for p in B.glob("*.csv") if not p.stem.startswith("00_")}
DU = set(NHAN.values()) | set(QUAN_HE.values()) | set(BANG_CHI_TIET.values()) | set(MM_LOP) | set(BRIDGE_LOP) | set(BRIDGE_QUAN_HE) | set(TM_CHUA_CO) | set(GOV_LOP) | set(STD_LOP) | set(STD_QUAN_HE) | set(GOV_QUAN_HE)
bat(tep_bang == DU, f"data/tables co dung {len(tep_bang)} tep = TM {len(NHAN)} nhan + {len(QUAN_HE)} quan he + {len(BANG_CHI_TIET)} bang chi tiet + {len(TM_CHUA_CO)} lop TM chua co + chuan {len(STD_LOP)}+{len(STD_QUAN_HE)} + MM {len(MM_LOP)} + Bridge {len(BRIDGE_LOP)} nut + {len(BRIDGE_QUAN_HE)} quan he + {len(GOV_LOP)} quan tri, khong thua thieu ({sorted(tep_bang ^ DU)})")
for lop, cols in list(MM_LOP.items()) + list(BRIDGE_LOP.items()) + list(TM_CHUA_CO.items()) + list(GOV_LOP.items()) + list(STD_LOP.items()):
    h = [c.strip() for c in (B / f"{lop}.csv").open(encoding="utf-8-sig").readline().split(",")]
    bat(h == cols, f"{lop}: tieu de cot dung luoc do ({len(cols)} cot)")
for q, cols in list(BRIDGE_QUAN_HE.items()) + list(STD_QUAN_HE.items()) + list(GOV_QUAN_HE.items()):
    h = [c.strip() for c in (B / f"{q}.csv").open(encoding="utf-8-sig").readline().split(",")]
    bat(h == cols, f"{q}: tieu de cot dung luoc do")
# Bridge: moi SUBJECT tro toi nut TM co that; moi ASSERTED_IN tro toi nut TM co that
for q in ("SUBJECT", "ASSERTED_IN"):
    rows = doc(B / f"{q}.csv")
    bat(all(r["target_id"] in loai for r in rows), f"{q}: {len(rows)} canh, moi target_id la nut TM co that")
# 2. So dong tung bang = so nut / canh cua ma tuong ung, o ca tables lan neo4j
for ma, ten in NHAN.items():
    b = doc(B / f"{ten}.csv"); x = doc(X / "nodes" / f"{ten}.csv", "utf-8")
    bat(len(b) == cn[ma] == len(x), f"{ten}: {cn[ma]:,} nut = tables {len(b):,} = neo4j {len(x):,}")
    bat(all(r["code_vn"] == ma for r in b) and all(r[":LABEL"] == f"MKG;{ten}" and r["code_vn"] == ma for r in x), f"{ten}: code_vn = {ma}, :LABEL = MKG;{ten} tren moi dong")
    bat(list(b[0]) == TM_NODE[ten], f"{ten}: tieu de cot = bo cot khai bao trong schema_physical ({len(TM_NODE[ten])} cot)")
    bat({r["node_id"] for r in b} == {r["node_id"] for r in N if r["entity_type"] == ma} == {r["node_id:ID"] for r in x}, f"{ten}: tap node_id trung khop nguon")
    bat(all(c in DAO or c in ("code_vn",) for c in b[0]) and all(c in DAO or c in ("node_id:ID", "code_vn", ":LABEL") for c in x[0]), f"{ten}: moi ten cot la ten tieng Anh trong bang anh xa")
    # gia tri tung cot EN = gia tri cot VN goc, dong dau tien lam mau
    g0 = next(r for r in N if r["entity_type"] == ma); b0 = next(r for r in b if r["node_id"] == g0["node_id"])
    bat(all(b0[COT[c]] == g0[c] for c in g0 if c in COT and COT[c] in b0), f"{ten}: gia tri cot EN = gia tri cot VN (mau {g0['node_id']})")
for ma, ten in QUAN_HE.items():
    b = doc(B / f"{ten}.csv"); x = doc(X / "rels" / f"{ten}.csv", "utf-8")
    bat(len(b) == ce[ma] == len(x), f"{ten}: {ce[ma]:,} canh = tables {len(b):,} = neo4j {len(x):,}")
    bat(all(r[":TYPE"] == ten and r["code_vn"] == ma for r in x), f"{ten}: :TYPE = {ten}, code_vn = {ma}")
    goc = Counter((r["source"], r["target"]) for r in E if r["predicate"] == ma)
    bat(Counter((r["source_id"], r["target_id"]) for r in b) == goc == Counter((r[":START_ID"], r[":END_ID"]) for r in x), f"{ten}: bo (source_id, target_id) trung khop nguon")
    hdr = list(b[0]) if b else [l.strip() for l in (B / f"{ten}.csv").open(encoding="utf-8-sig").readline().split(",")]   # v12 20:30: header-only tables
    bat(all(c in DAO or c == "code_vn" for c in hdr), f"{ten}: moi ten cot la ten tieng Anh trong bang anh xa")
    bat(hdr == TM_REL[ten], f"{ten}: tieu de cot = bo cot khai bao trong schema_physical ({len(TM_REL[ten])} cot)")
    # 3. Hai dau canh dung mien / anh cua luoc do (KIEU_CANH), dich sang ten tieng Anh
    can_s, can_t = KIEU_CANH[ma]
    can_s = set(can_s) if isinstance(can_s, tuple) else {can_s}; can_t = set(can_t) if isinstance(can_t, tuple) else {can_t}
    sai = [r for r in b if loai[r["source_id"]] not in can_s or loai[r["target_id"]] not in can_t]
    bat(not sai, f"{ten}: moi canh di tu {sorted(NHAN[c] for c in can_s)} toi {sorted(NHAN[c] for c in can_t)}")
    bat(all(r["source_id"] in loai and r["target_id"] in loai for r in b), f"{ten}: moi source_id/target_id la node_id co that")
# 4. Bang anh xa
am = doc(B / "00_SchemaMapping.csv")
bat(len(am) == len(NHAN) + len(QUAN_HE) + len(BANG_CHI_TIET) and all(int(r["rows"]) == (cn.get(r["code_vn"], 0) if r["kind"] == "nhan_nut" else ce.get(r["code_vn"], 0) if r["kind"] == "quan_he" else int(r["rows"])) for r in am), f"00_SchemaMapping.csv: {len(NHAN) + len(QUAN_HE) + len(BANG_CHI_TIET)} dong, rows khop nguon")
cm = doc(B / "00_ColumnMapping.csv")
bat({r["column_vn"] for r in cm} == set(COT) and len({r["column_en"] for r in cm}) == len(cm), f"00_ColumnMapping.csv: {len(cm)} cot, ten EN khong trung")
# moi cot cua moi bang chi tiet cung da doi ten
for f in sorted((G / "data/graph").glob("*.csv")):
    if f.name in ("nodes.csv", "edges.csv") or ".bak" in f.name: continue
    h_vn = [c.strip() for c in f.open(encoding="utf-8-sig").readline().split(",")]
    h_en = [c.strip() for c in (B / f"{BANG_CHI_TIET[f.stem]}.csv").open(encoding="utf-8-sig").readline().split(",")]
    bat(h_en == [COT[c] for c in h_vn], f"{BANG_CHI_TIET[f.stem]}: tieu de cot = ban dich EN cua {f.name}")
# 5. xlsx
try:
    from openpyxl import load_workbook
    wb = load_workbook(B / "tables.xlsx", read_only=True)
    sh = set(wb.sheetnames)
    bat({"00_SchemaMapping", "00_ColumnMapping", "00_CodeLists"} | set(NHAN.values()) | set(QUAN_HE.values()) <= sh, f"tables.xlsx: {len(sh)} sheet, du {len(NHAN)} nhan + {len(QUAN_HE)} quan he + 3 bang anh xa")
    h = next(wb["TMFormula"].iter_rows(min_row=1, max_row=1, values_only=True))
    bat(all(c in DAO or c == "code_vn" for c in h), "xlsx sheet TMFormula: tieu de cot tieng Anh")
    for ma, ten in list(NHAN.items())[:3] + list(QUAN_HE.items())[:2]:
        n = sum(1 for _ in wb[ten].iter_rows(values_only=True)) - 1
        bat(n == (cn.get(ma) or ce.get(ma)), f"xlsx sheet {ten}: {n:,} dong")
except ImportError:
    print("(bo qua xlsx: khong co openpyxl)")
print("\nDAT: anh xa CSV -> bang -> Neo4j khop nguon." if loi == 0 else f"\n{loi} LOI")
sys.exit(1 if loi else 0)
