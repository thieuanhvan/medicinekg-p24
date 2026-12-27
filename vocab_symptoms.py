"""Tu vung trieu chung cho do thi NDTH (14/09/2026).
Doc cac ve TRIEU_CHUNG (tach tu tieu de muc) -> (1) phan loai ve: trieu_chung / so_lieu / chi_dan / nguyen_nhan_giai_thich /
tien_luong / manh_vo; (2) chuan hoa ve trieu chung ve KHAI NIEM (dong nghia, dao trat tu, bo tu nhan manh); (3) gan nhom.
Chay: python vocab_symptoms.py   -> data/vocab/symptom_variants.csv (moi ve mot dong) + data/vocab/symptom_concepts.csv
Bo nap load_graph.py doc tu vung nay (neu co) de: khong sinh nut TRIEU_CHUNG cho ve khong phai trieu chung (dua vao cot ve_khac
cua muc), gan ten_chuan/nhom cho nut TRIEU_CHUNG, sinh nut KHAI_NIEM_TC va canh CHUAN_HOA.
Moi quy tac deu de lai dau vet (`can_cu`) va `can_kiem = 1` khi co quy tac dong nghia/dao trat tu tac dong; tu vung la heuristic
do nguoi thiet ke soan, chua doi chieu WHO IST; can nguoi (anh Van / bac si YHCT) soat.
"""
import csv, pathlib, re, unicodedata, collections
G = pathlib.Path(__file__).resolve().parent; P = G / "data" / "graph"; V = G / "data" / "vocab"; V.mkdir(exist_ok=True)

def ma(s):
    s = s.lower().replace("đ", "d"); s = "".join(c for c in unicodedata.normalize("NFD", s) if not unicodedata.combining(c))
    return re.sub(r"_+", "_", re.sub(r"[^a-z0-9]+", "_", s)).strip("_").upper()

# ---- 1. phan loai ve -------------------------------------------------------
RE_SO = re.compile(r"^\s*\d+(\s*(lần|ngày|năm|tháng|đồng|lạng|chén|bát|thang|tuổi|giờ|đêm|phân|cân|hôm))?\s*$|^\d[\d\s,.]*$")
RE_CHI_DAN = re.compile(r"^(dùng|đều dùng|có thể dùng|cũng dùng|không cứ|bất kể|bất luận|nên|phải|cần|chớ|đừng|kiêng|cho uống|lấy|sắc uống|sắc với|tán bột|đắp vào|xoa vào|uống (thuốc này|phương|bài|thang)|ăn (thuốc này|phương|bài))\b|^(uống|ăn|đắp|xoa)$", re.I)
RE_GIAI_THICH = re.compile(r"^(đó là|tức là|gọi là|là do|là vì|vì|do|bởi|phần nhiều|nguyên do|nếu|hễ|khi|lúc|sau khi|trước khi|cho nên|nên khi|đến nỗi|đến khi|thì)\b", re.I)
RE_TIEN_LUONG = re.compile(r"(gần chết|sắp chết|muốn chết|sắp nguy|nguy cấp|nguy kịch|không chịu nổi|để lâu sẽ|lâu ngày không khỏi|không khỏi|khó chữa|dễ chữa|chết|sống được|nguy đến tính mạng|rất nguy)", re.I)
BO_PHAN = {"lưng", "bụng", "mặt", "đầu", "ngực", "sườn", "chân", "tay", "mắt", "miệng", "họng", "cổ", "gối", "vai", "lưỡi", "răng", "tai", "mũi", "bụng dưới", "eo lưng", "chính giữa", "hai bên", "một bên", "bên trái", "bên phải", "trong họng", "dưới tim", "trên", "dưới", "trong", "ngoài", "vú", "dái", "hậu môn", "rốn"}

# 30/09/2026 (L5, P24 fix_plan): lop HEP 'cong_dung' - ve la cong nang / tac dung cua thuoc ("có tác dụng trừ độc", "lợi tiểu", "an thần"), khong phai
# trieu chung / benh. Liet ke tung dong tu, khong bat ca tien to rong nhu RE_BO_VE cua bo nap. Bao ve ten benh / ve nhan qua: 'tiêu khát', 'tiêu hóa kém',
# 'tiêu chảy', 'hoạt tinh', 'sinh …' (sinh ho, sinh vàng da), 'ôn dịch' khong bao gio vao lop nay.
RE_CONG_DUNG = re.compile(r"^(có tác dụng|bổ( |$|\()|trừ\b|tán trừ|giải (độc|rượu|biểu|nhiệt|khí|cảm|thử)|giảm đau|lợi (tiểu|trường|thủy|sữa|mật)|"
                          r"tiêu (thực|thũng|thúng|thủy|tích|đàm|đờm|độc)|hút mủ|lên da non|sát trùng|an thần|cầm (máu|sữa))", re.I)
RE_CONG_DUNG_BAO_VE = re.compile(r"^(tiêu (khát|hóa|hoá|chảy)|hoạt tinh|sinh\b|ôn dịch)", re.I)
# 01/10/2026 (P24 loi con ton, bug 3): mo rong lop cong_dung bang DANH SACH TUNG CUM (khop tron ca ve, khong phai tien to rong) - cong nang / loi hua hieu qua
# con nam o lop trieu_chung sau L5 (vd NDTH Q.VII 'Bổ ích' muc 5: ích khí, cường âm, nở da thịt, uống lâu sẽ thấy hay). Ngoai le co chu dich (van la trieu chung /
# benh / nguyen nhan): 'cường dương', 'tả', 'tả lỵ', 'hạ bộ …', 'cứng đau', 'cứng như đá…', 'làm cho bế tắc / bụng dạ buồn bực / người kinh sợ / nóng rét / phiền khát',
# 'làm việc quá sức', 'thêm cảm mạo…', 'uống nhiều (nước)…', 'kích thích đau đớn…'; cum 'sinh …' va ten benh (tiêu khát, hoạt tinh …) da duoc RE_CONG_DUNG_BAO_VE bao ve.
CONG_DUNG_THEM = ["ích khí", "ích tinh", "ích vị", "cường âm", "cường chí khí", "cường cơ", "nở da thịt", "mạnh chí", "mạnh trường vị", "làm mạnh gân cốt", "bền gân cốt",
                  "bền tinh khí sáng tai mắt", "cứng gân xương", "cứng xương đầy tinh tủy", "nhuận ngũ tạng", "nhuận tim phổi", "thêm khí lực", "thêm tinh tủy",
                  "tăng lực", "tăng trí nhớ", "tăng tâm chỉ", "tăng dục", "kích dục", "kích thích sinh dục", "kích thích thần kinh (liều nhỏ)", "kích thích thần kinh và bắp thịt",
                  "sáng mắt", "sáng tai mắt", "làm cho tỏ tai sáng mắt", "điều hòa tâm thận", "điều hòa họng ngực", "điều trung thuận khí", "định tâm", "định suyễn",
                  "định hồn phách", "kiện tỳ", "kiện vị", "khai vị kiện tỳ", "thư can", "nuôi huyết", "ấm khí", "hạ khí", "thu liễm trấn kinh", "thu mồ hôi",
                  "trục đờm", "trục phong hàn", "trục nước dọng", "trục tích tụ trong ngũ tạng", "phá tích trệ", "phá thương phong", "tả nhiệt ở vùng ngực",
                  "làm cho béo", "làm cho không đói", "làm ngon ăn hòa khí tiêu dờm", "sát khuẩn", "diệt chấy rận",
                  "uống lâu sẽ thấy hay", "uống lâu càng tốt", "uống vào rất bổ", "sống lâu rất bổ ích"]
_CONG_DUNG_THEM = {x.lower() for x in CONG_DUNG_THEM}

def phan_loai(v):
    t = v.strip().lower()
    if RE_SO.match(t): return "so_lieu"
    if t in BO_PHAN: return "manh_vo"
    if RE_CHI_DAN.match(t): return "chi_dan"
    if RE_GIAI_THICH.match(t): return "nguyen_nhan_giai_thich"
    from load_graph import RE_PHI_Y_TE
    if RE_PHI_Y_TE.match(t): return "phi_y_te"   # 01/10/2026 (bug 4): duoc ca, diet / duoi con trung, tru sau - cong dung phi y te (truoc 'cong_dung')
    if t in _CONG_DUNG_THEM: return "cong_dung"   # 01/10/2026 (bug 3)
    if RE_CONG_DUNG.match(t) and not RE_CONG_DUNG_BAO_VE.match(t): return "cong_dung"   # 30/09/2026 (L5)
    if RE_TIEN_LUONG.search(t) and not re.search(r"(đau|sưng|nôn|mửa|ho|sốt|nóng|lạnh|khát|tiện|ỉa|đái)", t): return "tien_luong"
    return "trieu_chung"

# ---- 2. chuan hoa ------------------------------------------------------------
BO_DAU_VE = re.compile(r"^(hoặc|hay|và|lại|cùng|kèm|có khi|có lúc|khi thì|lúc thì|thường|hay là|hoặc là|hoặc có|rồi|mà|thì|cũng|đều)\s+", re.I)
BO_NHAN_MANH = re.compile(r"\b(rất|quá|lắm|dữ dội|dữ|liên miên|không ngớt|không dứt|như búa bổ|như dùi đâm|như giùi đâm|như gai đâm|như kim châm|vô cùng|hết sức|cực kỳ|dằn vặt|khôn xiết)\b", re.I)
# (ten chuan, nhom, [regex bien the]) - thu tu: cu the truoc, chung sau
KN = [
 ("bất tỉnh nhân sự", "than_kinh_y_thuc", [r"bất tỉnh nhân sự", r"hôn mê bất tỉnh", r"mê man bất tỉnh", r"hôn mê", r"mê man", r"bất tỉnh", r"chết ngất", r"ngất đi", r"ngất"]),
 ("cấm khẩu", "than_kinh_y_thuc", [r"cấm khẩu", r"miệng câm", r"câm miệng", r"không nói được", r"không nói ra được"]),
 ("mất tiếng", "ho_hap", [r"tắc tiếng", r"mất tiếng", r"khản tiếng", r"khàn tiếng"]),
 ("co giật", "than_kinh_y_thuc", [r"co giật", r"kinh giật", r"giật kinh", r"kinh phong", r"phát kinh"]),
 ("co quắp", "co_xuong_khop", [r"co quắp", r"co rút", r"chân tay co rút", r"tay chân co rút", r"co cứng", r"gân co rút"]),
 ("uốn ván", "than_kinh_y_thuc", [r"uốn ván"]),
 ("phát cuồng", "than_kinh_y_thuc", [r"phát cuồng", r"điên cuồng", r"cuồng loạn", r"nói sảng", r"nói nhảm", r"mê sảng"]),
 ("sùi bọt mép", "than_kinh_y_thuc", [r"sùi bọt mi[ếệ]ng", r"sùi bọt mép", r"sùi bọt"]),
 ("tay chân không cử động", "than_kinh_y_thuc", [r"tay chân không cử động", r"chân tay không cử động", r"tay chân không co duỗi", r"chân tay không co duỗi", r"không đi đứng được", r"bại liệt", r"tê liệt", r"liệt nửa người", r"bán thân bất toại"]),
 ("tay chân lạnh", "toan_than", [r"tay chân giá lạnh", r"chân tay giá lạnh", r"tay chân lạnh ngắt", r"chân tay lạnh ngắt", r"tay chân lạnh", r"chân tay lạnh", r"tứ chi (quyết )?lạnh", r"quyết lạnh"]),
 ("đau đầu", "than_kinh_y_thuc", [r"nhức đầu", r"đau đầu", r"đầu nhức", r"đầu đau", r"đầu đau nhức", r"đầu thống"]),
 ("đau nửa đầu", "than_kinh_y_thuc", [r"đau (đầu )?một bên", r"đau nửa đầu", r"thiên đầu thống"]),
 ("hoa mắt chóng mặt", "than_kinh_y_thuc", [r"đầu mắt choáng mờ", r"đầu choáng váng", r"choáng váng", r"hoa mắt", r"mắt hoa", r"chóng mặt", r"xây xẩm", r"đầu váng mắt hoa"]),
 ("mắt mờ", "ngu_quan", [r"mắt mờ", r"mờ mắt", r"mắt kém", r"mắt tối", r"không trông thấy", r"mù mắt", r"mù"]),
 ("mắt đỏ", "ngu_quan", [r"mắt đỏ", r"đỏ mắt", r"mắt sưng đỏ", r"mắt đau"]),
 ("ù tai", "ngu_quan", [r"ù tai", r"tai ù", r"tai điếc", r"điếc"]),
 ("đau răng", "ngu_quan", [r"đau răng", r"nhức răng", r"răng đau"]),
 ("đau họng", "ngu_quan", [r"đau họng", r"họng đau", r"họng sưng", r"sưng họng", r"cổ họng sưng đau", r"yết hầu sưng đau", r"họng tắc"]),
 ("miệng khô", "toan_than", [r"miệng khô", r"khô miệng", r"họng khô", r"khô họng", r"miệng lưỡi khô", r"khô ráo"]),
 ("khát nước", "toan_than", [r"khát nước", r"phiền khát", r"háo khát", r"miệng khát", r"khát"]),
 ("uống nhiều nước", "toan_than", [r"uống nhiều nước", r"uống nước nhiều", r"uống nhiều", r"uống đến một thạch nước", r"uống bao nhiêu"]),
 ("ăn nhiều mau đói", "tieu_hoa", [r"ăn nhiều", r"mau đói", r"chóng đói", r"đói luôn"]),
 ("tiểu nhiều", "tiet_nieu", [r"đi tiểu luôn", r"tiểu tiện luôn", r"tiểu tiện đi luôn", r"đái đi luôn", r"tiểu nhiều", r"đái nhiều", r"tiểu tiện nhiều", r"đái luôn", r"đái dầm", r"đái són"]),
 ("tiểu tiện không thông", "tiet_nieu", [r"tiểu tiện không thông", r"đái không thông", r"tiểu tiện bế", r"bí tiểu", r"tiểu tiện không được", r"đái không được", r"tiểu tiện khó", r"đái khó", r"đái gắt", r"tiểu tiện đỏ gắt", r"tiểu gắt"]),
 ("tiểu ra máu", "tiet_nieu", [r"đái ra máu", r"tiểu ra máu", r"tiểu tiện ra máu", r"niệu huyết", r"đái máu"]),
 ("tiểu đục", "tiet_nieu", [r"đái đục", r"nước tiểu đục", r"tiểu đục", r"đái ra nước đục", r"tiểu tiện đục", r"đục đặc như cao"]),
 ("tiểu vàng đỏ", "tiet_nieu", [r"tiểu tiện vàng đỏ", r"nước tiểu vàng", r"tiểu tiện đỏ", r"đái đỏ", r"nước tiểu đỏ", r"tiểu vàng"]),
 ("đại tiểu tiện bình thường", "tiet_nieu", [r"đại tiểu tiện như thường", r"đại tiểu tiện bình thường"]),
 ("vành tai đen xám", "ngu_quan", [r"vành tai (dần )?đen xám", r"tai đen"]),
 ("đại tiện táo bón", "tieu_hoa", [r"đại tiện táo bón", r"táo bón", r"đại tiện bón", r"đại tiện bế", r"bí đại tiện", r"đại tiện không thông", r"đại tiện khó", r"bí ỉa"]),
 ("đại tiểu tiện không thông", "tiet_nieu", [r"đại tiểu tiện không thông", r"hai đường đại tiểu tiện", r"đại tiểu tiện bế"]),
 ("tiêu chảy", "tieu_hoa", [r"ỉa chảy", r"đi tả", r"tiết tả", r"đi lỏng", r"ỉa lỏng", r"đi ngoài lỏng", r"tả lỵ", r"ỉa ra nước"]),
 ("kiết lỵ", "tieu_hoa", [r"kiết lỵ", r"đi lỵ", r"lỵ", r"mót rặn", r"đi ngoài ra máu mủ"]),
 ("đại tiện ra máu", "tieu_hoa", [r"đại tiện ra huyết", r"đại tiện ra máu", r"ỉa ra máu", r"tiện huyết", r"đi ngoài ra máu"]),
 ("nôn ra máu", "huyet", [r"mửa ra máu", r"nôn ra máu", r"thổ huyết", r"ói ra máu"]),
 ("ho ra máu", "huyet", [r"khạc ra máu", r"ho ra máu", r"khạc huyết", r"ho ra đờm có máu", r"khạc ra máu mủ"]),
 ("chảy máu cam", "huyet", [r"chảy máu cam", r"máu cam", r"nục huyết", r"chảy máu mũi"]),
 ("băng huyết rong huyết", "phu_khoa", [r"ra huyết không ngớt", r"băng huyết", r"rong huyết", r"băng lậu", r"ra huyết", r"ra máu không dứt"]),
 ("kinh nguyệt không đều", "phu_khoa", [r"kinh nguyệt không đều", r"kinh không đều", r"kinh nguyệt bế", r"bế kinh", r"tắt kinh"]),
 ("khí hư bạch đới", "phu_khoa", [r"bạch đới", r"khí hư", r"đới hạ", r"xích bạch đới"]),
 ("thai động", "phu_khoa", [r"động thai", r"thai động", r"thai không yên", r"động thai ra huyết"]),
 ("thai chết trong bụng", "phu_khoa", [r"con chết trong bụng", r"thai chết", r"chết trong bụng"]),
 ("di tinh", "tiet_nieu", [r"di tinh", r"mộng tinh", r"hoạt tinh", r"tiết tinh"]),
 ("nôn mửa", "tieu_hoa", [r"nôn mửa", r"nôn oẹ", r"nôn ói", r"ói mửa", r"ăn vào mửa ra", r"nôn", r"mửa", r"ói", r"oẹ", r"buồn nôn", r"lợm giọng"]),
 ("nấc", "tieu_hoa", [r"nấc", r"nấc cụt", r"ách nghịch"]),
 ("ợ chua", "tieu_hoa", [r"ợ chua", r"nuốt chua", r"ợ hơi", r"ợ"]),
 ("nuốt khó", "tieu_hoa", [r"nuốt không xuống", r"ăn uống không xuống", r"nghẹn tắc", r"nghẹn", r"nuốt khó", r"khó nuốt", r"nuốt không trôi"]),
 ("ăn không tiêu", "tieu_hoa", [r"ăn uống không tiêu", r"ăn không tiêu", r"không tiêu", r"thực tích", r"tích trệ", r"đầy trướng không tiêu"]),
 ("ăn uống kém", "tieu_hoa", [r"ăn uống kém sút", r"ăn uống không được", r"không ăn được", r"ăn không được", r"ít ăn", r"kém ăn", r"ăn uống không ngon", r"ăn uống kém", r"biếng ăn", r"chán ăn", r"không muốn ăn", r"ăn kém"]),
 ("đau bụng", "tieu_hoa", [r"đau bụng", r"bụng đau", r"đau trong bụng", r"đau ở bụng", r"bụng đau nhói", r"đau quặn bụng", r"đau bụng quặn", r"bụng quặn đau"]),
 ("trướng bụng", "tieu_hoa", [r"bụng trướng đau", r"bụng trướng đầy", r"bụng đầy trướng", r"trướng bụng", r"bụng trướng", r"bụng đầy", r"đầy bụng", r"đầy hơi", r"bụng to", r"tức đầy", r"đầy tức", r"trướng đầy", r"bụng căng"]),
 ("cổ trướng", "tieu_hoa", [r"cổ trướng", r"bụng to như trống", r"báng"]),
 ("đau ngực", "tuan_hoan", [r"đau ngực", r"ngực đau", r"tức ngực", r"ngực tức", r"ngực và sườn đầy", r"ngực sườn đầy tức", r"đau vùng ngực", r"đau dưới tim", r"dưới tim đầy"]),
 ("đau thượng vị", "tieu_hoa", [r"đau vùng thượng vị", r"đau thượng vị", r"đau dạ dày", r"tâm vị đau", r"đau vùng tim"]),
 ("đau sườn", "tieu_hoa", [r"đau sườn", r"sườn đau", r"đau hông sườn", r"đau hai bên sườn"]),
 ("đau lưng", "co_xuong_khop", [r"đau lưng", r"lưng đau", r"đau eo lưng", r"lưng gối nặng nề", r"đau lưng mỏi gối", r"lưng gối đau"]),
 ("đau nhức xương khớp", "co_xuong_khop", [r"đau nhức xương", r"xương khớp đau", r"đau khớp", r"khớp xương đau", r"nhức xương", r"đau nhức gân xương", r"gân xương đau"]),
 ("tê thấp", "co_xuong_khop", [r"tê thấp", r"phong tê", r"phong thấp", r"tê bại", r"tê dại", r"tê mỏi", r"tê"]),
 ("đau nhức", "toan_than", [r"đau nhức", r"nhức nhối", r"đau đớn", r"đau như", r"đau"]),
 ("sốt", "toan_than", [r"phát nóng", r"mình nóng", r"nóng sốt", r"phát sốt", r"sốt cao", r"sốt", r"nóng dữ", r"nóng hầm", r"nóng đầy", r"mình mẩy nóng", r"người nóng", r"nóng"]),
 ("sốt rét", "toan_than", [r"nóng rét", r"rét run", r"sốt rét", r"lúc nóng lúc rét", r"nóng lạnh", r"hàn nhiệt", r"rét"]),
 ("ớn lạnh", "toan_than", [r"ớn lạnh", r"sợ lạnh", r"sợ rét", r"gai rét", r"ghê lạnh"]),
 ("phiền nhiệt", "toan_than", [r"phiền nóng", r"phiền nhiệt", r"nóng phiền", r"buồn phiền táo", r"phiền táo", r"bứt rứt", r"phiền muộn", r"buồn phiền", r"phiền"]),
 ("nóng trong xương", "toan_than", [r"nóng hầm trong xương", r"nóng âm ỉ trong xương", r"cốt chưng", r"nóng trong xương", r"xương nóng"]),
 ("đổ mồ hôi trộm", "toan_than", [r"mồ hôi trộm", r"đạo hãn", r"ra mồ hôi trộm"]),
 ("đổ mồ hôi", "toan_than", [r"đổ mồ hôi", r"ra mồ hôi", r"mồ hôi ra", r"tự hãn", r"mồ hôi"]),
 ("khó thở", "ho_hap", [r"khó thở", r"thở gấp", r"thở không được", r"nghẹt thở", r"suyễn thở", r"suyễn", r"hơi thở ngắn", r"thở ngắn", r"đoản hơi", r"hơi thở đoản", r"thở dốc", r"thở khò khè", r"hen"]),
 ("ho", "ho_hap", [r"ho hen", r"ho", r"ho khan", r"ho lâu ngày"]),
 ("đờm", "ho_hap", [r"dờm dãi", r"đờm dãi", r"dờm tắc", r"đờm tắc", r"nhiều dờm", r"nhiều đờm", r"dờm", r"đờm", r"đàm"]),
 ("sổ mũi", "ho_hap", [r"sổ mũi", r"chảy nước mũi", r"nghẹt mũi", r"ngạt mũi", r"tắc mũi"]),
 ("hồi hộp", "tuan_hoan", [r"hồi hộp", r"tim đập", r"kinh sợ", r"hay sợ", r"tim hồi hộp", r"tâm quý"]),
 ("mất ngủ", "than_kinh_y_thuc", [r"mất ngủ", r"không ngủ được", r"ít ngủ", r"khó ngủ"]),
 ("hay quên", "than_kinh_y_thuc", [r"hay quên", r"mau quên", r"kém trí nhớ", r"trí nhớ kém"]),
 ("mệt mỏi", "toan_than", [r"mệt mỏi", r"mỏi mệt", r"yếu sức", r"vô lực", r"uể oải", r"mệt nhọc", r"mệt"]),
 ("gầy yếu", "toan_than", [r"gầy yếu", r"gầy mòn", r"gầy còm", r"gầy gò", r"sút cân", r"mệt gầy", r"gầy"]),
 ("phù thũng", "toan_than", [r"phù thũng", r"thũng", r"phù", r"ống chân hơi sưng", r"chân sưng", r"mặt sưng", r"sưng phù"]),
 ("vàng da", "toan_than", [r"mặt vàng", r"da vàng", r"vàng da", r"mắt vàng", r"toàn thân vàng", r"vàng"]),
 ("mặt đỏ", "toan_than", [r"mặt đỏ", r"đỏ mặt", r"mặt bừng đỏ"]),
 ("sưng đau", "da_ngoai", [r"sưng đau", r"sưng đỏ", r"sưng tấy", r"sưng nóng", r"sưng"]),
 ("lở ngứa", "da_ngoai", [r"ngứa lở", r"lở ngứa", r"lở loét", r"lở", r"ngứa", r"mẩn ngứa"]),
 ("mụn nhọt", "da_ngoai", [r"mụn nhọt", r"nhọt", r"ung nhọt", r"đinh nhọt", r"mụn"]),
 ("chảy mủ", "da_ngoai", [r"chảy máu mủ", r"ra mủ", r"có mủ", r"chảy mủ", r"mủ"]),
 ("chảy nước", "da_ngoai", [r"chảy nước vàng", r"chảy nước", r"rỉ nước"]),
 ("vết thương", "da_ngoai", [r"vết thương", r"bị thương", r"dao chém", r"chảy máu"]),
 ("đau mắt", "ngu_quan", [r"đau mắt"]),
 ("đau vú", "phu_khoa", [r"đau vú", r"vú sưng", r"sưng vú"]),
 ("bụng dưới đau", "tieu_hoa", [r"bụng dưới đau", r"đau bụng dưới"]),
 ("lạnh bụng", "tieu_hoa", [r"lạnh bụng", r"bụng lạnh", r"lạnh trong bụng"]),
 ("khí nghịch", "toan_than", [r"khí nghịch", r"khí xông lên", r"khí xung lên", r"khí đưa lên"]),
 ("vật vã", "than_kinh_y_thuc", [r"vật vã kêu la", r"vật vã", r"giãy giụa", r"lăn lộn"]),
 ("nói khó", "than_kinh_y_thuc", [r"miệng nói ú ớ", r"nói ú ớ", r"nói ngọng", r"nói khó", r"miệng lập cập"]),
 ("cứng đờ", "co_xuong_khop", [r"cứng dờ", r"cứng đờ", r"xương sống cứng", r"mình mẩy cứng", r"gáy cứng", r"cổ gáy cứng", r"cứng gáy", r"không thể co duỗi", r"không co duỗi được"]),
 ("run", "than_kinh_y_thuc", [r"tay run", r"run rẩy", r"run tay", r"run", r"lập cập"]),
 ("méo miệng", "than_kinh_y_thuc", [r"miệng mắt méo lệch", r"méo miệng", r"miệng méo", r"mắt méo", r"méo lệch"]),
 ("mắt nhắm", "than_kinh_y_thuc", [r"mắt nhắm", r"nhắm mắt", r"mắt nhắm nghiền"]),
 ("hoảng hốt", "than_kinh_y_thuc", [r"hoảng hốt", r"hoảng", r"tâm phiền hoảng hốt", r"sợ hãi"]),
 ("nôn ra máu", "huyet", [r"mửa máu", r"nôn máu", r"thổ ra máu"]),
 ("sưng quai bị", "da_ngoai", [r"sưng quai bị", r"quai bị"]),
 ("lưỡi sưng", "ngu_quan", [r"lưỡi sưng", r"sưng lưỡi", r"lưỡi cứng", r"lưỡi co"]),
 ("sưng tinh hoàn", "tiet_nieu", [r"hòn dái sưng", r"sưng hòn dái", r"dái sưng", r"sưng dái", r"sán khí", r"hòn dái"]),
 ("chân tay xuôi rũ", "than_kinh_y_thuc", [r"chân tay xuôi rũ", r"tay chân xuôi rũ", r"chân tay rã rời", r"tay chân rã rời", r"chân yếu", r"chân tay yếu"]),
 ("miệng đắng", "tieu_hoa", [r"miệng đắng", r"đắng miệng"]),
 ("lưỡi trắng", "ngu_quan", [r"lưỡi trắng", r"rêu lưỡi trắng", r"lưỡi đen", r"lưỡi vàng", r"lưỡi đỏ"]),
 ("mặt xanh", "toan_than", [r"mặt xanh", r"sắc mặt xanh", r"mặt tái", r"mặt xám"]),
 ("mặt ốm vàng", "toan_than", [r"sắc mặt ốm vàng", r"mặt ốm vàng"]),
 ("mồ hôi không ra", "toan_than", [r"mồ hôi vẫn không ra", r"không ra mồ hôi", r"mồ hôi không ra", r"không có mồ hôi"]),
]
KN_C = [(t, nh, [re.compile(r"\b" + p + r"\b", re.I) for p in pats]) for t, nh, pats in KN]

def chuan_hoa(v):
    t = BO_DAU_VE.sub("", v.strip().lower()).strip()
    t2 = BO_NHAN_MANH.sub("", t); t2 = re.sub(r"\s+", " ", t2).strip(" ,.")
    n_tok = len(t2.split())
    # gom moi mau khop, uu tien mau CU THE nhat (nhieu tu nhat, roi dai nhat)
    khop = []
    for ten, nh, pats in KN_C:
        for p in pats:
            m = p.search(t2)
            if m:
                so_tu = len(m.group(0).split())
                khop.append((so_tu, len(m.group(0)), ten, nh, p.pattern))
    if khop:
        khop.sort(reverse=True)
        so_tu, _, ten, nh, pat = khop[0]
        # mau 1-2 tu chi duoc gan cho ve ngan (<= 3 tu) hoac khi ve == mau; ve dai chi nhan GOI Y
        # 22/09 05:50 (viec 1 sang 22/09 - ra 7.3k canh heuristic): mau MOT TU ('đau', 'sưng', 'lở', 'nóng', 'khát', 'hen', 'tê', 'vàng', 'mủ'...) tung gom
        # ve cu the vao khai niem chung ('sưng khớp' -> sưng đau, 'tiêu khát' -> khát nước, 'bí mồ hôi' -> đổ mồ hôi): 834 canh sai nghia. Nay mau mot tu chi
        # khop khi ve = tu ay, hoac tu ay + bo nghia trung tinh (quá / nhiều / lắm / cơn / hơi / lâu / nặng / dữ dội...); ve khac giu nguyen lam khai niem rieng.
        BO_NGHIA = {"quá", "nhiều", "lắm", "cơn", "hơi", "lâu", "nặng", "nhẹ", "dữ", "dội", "liên", "miên", "mãi", "luôn", "không", "bớt", "sinh", "phát", "hay", "thường", "rất", "ít", "dần", "dai", "dẳng", "từng", "lúc"}
        if so_tu == 1 and not (n_tok == 1 or all(w in BO_NGHIA or w == re.sub(r"^\\b|\\b$", "", pat) for w in t2.split())):
            return t2, "khac", f"giu_nguyen;goi_y:{ten}"
        if so_tu >= 3 or n_tok <= 3 or n_tok - so_tu <= 1:
            return ten, nh, f"dong_nghia:{pat}"
        return t2, "khac", f"giu_nguyen;goi_y:{ten}"
    # "đau <bộ phận>" tong quat
    m = re.match(r"^(đau|nhức|sưng|lở|tê|mỏi)\s+(\w+(?:\s\w+)?)$", t2)
    if m: return f"{m.group(1)} {m.group(2)}", "khac", "mau:dau_bo_phan"
    return t2, "khac", "giu_nguyen"

def hn_decisions():
    """26/09/2026: phan quyet ve chi dinh Hong Nghia (review_apply.py hn -> data/curated/hn_indication_decisions.csv): ve -> {loai, ten_chuan, khai_niem_id, quyet_boi}."""
    f = G / "data" / "curated" / "hn_indication_decisions.csv"
    return {r["ve"]: r for r in csv.DictReader(open(f, encoding="utf-8-sig"))} if f.exists() else {}

def cac_ve():
    """Moi ve trieu chung ma bo nap se sinh: tach tieu de moi muc trong JSON trang + cot trieu_chung cua patterns.csv.
    Doc lai tu nguon (khong tu do thi) de tu vung khong phu thuoc lan nap truoc."""
    import glob, json, sys
    sys.path.insert(0, str(G))
    from load_graph import tach_tieu_de
    dem = collections.Counter(); da = set()
    for f in sorted(glob.glob(str(G / "data" / "sources" / "books" / "ndth" / "trang" / "*.json"))):
        d = json.load(open(f, encoding="utf-8-sig"))
        for m in d.get("muc") or []:
            t = (m.get("tieu_de") or "").strip()
            key = (d.get("quyen"), d.get("benh"), m.get("so"), t)
            if not t or key in da: continue
            da.add(key)
            for tc in tach_tieu_de(t)["trieu_chung"]: dem[tc] += 1
    f = G / "data" / "sources" / "books" / "dtl" / "muc_vi.csv"   # 18/09 12:40: ve 'chu tri' cua muc tu Do Tat Loi (than sach)
    if f.exists():
        for r in csv.DictReader(open(f, encoding="utf-8-sig")):
            for tc in [v.strip(" .;") for v in re.split(r"[;]", r["chu_tri"]) if v.strip(" .;")]: dem[tc] += 1
    f = G / "data" / "curated" / "patterns.csv"
    if f.exists():
        for r in csv.DictReader(open(f, encoding="utf-8-sig")):
            for tc in [v.strip(" .;") for v in re.split(r"[,;]", r["trieu_chung"]) if v.strip(" .;")]: dem[tc] += 1
    # 21/09 21:05 (anh Van chon viec 1): ve chi dinh cua Hong Nghia / HNTY (cot chi_dinh) va cong dung / chi dinh cua tracuuduoclieu.vn - cung ham tach voi bo nap
    from load_graph import tach_chi_dinh, teaser_web
    hn_ok = {v for v, d in hn_decisions().items() if d["loai"] == "trieu_chung"}   # 26/09: ve HN da duyet (review_apply.py hn) vuot luat chi_da_biet
    for f, col, fn, chi_da_biet in ((G / "data/sources/books/hnty/formulas.csv", "chi_dinh", None, False), (G / "data/sources/web/tracuuduoclieu/cong_dung.csv", "cong_dung", teaser_web, False),
                                    (G / "data/sources/web/tracuuduoclieu/bai_thuoc.csv", "indication", None, False), (G / "data/sources/books/hnghia/formulas.csv", "chi_dinh", None, True)):
        if f.exists():   # Hong Nghia (van xuoi ke chung) chi dem ve DA CO tu nguon khac - nhu bo nap (chi_da_biet)
            for r in csv.DictReader(open(f, encoding="utf-8-sig")):
                for tc in tach_chi_dinh(fn(r[col]) if fn else r[col]):
                    if chi_da_biet and tc not in dem and tc not in hn_ok: continue
                    dem[tc] += 1
    return dem

NHOM_TIEN_LUONG = {"thai chết lưu": "phu_khoa", "thai chết lưu (đốt uống)": "phu_khoa", "thai chết không ra": "phu_khoa", "chết đuối": "toan_than"}   # 21/09 (Claude doc tay theo yeu cau anh Van): 4 dong khong phai trieu chung nhung co he co quan ro

if __name__ == "__main__":
    dem = cac_ve()
    from load_graph import va_cham, ma_nhom   # id giu dau khi bo dau bi trung ('mật xanh' / 'mặt xanh')
    vc_ve = va_cham(dem); vc_kn = va_cham(chuan_hoa(v)[0] for v in dem if phan_loai(v) == "trieu_chung")
    rows = []; kn = collections.defaultdict(lambda: {"so_bien_the": 0, "so_lan": 0, "bien_the": collections.Counter(), "nhom": ""})
    HN = hn_decisions(); hn_sau = []   # 26/09: ve HN da duyet xu ly SAU vong chinh (khai niem co san can ten chuan cua chinh no)
    for v, so in sorted(dem.items(), key=lambda x: (-x[1], x[0])):
        if v in HN and HN[v]["loai"] == "trieu_chung": hn_sau.append((v, so)); continue
        loai = phan_loai(v)
        if loai == "trieu_chung":
            ten, nh, cc = chuan_hoa(v); kid = ma_nhom("KTC", ten, vc_kn)
            k = kn[kid]; k["ten_chuan"] = ten; k["nhom"] = nh; k["so_bien_the"] += 1; k["so_lan"] += so; k["bien_the"][v] += so
        else:
            ten, nh, cc, kid = "", NHOM_TIEN_LUONG.get(v.strip().lower(), ""), "phan_loai:" + loai, ""   # 21/09: dong tien luong / manh vo van co nhom neu doc tay
        rows.append({"tc_id": ma_nhom("TC", v, vc_ve), "ten_goc": v, "so_lan": so, "loai": loai, "khai_niem_id": kid, "ten_chuan": ten, "nhom": nh, "can_cu": cc,
                     "can_kiem": 0 if cc == "giu_nguyen" and loai == "trieu_chung" else 1})
    for v, so in hn_sau:   # phan quyet nguoi -> can_kiem 0; de xuat may giu nguyen -> can_kiem 1
        d = HN[v]; ten = d["ten_chuan"] or v; kid = d["khai_niem_id"] or ma_nhom("KTC", ten, vc_kn)
        k = kn[kid]
        if not k.get("ten_chuan"): k["ten_chuan"] = ten; k["nhom"] = chuan_hoa(ten)[1]
        k["so_bien_the"] += 1; k["so_lan"] += so; k["bien_the"][v] += so
        rows.append({"tc_id": ma_nhom("TC", v, vc_ve), "ten_goc": v, "so_lan": so, "loai": "trieu_chung", "khai_niem_id": kid, "ten_chuan": k["ten_chuan"], "nhom": k["nhom"],
                     "can_cu": "hn_quyet:" + (d.get("quyet_boi") or "?"), "can_kiem": 1 if d.get("quyet_boi") in ("", "actor:assistant") else 0})
    print(f"ve Hong Nghia theo phan quyet (review_apply.py hn): {len(hn_sau)}")
    # 21/09/2026 (anh Van: "duyet gium minh luon"): nhom cho khai niem chua co nhom tu data/curated/symptom_group_review.csv (symptom_group_assign.py,
    # quy tac tu khoa do Claude soan; quyet_boi = actor:tav) - bang KN o tren van thang; bien the ke thua nhom cua khai niem
    _rv = G / "data/curated/symptom_group_review.csv"
    if _rv.exists():
        _rows_rv = list(csv.DictReader(_rv.open(encoding="utf-8-sig")))
        nh_rv = {r["khai_niem_id"]: r["nhom"] for r in _rows_rv if r["nhom"] and (r["nhom"] != "khac" or r.get("can_cu", "").startswith("doc_tay"))}   # 22/09: 'khac' doc tay = nhom that
        khac_tay = {r["khai_niem_id"] for r in _rows_rv if r["nhom"] == "khac" and r.get("can_cu", "").startswith("doc_tay")}
        n_rv = 0
        for kid, k in kn.items():
            if k["nhom"] in ("", "khac") and kid in nh_rv: k["nhom"] = nh_rv[kid]; n_rv += 1
        # 21/09 20:20 (duyet tai cho / Duyet tu vung tren app): Revision accepted table_name = symptom_group_review, field = nhom -> ghi de MOI gia tri (ke ca nhom da co), dong moi nhat thang
        _app = G / "data/app/export/app_Revision.csv"; n_app = 0
        if _app.exists():
            nh_app = {}
            for r in sorted(csv.DictReader(_app.open(encoding="utf-8-sig")), key=lambda r: r.get("proposed_at") or ""):
                if r.get("table_name") == "symptom_group_review" and r.get("field") == "nhom" and (r.get("curation_status") or "accepted") == "accepted" and r.get("new_value"): nh_app[r["row_id"]] = r["new_value"]
            for kid, nh in nh_app.items():
                if kid in kn and kn[kid]["nhom"] != nh: kn[kid]["nhom"] = nh; n_app += 1
        for r in rows:
            if r["khai_niem_id"] and (r["nhom"] in ("", "khac") or r["khai_niem_id"] in (nh_app if _app.exists() else {})): r["nhom"] = kn[r["khai_niem_id"]]["nhom"]
        print(f"nhom tu symptom_group_review.csv: {n_rv} khai niem; tu app (Revision accepted): {n_app}")
    # 21/09 21:20: 'khac' do may gan mac dinh (khong quy tac nao khop) = CHUA XEP -> de trong (anh Van 21/09: 'khac' la nhom that ngoai 11 he, 'trong' la chua xep)
    n_trong = 0
    _kt = khac_tay if _rv.exists() else set()
    for kid, k in kn.items():
        if k["nhom"] == "khac" and kid not in _kt: k["nhom"] = ""; n_trong += 1
    for r in rows:
        if r["nhom"] == "khac" and r["khai_niem_id"] not in _kt: r["nhom"] = ""
    print(f"khai niem may khong xep duoc -> nhom trong (chua xep): {n_trong}")
    with (V / "symptom_variants.csv").open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()), lineterminator="\n"); w.writeheader(); w.writerows(rows)
    with (V / "symptom_concepts.csv").open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f, lineterminator="\n"); w.writerow(["khai_niem_id", "ten_chuan", "nhom", "so_bien_the", "so_lan", "bien_the_top"])
        for kid, k in sorted(kn.items(), key=lambda x: -x[1]["so_lan"]):
            w.writerow([kid, k["ten_chuan"], k["nhom"], k["so_bien_the"], k["so_lan"], " | ".join(f"{b} ({c})" for b, c in k["bien_the"].most_common(5))])
    lo = collections.Counter(r["loai"] for r in rows); cc = collections.Counter(r["can_cu"].split(":")[0] for r in rows)
    print("ve:", len(rows), dict(lo)); print("can_cu:", dict(cc)); print("khai niem:", len(kn), "| nhom:", dict(collections.Counter(k["nhom"] for k in kn.values())))
    print("top:", [(k["ten_chuan"], k["so_bien_the"], k["so_lan"]) for _, k in sorted(kn.items(), key=lambda x: -x[1]["so_lan"])[:25]])
