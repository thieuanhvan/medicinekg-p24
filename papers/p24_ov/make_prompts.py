# -*- coding: utf-8 -*-
"""P24 objective validation, C2: write the fixed prompt files for model B (passes P1, P2, P3).

Protocol section 4.4. The prompts are drafted from the page-record specifications (ndth_page_record.py,
hn_page_record.py, hnty_page_record.py and their kiem_mot checks) and from the recall instructions given to
human transcribers on 06/10/2026 (p24_fix/huong_dan_nguoi_cham_p24_vi_v1_20261006_0542.md, "Viec 1").

Rules applied:
  * Model B never sees A's records, the graph or any value drawn from them. Example values in the prompts are
    placeholders (<...>), never book content. The closed vocabularies (token lists) are imported from the
    spec modules so they match the loader exactly; the spec comments (which quote book pages) are not used.
  * P2 omits the builder's note fields (ghi_chu, chua_kiem_duoc_tiep) and the identifiers that the run script
    fills itself (trang_pdf, tac_pham, ma_nguon).
  * P3 keeps the eight relation names and the rules of the recall instructions. The example column of that
    table is replaced by placeholders, because one example ("cam rang thoi mieng | TREATED_BY | phuong 1")
    is a fact of recall entry p24r:01. A page column is added (protocol 4.4: subject | relation | object | page).
  * The JSON-format edit allowed once at calibration (protocol 4.2) is made by editing these files and
    re-running this script; prompt hashes are logged by run_b.py.

Prompts are in Vietnamese because the pages and the human instructions are Vietnamese.

Run:  python -I -X utf8 make_prompts.py   (writes ./prompts/*.txt and ./prompts/PROMPT_HASHES.txt)
"""
from __future__ import annotations

import hashlib
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
sys.path.insert(0, str(REPO))
import ndth_page_record as N  # noqa: E402
import hnty_page_record as T  # noqa: E402
import hn_page_record as H  # noqa: E402

OUT = HERE / "prompts"


def toks(s) -> str:
    return ", ".join(f'"{x}"' for x in sorted(s))


COMMON_JSON = """Yêu cầu định dạng:
- Chỉ xuất MỘT đối tượng JSON hợp lệ (UTF-8), không có chữ nào trước hoặc sau, không dùng khối mã Markdown.
- Chuỗi chép từ sách giữ nguyên chính tả, dấu thanh, chữ hoa và số như in. Không sửa chính tả, không chuẩn hoá tên, không dịch, không suy đoán chữ không có trên trang.
- Chỉ dùng các khoá được mô tả. Khoá tuỳ chọn không có giá trị thì bỏ hẳn khoá đó (không ghi null, không ghi chuỗi rỗng), trừ khi mô tả nói khác.
- Chữ không đọc được ghi [?] tại chỗ đó.
"""

P1 = """Ảnh là một trang sách tiếng Việt in (sách y học cổ truyền). Hãy chép lại TOÀN BỘ chữ trên trang.

Quy tắc:
- Theo thứ tự đọc: đầu trang (tiêu đề chạy, số trang), thân trang từ trên xuống; trang hai cột thì hết cột trái rồi mới tới cột phải; bảng thì chép theo hàng, các ô ngăn bằng " | "; cuối cùng là chú thích chân trang.
- Giữ nguyên chính tả, dấu thanh, chữ hoa, chữ số, dấu câu và số chú thích như in. Không sửa chính tả, không chuẩn hoá, không dịch, không tóm tắt, không thêm lời giải thích.
- Mỗi dòng in là một dòng. Chữ bị ngắt bằng gạch nối cuối dòng thì giữ như in.
- Chữ Hán, chữ Nôm: chép nếu đọc được; không chép được thì ghi [chữ Hán].
- Chữ không đọc được ghi [?]. Hình vẽ ghi [hình] và chép chữ chú thích của hình.
- Chỉ xuất văn bản thuần, không Markdown, không JSON.
"""

P2_NDTH = f"""Ảnh là một trang sách "Nam dược thần hiệu" (Tuệ Tĩnh), bản dịch quốc ngữ. Hãy điền BẢN GHI MỘT TRANG dưới dạng JSON theo mẫu sau.

{COMMON_JSON}
Mẫu (giá trị <...> chỉ là chỗ điền, không phải nội dung sách):
{{"trang_in_doc_duoc": <số trang in đọc trên ảnh, số nguyên; không thấy thì null>,
 "quyen": "<quyển: I..X hoặc BT, theo tiêu đề / đầu trang; không thấy thì chuỗi rỗng>",
 "loai_trang": "<một trong {toks(N.LOAI_TRANG_HOP_LE)}>",
 "benh": "<tên chương bệnh mà trang thuộc về, như in>",
 "tiep_muc_truoc": <true nếu đầu trang là phần tiếp của một mục từ trang trước>,
 "muc": [ ... ]}}

Khoá cấp trang tuỳ chọn:
- "benh_khac_tren_trang": ["<tên chương khác bắt đầu trên trang>"]
- "nhan_de_quyen": "<nhan đề quyển>" (chỉ trên trang bìa quyển)
- "mo_ta": "<mô tả ngắn>" (bắt buộc khi loai_trang khác "bai_thuoc"; khi đó "muc" là [])
- "hinh_ve": [{{"chu_thich": "<chữ chú thích của hình>", "doc_duoc": true|false}}] (trang hình vẽ; hình không có chữ thì {{"khong_ghi": true}})
- "chu_thich_ban_in": [{{"so": <số chú thích>, "nguyen_van": "<chữ chân trang>", "vi": "<tên vị được chú thích, nếu có>"}}] (có dấu chú thích mà không có chân trang thì {{"so": n, "khong_co_chan_trang": true}})
- "phep_chua": [{{"pham_vi": "quyen"|"chuong"|"muc", "the_thuc": "chi_dinh"|"cam", "ten": ["<tên phép chữa>"], "nguyen_van": "<câu sách>", "benh": "<tên chương, nếu khác>", "muc_so": <số mục khi pham_vi = "muc">}}]
- "phong_benh", "chan_doan": [{{"mo_ta": "<nội dung>", "vi": ["<tên vị>"]}}] (không có vị thì {{"mo_ta": ..., "khong_co_vi": true}})

Mỗi phần tử của "muc" (một mục đánh số in trong sách):
{{"so": <số mục in, số nguyên>,
 "tieu_de": "<câu đầu mục: chứng / chỉ định, chép như in>",
 "tiep_trang_sau": <true nếu mục còn tiếp sang trang sau>,
 "phuong": [ ... ]}}
 Tuỳ chọn: "benh": "<tên chương mới>" (khi mục mở chương mới trên trang); "khong_co_phuong": true (mục không kể bài thuốc nào);
 "cam_ky_muc": [{{"loai": ..., "nguyen_van": "<câu sách>", "ten_vi": "<vị bị cấm>"}}] (mục là một danh sách cấm kỵ chung) và "danh_sach_mo": true khi sách tự nói chưa kể hết.

Mỗi phần tử của "phuong" (một bài thuốc / phương trong mục, theo thứ tự in):
{{"vi": [{{"ten": "<tên vị như in>"}}, ...],
 "duong_dung": "<một trong {toks(N.DUONG_DUNG_HOP_LE)}>",
 "bao_che": {{"nguyen_van": "<chép nguyên văn cả đoạn của phương: tên vị, lượng, cách chế, cách dùng>",
             "buoc": [{{"tt": 1, "dong_tac": "<...>", "doi_tuong": ["<tên vị>"] hoặc "*", "chi_tiet": "<cụm chữ của bước>"}}]}}}}
- "vi": mọi vị của phương, mỗi lần nhắc một phần tử, đúng tên in; không ghi lượng vào "ten" (lượng nằm trong bao_che.nguyen_van). Phương không dùng vị nào: "vi": [] và "khong_co_vi": true.
- Đường dùng: có đúng MỘT trong ba: "duong_dung" (giá trị trên), "duong_dung_ngoai_tu_vung": true (sách nói đường dùng nhưng không có trong danh sách), "duong_dung_khong_ghi": true (sách không nói).
- "nguoi_lam" (tuỳ chọn, nối bằng ";"): {toks(N.NGUOI_LAM_HOP_LE)}. "nguoi_nhan" (tuỳ chọn): {toks(N.NGUOI_NHAN_HOP_LE)}.
- "bao_che.buoc[].dong_tac" thuộc: {toks(N.DONG_TAC_HOP_LE)}. Khoá được phép trong một bước: {toks(N.KHOA_BUOC_HOP_LE)}; "voi", "tac_nhan", "chon" là danh sách tên vị có trong "vi" của phương; "doi_tuong" là "*" (mọi thứ đang chế) hoặc danh sách tên vị. Phương có bất kỳ chữ nào về cách chế (tán, sắc, nấu, ngâm, sao...) thì ghi "bao_che" với ít nhất một bước. Chỉ khi sách hoàn toàn không nói cách chế nào thì bỏ "bao_che" và ghi "khong_co_bao_che": true.
- "cam_ky" (tuỳ chọn): [{{"loai": "<{'|'.join(sorted(N.CAM_KY_HOP_LE))}>", "nguyen_van": "<câu cấm như in>", "vi": "<tên vị trong phương, nếu lời cấm chỉ cho một vị>", "dieu_kien": "<{'|'.join(sorted(N.DIEU_KIEN_HOP_LE))}>", "dieu_kien_nv": "<chữ sách về điều kiện>", "chu_the": "<{'|'.join(sorted(N.CHU_THE_HOP_LE))}>", "thoi_han": "<chữ sách>", "co_che": "<chữ sách>"}}]. Mọi lời cấm, kiêng sách nêu đều phải ghi.
- "sau_dung_thuoc" (tuỳ chọn): [{{"loai": "<{'|'.join(sorted(N.SAU_DUNG_THUOC_HOP_LE))}>", "nguyen_van": "<câu sách>", "vi": ["<tên vị>"]}}] cho thứ dùng SAU bài thuốc (không phải thành phần bài); không có vị thì "khong_co_vi": true.
- "lieu" (tuỳ chọn, chỉ khi liều là một quy tắc máy không đọc thành số được): [{{"loai": "<{'|'.join(sorted(N.LIEU_LOAI_HOP_LE))}>", "gia_tri": "<chữ sách>", "bien": "<{'|'.join(sorted(N.LIEU_BIEN_HOP_LE))}>", "quy_tac": "<diễn đạt lại>"}}] ("bien" và "quy_tac" bắt buộc khi loai = "quy_tac").
- "thu_thuat" (tuỳ chọn, thủ thuật tác động lên người bệnh không qua vị thuốc): [{{"tt": 1, "dong_tac": "<{'|'.join(sorted(N.DONG_TAC_THU_THUAT_HOP_LE))}>", "chi_tiet": "<chữ sách>", "vi_tri": "<chỗ trên cơ thể>", "so_moi": "<số mồi>", "dieu_kien": "<chữ sách>"}}].
"""

P2_HN = f"""Ảnh là một trang sách "Hồng Nghĩa giác tư y thư" (Tuệ Tĩnh), bản dịch quốc ngữ. Hãy điền BẢN GHI MỘT TRANG dưới dạng JSON theo mẫu sau.

{COMMON_JSON}
Khung chung (giá trị <...> chỉ là chỗ điền):
{{"phan": "<một trong {toks(H.PHAN)}>",
 "trang_in_doc_duoc": <số trang in đọc trên ảnh, số nguyên; không thấy thì null>,
 "tiep_doan_truoc": <true nếu đầu trang là phần tiếp của một đoạn từ trang trước>,
 "doan": [ ... ],
 "chu_thich_bien_tap": [{{"so": <số chú thích>, "nguyen_van": "<chữ chú thích chân trang>"}}]}}
Tuỳ chọn cấp trang: "muc": "<tên phần lớn đang đọc, như in>" (phần y lý); "nhom": "<tên nhóm phương như in>" (phần phương).

Mỗi đoạn trong "doan" có "so" (số hoặc ký hiệu in của đoạn), "tiep_trang_sau" (true nếu đoạn còn tiếp sang trang sau), và theo "phan":
1. phan = "nam_duoc_quoc_ngu_phu" (phú Nôm về tên vị): {{"so", "tieu_de", "tiep_trang_sau", "cau": [{{"nguyen_van": "<câu phú>", "cap": [{{"han_viet": "<tên Hán Việt>", "nom": "<tên Nôm>", "bo_phan": "<bộ phận dùng>", "cong_dung": "<công dụng nêu trong câu>", "chu_thich": "<số chú thích gắn vào, nếu có>"}}]}}]}}
2. phan = "duoc_tinh_phu" (phú dược tính): {{"so", "tieu_de", "tiep_trang_sau", "cau": [{{"nguyen_van": "<câu phú>", "tac_dung": [{{"vi": "<tên vị>", "cong_dung": "<công dụng>", "luu_y": "<kiêng, liều, so sánh>"}}]}}]}}
3. phan = "y_luan" (lý luận): {{"so", "tieu_de", "tiep_trang_sau", "menh_de": [{{"ten": "<tên mệnh đề ngắn>", "nguyen_van": "<câu sách>", "loai": "<am_duong|ngu_hanh|tang_phu|kinh_lac|tam_tieu|khieu|mach|chan_doan|benh_co|tri_phap|thai_san|khai_thuyet|khac>", "thuc_the": ["<thực thể nêu trong câu>"]}}]}}
   Trang về tạng phủ và kinh lạc có thêm hai khoá cấp trang:
   "tang": [{{"ten": "<tạng / phủ>", "mo_ta": "<mô tả hình trạng>", "thuoc_tinh": ["<thuộc tính>"]}}]
   "kinh": [{{"so": <số thứ tự kinh>, "ten": "<tên kinh như in>", "tang_phu": "<tạng / phủ của kinh>", "duong_di": ["<chặng đường đi>"], "thi_dong": "<chữ sách>", "so_sinh": "<chữ sách>", "kieng": "<chữ sách>", "tiep_trang_sau": <bool>,
             "thuoc": {{"bo": ["<vị bổ kinh này>"], "ta": ["<vị tả>"], "on": ["<vị ôn>"], "luong": ["<vị lương>"], "dan_kinh": ["<vị dẫn kinh>"]}}}}]
   Trong "thuoc", ghi tên vị như in; vị có ghi "(đi lên)" hoặc "(đi xuống)" thì giữ cụm đó sau tên.
4. phan = "phuong" (phương thuốc): {{"so": "<số in của phương, như I, VI, 12>", "ten": "<tên phương>", "chi_dinh": "<chỉ định như in>",
     "cong_thuc": [{{"vi": "<tên vị>", "luong": "<lượng như in>", "ghi": "<cách chế ghi kèm vị>"}}],
     "cach_dung": "<cách dùng>", "gia_giam": [{{"dieu_kien": "<điều kiện>", "them": ["<vị thêm, kèm lượng nếu in>"], "bot": ["<vị bớt>"], "hop": ["<phương hợp vào>"], "ghi": "<chữ sách khác>"}}],
     "hoi_dap": "<phần hỏi đáp, nếu có>", "tiep_trang_sau": <bool>}}
   Tuỳ chọn: "ghi_ten" (chữ ghi kèm tên), "goc" (phương gốc khi đây là phương biến thể), "kinh" (kinh nêu trong mục), "phu": ["<câu phú kèm phương>"].
   Mỗi câu gia giảm là một phần tử; một câu nêu nhiều điều kiện thì tách thành nhiều phần tử.
5. phan = "tua", "loi_ket", "muc_luc", "duoc_vat": {{"so", "tieu_de", "tiep_trang_sau", "cau": [{{"nguyen_van": "<câu sách>"}}]}}
"""

P2_HNTY = f"""Ảnh là một trang sách "Hoạt nhân toát yếu" (Hoàng Đôn Hoà), bản dịch quốc ngữ năm 1980. Hãy điền BẢN GHI MỘT TRANG dưới dạng JSON theo mẫu sau.

{COMMON_JSON}
Khung phần I (phương thuốc; giá trị <...> chỉ là chỗ điền):
{{"trang_in_doc_duoc": <số trang in đọc trên ảnh, số nguyên; không thấy thì null>,
 "khoa": "<một trong {toks(T.KHOA)}>",
 "benh": "<tên bệnh / chương đang đọc, như in>",
 "tiep_muc_truoc": <true nếu đầu trang là phần tiếp của một phương từ trang trước>,
 "phuong": [ ... ],
 "chu_thich_bien_tap": [{{"so": <số chú thích>, "tom_y": "<tóm ý chú thích chân trang của người dịch, một câu ngắn>"}}]}}

Mỗi phương:
{{"benh": "<bệnh của phương>", "so": <số bài in, số nguyên>, "ten": "<tên phương như in>", "chi_dinh": "<chỉ định như in>", "tiep_trang_sau": <bool>,
 "vi": [{{"ten": "<tên vị như in>", "luong": "<lượng như in>", "ghi": "<cách chế ghi kèm>", "bo_phan": "<bộ phận dùng>", "ten_khac": "<tên khác in kèm>", "vai_tro": "<quan|than|ta|su, chỉ khi sách ghi>", "chu_thich": <số chú thích gắn vào>}}],
 "bao_che": "<cách bào chế như in>", "dang": "<dạng thuốc: hoàn, tán, thang...>", "cach_dung": "<cách dùng>",
 "duong_dung": [<một hay nhiều trong {toks(T.DUONG_DUNG)}>],
 "kieng": "<lời kiêng / cấm như in>", "y_ly": "<lời giải ý lý, nếu có>", "cong_dung": "<công dụng, nếu có>",
 "gia_giam": [{{"dieu_kien": "<điều kiện>", "them": ["<vị thêm>"], "bot": ["<vị bớt>"], "thang": ["<vị làm thang>"], "phuong_rieng": {{"vi": ["<vị>"], "cach": "<cách>"}}, "ghi": "<chữ sách khác>"}}],
 "bien_the": [{{"ten": "<tên biến thể>", "vi": [{{"ten": "<vị>", "luong": "<lượng>"}}], "bao_che": "<...>", "cach_dung": "<...>"}}]}}
- Phương có số in mà không có tên thì "ten": "" và "vo_danh": true. Phương in không có số thì "so_in": "" và "so" là số bạn đọc được theo thứ tự.
- Phương TIẾP từ trang trước: {{"so": N, "ten": "<tên>", "tiep": true, ...}} chỉ ghi phần có trên trang này (vị tiếp theo, "bao_che_them", "cach_dung_them", "chi_dinh_them", gia_giam...).
- Mục chỉ nói "xem bài số N" (không phải phương mới): {{"benh": ..., "ten": ..., "chi_dinh": ..., "chi_tham_chieu": true, "tham_chieu": N}}.
- Khoá "khoa" ghi trên phương đầu tiên của một khoa mới nếu khoa đổi giữa trang.

Phần II (dưỡng sinh, trang in 64-72): {{"trang_in_doc_duoc": ..., "phan": "duong_sinh", "muc": "<tên phần>", "doan": [{{"so": <số>, "tieu_de": "<...>", "tom_y": "<tóm ý>", "loai": "<loại>", "huyet": ["<huyệt>"], "nguon_trich": ["<nguồn>"], "dong_tac": "<động tác>"}}]}}
"""

P3 = """Ảnh (một hoặc nhiều trang liền nhau) là trang sách y học cổ truyền tiếng Việt. Mục cần chép: {label}. Các ảnh theo thứ tự là trang in: {pages}.

Đọc TRỌN mục đó (lật qua mọi ảnh nếu mục kéo dài), rồi liệt kê MỌI sự kiện của mục, mỗi sự kiện dạng
chủ thể | quan hệ | đối tượng | trang
Quan hệ chỉ dùng tám tên sau:

| Quan hệ | Chủ thể → đối tượng | Dạng |
|---|---|---|
| COMPOSED_OF | bài / phương → vị | <tên bài> | COMPOSED_OF | <tên vị> |
| TREATED_BY | chứng / chỉ định → bài | <chứng> | TREATED_BY | <tên bài hoặc "phương 1"> |
| HAS_SYMPTOM | chứng / chỉ định → triệu chứng | <chứng> | HAS_SYMPTOM | <triệu chứng> |
| INDICATED_FOR | vị (mục ĐTL) → bệnh / chứng | <tên vị> | INDICATED_FOR | <bệnh hoặc chứng> |
| ENTERS_MERIDIAN | vị → kinh (quy kinh, dẫn kinh) | <tên vị> | ENTERS_MERIDIAN | <tên kinh> |
| ACTS_ON_MERIDIAN | vị → kinh (bổ / tả / ôn / lương, HN) | <tên vị> | ACTS_ON_MERIDIAN | <tên kinh> |
| VARIANT_OF | bài gia giảm → bài gốc | <bài gia giảm> | VARIANT_OF | <bài gốc> |
| cấm dùng | bài / chứng → vị hoặc đối tượng bị cấm | <bài hoặc chứng> | cấm dùng | <vị, thức ăn, hành vi hoặc người bị cấm> |

- Tên ghi như sách in là được (không cần dấu chuẩn hay tên chuẩn). Bài không tên: ghi "phương 1", "phương 2" theo thứ tự in.
- Mỗi vị của mỗi bài là một dòng COMPOSED_OF; vị thêm trong câu gia giảm thuộc bài gia giảm.
- Công dụng ("bổ khí", "uống lâu thấy hay") không phải triệu chứng: không chép thành HAS_SYMPTOM.
- Với ACTS_ON_MERIDIAN, ghi vai (bổ, tả, ôn, lương) trong ô "vai"; các quan hệ khác bỏ ô này.
- "trang" là số trang in nơi sự kiện được in.
- Chỉ chép sự kiện của mục đã nêu, không chép mục khác trên cùng trang. Không bỏ dở giữa mục.

Xuất MỘT đối tượng JSON hợp lệ, không có chữ nào khác, không dùng khối mã Markdown:
{{"muc": "<tiêu đề mục như in>", "su_kien": [{{"chu_the": "<...>", "quan_he": "<một trong tám tên trên>", "doi_tuong": "<...>", "trang": <số trang in>, "vai": "<bổ|tả|ôn|lương, chỉ cho ACTS_ON_MERIDIAN>"}}]}}
Mục không có sự kiện nào thuộc tám quan hệ: "su_kien": [].
"""

FILES = {"p1_raw_vi.txt": P1, "p2_ndth_vi.txt": P2_NDTH, "p2_hn_vi.txt": P2_HN, "p2_hnty_vi.txt": P2_HNTY, "p3_facts_vi.txt": P3}


def main() -> int:
    OUT.mkdir(exist_ok=True)
    lines = []
    for name, text in FILES.items():
        p = OUT / name
        p.write_text(text, encoding="utf-8", newline="\n")
        h = hashlib.sha256(p.read_bytes()).hexdigest()
        lines.append(f"{h}  {name}")
        print(f"{name}: {len(text)} chars, sha256 {h[:16]}")
    (OUT / "PROMPT_HASHES.txt").write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
