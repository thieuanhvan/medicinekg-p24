"""HONG NGHIA pha A: tu ban ghi trang (data/sources/books/hnghia/trang/*.json) -> ba bang CSV + khop vao tu vung vi thuoc.

  data/sources/books/hnghia/name_pairs.csv     moi dong = mot CAP han_viet <-> nom trong *Nam duoc quoc ngu phu* (ma_nguon HNGTYT_TT501, trang, doan, cau_so)
      KHONG mang cot nguyen_van (anh Van 15/09: gop lai la gan tron van ban ban dich 2007); nguyen van chi o ban ghi trang (data/sources/books/hnghia/trang/, khong commit)
  data/sources/books/hnghia/actions.csv   moi dong = mot PHAT BIEU vi -> cong dung trong *Truc giai chi nam duoc tinh phu* (+ luu_y: kieng ky, cach dung, so sanh)
  data/sources/books/hnghia/vocab_match.csv  moi cap doi chieu voi tu vung vi thuoc cua NDTH (vocab_herbs.py: tu dien 499 vi + khai niem KV_*):
      khop_hv   = han_viet trung dau muc tu dien 499 vi / trung ten mot khai niem hoac bien the
      khop_nom  = goc cua ten Nom (qua tach()) trung khai niem / bien the
      ket_luan  = xac_nhan (hai ve cung khai niem) | mau_thuan (hai ve ra hai khai niem) | them_ten_hv | them_ten_nom (mot ve khop, ve kia la ten moi)
                  | moi (khong ve nao khop: vi Hong Nghia noi ma NDTH khong dung)
Xuat xu: moi dong mang ma_nguon = HNGTYT_TT501 (data/graph/sources.csv) - CUNG an ban 2007 voi NDTH_TT501 nhung la TAC PHAM KHAC;
khong tron voi cac cot can_cu heuristic cua NDTH. Chay sau hn_page_record.py kiem; truoc vocab_herbs.py (tu vung doc vocab_match.csv de them cot hnghia).
Chay: python hn_name_pairs.py
"""
from __future__ import annotations
import collections, csv, json, re, sys
from pathlib import Path
for _l in (sys.stdout, sys.stderr):
    try: _l.reconfigure(encoding="utf-8")
    except (AttributeError, ValueError): pass
G = Path(__file__).parent; sys.path.insert(0, str(G))
from vocab_herbs import kd, tach, nap_bang_vi  # noqa: E402
from load_graph import ma  # noqa: E402
TRANG = G / "data/sources/books/hnghia/trang"; OUT = G / "data/sources/books/hnghia"; V = G / "data/vocab"

def bo_ngoac(s: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"\s*\([^)]*\)", "", s)).strip(" ,.;:")

def doc_ban_ghi():
    caps, tds = [], []
    for p in sorted(TRANG.glob("*.json")):
        d = json.load(p.open(encoding="utf-8"))
        for dn in d["doan"]:
            for j, c in enumerate(dn.get("cau", []), 1):
                for cp in c.get("cap", []):
                    caps.append({"cap_id": "", "ma_nguon": d["ma_nguon"], "tac_pham": d["tac_pham"], "phan": d["phan"], "trang_pdf": d["trang_pdf"],
                                 "trang_in": d["trang_in_doc_duoc"], "doan_so": dn["so"], "doan_tieu_de": dn.get("tieu_de", ""), "cau_so": j,
                                 "han_viet": cp["han_viet"], "nom": cp["nom"], "bo_phan": cp.get("bo_phan", ""), "cong_dung": cp.get("cong_dung", ""),
                                 "chu_thich_so": cp.get("chu_thich", ""), "ghi_chu": cp.get("ghi_chu", "")})
                for t in c.get("tac_dung", []):
                    tds.append({"tac_dung_id": "", "ma_nguon": d["ma_nguon"], "tac_pham": d["tac_pham"], "phan": d["phan"], "muc": d.get("muc", ""), "trang_pdf": d["trang_pdf"],
                                "trang_in": d["trang_in_doc_duoc"], "doan_so": dn["so"], "doan_tieu_de": dn.get("tieu_de", ""), "cau_so": j,
                                "vi": t["vi"], "cong_dung": t["cong_dung"], "luu_y": t.get("luu_y", "")})
    for i, r in enumerate(caps, 1): r["cap_id"] = f"HN_C{i:04d}"
    for i, r in enumerate(tds, 1): r["tac_dung_id"] = f"HN_T{i:04d}"
    return caps, tds

def doc_phuong():
    """Pha B (15/09/2026): 13 phuong gia giam + Bo am don + 37 phuong thuong han -> ba bang: phuong, phuong_vi (cong thuc), gia_giam; + chu_tri (bang chi dinh -> phuong, in 449)."""
    ph, vi, gg, ct = {}, [], [], []
    for p in sorted(TRANG.glob("*.json")):
        d = json.load(p.open(encoding="utf-8"))
        for i, c in enumerate(d.get("chu_tri", []), 1):
            ct.append({"ma_nguon": d["ma_nguon"], "trang_in": d["trang_in_doc_duoc"], "so": i, "chi_dinh": c["chi_dinh"], "phuong": " | ".join(c["phuong"])})
        if d["phan"] != "phuong": continue
        for x in d["doan"]:
            k = (d["nhom"], x["so"]); r = ph.setdefault(k, {"phuong_id": f"HN_{'TTP' if d['nhom'] == 'thap_tam_phuong' else 'TH'}_{x['so']}", "nhom": d["nhom"], "so": x["so"], "ten": x["ten"],
                 "ghi_ten": "", "goc": "", "kinh": "", "chi_dinh": "", "cach_dung": "", "hoi_dap": "", "phu": "", "trang_in": str(d["trang_in_doc_duoc"]), "ma_nguon": d["ma_nguon"], "ghi_chu": ""})
            for f_ in ("ghi_ten", "goc", "kinh"):
                if x.get(f_) and not r[f_]: r[f_] = x[f_]
            for f_ in ("chi_dinh", "cach_dung", "hoi_dap", "ghi_chu"):
                if x.get(f_): r[f_] = (r[f_] + " " + x[f_]).strip()
            if x.get("phu"): r["phu"] = (r["phu"] + " / " + " / ".join(x["phu"])).strip(" /")
            if str(d["trang_in_doc_duoc"]) not in r["trang_in"].split(";"): r["trang_in"] += f";{d['trang_in_doc_duoc']}"
            for j, v in enumerate(x["cong_thuc"], 1):
                vi.append({"phuong_id": r["phuong_id"], "thu_tu": len([w for w in vi if w["phuong_id"] == r["phuong_id"]]) + 1, "vi": v["vi"], "luong": v["luong"], "ghi": v["ghi"], "trang_in": d["trang_in_doc_duoc"]})
            for j, g in enumerate(x["gia_giam"], 1):
                n = len([w for w in gg if w["phuong_id"] == r["phuong_id"]]) + 1
                gg.append({"gia_giam_id": f"{r['phuong_id']}_GG{n:02d}", "phuong_id": r["phuong_id"], "dieu_kien": g["dieu_kien"], "them": " | ".join(g["them"]), "bot": " | ".join(g["bot"]),
                           "hop": " | ".join(g["hop"]), "ghi": g["ghi"], "trang_in": d["trang_in_doc_duoc"]})
    return list(ph.values()), vi, gg, ct

def doc_y_luan():
    """Pha C (15/09/2026): y luan -> menh de (doctrine.csv), tang phu hinh trang (organs.csv), 12 kinh (meridians.csv), thuoc quy kinh (meridian_entries.csv)."""
    md, tang, kinh, qk = [], [], {}, []
    for p in sorted(TRANG.glob("*.json")):
        d = json.load(p.open(encoding="utf-8"))
        if d["phan"] != "y_luan": continue
        pdf = d["trang_pdf"]; goc = "tang_bo_1723" if 395 <= pdf <= 414 else "ban_1717"   # chu thich chan trang: phan B in them tu 1723 (giong Van benh hoi xuan); phan A (394) va Tang phu kinh lac (415+) co tu 1717
        for dn in d["doan"]:
            for m in dn["menh_de"]:
                md.append({"ly_luan_id": f"HN_Y{len(md)+1:04d}", "muc": d.get("muc", ""), "doan": dn["so"], "ten": m["ten"], "nguyen_van": m["nguyen_van"], "loai": m["loai"],
                           "thuc_the": " | ".join(m["thuc_the"]), "nguon_ly_luan": goc, "trang_in": d["trang_in_doc_duoc"], "ma_nguon": d["ma_nguon"]})
        for t in d.get("tang", []):
            tang.append({"tang_id": f"HN_TANG_{len(tang)+1:02d}", "ten": t["ten"], "mo_ta": t["mo_ta"], "thuoc_tinh": " | ".join(t["thuoc_tinh"]), "trang_in": d["trang_in_doc_duoc"], "ma_nguon": d["ma_nguon"]})
        for k in d.get("kinh", []):
            r = kinh.setdefault(k["ten"], {"kinh_id": f"HN_KINH_{k['so']:>02}", "so": k["so"], "ten": k["ten"], "tang_phu": k["tang_phu"], "duong_di": "", "thi_dong": "", "so_sinh": "", "kieng": "", "trang_in": str(d["trang_in_doc_duoc"]), "ma_nguon": d["ma_nguon"]})
            for f_ in ("tang_phu", "kieng"):
                if k.get(f_) and not r[f_]: r[f_] = k[f_]
            if k.get("duong_di"): r["duong_di"] = (r["duong_di"] + " / " + " / ".join(k["duong_di"])).strip(" /")
            for f_ in ("thi_dong", "so_sinh"):
                if k.get(f_): r[f_] = (r[f_] + " " + k[f_]).strip()
            if str(d["trang_in_doc_duoc"]) not in r["trang_in"].split(";"): r["trang_in"] += f";{d['trang_in_doc_duoc']}"
            for td_, vis in k["thuoc"].items():
                for v in vis:
                    huong = "đi lên" if "đi lên" in v else ("đi xuống" if "đi xuống" in v else "")
                    ten_vi = re.sub(r"\s*\((đi lên|đi xuống)\)", "", v).strip()
                    qk.append({"kinh_id": r["kinh_id"], "kinh": k["ten"], "tac_dung": td_, "vi": ten_vi, "huong": huong, "trang_in": d["trang_in_doc_duoc"], "ma_nguon": d["ma_nguon"]})
    return md, tang, list(kinh.values()), qk

def ghi_csv(p: Path, rows: list[dict]):
    with p.open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)

def doc_cap() -> list[dict]:
    return list(csv.DictReader((OUT / "name_pairs.csv").open(encoding="utf-8-sig"))) if (OUT / "name_pairs.csv").exists() else []

def khop(caps: list[dict], tv: list[dict], kn: dict, khoa_bv: dict | None = None) -> list[dict]:
    """Doi chieu tung cap voi tu vung NDTH (tv = dong bien the, kn = khai_niem_id -> dong khai niem; goi tu vocab_herbs.py
    voi bang vua dung trong bo nho). Khoa: kd() giu dau; ten Nom qua tach() de lay goc."""
    if khoa_bv is None: _, khoa_bv = nap_bang_vi()
    theo_ten = {}  # khoa ten -> khai_niem_id (ten_chuan cua khai niem, ten_goc cua bien the)
    for kid, r in kn.items(): theo_ten.setdefault(kd(r["ten_chuan"]), kid)
    for r in tv: theo_ten.setdefault(kd(bo_ngoac(r["ten_goc"])), r["khai_niem_id"])
    bv_kid = {}  # so muc tu dien -> khai niem (qua bien the co bang_vi_so)
    for r in tv:
        if r["bang_vi_so"]: bv_kid.setdefault(r["bang_vi_so"], r["khai_niem_id"])
    out = []; dem = collections.Counter()
    for c in caps:
        if not c.get("han_viet"): continue
        hv = kd(bo_ngoac(c["han_viet"])); nom = bo_ngoac(c["nom"])
        # ve Han-Viet
        h = khoa_bv.get(hv); kid_hv = ""; cach_hv = ""
        if h:
            muc, cach = h; cach_hv = f"bang_vi:{muc['so']}:{cach}"; kid_hv = bv_kid.get(muc["so"], "") or theo_ten.get(kd(muc["_goc"]), "")
        if not kid_hv and hv in theo_ten: kid_hv = theo_ten[hv]; cach_hv = cach_hv or "ten"
        # ve Nom: thu ca ten, roi goc sau tach
        t = tach(nom); kid_nom = ""; cach_nom = ""
        for k, cach in ((kd(nom), "ten"), (kd(t["goc"]), "goc")):
            if k in theo_ten: kid_nom = theo_ten[k]; cach_nom = cach; break
            hb = khoa_bv.get(k)
            if hb:
                kid_nom = bv_kid.get(hb[0]["so"], "") or theo_ten.get(kd(hb[0]["_goc"]), ""); cach_nom = f"bang_vi:{hb[0]['so']}:{hb[1]}"
                if kid_nom: break
        if kid_hv and kid_nom: kl = "xac_nhan" if kid_hv == kid_nom else "mau_thuan"
        elif kid_hv: kl = "them_ten_nom"
        elif kid_nom: kl = "them_ten_hv"
        else: kl = "moi"
        dem[kl] += 1
        out.append({**{k: c[k] for k in ("cap_id", "ma_nguon", "trang_in", "han_viet", "nom")}, "goc_nom": t["goc"], "bo_phan_nom": t["bo_phan"] or c["bo_phan"],
                    "khop_hv": cach_hv, "khai_niem_hv": kid_hv, "ten_khai_niem_hv": kn.get(kid_hv, {}).get("ten_chuan", ""),
                    "khop_nom": cach_nom, "khai_niem_nom": kid_nom, "ten_khai_niem_nom": kn.get(kid_nom, {}).get("ten_chuan", ""),
                    "ket_luan": kl, "khai_niem_de_xuat": kid_hv or kid_nom or f"KV_{ma(t['goc'])}"})
    print("khop Hong Nghia <-> tu vung NDTH:", dict(dem), "/", len(out))
    return out

def cot_hnghia(kq: list[dict], tv: list[dict], kn: dict) -> None:
    """Them cot `hnghia` (cap Hong Nghia noi ve khai niem nay, co xuat xu) va `hnghia_mau_thuan` vao bang khai niem; cot `hnghia_cap` vao bang bien the.
    KHONG doi id, KHONG gop khai niem: mau thuan chi duoc ghi de nguoi duyet quyet."""
    theo_kid = collections.defaultdict(list); mt = collections.defaultdict(list)
    for r in kq:
        if r["ket_luan"] == "moi": continue
        s = f"{r['han_viet']} ↔ {r['nom']} ({r['cap_id']}, tr.{r['trang_in']}, {r['ket_luan']})"
        theo_kid[r["khai_niem_de_xuat"]].append(s)
        if r["ket_luan"] == "mau_thuan":
            for k in (r["khai_niem_hv"], r["khai_niem_nom"]): mt[k].append(f"{r['cap_id']}: {r['han_viet']} ↔ {r['nom']} = {r['khai_niem_hv']} ? {r['khai_niem_nom']}")
    for kid, k in kn.items():
        k["hnghia"] = " | ".join(theo_kid.get(kid, [])); k["hnghia_mau_thuan"] = " | ".join(mt.get(kid, []))
    theo_ten = collections.defaultdict(list)
    for r in kq:
        theo_ten[kd(bo_ngoac(r["han_viet"]))].append(r["cap_id"]); theo_ten[kd(bo_ngoac(r["nom"]))].append(r["cap_id"])
    for r in tv: r["hnghia_cap"] = ";".join(theo_ten.get(kd(bo_ngoac(r["ten_goc"])), []))

if __name__ == "__main__":
    caps, tds = doc_ban_ghi()
    ghi_csv(OUT / "name_pairs.csv", caps); ghi_csv(OUT / "actions.csv", tds)
    md, tang, kinh, qk = doc_y_luan()
    if md:
        ghi_csv(OUT / "doctrine.csv", md); ghi_csv(OUT / "organs.csv", tang); ghi_csv(OUT / "meridians.csv", kinh); ghi_csv(OUT / "meridian_entries.csv", qk)
        print(f"doctrine.csv {len(md)} menh de ({sum(1 for r in md if r['nguon_ly_luan']=='tang_bo_1723')} tang bo 1723); organs.csv {len(tang)}; meridians.csv {len(kinh)}; meridian_entries.csv {len(qk)} (vi rieng {len({r['vi'].lower() for r in qk})})")
    ph, vi, gg, ct = doc_phuong()
    if ph:
        ghi_csv(OUT / "formulas.csv", ph); ghi_csv(OUT / "formula_ingredients.csv", vi); ghi_csv(OUT / "modifications.csv", gg); ghi_csv(OUT / "indications.csv", ct)
        print(f"formulas.csv {len(ph)} phuong ({sum(1 for r in ph if r['goc'])} co phuong goc kinh dien); formula_ingredients.csv {len(vi)} dong; modifications.csv {len(gg)} (bot {sum(1 for r in gg if r['bot'])}, hop {sum(1 for r in gg if r['hop'])}); indications.csv {len(ct)}")
    print(f"name_pairs.csv {len(caps)} cap ({len({r['trang_pdf'] for r in caps})} trang, {len({kd(r['han_viet']) for r in caps})} ten Han-Viet, {len({kd(r['nom']) for r in caps})} ten Nom); "
          f"actions.csv {len(tds)} phat bieu ({len({kd(r['vi']) for r in tds})} vi)")
    # khop thu voi tu vung hien co tren dia (ban chinh thuc do vocab_herbs.py ghi khi chay chuoi)
    tv = list(csv.DictReader((V / "herb_variants.csv").open(encoding="utf-8-sig")))
    kn = {r["khai_niem_id"]: r for r in csv.DictReader((V / "herb_concepts.csv").open(encoding="utf-8-sig"))}
    kq = khop(caps, tv, kn); ghi_csv(OUT / "vocab_match.csv", kq)
    kids = {r["khai_niem_de_xuat"] for r in kq if r["ket_luan"] != "moi"}
    print(f"khai niem NDTH co it nhat mot cap Hong Nghia: {len(kids)}/{len(kn)}; cap 'moi' (ten Hong Nghia khong co trong NDTH): {sum(1 for r in kq if r['ket_luan']=='moi')}")
    # vi trong phu duoc tinh co trong tu vung?
    tv_ten = {kd(bo_ngoac(r["ten_goc"])) for r in csv.DictReader((V / "herb_variants.csv").open(encoding="utf-8-sig"))}
    kn_ten = {kd(r["ten_chuan"]) for r in csv.DictReader((V / "herb_concepts.csv").open(encoding="utf-8-sig"))}
    hv_hn = {kd(bo_ngoac(r["han_viet"])) for r in caps}
    co = sum(1 for r in tds if kd(bo_ngoac(r["vi"])) in tv_ten | kn_ten or kd(tach(bo_ngoac(r["vi"]))["goc"]) in kn_ten or kd(bo_ngoac(r["vi"])) in hv_hn)
    print(f"phat bieu cong dung co vi khop tu vung NDTH hoac phu 1: {co}/{len(tds)}")
