"""Tu vung VI THUOC cua Nam Duoc Than Hieu (14/09/2026): moi CACH VIET trong sach -> mot KHAI NIEM.

Cung khuon voi vocab_symptoms.py: hai bang, bang bien the (mot dong / cach viet) va bang khai niem
(mot dong / khai niem). Khac o cho: cuon sach mang san TU DIEN 499 vi (data/sources/books/ndth/glossary.csv, trang in 17-49) voi
dau muc Han-Viet va ten Nom, nen neo dau tien la chinh cuon sach ("Nguu tat" = "Re co xuoc" -> mot khai niem).

Mot ten vi trong bai thuoc = [dang] + [bo phan] + GOC + [trang thai / bao che]. Vi du:
    "Nuoc la ngai cuu sao"  -> dang=nuoc, bo_phan=la, goc=ngai cuu, bao_che=sao
    "Cut ga"                -> bo_phan=cut, goc=ga
    "Tran bi"               -> khop dau muc bang vi 167 (ten Nom "Vo Quit") -> goc=quít, bo_phan=vỏ
HAI MUC: khai niem = GOC (mot cay / mot con / mot chat), id KV_<goc>; muc tu dien 499 vi la MUC THUOC (goc + bo phan:
"Tru nao" = oc heo, "Tung chi" = nhua thong, "Tuu tao" = ba ruou) nen KHONG lam khai niem, ma lam neo o muc bien the
(`bang_vi_so`, `bang_vi_dau_muc`) va duoc liet ke duoi khai niem cua goc no. Chi khop tu dien khi CA TEN khop dau muc
hoac ten Nom (giu dau), khong khop theo goc - lan thu dau khop theo goc da gan "Phan heo" vao "Tru nao" va "La thong"
vao "Tung chi". "La dau" va "Vo re dau" cung khai niem "dau", khac bo_phan; bo_phan, bao_che, trang thai giu o cot rieng.
Nguoi doc YHCT co the muon "sinh khuong" / "can khuong" la hai khai niem: khi do sua bang khai niem, khong sua bo nap.

Heuristic, chua ai duyet: cot `can_kiem` = 1 khi co tach bat ky; `can_cu` ghi cach khop (bang_vi:<so> / goc / dung_moi).
Chay: python vocab_herbs.py  ->  data/vocab/herb_variants.csv, data/vocab/herb_concepts.csv
"""
from __future__ import annotations
import collections, csv, re, sys, unicodedata
from pathlib import Path

G = Path(__file__).parent
sys.path.insert(0, str(G))
from load_graph import ma, va_cham, ma_nhom, ma_telex  # noqa: E402

def kd(s: str) -> str:
    """Khoa khop: chu thuong, NFC, gon khoang trang. GIU DAU: 'dao' (luoi dao) khong duoc khop 'đào' (bang vi 155)."""
    return re.sub(r"\s+", " ", unicodedata.normalize("NFC", s).lower()).strip()

from herb_vocab_lists import DANG, BO_PHAN, TRANG_THAI   # 21/09: danh sach dong o mot tep rieng (schema_physical cung dung); BO_PHAN co them bo phan chi de ma mo ta in
BO_PHAN_TACH = BO_PHAN[:BO_PHAN.index("vỏ trong") + 1]   # 69 muc dau (den "vỏ trong") = danh sach tach ten goc (khong doi hanh vi bo tach)
LOAI_TU = ["cây", "con"]  # chi hai loai tu nay bo duoc: "la cay dau" -> dau. "co", "rau", "day" la mot phan cua ten (co cu, rau sam, day to hong)
BAO_CHE = r"(sao (vàng|đen|cháy|qua|giòn|thơm|với [^,]+|tồn tính|rượu|giấm|muối|mật|gừng|cám|khô)?|nướng( chín)?|đốt( tồn tính| ra tro| cháy| thành than)?|tán( nhỏ| bột| mịn)?|nghiền( nhỏ)?|giã( nát| nhỏ| dập)?|tẩm( rượu| giấm| mật| muối| nước gừng| sữa)?|chích( mật)?|nung( đỏ)?|phơi khô|sấy( khô)?|luộc( chín)?|rang( vàng| cháy)?|thái( nhỏ| lát| mỏng)?|mài|ngâm( rượu| nước| giấm)?|bỏ (vỏ|hạt|hột|lõi|ruột|đầu|chân|cánh|đầu chân|cánh chân|gai|màng|cuống|lông|xơ|tim|vỏ ngoài|đầu đuôi|mắt|đốt)|rửa sạch|xé nhỏ|bào( mỏng)?|bỏ đi|rút lõi|cạo vỏ|tách vỏ|khử độc|chưng|hấp|đồ chín|nấu chín|hầm|nghiền nát|nhai nát|băm nhỏ|đập dập|ép lấy nước|vắt lấy nước)"
# KHONG tach mau (dau den / dau do), nep / te, dai / rung / nha, nam / bac / ta / tau: chung phan biet LOAI vi thuoc, khong phai trang thai.
# TRANG_THAI: xem herb_vocab_lists
RE_BC = re.compile(r"\s+" + BAO_CHE + r"$", re.I)
RE_TT = re.compile(r"\s+" + TRANG_THAI + r"$", re.I)
DUNG_MOI = {"nước", "rượu", "giấm", "cháo", "cơm", "nước cơm", "nước sôi", "nước nóng", "nước lạnh", "nước giếng", "nước mưa", "nước sông", "nước đun sôi để nguội"}

def tach(ten: str) -> dict:
    t = re.sub(r"\s+", " ", ten).strip(); ngoac = ""
    m = re.search(r"\(([^)]*)\)", t)
    if m: ngoac = m.group(1).strip(); t = re.sub(r"\s*\([^)]*\)", "", t).strip()
    goc = t.lower(); bao_che, trang_thai = [], []
    # duoi: bao che / trang thai, lap cho toi khi het (toi da 3 lan)
    for _ in range(3):
        m = RE_BC.search(goc)
        if m and m.start() > 0: bao_che.insert(0, m.group(1)); goc = goc[:m.start()].strip(); continue
        m = RE_TT.search(goc)
        if m and m.start() > 0: trang_thai.insert(0, m.group(1)); goc = goc[:m.start()].strip(); continue
        break
    # dau: dang (nuoc/ruou/bot...) roi bo phan, roi loai tu
    dang = ""; bo_phan = ""
    for d in sorted(DANG, key=len, reverse=True):
        if goc.startswith(d + " "):
            dang = d; goc = goc[len(d):].strip(); break
    for b in sorted(BO_PHAN_TACH, key=len, reverse=True):
        if goc.startswith(b + " "):
            bo_phan = b; goc = goc[len(b):].strip(); break
    for l in LOAI_TU:
        if goc.startswith(l + " ") and len(goc.split()) > 1:
            goc = goc[len(l):].strip(); break
    if not goc:  # "Nuoc", "Ruou", "La" (chi co dang / bo phan)
        goc = dang or bo_phan or t.lower(); dang = "" if goc == dang else dang; bo_phan = "" if goc == bo_phan else bo_phan
    return {"goc": goc, "dang": dang, "bo_phan": bo_phan, "bao_che": "; ".join(bao_che), "trang_thai": "; ".join(trang_thai), "ngoac": ngoac}

def nap_bang_vi() -> tuple[list[dict], dict]:
    """Chi muc tu dien: khoa = dau muc (tung bien the / ) va tung phan ten Nom (nguyen van, giu dau) -> muc."""
    rows = list(csv.DictReader((G / "data/sources/books/ndth/glossary.csv").open(encoding="utf-8-sig")))
    khoa = {}
    for r in rows:
        tn = re.sub(r"\s*/[^/]*/\s*", " ", r["ten_nom"]); tn = re.sub(r"\([^)]*\)", "", tn)
        phan = [x.strip(" .") for x in re.split(r"[,;]", tn) if x.strip(" .")]
        r["_goc"] = tach(phan[0])["goc"] if phan else kd(r["dau_muc"].split("/")[0])
        r["_bo_phan"] = tach(phan[0])["bo_phan"] if phan else ""
        for dm in re.split(r"\s*/\s*", r["dau_muc"]):
            khoa.setdefault(kd(dm), (r, "dau_muc"))
        for x in phan:
            khoa.setdefault(kd(x), (r, "ten_nom"))
        # "/song/" "/kho/" trong ten Nom la dinh ngu cua muc: "Cu gung /song/" -> them khoa "cu gung song", "gung song"
        for m in re.finditer(r"/([^/]+)/", r["ten_nom"]):
            dn = m.group(1).strip()
            if phan:
                khoa.setdefault(kd(f"{phan[0]} {dn}"), (r, "ten_nom_dinh_ngu"))
                khoa.setdefault(kd(f"{r['_goc']} {dn}"), (r, "ten_nom_dinh_ngu"))
    return rows, khoa

if __name__ == "__main__":
    P = G / "data/graph"
    # CHI ten vi xuat hien trong bai thuoc (loai_tv vi_thuoc / dung_moi hoac chua gan). Nut muc tu dien BV_* va cap Hong Nghia HN_C*
    # (15/09 toi) cung la VI_THUOC nhung do load_graph tu noi vao khai niem; neu dua vao day se tu sinh khai niem lan hai (vong lap).
    n = [r for r in csv.DictReader((P / "nodes.csv").open(encoding="utf-8-sig"))
         if r["entity_type"] == "VI_THUOC" and not r["node_id"].startswith(("BV_", "HN_C", "WEB_", "DTL_")) and r.get("trang_thai_dong") != "deprecated"]   # 07/10/2026: soft-deleted rows stay in nodes.csv; never derive from them   # WEB_ / DTL_: nut trang web (v11) / muc tu Do Tat Loi (18/09 12:40) noi khai niem trong load_graph, khong sinh khai niem
    deg = collections.Counter(r["target"] for r in csv.DictReader((P / "edges.csv").open(encoding="utf-8-sig")) if r["predicate"] == "GOM")
    bang, khoa = nap_bang_vi()
    def goc_cua(r):
        ten = r["node_name"]; t = tach(ten); h = khoa.get(kd(re.sub(r"\s*\([^)]*\)", "", ten)))
        if h:
            muc, cach = h
            return t, muc, cach, (muc["_goc"] or t["goc"]), (t["bo_phan"] or muc["_bo_phan"])
        return t, None, "", t["goc"], t["bo_phan"]
    # luot 1: goc cua moi ten + goc cua moi muc tu dien -> nhom bi trung khi bo dau ('bấc'/'bạc', 'dâu'/'dầu'/'đậu') -> id Telex cho ca nhom
    vc = va_cham([goc_cua(r)[3] for r in n] + [m["_goc"] for m in bang])
    # v11 (16/09/2026 20:10): id ON DINH khi co nguon moi. Truoc: ca nhom va cham deu doi sang Telex (doi xung) -> mot ten web sai dau ('Bach thuoc')
    # lam 'Bạch thược' (91 lan, NDTH) mat id KV_BACH_THUOC. Nay: trong nhom va cham, goc DUONG NHIEM (nhieu lan nhac nhat; hoa thi co muc tu dien;
    # hoa nua thi thu tu chu) giu id thuong KV_<ma>, cac goc con lai mang id Telex. Doi voi ten moi den sau, id cu khong doi.
    goc_lan = collections.Counter(); goc_bang = set(m["_goc"].lower().strip() for m in bang)
    for r in n: goc_lan[goc_cua(r)[3].lower().strip()] += deg[r["node_id"]]
    for m in bang: goc_lan.setdefault(m["_goc"].lower().strip(), 0)
    duong_nhiem = {}
    for goc_k, lan in goc_lan.items():
        m_ = ma(goc_k)
        if m_ in vc:
            ung = (lan, goc_k in goc_bang, -len(goc_k), goc_k)
            if m_ not in duong_nhiem or ung > duong_nhiem[m_][0]: duong_nhiem[m_] = (ung, goc_k)
    def kid_cua(goc):
        m_ = ma(goc)
        if m_ in vc and duong_nhiem.get(m_, (None, None))[1] != goc.lower().strip(): return f"KV_{ma_telex(goc)}"
        return f"KV_{m_}"
    rows = []; kn = collections.defaultdict(lambda: {"so_bien_the": 0, "so_lan": 0, "bien_the": collections.Counter(), "muc": {}})
    for r in sorted(n, key=lambda r: -deg[r["node_id"]]):
        ten = r["node_name"]; so = deg[r["node_id"]]
        t, muc, cach, goc, bo_phan = goc_cua(r)
        if muc: can_cu = f"bang_vi:{muc['so']}:{cach}"; bv_so, bv_dm = muc["so"], muc["dau_muc"]
        else: can_cu = "goc"; bv_so = bv_dm = ""
        kid = kid_cua(goc)
        loai = "dung_moi" if (goc in DUNG_MOI and not bo_phan and not t["dang"]) or ten.lower() in DUNG_MOI else "vi_thuoc"
        if loai == "dung_moi": can_cu += ";dung_moi"
        tach_gi = any(t[k] for k in ("dang", "bao_che", "trang_thai", "ngoac")) or bool(bo_phan)
        rows.append({"vi_id": r["node_id"], "ten_goc": ten, "so_lan": so, "loai": loai, "khai_niem_id": kid, "ten_chuan": goc, "dang": t["dang"], "bo_phan": bo_phan,
                     "bao_che": t["bao_che"], "trang_thai": t["trang_thai"], "ghi_chu_ngoac": t["ngoac"], "bang_vi_so": bv_so, "bang_vi_dau_muc": bv_dm,
                     "can_cu": can_cu, "can_kiem": int(tach_gi and not muc)})
        k = kn[kid]; k["ten_chuan"] = goc; k["so_bien_the"] += 1; k["so_lan"] += so; k["bien_the"][ten] += so
        if muc: k["muc"][muc["so"]] = f"{muc['so']}:{muc['dau_muc']} ({muc['ten_nom']})"
    # muc tu dien co cung goc nhung chua xuat hien trong bai nao: van liet ke duoi khai niem (neu khai niem co)
    for muc in bang:
        kid = kid_cua(muc["_goc"])
        if kid in kn and muc["so"] not in kn[kid]["muc"]:
            kn[kid]["muc"][muc["so"]] = f"{muc['so']}:{muc['dau_muc']} ({muc['ten_nom']})*"
    V = G / "data/vocab"; V.mkdir(exist_ok=True)
    # Hong Nghia (HNGTYT_TT501, pha A): cap han_viet <-> nom cua CHINH TAC GIA doi chieu voi tu vung heuristic nay -> cot hnghia / hnghia_cap.
    # Khong doi id, khong gop: mau thuan ghi ra cho nguoi duyet (data/sources/books/hnghia/vocab_match.csv).
    import hn_name_pairs
    caps = hn_name_pairs.doc_cap()
    for k in kn.values(): k.setdefault("hnghia", ""); k.setdefault("hnghia_mau_thuan", "")
    for r in rows: r.setdefault("hnghia_cap", "")
    if caps:
        kq = hn_name_pairs.khop(caps, rows, kn, khoa); hn_name_pairs.ghi_csv(G / "data/sources/books/hnghia/vocab_match.csv", kq); hn_name_pairs.cot_hnghia(kq, rows, kn)
    with (V / "herb_variants.csv").open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
    with (V / "herb_concepts.csv").open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f); w.writerow(["khai_niem_id", "ten_chuan", "muc_bang_vi", "so_bien_the", "so_lan", "bien_the_top", "hnghia", "hnghia_mau_thuan"])
        for kid, k in sorted(kn.items(), key=lambda x: (-x[1]["so_lan"], x[0])):
            w.writerow([kid, k["ten_chuan"], " | ".join(k["muc"][s_] for s_ in sorted(k["muc"], key=int)), k["so_bien_the"], k["so_lan"],
                        " | ".join(f"{a} ({b})" for a, b in k["bien_the"].most_common(5)), k["hnghia"], k["hnghia_mau_thuan"]])
    print(f"khai niem co cap Hong Nghia: {sum(1 for k in kn.values() if k['hnghia'])}; mau thuan: {sum(1 for k in kn.values() if k['hnghia_mau_thuan'])}")
    c = collections.Counter(r["loai"] for r in rows); bv = [r for r in rows if r["bang_vi_so"]]
    tong_lan = sum(r["so_lan"] for r in rows)
    print(f"{len(rows)} ten vi -> {len(kn)} khai niem; {dict(c)}; ten khop dung muc tu dien 499 vi: {len(bv)} ten ({sum(r['so_lan'] for r in bv)}/{tong_lan} lan nhac), "
          f"{len({r['bang_vi_so'] for r in bv})} muc; khai niem co it nhat mot muc tu dien: {sum(1 for k in kn.values() if k['muc'])}; "
          f"can_kiem {sum(r['can_kiem'] for r in rows)}; bo_phan {sum(1 for r in rows if r['bo_phan'])}, dang {sum(1 for r in rows if r['dang'])}, "
          f"bao_che {sum(1 for r in rows if r['bao_che'])}, trang_thai {sum(1 for r in rows if r['trang_thai'])}")
