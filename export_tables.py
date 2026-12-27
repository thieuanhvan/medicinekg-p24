"""Bo CSV "MOT TEP = MOT BANG NEO4J" de lam viec bang Excel truoc khi nhap Neo4j (14/09/2026, anh Van yeu cau).

Khac voi data/neo4j/ (tep nhap may: header `:ID`, `:START_ID`, khong BOM), thu muc nay danh cho NGUOI:
    data/tables/<NHAN>.csv        mot nhan nut = mot bang; cot dau `node_id`; BO COT CO DINH theo schema_physical.py (16/09/2026, truoc do chi giu cot co du lieu)
    data/tables/<KIEU>.csv        mot kieu quan he = mot bang; cot dau `source`, `target`, roi cot xuat xu
    data/tables/<bang_chi_tiet>.csv   15 bang chi tiet (cam_ky, lieu, thu_thuat, ...) copy nguyen tu data/graph
    data/tables/README.md         tu dien du lieu: tung bang, so dong, tung cot va nghia
Ten tep = TEN LUOC DO TIENG ANH (schema_names.py: TMFormula.csv, TMHerb.csv, COMPOSED_OF.csv, ...) = nhan / kieu quan he Neo4j;
ma tieng Viet giu o cot `ma_vn`. UTF-8 co BOM (Excel mo dung dau). tables.xlsx = moi bang mot sheet. 00_SchemaMapping.csv = bang anh xa.
Nguon su that van la data/graph/nodes.csv + edges.csv; thu muc nay la dan xuat, sinh lai bang: python export_tables.py
"""
from __future__ import annotations
import csv, shutil
from collections import defaultdict
from pathlib import Path

G = Path(__file__).parent
SRC = G / "data/graph"; RA = G / "data/tables"

# Nghia cua cot (tu dien du lieu). Cot khong co o day thi README ghi "(chua chu giai)".
NGHIA = {
    "node_id": "khoá nút, duy nhất toàn đồ thị; mã không dấu", "node_name": "tên hiển thị (có dấu); với CHUNG là chứng chính, với VI_THUOC là tên đúng như sách in",
    "ten_vi": "tên đầy đủ / nguyên văn (với PHUONG là tên bài hoặc tên sinh từ chứng chính + số bài)", "ten_khoa_hoc": "tên khoa học (chưa điền)", "ho_thuc_vat": "họ thực vật (chưa điền)",
    "muc_khop": "(dự phòng) mục từ điển khớp", "vi_tri_bang_tra": "(dự phòng) vị trí trong bảng tra", "can_kiem": "1 = máy tự tách/suy, người cần kiểm; ghi tên bước sinh ra",
    "tieu_de": "nguyên văn tiêu đề mục (CHUNG) / tên chương in kèm ghi chú (BENH) / vế triệu chứng của thể (THE)", "doi_tuong": "quần thể nêu ở tiêu đề (trẻ con, đàn bà, sản phụ…)",
    "ket_qua_hua": "lời hứa kết quả trong tiêu đề (uống thang này thời khỏi…)", "benh_id": "khoá chương (BENH) mà mục/thể thuộc về", "ve_khac": "vế trong tiêu đề không phải triệu chứng (số liệu, chỉ dẫn, giải thích, tiên lượng)",
    "ten_chuan": "tên chuẩn theo từ vựng (triệu chứng / gốc vị thuốc / tên chương người lớn)", "nhom_tc": "nhóm triệu chứng (tiêu hoá, tiết niệu, thần kinh…)",
    "tang": "tạng của thể (phế, vị, thận)", "co_che": "cơ chế bệnh sinh của thể theo sách", "nguyen_nhan": "nguyên nhân theo lý luận chương (trích tay)", "tien_luong": "tiên lượng theo lý luận chương", "trang_ly_luan": "trang in của đoạn lý luận",
    "bo_phan": "bộ phận dùng (lá, rễ, vỏ, cứt, mật…)", "dang_dung": "dạng (nước, rượu, bột, dầu…)", "bao_che": "bào chế ghi trong tên (sao, nướng, tán…)", "trang_thai": "trạng thái (tươi, khô, sống, già, non…)",
    "bang_vi_so": "số mục trong bảng 499 vị của sách (tr.17–49) nếu tên khớp", "loai_tv": "loại theo từ vựng (vi_thuoc / dung_moi; chuong_2007 / ghi_chu_ten / …)",
    "source": "khoá nút đầu", "target": "khoá nút cuối", "ma_nguon": "mã ấn bản nguồn (NDTH_TT501 = Tuệ Tĩnh toàn tập 2007)", "quyen": "quyển (I–X, IX = nhi)", "chuong": "tên chương",
    "muc": "số mục trong chương", "thu_tu": "thứ tự bài trong mục (đếm xuyên trang) / thứ tự vế triệu chứng", "trang": "trang in của bản 2007 (đọc trên ảnh)", "hang_bc": "hạng bằng chứng của cạnh (A/B/C/D)",
    "cach_lay": "may_sinh (bộ nạp từ bản ghi) / trich_tay / suy_dien (theo quy tắc nêu rõ)", "nhan_goc": "nhãn của chính văn bản: kinh_tri / truyen_tri / kinh_nghiem / khong_ghi", "ma_tham_dinh": "khoá phiếu thẩm định (nếu có)",
    "duong_dung": "đường dùng (uong, dap, xong, rua…)", "vai_tro": "vai trò của vị trong bài (chinh, do_dung, nhien_lieu…)", "vai_tro_ghi": "1 = bản ghi nói rõ vai trò; 0 = bộ nạp suy",
    "nguoi_lam": "ai thực hiện (thay_thuoc, benh_nhan…)", "nguoi_nhan": "lên ai (benh_nhan, tre, me…)", "ngoi_ghi": "1 = bản ghi nêu hai ngôi; 0 = mặc định", "lop": "lớp nói: tac_gia (Tuệ Tĩnh qua bản dịch) / bien_tap_2007",
    "can_cu": "căn cứ của cạnh BAC (mã dòng cấm kỵ) / của từ vựng (quy tắc, mục từ điển, cặp Hồng Nghĩa) / của THAY_THE (chú thích, câu phú)", "ly_do": "lý do (BAC, THAM_CHIEU, THAY_THE)",
    "dieu_kien": "VARIANT_OF: điều kiện gia giảm do sách nêu ('nếu thân mình đau nhức…'); NDTH từ dieu_kien_bien_the, Hồng Nghĩa từ gia_giam (v4, pha B 15/09)",
    "loai_ly_luan": "TMTheory: loại mệnh đề (khai_thuyet, tang_phu, ngu_hanh, kinh_lac, am_duong, khieu, tam_tieu, benh_co, mach, chan_doan, thai_san, tri_phap, tang_phu_hinh_trang, khac)",
    "thuc_the": "TMTheory: các cặp thực thể máy rút từ mệnh đề (vd 'tâm=hỏa'), cách nhau ' | '", "nguon_ly_luan": "lớp văn bản: ban_1717 (bản in Hồng Nghĩa 1717) / tang_bo_1723 (in thêm 1723, giống Vạn bệnh hồi xuân)",
    "tinh_td": "TMHerb: tính (hàn/nhiệt/ôn/lương/bình…) theo quyển 499 vị NDTH tr.17–49", "vi_td": "TMHerb: vị (cay/ngọt/đắng/chua/mặn/chát…) theo quyển 499 vị", "khi_td": "TMHerb: khí (hơi lạnh/nóng vừa/thơm…) khi sách tách riêng với tính",
    "doc_td": "TMHerb: độc tính sách ghi (không độc / ít độc / hơi độc / có độc…; rỗng = sách không ghi)", "cong_dung_td": "TMHerb: công dụng, chủ trị nguyên văn quyển 499 vị", "bao_che_td": "TMHerb: cách chế/kiêng kỵ ghi ở mục từ điển", "trang_td": "TMHerb: trang in 2007 của mục từ điển",
    "nhap_boi": "ai nhập dòng này: assistant (trợ lý Claude Opus 5 đọc ảnh, ghi bản ghi trang, chạy script; chỉ đạo Thiều Anh Vân) / tav / designer", "nhap_luc": "ngày tạo dòng = ngày ghi bản ghi trang mà dòng này rút ra (ISO); cạnh từ vựng = ngày tệp từ vựng", "sua_boi": "ai sửa/duyệt lần cuối (Actor; = nhap_boi khi chưa sửa)", "sua_luc": "lúc sửa/duyệt lần cuối (ISO 8601; = nhap_luc khi chưa sửa); loại thay đổi ở AuditLog", "trang_thai_dong": "active / deprecated (không xoá dòng)",
    "tang_phu": "TMMeridian: tạng/phủ của kinh", "duong_di": "TMMeridian: đường đi (ca Nôm, đã gộp)", "thi_dong": "TMMeridian: chứng 'thị động' (kinh bị xúc động)", "so_sinh": "TMMeridian: chứng 'sở sinh' (bệnh phát sinh từ kinh)", "kieng_an": "TMMeridian: kiêng khem ăn uống (Giáp Ất kinh)",
    "bang_chung": "NORMALISED_TO: ai nói hai tên là một — heuristic / dictionary_499 / author_asserted / reviewer (v4 15/09)", "toa_do": "hệ toạ độ con trỏ (THAM_CHIEU)", "giai_duoc": "1 = con trỏ giải được trong bản in này",
    # bang chi tiet
    "ma": "khoá dòng (cấm kỵ: <mục>_CK<n>)", "phuong": "khoá bài thuốc (PHUONG) mà dòng gắn vào", "muc_id": "khoá mục (CHUNG)", "vi": "khoá vị thuốc liên quan",
    "pham_vi": "phạm vi: bai (một bài) / muc / chuong", "loai": "loại dòng (cấm kỵ: kieng_an, ky_thai…; liều: moi_lan, so_lan_ngay, thoi_diem…; nguồn: thu_tich / tu_dien…)",
    "chu_the": "ai phải giữ cấm kỵ (benh_nhan, me, nguoi_lam…)", "chu_the_ghi": "1 = bản ghi nêu; 0 = mặc định", "dieu_kien": "điều kiện áp dụng (co_thai, khi_che, dang_dung_thuoc…)", "dieu_kien_ghi": "1 = bản ghi nêu điều kiện",
    "dieu_kien_nv": "điều kiện nguyên văn", "thoi_han": "thời hạn cấm kỵ", "danh_sach_mo": "1 = thuộc danh sách cấm kỵ mở của chương (không gắn bài)", "mo_ta": "mô tả ngắn", "nguon_mo_ta": "nguồn dẫn cho mô tả (edition_id / pmid, ; ngăn cách)", "loai_thay_doi": "loại thay đổi so với bài gốc (gia / giảm / thay / liều / dạng)", "nguyen_van": "trích ngắn nguyên văn để kiểm trên trang",
    "gia_tri": "giá trị liều nguyên văn", "so_min": "số nhỏ nhất tách được", "so_max": "số lớn nhất", "don_vi": "đơn vị (đồng cân, lạng, bát, thìa…)", "bien": "biến của quy tắc liều (tuoi, chung…)", "quy_tac": "quy tắc liều phát biểu lại bằng tay",
    "tt": "thứ tự bước", "dong_tac": "động tác thủ thuật (moxa, nan xuong, thoi hoi…)", "vi_tri": "vị trí trên cơ thể / vị trí trong nguồn (chứng thực)", "so_moi": "số mồi (cứu)", "nguoi_lam_ghi": "1 = bản ghi nêu người làm", "chi_tiet": "chi tiết bước",
    "ma_benh": "khoá bệnh (chứng thực)", "ma_vi": "khoá vị (chứng thực)", "cach_tra": "cách tra nguồn đối chiếu", "ghi_chu": "ghi chú", "nguoi_duyet": "người thẩm định", "ngay": "ngày", "ket_luan": "kết luận thẩm định",
    "ten_sach": "tên sách nguồn", "tac_gia": "tác giả", "ban_dich": "bản dịch / người dịch", "nxb": "nhà xuất bản", "nam": "năm in", "isbn": "ISBN", "doi": "DOI", "loai_nguon": "loại nguồn", "qua_dich_may": "1 = tra qua bản dịch máy", "lan_in": "lần in", "lich_su_ban_in": "lịch sử các bản in", "ngon_ngu": "ngôn ngữ nguồn (ISO 639-1)", "truy_cap": "quyền tái phân phối (mã source_access)", "url": "địa chỉ chính thức của nguồn", "ngay_truy_cap": "ngày đọc / tải nguồn trực tuyến",
    "benh": "tên chương/bệnh của dòng", "the_thuc": "thể thức phép chữa (chi_dinh, cam…)", "ten_phep": "tên phép chữa", "phap_chuan": "pháp điều trị BYT cùng tên (QĐ 3080 PL IV)", "so": "số thứ tự", "so_chuong": "số chương", "so_muc": "số mục", "so_trang": "số trang in ghi trong con trỏ",
    "trang_pdf": "trang PDF", "trang_in": "trang in đọc trên ảnh", "loai_trang": "loại trang (chinh_van, hinh_ve, muc_luc…)", "doc_duoc": "1 = trang đọc được", "nhan_de_quyen": "nhan đề quyển", "chu_thich": "nội dung chú thích", "khong_co_chan_trang": "1 = marker chú thích có mà chân trang không có",
    "trang_source": "trang in của phía trỏ", "trang_target": "trang in của phía được trỏ", "dich_du_kien": "đích dự kiến của con trỏ", "sinh_canh": "1 = dòng này sinh cạnh trong đồ thị", "co_canh": "1 = có cạnh tương ứng",
    "chu_duoc_chu": "chữ được chú (chú thích biên tập)", "luong": "lượng nguyên văn của vị trong bài", "luong_so_min": "lượng số nhỏ nhất (tách máy)", "luong_so_max": "lượng số lớn nhất", "luong_don_vi": "đơn vị lượng", "luong_chung": "lượng chung cho cả bài",
}

def doc(ten):
    with (SRC / ten).open(encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))

def ghi(path, rows, cols):
    """Ghi CSV voi TEN COT TIENG ANH (schema_names.COT); rows van khoa theo ten VN."""
    from schema_names import cot_en
    en = cot_en(cols)
    with path.open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f, lineterminator="\n"); w.writerow(en)
        for r in rows: w.writerow([r.get(c, "") for c in cols])

if __name__ == "__main__":
    import sys
    sys.path.insert(0, str(G))
    from schema_names import NHAN, QUAN_HE, BANG_CHI_TIET, COT, MA_GIA_TRI, cot_en, kiem_du
    from schema_physical import TM_NODE, TM_REL, DETAIL   # 16/09/2026: bo cot CO DINH cua tung bang (luoc do vat ly), khong con "chi cot co du lieu"
    DAO = {v: k for k, v in COT.items()}
    def cot_khai_bao(ten_en, rows, bo_qua):
        """Cot VN theo dung thu tu khai bao trong schema_physical; DUNG neu du lieu co cot nao khong khai bao (khong cot nao roi ra ngoai)."""
        vn = [DAO[c] for c in ten_en]
        thua = sorted({c for r in rows for c, v in r.items() if v and c not in vn and c not in bo_qua})
        assert not thua, f"cot co du lieu nhung chua khai bao trong schema_physical: {thua}"
        return vn
    if RA.exists(): shutil.rmtree(RA)
    RA.mkdir()
    N = doc("nodes.csv"); E = doc("edges.csv")
    phu = [f for f in sorted(SRC.glob("*.csv")) if f.name not in ("nodes.csv", "edges.csv") and ".bak" not in f.name]
    # BAO DAM ANH XA: moi ma trong du lieu phai co ten luoc do, khong ten nao trung; sai thi dung ngay, khong xuat.
    kiem_du({r["entity_type"] for r in N}, {r["predicate"] for r in E}, [f.stem for f in phu])
    by_label = defaultdict(list)
    for r in N: by_label[r["entity_type"]].append(r)
    by_type = defaultdict(list)
    for r in E: by_type[r["predicate"]].append(r)
    ids = {r["node_id"]: r["entity_type"] for r in N}
    kieu = {}
    for typ, rows in by_type.items():
        cap = sorted({(NHAN[ids[r["source"]]], NHAN[ids[r["target"]]]) for r in rows})
        kieu[typ] = "; ".join(f"{a} → {b}" for a, b in cap)
    # bang anh xa (CSV) - tep dau tien trong thu muc
    anh_xa = [{"loai": "nhan_nut", "ma_vn": k, "ten_luoc_do": v, "so_dong": len(by_label.get(k, [])), "tep": f"{v}.csv", "tu_den": ""} for k, v in NHAN.items()]
    anh_xa += [{"loai": "quan_he", "ma_vn": k, "ten_luoc_do": v, "so_dong": len(by_type.get(k, [])), "tep": f"{v}.csv", "tu_den": kieu.get(k, "")} for k, v in QUAN_HE.items()]
    for f in phu:
        anh_xa.append({"loai": "bang_chi_tiet", "ma_vn": f.stem, "ten_luoc_do": BANG_CHI_TIET[f.stem], "so_dong": sum(1 for _ in f.open(encoding="utf-8-sig")) - 1, "tep": f"{BANG_CHI_TIET[f.stem]}.csv", "tu_den": ""})
    with (RA / "00_SchemaMapping.csv").open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["kind", "code_vn", "schema_name", "rows", "file", "domain_range"], lineterminator="\n"); w.writeheader()
        for a in anh_xa: w.writerow(dict(zip(["kind", "code_vn", "schema_name", "rows", "file", "domain_range"], a.values())))
    # 00_ColumnMapping.csv: ten cot VN -> EN + nghia; 00_CodeLists.csv: ma gia tri + nghia tieng Anh
    with (RA / "00_ColumnMapping.csv").open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f, lineterminator="\n"); w.writerow(["column_vn", "column_en", "meaning_vi"])
        for vn, en in COT.items(): w.writerow([vn, en, NGHIA.get(vn, "")])
    with (RA / "00_CodeLists.csv").open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f, lineterminator="\n"); w.writerow(["column_en", "code", "meaning_en"])
        for col, m in MA_GIA_TRI.items():
            for code, mean in m.items(): w.writerow([col, code, mean])
        # tu vung dong cua bridge (schema §7): bridge/closed_vocab.json
        import json
        tvd = json.load((G / "bridge/closed_vocab.json").open(encoding="utf-8-sig"))
        for code, mean in tvd["ext_admissibility_verdict"].items(): w.writerow(["admissibility_verdict", code, mean])
        for c in tvd["ext_transfer_conditions"]["conditions"]: w.writerow(["transfer_conditions.condition", c, tvd["ext_transfer_conditions"]["cau_hoi"].get(c, "")])
        for st in tvd["ext_transfer_conditions"]["states"]: w.writerow(["transfer_conditions.state", st, ""])
        for axis in ("src", "pop", "out", "type"):
            for code, mean in tvd["ext_evidence_scope"].get(axis, {}).items(): w.writerow([f"evidence_scope.{axis}", code, mean])
        for code, mean in tvd["target_claim_level"].items(): w.writerow(["target_claim_level", code, mean])
    md = ["# data/tables — một tệp CSV = một bảng Neo4j; tên bảng và tên cột tiếng Anh, nội dung tiếng Việt", "",
          "**Quy ước (14/09/2026):** tên bảng = tên lớp/quan hệ của lược đồ (tiếng Anh); tên cột = tên thuộc tính tiếng Anh (`00_ColumnMapping.csv`, một bảng ánh xạ duy nhất trong `schema_names.py`); "
          "**nội dung ô giữ tiếng Việt** đúng như sách (tên vị, tên chứng, trích nguyên văn) vì đó là dữ liệu, không phải lược đồ; mã phương pháp (`acquisition`, `speaker_layer`, `source_label`, `route`…) giữ mã cũ, "
          "nghĩa tiếng Anh ở `00_CodeLists.csv`. Kho mã nội bộ (`data/graph`, bộ nạp, bộ kiểm) vẫn dùng tên cột Việt; phép đổi tên xảy ra khi xuất và được `check_tables.py` kiểm.", "",
          "Sinh bởi `export_tables.py` từ `data/graph/` (nguồn sự thật). Tên tệp = **tên lớp / quan hệ trong lược đồ** "
          "(schema_spec v3 bảng 3.1 / 3.2, tiếng Anh) = nhãn / kiểu quan hệ khi nhập Neo4j (`export_neo4j.py` dùng cùng bảng ánh xạ `schema_names.py`). "
          "Mã tiếng Việt cũ (`PHUONG`, `GOM`…) giữ ở cột `ma_vn` để truy ngược. UTF-8 có BOM; `tables.xlsx` gộp mọi bảng, mỗi bảng một sheet. "
          "Sửa dữ liệu thì sửa ở bản ghi trang / bảng curated / từ vựng rồi nạp lại, không sửa ở đây.", "",
          "**`TMHerb` có hai loại nút (15/09/2026):** tên vị *xuất hiện trong bài thuốc* (`vocab_type` = `vi_thuoc` / `dung_moi`) và *đầu mục từ điển 499 vị* của sách (`BV_<số>`, `vocab_type` = `tu_dien_499`; mục XXIII đời sau chép thêm `BV_TD_<số>`, `thap_di`). Truy vấn thành phần bài thuốc lọc `vocab_type IN ('vi_thuoc','dung_moi')`; mục từ điển mang `nature/flavour/qi/toxicity/actions` và nối `NORMALISED_TO` tới khái niệm.", "",
          f"Tổng: **{len(N):,} nút · {len(E):,} cạnh**. Bảo đảm ánh xạ: script dừng nếu có mã chưa có tên hoặc tên trùng; `00_SchemaMapping.csv` liệt kê đủ {len(anh_xa)} bảng.".replace(",", "."), "",
          "## Bảng ánh xạ (`00_SchemaMapping.csv`)", "", "| loại | mã VN (trong `graph`) | tên lược đồ = tên tệp / nhãn Neo4j | dòng | từ → đến |", "|---|---|---|---|---|"]
    for a in anh_xa: md.append(f"| {a['loai']} | `{a['ma_vn']}` | `{a['ten_luoc_do']}` | {a['so_dong']:,} | {a['tu_den']} |".replace(",", "."))
    md += ["", "**Bản thể MM và Bridge** (schema_spec v3 §4, §5): các bảng `MM*.csv`, `Correspondence.csv`, `SourceClaim.csv`, `TargetClaim.csv`, `Item.csv`, `EvidenceScope.csv`, `Assessment.csv`, `SupportPackage.csv`… và quan hệ `SUBJECT`, `OBJECT`, `HAS_*`, `ASSERTED_IN`, `ABOUT`, `COUNTER` do `export_mm_bridge.py` sinh (bảng `00_SchemaMapping_MM_Bridge.csv` ghi bảng nào đã có dữ liệu từ pilot, bảng nào mới có tiêu đề). Tên bảng bắt đầu bằng `TM`/`MM` hoặc tên lớp cầu nối, sắp xếp theo tên là thấy ba miền.", ""]
    def bang_md(ten, ma_vn, rows, cols, loai):
        md.append(f"## `{ten}.csv` — {loai} (mã VN `{ma_vn}`), {len(rows):,} dòng".replace(",", "."))
        md.append(""); md.append("| cột (EN) | cột VN gốc | nghĩa | ví dụ |"); md.append("|---|---|---|---|")
        vd = rows[0] if rows else {}
        for c in cols:
            v = str(vd.get(c, "")).replace("|", "\\|")[:60]
            md.append(f"| `{COT[c]}` | `{c}` | {NGHIA.get(c, '(chưa chú giải)')} | {v} |")
        md.append("")
    sheets = [("00_SchemaMapping", ["loai", "ma_vn", "ten_luoc_do", "so_dong", "tep", "tu_den"], anh_xa),
              ("00_ColumnMapping", ["column_vn", "column_en", "meaning_vi"], [{"column_vn": vn, "column_en": en, "meaning_vi": NGHIA.get(vn, "")} for vn, en in COT.items()]),
              ("00_CodeLists", ["column_en", "code", "meaning_en"], [{"column_en": col, "code": code, "meaning_en": mean} for col, m in MA_GIA_TRI.items() for code, mean in m.items()])]
    TIEU_DE_XLSX = {"loai": "kind", "ma_vn": "code_vn", "ten_luoc_do": "schema_name", "so_dong": "rows", "tep": "file", "tu_den": "domain_range"}
    for lab, rows in sorted(by_label.items(), key=lambda x: NHAN[x[0]]):
        cols = cot_khai_bao(TM_NODE[NHAN[lab]], rows, ("entity_type",))
        out = [{**{c: r.get(c, "") for c in cols}, "ma_vn": lab} for r in rows]
        ghi(RA / f"{NHAN[lab]}.csv", out, cols); bang_md(NHAN[lab], lab, out, cols, "nhãn nút"); sheets.append((NHAN[lab], cols, out))
    for typ in sorted(QUAN_HE, key=lambda k: QUAN_HE[k]):   # v12 20:30: moi kieu quan he khai bao deu co tep, ke ca chua co canh (header-only)
        rows = by_type.get(typ, [])
        cols = cot_khai_bao(TM_REL[QUAN_HE[typ]], rows, ("predicate",))
        out = [{**{c: r.get(c, "") for c in cols}, "ma_vn": typ} for r in rows]
        ghi(RA / f"{QUAN_HE[typ]}.csv", out, cols); bang_md(QUAN_HE[typ], typ, out, cols, f"kiểu quan hệ ({kieu.get(typ, 'chưa có cạnh')})"); sheets.append((QUAN_HE[typ], cols, out))
    for f in phu:
        rows = list(csv.DictReader(f.open(encoding="utf-8-sig"))); ten = BANG_CHI_TIET[f.stem]
        cols = list(rows[0]) if rows else [c.strip() for c in f.open(encoding="utf-8-sig").readline().split(",")]
        assert cot_en(cols) == DETAIL[ten][0], f"{ten}: cot cua data/graph/{f.name} {cot_en(cols)} khac khai bao schema_physical {DETAIL[ten][0]}"
        ghi(RA / f"{ten}.csv", rows, cols)
        if rows: bang_md(ten, f.stem, rows, cols, "bảng chi tiết"); sheets.append((ten, cols, rows))
    (RA / "README.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    # xlsx: moi bang mot sheet (openpyxl, che do write_only cho nhanh)
    from openpyxl import Workbook
    from openpyxl.styles import Font, PatternFill
    from openpyxl.utils import get_column_letter
    wb = Workbook(write_only=True)
    for ten, cols, rows in sheets:
        ws = wb.create_sheet(title=ten[:31])
        ws.freeze_panes = "A2"
        for i, c in enumerate(cols, 1):
            ws.column_dimensions[get_column_letter(i)].width = min(60, max(10, len(c) + 2, *(min(60, len(str(r.get(c, "")))) for r in rows[:200])) if rows else 12)
        from openpyxl.cell import WriteOnlyCell
        hdr = []
        ten_cot = [TIEU_DE_XLSX.get(c, c) for c in cols] if ten.startswith("00_") else cot_en(cols)
        for c in ten_cot:
            cell = WriteOnlyCell(ws, value=c); cell.font = Font(bold=True); cell.fill = PatternFill("solid", fgColor="DDEBF7"); hdr.append(cell)
        ws.append(hdr)
        for r in rows: ws.append([r.get(c, "") for c in cols])
        ws.auto_filter.ref = f"A1:{get_column_letter(len(cols))}{len(rows) + 1}"
    # MM + Bridge (schema §4, §5): sinh CSV roi them sheet, ke ca bang rong (chi tieu de)
    from export_mm_bridge import xuat as xuat_mm
    tong_mb = xuat_mm()
    def add_csv_sheet(ten):
        rows = list(csv.DictReader((RA / f"{ten}.csv").open(encoding="utf-8-sig")))
        cols = list(rows[0]) if rows else [c.strip() for c in (RA / f"{ten}.csv").open(encoding="utf-8-sig").readline().split(",")]
        ws = wb.create_sheet(title=ten[:31]); ws.freeze_panes = "A2"
        hdr = []
        for c in cols:
            cell = WriteOnlyCell(ws, value=c); cell.font = Font(bold=True); cell.fill = PatternFill("solid", fgColor="E2EFDA"); hdr.append(cell)
        ws.append(hdr)
        for r in rows: ws.append([r.get(c, "") for c in cols])
    add_csv_sheet("00_SchemaMapping_MM_Bridge")
    for mien, loai, ten, n in tong_mb: add_csv_sheet(ten)
    wb.save(RA / "tables.xlsx")
    # 16/09/2026: khai bao tang vat ly dang CSV (00_Tables / 00_Columns / 00_Prefixes) sinh lai SAU khi thu muc bi xoa o dau script
    import schema_physical
    schema_physical.write_csvs(schema_physical.schema(), RA, schema_physical.row_counts())
    print(f"TM {len(by_label)} nhan + {len(by_type)} quan he + {len(phu)} chi tiet; MM/Bridge {len(tong_mb)} bang ({sum(1 for t in tong_mb if t[3])} co du lieu) -> {RA}; tables.xlsx {len(sheets) + 1 + len(tong_mb)} sheet")
