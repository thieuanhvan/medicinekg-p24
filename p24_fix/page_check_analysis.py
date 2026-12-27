# -*- coding: utf-8 -*-
"""Kiem trang P24 - phan tich theo de cuong dang ky truoc (page_check_protocol.md, 30/09/2026 11:32).
Vao: data/vocab/p24_page_check_sample_20260930.csv (repo), page_check_frame.csv, rater1/out_*.csv (nguoi cham 1 = actor:assistant).
Ra:  page_check_rater1_assistant.csv (gop), page_check_results.md."""
import csv, datetime, math, subprocess
from collections import Counter, defaultdict
from pathlib import Path

HERE = Path(__file__).parent; G = Path(".")
Z = 1.959964
LOI = ["phu_dinh_cam_ky", "ke_thua_bien_the", "cong_dung_thanh_trieu_chung", "tieu_de_nhom_thanh_quan_he", "sai_trang", "sai_muc", "ocr_sai_chu", "chuan_hoa_sai", "khac"]
# dem loai khoi khung - in ra boi page_check_sample.py (30/09 11:35), chep lai de bao cao
LOAI_KHOI = {"cạnh web (TRACUUDUOCLIEU)": 849 + 108 + 171 + 4657 + 462, "hàng deprecated": 11, "INDICATED_FOR ĐTL 'xếp vị vào chương' (cấu trúc)": 753,
             "sự kiện mẫu thử P27 (khớp được 29/32; 3 cạnh mẫu thử không còn trong đồ thị đã sửa)": 29}

NGOAI = [
    "**Ánh xạ ảnh trang ĐTL sai quanh tr. 1016–1038** (dữ liệu `data/sources/books/dtl/page_map.csv`, dùng chung bởi app `page_image` và công cụ kiểm): bảng ghi pdf = in + 17 đều, nhưng bản quét THIẾU trang in 1016 (pdf 1033 = in 1017) và CHỤP LẶP trang in 1034 (pdf 1050 và pdf 1055). Đúng: in ≤ 1015 → +17; in 1017–1038 → +16; in ≥ 1039 → +17. Đã kiểm bằng số trang in trên ảnh pdf 1030–1061. Người chấm 2 sẽ thấy ảnh lệch một trang cho tr. 1017–1038 (trong mẫu: p24v:017 tr. 1019, p24v:046 tr. 1033; nút lật ±1 vẫn tới được). Số trang của đồ thị ở hai hàng này vẫn đúng.",
    "Tách ở chữ 'hoặc': 'X hoặc Y' thành một tên vị sai và mất X (ĐTL p24v:004); ở NDTH mỗi vế 'Hoặc…' lại thành một phương riêng nên số 'gạch' lệch thứ tự in (không nhất quán: Hoắc loạn P03 '…hoặc dùng cùi dừa' không tách).",
    "NDTH `CHUNG_DAU_VUNG_THUONG_VI_QIV_M19_P01` (bài gốc) mang cả Khương hoàng, Giấm, Rượu vốn chỉ thuộc biến thể 'Có phương gia…' (kế thừa ngược); Khương hoàng lại mang vai trò `thang`.",
    "NDTH `CHUNG_BI_DAI_TIEU_TIEN_QVI_M05_P08`: liều 'đều 5 đồng cân' của Ba đậu, Hoàng liên bị rải sang Hành, Muối, Lá ngải.",
    "NDTH tên chỉ định: tiêu đề không mở bằng 'Kinh trị' giữ nguyên tiền tố ('Các phương kinh nghiệm chữa…', 'Trị…', 'Lại có phương…'); câu 'Phương này có thể…' và lời khen 'đều hay cả' dính vào chỉ định/triệu chứng; 'Có phương gia…' ghi 'có phương' làm điều kiện biến thể; 'Nếu X thì…' không tách điều kiện (BT1 = BT2).",
    "ĐTL: công dụng phi y tế (duốc cá, trừ sâu) thành nút bệnh/chỉ định; chỉ định 'giun chui ống mật' lấy từ đoạn công dụng chung của mục, không từ dưới đơn (p24v:052); quy kinh / chủ trị của một bộ phận (thịt dê, lá sen, qua lâu bì) gắn cho cả mục.",
    "HNTY: câu 'Phương này cũng chữa…' thành triệu chứng; hai phương đánh số độc lập dưới một mục thành VARIANT_OF; 'Cách nuôi trâu bò' (biện pháp chăn nuôi) thành phương chữa.",
    "TMProhibition: `condition_verbatim` có khi tràn sang câu sau ('nên dùng bài này', HN p24v:098) hoặc rơi chữ 'không được' (p24v:099) — phán nghĩa vẫn đúng.",
    "Hồng Nghĩa / ĐTL: `page` = trang đầu mục (bài ca / đầu mục), sự kiện thường ở trang sau — 28/220 hàng lệch trang đầu mục (đúng quy ước, không tính lỗi).",
]

def wilson(x, n, z=Z):
    if n <= 0: return (float("nan"),) * 3
    p = x / n; d = 1 + z * z / n; c = (p + z * z / (2 * n)) / d; h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return p, max(0.0, c - h), min(1.0, c + h)

def weighted(cells):
    """cells: list of (N_h, n_h, x_h). Tra (p, lo, hi, n_eff, wald_lo, wald_hi) theo de cuong muc 5."""
    cells = [c for c in cells if c[1] > 0]
    Nt = sum(c[0] for c in cells)
    if not Nt: return (float("nan"),) * 6
    p = sum(N / Nt * x / n for N, n, x in cells)
    V = 0.0
    for N, n, x in cells:
        pt = (x + 0.5) / (n + 1); V += (N / Nt) ** 2 * (1 - n / N) * pt * (1 - pt) / n
    if V <= 0: return p, p, p, float("inf"), p, p
    # SUA DOI SAU DANG KY (30/09 11:40, ghi o de cuong): n_eff = p~(1 - p~)/V voi p~ = sum W_h p~_h (cung lam tron voi V), chan tren boi tong n.
    # Ban dang ky (p^(1 - p^)/V) cho n_eff ~ 0 khi p^ sat 1 (vd. 99,8 % -> n_eff 1, CI [18; 100]) - vo nghia.
    pt_all = sum(N / Nt * (x + 0.5) / (n + 1) for N, n, x in cells)
    neff = min(pt_all * (1 - pt_all) / V, sum(c[1] for c in cells))
    _, lo, hi = wilson(p * neff, neff)
    se = math.sqrt(V)
    return p, lo, hi, neff, max(0, p - Z * se), min(1, p + Z * se)

def pct(v): return "—" if v != v else f"{100 * v:.1f}"
def main():
    S = {r["row_id"]: r for r in csv.DictReader((G / "data/vocab/p24_page_check_sample_20260930.csv").open(encoding="utf-8-sig"))}
    FR = list(csv.DictReader((HERE / "page_check_frame.csv").open(encoding="utf-8-sig")))
    O = {}
    for f in sorted((HERE / "rater1").glob("out_*.csv")):
        for r in csv.DictReader(f.open(encoding="utf-8-sig")): O[r["row_id"].strip()] = {k.strip(): (v or "").strip() for k, v in r.items() if k}
    thieu = sorted(set(S) - set(O)); la = sorted(set(O) - set(S))
    rows = []
    for rid, s in S.items():
        o = O.get(rid, {})
        rows.append(dict(s, **{k: o.get(k, "") for k in ("muc_dung", "trang_quy_uoc", "trang_thuc", "trang_that", "nghia_dung", "sai_kieu", "loai_loi", "ghi_chu", "khong_cham_duoc", "rater")}))
    COT = ["row_id", "fact_key", "sach", "quan_he", "quyen", "trang", "chu_the_id", "doi_tuong_id", "muc_dung", "trang_quy_uoc", "trang_thuc", "trang_that", "nghia_dung", "sai_kieu", "loai_loi", "ghi_chu", "khong_cham_duoc", "rater"]
    with (HERE / "page_check_rater1_assistant.csv").open("w", newline="", encoding="utf-8-sig") as fh:
        w = csv.DictWriter(fh, fieldnames=COT, extrasaction="ignore"); w.writeheader(); w.writerows(rows)
    cham = [r for r in rows if r["nghia_dung"] in ("yes", "partly", "no") and not r["khong_cham_duoc"]]
    CHI = {"nghĩa đúng (chính)": lambda r: r["nghia_dung"] == "yes",
           "nghĩa đúng hoặc một phần": lambda r: r["nghia_dung"] in ("yes", "partly"),
           "đúng mục": lambda r: r["muc_dung"] == "yes",
           "đúng trang (quy ước trang đầu mục)": lambda r: r["trang_quy_uoc"] == "yes",
           "sự kiện in trên trang trích": lambda r: r["trang_thuc"] == "yes",
           "chặt (mục ∧ trang quy ước ∧ nghĩa yes)": lambda r: r["muc_dung"] == "yes" and r["trang_quy_uoc"] == "yes" and r["nghia_dung"] == "yes"}
    Nh = {(f["sach"], f["quan_he"]): int(f["N_h"]) for f in FR}
    by = defaultdict(list)
    for r in cham: by[(r["sach"], r["quan_he"])].append(r)
    khong_kiem = [k for k in Nh if not by.get(k)]
    L = []; ap = L.append
    now = datetime.datetime.now().strftime("%d/%m/%Y %H:%M")
    ap(f"# Kiểm trang P24 (Technical Validation) — kết quả người chấm 1\n\nSinh bởi `page_check_analysis.py` lúc {now} (giờ máy). Đề cương đăng ký trước: `page_check_protocol.md` (30/09/2026 11:32). "
       f"Đồ thị: bản đã sửa (sau L1–L6, L3, bước 0), repo `<MKG_REPO>` (chưa commit). Người chấm 1 = `actor:assistant` (đọc ảnh trang; máy chấm máy — xem Giới hạn). "
       f"Mẫu: `data/vocab/p24_page_check_sample_20260930.csv`; phán quyết: `page_check_rater1_assistant.csv`.\n")
    ap(f"- Mẫu {len(S)} sự kiện; chấm được **{len(cham)}**; thiếu phán quyết {len(thieu)}{(' (' + ', '.join(thieu[:10]) + ')') if thieu else ''}; không chấm được (thiếu/mờ ảnh) {sum(1 for r in rows if r['khong_cham_duoc'])}.")
    if la: ap(f"- Dòng lạ trong tệp chấm (không có trong mẫu): {', '.join(la)}")
    ap(f"- Tầng không kiểm được: {', '.join('×'.join(k) for k in khong_kiem) if khong_kiem else 'không có (đủ ảnh trang cho cả 4 sách)'}.\n")
    ap("## 1. Khung mẫu\n")
    ap(f"Tổng khung **{sum(Nh.values()):,}**".replace(",", ".") + f" sự kiện, {len(Nh)} tầng (sách × quan hệ). Hạt 20260930, cỡ mục tiêu 220, tối thiểu 10/tầng (tầng N ≤ 10 lấy toàn bộ).\n")
    ap("| Sách | Quan hệ | N_h | n_h | W_h |\n|---|---|---:|---:|---:|")
    for f in FR: ap(f"| {f['sach']} | {f['quan_he']} | {int(f['N_h']):,} | {f['n_h']} | {int(f['N_h']) / sum(Nh.values()):.3f} |".replace(",", "."))
    ap("\nLoại khỏi khung: " + "; ".join(f"{k} {v:,}".replace(",", ".") for k, v in LOAI_KHOI.items()) + ".\n")
    ap("## 2. Theo tầng (Wilson 95 %)\n")
    ap("| Sách | Quan hệ | n | nghĩa yes | [CI] | partly | no | đúng mục | trang quy ước | in trên trang trích | chặt |\n|---|---|---:|---:|---|---:|---:|---:|---:|---:|---:|")
    for f in FR:
        k = (f["sach"], f["quan_he"]); rr = by.get(k, [])
        if not rr: ap(f"| {k[0]} | {k[1]} | 0 | — | không kiểm được | | | | | | |"); continue
        n = len(rr); x = sum(CHI["nghĩa đúng (chính)"](r) for r in rr); p, lo, hi = wilson(x, n)
        c = lambda nm: sum(CHI[nm](r) for r in rr)
        ap(f"| {k[0]} | {k[1]} | {n} | {x} ({pct(p)} %) | [{pct(lo)}; {pct(hi)}] | {sum(r['nghia_dung'] == 'partly' for r in rr)} | {sum(r['nghia_dung'] == 'no' for r in rr)} | {c('đúng mục')} | {c('đúng trang (quy ước trang đầu mục)')} | {c('sự kiện in trên trang trích')} | {c('chặt (mục ∧ trang quy ước ∧ nghĩa yes)')} |")
    ap("\n## 3. Ước lượng có trọng số (W_h = N_h / N)\n")
    ap("CI chính = Wilson với cỡ mẫu hiệu dụng n_eff = p̃(1 − p̃)/V (sửa đổi sau đăng ký 11:40, xem đề cương; chặn trên bởi n) (V có hiệu chỉnh hữu hạn, p̃ = (x + 0,5)/(n + 1)); kèm Wald có trọng số để đối chiếu.\n")
    def bang(nhom, ten):
        ap(f"### {ten}\n\n| Nhóm | Chỉ số | n | ước lượng | Wilson-n_eff 95 % | n_eff | Wald 95 % |\n|---|---|---:|---:|---|---:|---|")
        for g, keys in nhom:
            for nm, fn in CHI.items():
                cells = [(Nh[k], len(by.get(k, [])), sum(fn(r) for r in by.get(k, []))) for k in keys]
                p, lo, hi, ne, wl, wh = weighted(cells)
                ap(f"| {g} | {nm} | {sum(c[1] for c in cells)} | {pct(p)} % | [{pct(lo)}; {pct(hi)}] | {ne:.0f} | [{pct(wl)}; {pct(wh)}] |")
        ap("")
    bang([("Toàn khung", list(Nh))], "3.1 Toàn khung")
    bang([(s, [k for k in Nh if k[0] == s]) for s in ("NDTH", "HN", "HNTY", "DTL")], "3.2 Theo sách")
    rels = sorted({k[1].split("·")[0] for k in Nh})
    bang([(q, [k for k in Nh if k[1].split("·")[0] == q]) for q in rels], "3.3 Theo quan hệ (gộp qua sách)")
    ap("## 4. Loại lỗi (lượt; một sự kiện có thể mang nhiều loại)\n")
    dem = Counter(); dem_t = defaultdict(Counter)
    for r in cham:
        for l in [x.strip() for x in r["loai_loi"].split(";") if x.strip()]:
            dem[l] += 1; dem_t[l][f"{r['sach']}×{r['quan_he']}"] += 1
    ap("| Loại lỗi | Lượt | Tầng |\n|---|---:|---|")
    for l in LOI + sorted(set(dem) - set(LOI)):
        if dem[l] or l in LOI: ap(f"| {l}{'' if l in LOI else ' (ngoài danh sách!)'} | {dem[l]} | {', '.join(f'{k} {v}' for k, v in dem_t[l].most_common())} |")
    ap(f"\n`sai_kieu = yes`: {sum(r['sai_kieu'] == 'yes' for r in cham)} sự kiện. Lệch trang đầu mục (trang quy ước yes, sự kiện không in trên trang trích — không tính lỗi): {sum(r['trang_quy_uoc'] == 'yes' and r['trang_thuc'] == 'no' for r in cham)}.\n")
    ap("### Các sự kiện không đạt nghĩa (partly / no)\n\n| row_id | Tầng | Sự kiện | Trang | nghĩa | Loại lỗi | Ghi chú |\n|---|---|---|---|---|---|---|")
    for r in cham:
        if r["nghia_dung"] != "yes" or r["muc_dung"] == "no" or r["trang_quy_uoc"] == "no":
            ap(f"| {r['row_id']} | {r['sach']}×{r['quan_he']} | {r['chu_the'][:40]} → {r['doi_tuong'][:30]} | {r['trang']} | {r['nghia_dung']} | {r['loai_loi']} | {r['ghi_chu'].replace('|', '/')[:220]} |")
    ap("\n## 5. So với mẫu thử P27 (đồ thị TRƯỚC sửa)\n")
    p_all = {nm: weighted([(Nh[k], len(by.get(k, [])), sum(fn(r) for r in by.get(k, []))) for k in Nh]) for nm, fn in CHI.items()}
    un = lambda fn: sum(fn(r) for r in cham)
    ap("| Chỉ số | Mẫu thử P27 (32, không chia tầng, trước sửa) | Mẫu P24 không trọng số (sau sửa) | Mẫu P24 có trọng số |\n|---|---|---|---|")
    for nm, pil in (("đúng mục", (32, 32)), ("nghĩa đúng (chính)", (28, 32)), ("đúng trang (quy ước trang đầu mục)", None), ("sự kiện in trên trang trích", (22, 32))):
        pw = p_all[nm]; x = un(CHI[nm]); n = len(cham); pu = wilson(x, n)
        ps = f"{pil[0]}/{pil[1]} = {pct(pil[0] / pil[1])} % [{pct(wilson(*pil)[1])}; {pct(wilson(*pil)[2])}]" if pil else "32/32 theo quy ước (mọi 10 ca lệch đều là trang sau cùng mục)"
        ap(f"| {nm} | {ps} | {x}/{n} = {pct(pu[0])} % [{pct(pu[1])}; {pct(pu[2])}] | {pct(pw[0])} % [{pct(pw[1])}; {pct(pw[2])}] |")
    ap("\nKhác thiết kế: mẫu thử nghiêng COMPOSED_OF (19/32), không trọng số; mẫu P24 chia 21 tầng, tối thiểu 10/tầng, nên tầng nhỏ (HN, VARIANT_OF, TMProhibition) được lấy dày hơn tỉ lệ khung.\n")
    ap("## 6. Lỗi bộ nạp mới (ghi chú `BONAP:`; KHÔNG sửa trong lượt này)\n")
    bn = [r for r in cham if r["ghi_chu"].startswith("BONAP")]
    if not bn: ap("(không có)")
    for r in bn: ap(f"- `{r['row_id']}` {r['sach']}×{r['quan_he']} `{r['fact_key']}` tr. {r['trang']}: {r['ghi_chu'][6:].strip()}")
    ap("\n### Quan sát thêm của người chấm (ngoài cột phán, gồm cả hàng ngoài mẫu — chưa đếm, chưa sửa)\n")
    for t in NGOAI: ap(f"- {t}")
    ap("\n## 7. Giới hạn\n\n- Người chấm 1 cùng họ hệ thống đã dựng đồ thị (máy chấm máy), không mù giá trị máy → có thể thiên lệch thuận; con số chỉ dùng cho bài khi người chấm 2 (người, hàng đợi app «P24 · kiểm trang Technical Validation», mù) xác nhận; κ/AC1 tính sau.\n"
       "- Người chấm 1 thực hiện qua 7 tác tử con song song theo cùng hướng dẫn `rater1/HUONG_DAN_CHAM.md` (cụ thể hoá mục 3 đề cương); chưa đo đồng thuận giữa các tác tử.\n"
       "- Tầng HN × TMProhibition là điều tra toàn bộ (5/5).")
    (HERE / "page_check_results.md").write_text("\n".join(L) + "\n", encoding="utf-8")
    print("\n".join(L[:12])); print(f"... -> {HERE / 'page_check_results.md'}")

if __name__ == "__main__": main()
