"""P25: dinh dang BAN GHI MOT TRANG, va bo nap tu ban ghi ra nut voi canh.

Vi sao mot tep cho mot trang, chu khong mot script om het nhu `sinh_may_trich.py`.

Bo may trich hien nay giu ca muoi chuong trong MOT tep Python. Cach ay chay duoc
voi 10 chuong; voi 308 trang thi khong. Ba ly do:

  1. KHONG NOI LAI DUOC.  308 trang la nhieu phien lam viec. Phai biet trang nao
     da doc, trang nao chua, ma khong phai do bang mat.
  2. KHONG KIEM DUOC TUNG TRANG.  Sai o trang 212 thi phai tim ra trang 212, chu
     khong phai doc lai ca tep.
  3. XUAT XU PHAI THEO CAU TRUC.  Bo trich nhan vao MOT trang mot. Moi khang dinh
     no sinh ra deu thuoc dung trang ay. `trang` khong phai truong gan them ve
     sau, no la DINH DANH CUA DAU VAO. Do la luan diem cua P25, va cach to chuc
     nay lam no thanh su that ky thuat chu khong phai loi hua.

Mot rang buoc quan trong: moi ban ghi phai chep lai `trang_in_doc_duoc`, tuc so
trang DOC TREN ANH, chu khong lay tu `ndth_printed_page.py`. Hai con so nay phai khop.
Lech la loi, va la loi bat duoc ngay tai trang do. Do la cach re nhat de chan cai
bay da phat hien o buoc 0: do lech trang khong phai hang so, va 268 trong 308
trang hien moi chi la NOI SUY.

Ban ghi la JSON, mot tep mot trang, o `data/sources/books/ndth/trang/NNN.json`:

    {
      "trang_pdf": 155,
      "trang_in_doc_duoc": 160,
      "quyen": "V",
      "benh": "Tiêu khát",
      "tiep_muc_truoc": false,
      "muc": [
        {"so": 1,
         "tieu_de": "Kinh trị khát của bệnh bách hợp (ốm lửng, ốm giả cách)",
         "tiep_trang_sau": false,
         "phuong": [{"vi": ["Thiên hoa phấn", "Mẫu lệ sao"], "duong_dung": "uong"}]}
      ],
      "ghi_chu": ""
    }

Chay:
    python ndth_page_record.py kiem            # kiem moi ban ghi da co
    python ndth_page_record.py nap <benh>      # nap thanh nodes/edges cho mot benh
    python ndth_page_record.py tinh_trang      # trang nao da doc, trang nao chua
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

# Console Windows mac dinh cp1252, khong in noi dau tieng Viet. Ep UTF-8 de
# `tinh_trang` khong vo khi liet ke ten benh.
for _luong in (sys.stdout, sys.stderr):
    try:
        _luong.reconfigure(encoding="utf-8-sig")
    except (AttributeError, ValueError):
        pass

GOC = Path(__file__).parent
TRANG = GOC / "data" / "sources" / "books" / "ndth" / "trang"

sys.path.insert(0, str(GOC))
from ndth_printed_page import NDTH_BAI_THUOC, ChuaDoTrang, trang_in  # noqa: E402

# HAI NGOI CUA HANH DONG (them 12/09/2026, design_log.md muc 6.1). `duong_dung`
# la "lam gi / bang gi"; hai khoa nay la "AI LAM" va "LEN AI". Vang = mac dinh
# (thay thuoc, benh nhan) - bo nap ghi mac dinh ay TUONG MINH len canh kem co
# `ngoi_ghi = 0`, de mot mac dinh khong nuot mot su vang mat. Nhieu gia tri noi
# bang ';' (in 334: 'trau, ngua cung chua duoc' -> "benh_nhan;suc_vat").
NGUOI_LAM_HOP_LE = {
    "thay_thuoc",   # nguoi chua (mac dinh)
    "benh_nhan",    # benh nhan tu lam (hit, nhai, tu buoc)
    "nguoi_khac",   # mot nguoi thu ba (ngam ong truc hut, phun nuoc mieng, dap len)
    "nhieu_nguoi",  # 'mot nguoi ... mot nguoi ...', 'hai nguoi', 'thay nguoi khac'
}
NGUOI_NHAN_HOP_LE = {
    "benh_nhan",    # (mac dinh)
    "me",           # me nhan thuoc (uong / boi vu) de con huong
    "nguoi_khac",   # thuoc vao nguoi khac truoc (xoa tay nguoi khac roi xat cho tre)
    "suc_vat",      # trau, ngua, ga, heo, de, ca
    "moi_truong",   # buong, nha, chuong, ao, giuong chieu
}

DUONG_DUNG_HOP_LE = {
    "uong", "ngam", "dap", "bo", "xoa", "chuom", "thoi", "nhet", "nho", "xong", "rua",
    # Bon gia tri them 11/09/2026 (luot 16) sau khi moi gia tri da co >= 6 cho
    # lam chung ma van bi ghi tam vao gia tri gan nhat (rac->bo, dan->dap,
    # tam->rua, phun->ngoai_tu_vung). Ky luat hai cho la NGUONG DUOI; de qua
    # 30 cho (rac) moi them la tri hoan, khong phai than trong.
    "rac",   # RAC bot kho len vet thuong - KHAC `bo` (thuoc uot/deo len da).
             # 31 phuong dung 'rac' bi ghi `bo`; di tru bang mau 'rac' va KHONG
             # co 'boi/xuc/phet/xoa' trong nguyen van.
    "dan",   # DAN mieng thuoc (cao, banh, lat) len da va giu - KHAC `dap` (dap
             # khoi thuoc, khong nhat thiet dinh). 21 phuong.
    "tam",   # TAM ca nguoi trong nuoc thuoc - KHAC `rua` (rua mot cho). 14
             # phuong. (Trung ten voi dong_tac `tam` = tam uop; hai tap khac.)
    "phun",  # PHUN suong thuoc len nguoi/giuong chieu, thuong bang mieng nguoi
             # cham soc - 6 phuong, 5 trong chuong Dau (in 305-307): gia tri
             # do MOT chuong ep ra.
    # "cuu": vat lieu duoc DOT tren nguoi benh (ngai cuu, hoac ngai cuu dot cach
    # mot lop toi / muoi). KHAC "dap": "dap" de vat lieu len da cho ngam qua da,
    # "cuu" dua NHIET vao huyet va vat lieu chay het. Them 10/09/2026 sau HAI cho
    # lam chung: in 143 muc 11 ("Cuu cach toi den lanh moi thoi") va in 147 muc 10
    # ("do Muoi vao giua lo ron day nua tac, lay ngai cuu dat len tren lop muoi ma
    # dot"). Cung ky luat doi hai cho da dung cho `thai`, `ep`, `mai`, `de_tan`,
    # `toi` - va khong ap cho `cam_ky`, xem cho khai bao truong ay.
    "cuu",
}

# Trong khoang PDF 45..357 khong phai trang nao cung la trang bai thuoc: co trang
# HINH VE (trang in 81, chin hinh cay co chu thich), co the co trang trong hoac
# trang bia quyen. Neu khong khai loai, mot trang hinh ve se hoac bi bo qua (roi
# `tinh_trang` bao "chua doc" mai mai) hoac bi ep mang mot `benh` bia ra. Khai ro
# thi mau so 313 van dung ma khong phai noi doi.
LOAI_TRANG_HOP_LE = {"bai_thuoc", "hinh_ve", "trong", "bia_quyen", "muc_luc"}

# LOP BAO CHE, them 09/09/2026. Xem tai lieu thiet ke lop bao che.
#
# Loi dan bao che trong sach THAT SU la mo ta quy trinh: co thu tu, co song hanh,
# co lua chon, va co buoc BO vat lieu di. Cho toi hom nay duong ong lai luoc bo
# chung khi ghi ten vi, tuc vut mat dung cai lop ma mot bai khai mo quy trinh
# can. Khoa nay la cho chua chung.
#
# Tu vung 17 dong tac, chot tu trang in 84-85 (chuong Dam am, trang giau bao che
# nhat trong 46 trang da doc). Moi cum deu chep nguyen van tu sach, khong bia.
DONG_TAC_HOP_LE = {
    "bo_phan",    # bo vo, bo ruot, bo cui trang, bo dau chan
    "tay",        # tay nuoc soi 7 lan
    "ngam",       # ngam nuoc vo gao, u ngam cho tan ra nuoc
    "tam",        # tam dau, tam mat, boi mo, che voi nuoc gung
    "sao",        # sao, sao kho, sao thom, sao qua
    "nuong",
    "dot",        # dot ton tinh
    "nau",        # nau, ninh cho nhu, sac
    "thai",       # xat nho, thai nho, cat nho - KHAC `tan`: cat thanh mieng chu
                  # khong nghien thanh bot. Trang in 94 ep ra ("Tung tiet xat nho").
    "tan",        # tan nho, nghien nho, gia nho, gia nat
    "mai",        # mai vao nuoc dai tre em / nuoc nong - KHAC `tan`: `tan` sinh
                  # BOT KHO roi moi hoa vao dich, `mai` mai thang vat lieu vao
                  # dich va ra lien lieu uong, khong qua chang bot. Them
                  # 09/09/2026 sau HAI cho lam chung: trang in 98 muc 5 ("lay
                  # nuoc dai tre em mai vao nua hat ma uong") va trang in 99 muc
                  # 17 ("mai vao nuoc nong ma uong"). Doi den hai cho moi them,
                  # cung ky luat da dung cho `thai` va `ep`.
    "ep",         # vat lay nuoc cot, ep lay nuoc - KHAC `loc`: `loc` bo ba khoi
                  # dich da co, `ep` sinh ra dich tu vat lieu. Trang in 94 ep ra.
    "ray",        # ray lay bot lan dau, gia lay lop bot dau
    "phoi",       # phoi kho, phoi suong
    "u_len_men",  # de vao sot tre, day la cay duong u kin, doi moc meo vang
    "hoa",        # hoa voi nuoc cot gung, khuay ho
    "tao_hinh",   # lam thanh banh, lam vien, co thanh cao
    "loc",        # loc bo ba
    "tach",       # nua sao nua de song
    "them",       # them bot huong phu
    "toi",        # nhung kim loai / khoang vat DANG NONG DO vao chat long, de
                  # truyen tinh sang chat long ay. KHAC `ngam` (de vat lieu nguoi
                  # trong dich cho tham) va KHAC `tam` (thoa uot be mat): o day
                  # cai duoc GIU LAI thuong la CHAT LONG chu khong phai vat lieu.
                  # Them 09/09 sau hai cho lam chung: trang in 108 muc 3 ("Luoi
                  # bua sat dot do, lay ruou ba bat ma TOI 3 lan, dung ruou ay
                  # uong") va trang in 114 muc 2 ("Dai gia thach nung do, TOI voi
                  # giam, lai nung lai toi may lan").
    "deo",        # MANG THUOC TREN NGUOI mot thoi gian truoc khi dung no. Khong
                  # phai bao che (khong lam gi vat lieu) va khong phai duong dung
                  # (thuoc chua vao nguoi o buoc ay). Them 10/09/2026 sau HAI cho
                  # lam chung, va hai cho ay gan nhu la MOT bai thuoc ke hai lan
                  # o hai chuong khac nhau:
                  #   in 238 muc 5 (chuong VI, Duong thai)
                  #     "Dat o cong cho 1 hon, co thai duoc 8 thang thi dung vao
                  #      TUI NHO MA DEO, den luc sap de lay ra tan nho, moi lan
                  #      uong 1 dong, thang voi ruou"
                  #   in 246 muc 1 (chuong VIII, Thai tien)
                  #     "Dao lay mot cuc DAT O GIUA CUA CHO do 3 dong ma THUONG
                  #      DEO BEN MINH, den luc sap de, lay mot dong nghien nho
                  #      hoa voi ruou ma uong"
                  # Ban ghi in 238 da khai ro rang day la cho THU NHAT va vi vay
                  # KHONG them gia tri; cho thu hai den o luot ke tiep. Ky luat
                  # hai cho lam chung, y nhu da dung cho `thai`, `ep`, `mai`,
                  # `toi`, `de_tan` va `cuu`.
    "de_tan",     # de ngoai khong khi cho tu tan ra (voi song hut am ma ra bot)
                  # KHAC `phoi`: `phoi` lam MAT nuoc, `de_tan` la HUT nuoc tu
                  # khong khi - nguoc chieu han nhau, va ket qua khac han (kho
                  # so voi ra bot). Them 09/09 sau HAI cho lam chung tren cung
                  # trang in 109: muc 6 "gia voi da 1 dong DE NGOAI GIO cho no
                  # TU TAN, lay bot ay" va muc 9 "Voi da DE RA GIO CHO TAN nua
                  # thang". Cho thu hai con lam ro cho thu nhat: 'da' o muc 6
                  # gan nhu chac cung la voi.
    "hap",        # HAP: lam chin bang hoi nuoc, KHAC `nau` (vat lieu nam trong
                  # nuoc) - thuong 'hap tren noi com', 'hap cach thuy'. Them
                  # 11/09/2026 sau BON cho, tat ca truoc do phai ghi `nau` voi
                  # chu 'hap' trong `chi_tiet`: in 94 muc 3 ("hap tren com cho
                  # chin"), in 275 muc 2 ("trung ga xoi lo nhet vien thuoc, dem
                  # HAP tren noi com"), in 276 muc 3 ("cho vao trung ga, HAP
                  # chin tren noi com"), in 284 muc 3 ("Mut hong HAP tren noi
                  # com cho chin"). Bon cho ay da duoc doi sang `hap` cung luc.
                  # Luot 15 (11/09) doi them 10 buoc 'nau cach thuy / chung cach
                  # thuy' (in 134, 137, 151 x2, 152, 169 x2, 214, 273, 280) sang
                  # `hap` - cach thuy la hap. Tong 15 cho.
    "goi",        # GOI / BOC vat lieu trong mot lop (lua, vai, la) - lop boc
                  # thuong KHONG vao nguoi (lua boc ba dau nhet mui) hoac chi de
                  # nuong (la bac ha goi bo cap). Them 11/09/2026 sau BON cho
                  # trong bon trang lien tiep: in 283 Suyen muc 1 ("lay LUA BOC
                  # lai, nhet vao lo mui"), in 285 Truong bung muc 1 ("Toi ...
                  # lay LUA GOI lai nhet vao lo dit"), in 285 muc 2 ("Bot gao,
                  # muoi ... lay VAI BOC lai ... chuom"), in 286 Thai kinh ("Bo
                  # cap ... lay LA BAC HA GOI lai nuong kho"). Ba cho dau ghi
                  # nhan thieu, cho thu tu moi them - cung ky luat hai cho.
}


# VAI TRO cua mot lan nhac vi thuoc, chot 09/09/2026.
#
# Truong `vi` xua nay la mot danh sach ten phang, va no TRON BA VAI khac nhau.
# Ba loai chung cu doc lap dan toi cho nay:
#
#   1. Bo xuat PNML buoc phai phan vai moi dung duoc luoi: buoc "deu tan nho"
#      voi doi_tuong "*" quet ca nuoc cot gung vao may tan, va o phuong "bo oc
#      lay nuoc nhot" thi thang dan Hoac huong lam hong luat bo_di. Do tren 32
#      phuong dau: 36 vi hop thanh, 42 vi khong buoc bao che nao dung den.
#   2. Trang in 96 muc 3: GUNG xuat hien HAI LAN voi HAI VAI trong cung mot
#      phuong - "nau gung sao vang" (tac nhan che) roi "7 lat gung" (vi cho vao
#      thang sac). Vai tro vi vay khong phai thuoc tinh cua TEN ma cua LAN NHAC.
#   3. Trang in 96 muc 2: CA DIEC luoc chin gia nhuyen "lam vien" - chat ket
#      dinh, khong phai vi chua benh.
#
# CACH LAM: KHONG gan tay 1.474 lan nhac. SUY RA tu lop bao che, roi chi ghi tay
# cho nao suy sai - dung ky luat da dung cho `nhan_goc` (suy tu tieu de muc roi
# doi chieu voi gia tri da luu).
# KHOA duoc phep xuat hien trong mot BUOC bao che. Danh sach nay khong phai de
# trang tri: xem phep kiem "khoa la" o `kiem_ban_ghi`, va xem loi comment trong
# `suy_vai_tro` ve chuyen `voi` / `tac_nhan`.
#
# `voi` va `tac_nhan` la HAI TEN CUA MOT Y va deu duoc giu, vi doi ten mot trong
# hai bay gio se phai sua 95 tep ban ghi - moi tep la mot phep doc mot trang in,
# va sua hang loat bang may tren cai lop ay la dung cach de sinh ra mot loi im
# lang moi. Giu ca hai, VA doc ca hai, la lua chon dat duoc kiem.
KHOA_BUOC_HOP_LE = {
    "tt", "dong_tac", "doi_tuong", "voi", "tac_nhan", "chon", "chi_tiet",
    # Bon khoa duoi day da nam trong du lieu tu truoc va toi da QUEN chung khi
    # ghi luot in 191..202: trong ghi chu cua may trang toi viet rang luoc do
    # "khong dien dat duoc" mot vong lap che bien, mot vat chua, mot dieu kien
    # dung, hay mot vi bi bo di - trong khi ca bon deu co khoa san. Xem ban ghi
    # in 198 muc 8 de biet vi sao cac cho lech ay duoc giu lai chu khong xoa.
    "lap",                 # so lan lap lai mot buoc / mot chu trinh
    "vat_chua",            # do dung chua trong khi che (mieng ngoi, noi, bong bong)
    "dieu_kien_ket_thuc",  # dieu kien de dung buoc, thay cho mot con so
    "bo_di",               # vat lieu bi loai ra khoi buoc, khong vao thuoc
}

VAI_TRO_VI_HOP_LE = {
    "hop_thanh",   # vi hop thanh bai thuoc
    "tac_nhan",    # dung de che mot vi khac (tam, sao voi, ngam trong)
    "ket_dinh",    # chat ket dinh de lam vien (mat, ho bot nep, banh chung, ca diec)
    "thang",       # nuoc chieu thuoc, khong tham gia bao che
    "chua_xet",    # chua co lop bao che nen chua suy duoc
    # Bon vai QUAN / THAN / TA / SU (16/09/2026, v10): Hoat Nhan Toat Yeu ghi ro "(deu lam quan)... (lam than)... (deu lam ta)... (lam su)"
    # o 20 phuong (chu yeu thu y). Chi ghi khi SACH ghi (vai_tro_ghi = 1); NDTH khong ghi nen khong suy.
    "quan", "than", "ta", "su",
    # Hai vai them 12/09/2026 (design_log.md muc 6.2), sau khi doc het sach:
    # bon vai tren deu la vai cua thu DI VAO thuoc (hoac chieu no). Sach con
    # ke hai thu KHONG di vao thuoc ma van duoc liet ke nhu mot vi:
    "do_dung",     # boc, dung, bit, buoc, dan len - roi bo (giay boc nuong, la
                   # chuoi bit noi, tui lua, khan vai chuom, ong tre, bong bong heo
                   # lam dung cu). Truoc 12/09 phep suy tra ve `thang` cho tat ca
                   # - tuc do thi noi nguoi benh UONG KEM TO GIAY.
    "nhien_lieu",  # dot de lay nhiet / khoi, khong vao thuoc (trau, cui, rom,
                   # than do, dau me tham moi). Tro cua rom DUOC DUNG thi la
                   # hop_thanh, khong phai nhien lieu.
}


# CAM KY, them 09/09/2026 sau khi co BA cho lam chung tren bon trang lien nhau.
#
# Sach doi khi CAM mot dieu gi do quanh mot bai thuoc. Ba cho da gap:
#
#   trang in 99  muc 15  "Thach xuong bo, tam nuoc vo gao, KY SAT"
#   trang in 100 muc 1   "... dung Tran bi sac nuoc lam thang ma uong. KY THAI"
#   trang in 101 muc 1   "Tang bach bi (KY SAT) dong"
#
# Vi sao phai co truong rieng, chu khong nhet vao `ghi_chu`. Loi cam thu hai la
# mot CHONG CHI DINH: bai ay cam cho nguoi co thai. Mot do thi khong mang no se
# de nghi dung bai thuoc ay cho dung nguoi ma sach da noi ro la khong duoc. Do
# khong phai mat mot chi tiet trang tri, do la mot mac dinh nuot mat mot loi
# cam - va hau qua roi vao nguoi benh chu khong vao so lieu.
#
# KY LUAT "DOI CHO THU HAI" KHONG AP CHO TRUONG NAY, va can noi ro mot lan de
# khoi phai can nhac lai moi trang. Voi tu vung DONG TAC, doi cho lam chung thu
# hai la dung: them mot dong tac chi vi mot cho se lam vun mo hinh quy trinh, ma
# cai gia phai tra khi cho doi chi la mot dong `chi_tiet` giu nguyen van.
#
# Voi `cam_ky` thi nguoc han. Day la truong AN TOAN, va no duoc doc nhu mot danh
# sach DAY DU. Neu mot phuong co hai loi cam ma ta chi ghi mot (vi loai kia chua
# du hai cho), thi `cam_ky` khong con rong de ai do nghi ngo - no co mot muc va
# TRONG NHU DA DAY DU. Du lieu thieu ma nhin nhu du la te hon du lieu trong.
#
# Nen: moi loai cam ky sach neu ra deu duoc mot gia tri, ngay tu cho dau tien.
#
# Vi sao KHONG gan vao `buoc`. Hai cho "ky sat" gan o hai cap khac nhau: cho
# thu nhat gan vao mot buoc tam co that, cho thu hai gan vao mot vi KHONG co
# buoc bao che nao (Tang bach bi di thang vao am sac). Mot truong tren `buoc`
# khong giu duoc cho thu hai. Nen `cam_ky` nam o cap PHUONG va tro xuong bang
# `vi` khi loi cam chi ap cho mot vi.
CAM_KY_HOP_LE = {
    "dung_cu",     # cam dung mot loai DUNG CU de che (ky sat)
    "vat_lieu",    # cam dung mot VAT LIEU khi che
                   #   trang in 102: "Tiet lon (huyet heo) KHONG DUNG DEN MUOI
                   #   VA NUOC LANH, phoi kho tan bot..."
                   # Them ngay 09/09 voi chi MOT cho lam chung, khac ky luat
                   # thong thuong (doi cho thu hai). Ly do: truong `cam_ky` DA
                   # ton tai. Bo mot loi cam co that ra ngoai cai truong sinh ra
                   # de giu loi cam thi te hon la them mot gia tri - vi khi ay
                   # ai doc `cam_ky` cua phuong nay se thay RONG, tuc doc duoc
                   # "khong cam gi". Mot truong an toan de trong dung nghia la
                   # noi doi; con them mot gia tri thi cung lam la thua.
    "nguoi_dung",  # cam dung cho mot hang NGUOI (ky thai, nguoi gia yeu cho dung)
    "phep_tri",    # 30/09/2026 (actor:tav): cam mot PHEP CHUA (Hong Nghia "(cam han)" = khong phat han, "(cam bo...)" = khong dung thuoc bo), khong phai cam mot hang nguoi
    "dong_tac",    # cam mot DONG TAC CHE, khong phai mot vat va cung khong phai
                   # mot dung cu
                   #   trang in 108 muc 1: "lay Chi xac phoi kho, (CHO SAO)"
                   # Neu bo qua thi mot nguoi doc `bao_che` se thay buoc `phoi`
                   # roi tu hoi co nen sao them khong - ma sach da tra loi la
                   # KHONG. Cho trong o day khong trung lap voi `buoc`: `buoc` ke
                   # nhung gi PHAI lam, `cam_ky` ke nhung gi KHONG duoc lam, va
                   # hai cai ay khong suy ra nhau duoc.
    "hanh_vi",     # kieng mot HANH VI, khong phai mot vat
                   #   trang in 105: "nhat thiet kieng tuc gian"
    "an_uong",     # KIENG trong thoi gian dung thuoc - cam voi nguoi benh, khong
                   # cam voi nguoi che. Hai cho lam chung tren cung trang in 103:
                   #   muc 12  "Kieng an do song lanh"
                   #   muc 13  "Kieng uong ruou"
                   # Khac `nguoi_dung` o cho quan trong: `nguoi_dung` noi AI
                   # KHONG DUOC UONG bai nay (ky thai), con `an_uong` noi nguoi
                   # dang uong bai nay KHONG DUOC AN gi. Mot cai loai tru benh
                   # nhan, mot cai kem theo phac do. Gop lam mot thi cho nao suy
                   # dien chi dinh se hieu "kieng ruou" thanh "nguoi uong ruou
                   # khong duoc dung bai nay", nguoc han y sach.
}


# LOP THU THUAT, them 12/09/2026 (design_log.md muc 6.3) sau khi doc het sach.
#
# 25 dong tac cua lop bao che deu tac len VAT LIEU. Sach con ke nhung buoc tac
# len chinh NGUOI BENH, khong qua mot vi thuoc nao: nan xuong (in 344-345), cay
# rang khi cam khau (8 bai), can got chan (357-358), ong tre thoi hoi vao tai
# (356-357), long ngong ngoay hong cho non (128, 154, 283), cuu ngai tren ron
# hay huyet (17 bai), chich kim cho ra mau, dat nam ngua sau khi uong (8 bai).
# Truoc hom nay chung bi nem vao `ghi_chu` van xuoi, hoac te hon: bi ghi thanh
# mot `duong_dung` cua mot vi khong lien quan (Nuoc mieng: `phun`) - tuc lop
# dieu tri mat han "ai lam gi len benh nhan".
#
# Khoa `thu_thuat` cap PHUONG, song song voi `bao_che`: danh sach buoc {tt,
# dong_tac, chi_tiet (NGUYEN VAN doan ay, bat buoc), vi_tri (cho tren co the,
# tuy chon), so_moi (voi `cuu`), nguoi_lam (tu vung NGUOI_LAM_HOP_LE, tuy chon
# - mac dinh thay thuoc), dieu_kien ("neu cam khau", tuy chon)}.
#
# `cuu` co mat o ca hai lop: `duong_dung: cuu` noi vi ngai DEN nguoi benh bang
# cach dot; buoc `cuu` cua lop thu thuat noi O DAU va BAO NHIEU MOI - hai cau
# hoi khac nhau, khong trung. Xoa/xat MOT VI THUOC len da van la duong dung
# `xoa`, khong phai thu thuat; `xoa` o day la tay khong (xat long nguc, an day
# ruot lon len).
DONG_TAC_THU_THUAT_HOP_LE = {
    "nan",       # nan sua xuong / khop ve cho cu
    "cay",       # cay rang, cay mieng (thuong voi dieu kien "neu cam khau")
    "can",       # can (got chan, ngon chan cai; benh nhan tu can mun com)
    "thoi_hoi",  # thoi HOI (khong phai thuoc) bang ong vao tai / mui / hau mon / lo dai
    "hut",       # hut bang ong (nguoi khac ngam ma hut)
    "ngoay",     # ngoay hong / mui bang long chim, loi hanh - gay non, gay chay mau
    "xoa",       # tay khong: xat nguc, vuot co, an - day (loi dom), xoa mi mat
    "keo",       # keo toc dinh dau, co duoi tay chan
    "ep",        # ep nuoc ra: dap hai vai, cong lung sat lung di lom khom
    "bit",       # bit mieng mui, bit hau mon "cho cho tiet khi"
    "tu_the",    # dat / giu tu the: nam ngua, dau doc, thong dau, do ngoi day
    "coi",       # coi day that co, coi ao that lung ("khong nen voi cat")
    "cuu",       # cuu ngai tren mot cho cua co the (vi_tri, so_moi)
    "chich",     # chich / le kim cho ra mau
    "rut",       # rut di vat (mui ten)
    "goi",       # goi ten ho to len, goi tinh day
    "lay",       # lay dong nguoi benh
    "buoc",      # buoc chat chi / ngon (garo, co dinh)
    "ho",        # ho vet thuong tren ngon den (khong thuoc)
}


# LIEU DUNG GHI TAY, them 12/09/2026 (docs muc 7.12). Lieu / so lan / thoi diem /
# thoi gian binh thuong do `parse_dose.py` tach bang mau tu `nguyen_van`
# (may_sinh, xem docstring cua script). Khoa `lieu` o phuong CHI dung khi lieu
# la mot QUY TAC ma may khong doc thanh so duoc: theo tuoi (in 305: 1 vien + 3
# vien moi tuoi), theo chung (in 300: bo hung ca con / nua tren / nua duoi tuy
# duong nao bi), theo suc. Moi dong: {loai (LIEU_LOAI), gia_tri = NGUYEN VAN,
# bien (tuoi / chung / suc / can_nang...), quy_tac (dien dat lai bang loi), ghi_chu}.
LIEU_LOAI_HOP_LE = {"lieu_lan", "so_lan", "chia_lan", "thoi_diem", "thoi_gian", "quy_tac"}
LIEU_BIEN_HOP_LE = {"tuoi", "chung", "suc", "nang_nhe", "gioi_tinh", "khac"}


# BON THUOC TINH CUA MOT LOI CAM, them 12/09/2026 (design_log.md muc 7.5).
#
# `loai` noi loi cam thuoc LOP nao; no khong noi AI phai giu, GIU BAO LAU, va VI
# SAO. Ba cai ay sach co noi o mot so cho, va chung khong suy duoc tu `loai`:
#   in 162 muc 5   "dao luc mo sang dung cho dan ba, ga, cho thay" - hanh_vi,
#                  nhung nguoi phai giu la NGUOI DAO THUOC, khong phai benh nhan
#   in 358 muc 12  "Cho thap lua soi" - hanh_vi, nguoi giu la NGUOI CUU
#   in 352 muc 3   "trong 100 ngay kieng an do chua, man" / "trong mot nam cho
#                  an ca tanh" / "suot doi cho an thit cho" - ba THOI HAN khac
#                  nhau trong mot bai
#   in 320 muc 26  "khong nen dung 2, 3 cai, VI NO SE PHA RA 2, 3 MIENG" - co che
#
# `chu_the` (ai phai giu) co MAC DINH theo `loai` o bo nap (an_uong, hanh_vi ->
# benh_nhan; dung_cu, vat_lieu, dong_tac -> nguoi_che; nguoi_dung -> thay_thuoc)
# va bo nap ghi `chu_the_ghi` = 0/1 de phan biet mac dinh voi sach noi - cung
# ky luat voi `nguoi_lam`/`nguoi_nhan`. `thoi_han` va `co_che` KHONG co mac
# dinh: khong ghi thi bo nap dien token `khong_ghi`, vi "khong ghi thoi han"
# khac "suot doi" va khong duoc de trong.
# DIEU KIEN cua loi cam (12/09/2026, docs muc 7.9): GIAI DOAN / THE TRANG cua
# nguoi benh ma loi cam ap vao. Ban thao P25 muc 7.5 chi ra rang "ky thai" khong
# phai thuoc tinh cua vi thuoc ma la QUAN HE giua vi, giai doan cua benh nhan
# va cho trong sach: cung mot vi bi cam khi co thai, duoc dung de day thai chet
# ra, va duoc dung sau khi de. Khong co cot nay thi phep kiem "vi X ky thai ma
# bai Y dung X" keu o ca ba truong hop - tuc bi tat di.
# Gia tri la TOKEN (de may so duoc); chu sach noi ghi o `dieu_kien_nv`. Khong
# ghi -> bo nap dien `khong_ghi`, khong doan.
DIEU_KIEN_HOP_LE = {
    "co_thai",        # dang co thai (ky thai)
    "hau_san",        # sau khi de
    "tre_em",         # tre nho
    "nguoi_gia",      # gia yeu
    "benh_lau_ngay",  # benh lau ngay, suy nhuoc
    "khac",           # the trang khac, ghi nguyen van o dieu_kien_nv (da day hu han...)
    # Hai token MAC DINH do bo nap dien (dieu_kien_ghi = 0) cho loi cam cap bai
    # khong noi dieu kien - viet ra thay vi de 'khong_ghi', vi loi cam an uong
    # / hanh vi cua mot bai ap trong luc DANG DUNG bai ay, loi cam dung cu /
    # vat lieu / dong tac ap luc CHE bai ay - do la nghia cua chinh loai:
    "dang_dung_thuoc",
    "khi_che",
}

# CAM KY CAP MUC (12/09/2026): mot muc CO THE la mot danh sach cam ap cho ca
# chuong / ca sach, khong gan voi bai nao - chuong Duong thai (in 237-238) co
# hai muc nhu the: 'Do an nen kieng cu' (15 mon, moi mon mot he qua) va 'Vi
# thuoc ky thai' (58 ten, ket bang dau ba cham). Truoc hom nay chung chi nam
# trong `ghi_chu` cua mot muc `khong_co_phuong` - tuc do thi tra loi "khong"
# cho cau "Ban mieu co ky thai khong". Khoa `cam_ky_muc` (danh sach, cung
# hinh dang voi `cam_ky` cua phuong, them `ten_vi` thay cho `vi`) va
# `danh_sach_mo: true` khi sach tu khai chua ke het.
CHU_THE_HOP_LE = {
    "benh_nhan",   # nguoi dang dung thuoc
    "nguoi_che",   # nguoi bao che / dao thuoc
    "thay_thuoc",  # nguoi ke don, nguoi ap thuoc len benh nhan
    "nguoi_cuu",   # nguoi cap cuu (chuong chet duoi, thoi tu, chet ret)
    "nguoi_khac",  # nguoi than, nguoi tham nom, nguoi ngoai
}


# SAU KHI DUNG THUOC, them 09/09/2026 sau BON cho lam chung.
#
# Sach thuong keo them mot cau sau bai thuoc, ke mot thu KHAC de dung VE SAU:
#
#   in 100 muc 5   "neu qua nhieu ma khong cam thi lay nuoc lanh rua lo dit...
#                   roi an chao trang vao ma bo lai"
#   in 102 muc 4   "bat hai con oc buou nau chin... lai dung chao trang ma dieu
#                   bo lai"
#   in 105         "thay di dai tien 2, 3 lan la lanh, ROI AN CHAO TRANG THI CAM"
#   in 106 muc 3   "lay 2 con oc buou bo vao ruou nau soi... thi NGUNG IA NGAY,
#                   lai nau chao nong ma an la lanh"
#
# Vi sao phai co truong rieng chu khong nhet vao `phuong`. Nhung thu nay KHONG
# chua benh cua chuong. Con oc buou o in 102 da bi ghi thanh mot `phuong` cua
# muc Co truong, va bo nap sinh ra canh (Co truong, DIEU_TRI_BANG, ... GOM Oc
# buou) - tuc do thi khang dinh oc buou chua co truong, trong khi sach dung no
# de CAM IA sau khi bai thuoc gay ia chay. Do la dung cai bay ma quy tac
# `phong_benh` va `chan_doan` da dung de tranh, va lan nay da roi vao that.
#
# Bo qua han thi mat mot cong dung co that; nhet vao `phuong` thi noi sai. Nen
# tach ra, va bo nap ghi chung sang tep rieng chu khong sinh canh dieu tri.
SAU_DUNG_THUOC_HOP_LE = {
    "chan_tac_dung",  # chan mot tac dung qua manh cua chinh bai thuoc
    "boi_duong",      # boi bo sau khi thuoc da cong hieu
}


def suy_vai_tro(ten_vi: str, bao_che: dict | None) -> str:
    """Suy vai tro cua mot lan nhac tu lop bao che cua chinh phuong ay.

    Khong co lop bao che thi tra `chua_xet` - KHONG tra `hop_thanh`. Mot gia tri
    mac dinh khong duoc nuot mat mot su vang mat: chua biet khac han la la vi
    hop thanh.
    """
    if not bao_che:
        return "chua_xet"
    la_doi_tuong = False
    la_vat_chua = False     # ten vi TRUNG HAN mot `vat_chua` cua buoc nao do
    la_tac_nhan_tao_hinh = False
    la_tac_nhan = False
    co_sao = False          # co buoc nao dung doi_tuong "*" khong
    for b in bao_che.get("buoc", []):
        dt = b.get("doi_tuong")
        if isinstance(dt, list) and ten_vi in dt:
            la_doi_tuong = True
        if dt == "*":
            co_sao = True
        # `vat_chua` (12/09/2026): neu ten vi trung han (khong phan biet hoa
        # thuong) voi vat chua cua mot buoc thi no la do dung - TRU KHI no cung
        # la doi tuong cua mot buoc khac (bao tu heo don thuoc roi nau AN, trung
        # ga hap AN: khi ay no vao thuoc, la hop_thanh). Chi nhan trung HAN:
        # 'la chuoi' trong 'noi bit kin bang la chuoi' hay 'trau' trong 'dat bun
        # tron trau' phai ghi tay, vi chuoi con co the la vi (rau, giam).
        vc = b.get("vat_chua")
        for x in (vc if isinstance(vc, list) else [vc] if vc else []):
            if isinstance(x, str) and x.strip().lower() == ten_vi.strip().lower():
                la_vat_chua = True
        # PHAI doc CA HAI khoa. Cho 10/09/2026 do ra rang lop bao che dung hai
        # ten cho cung mot y: cac trang in 84..139 ghi `tac_nhan`, cac trang in
        # 140..202 ghi `voi`, khong trang nao dung ca hai. Ham nay chi doc
        # `tac_nhan`, nen suot 56 trang sau moi vat lieu di kem deu tut xuong
        # `thang` - tuc do thi khang dinh nguoi benh UONG KEM chung, trong khi
        # sach noi chung duoc dung DE CHE mot vi khac. Do duoc: 440 lan nhac,
        # 9,0% toan bo, trong do 350 lan `thang` -> `tac_nhan` va 90 lan
        # `thang` -> `ket_dinh`.
        #
        # Khong bo kiem nao bat duoc, vi khong co gi trong du lieu mau thuan voi
        # gi ca: mot khoa doi ten thi khoa cu chi don gian khong bao gio khop
        # nua, va phep suy tra ve gia tri mac dinh mot cach tron tru. Dung kieu
        # hong ma ca du an nay ton tai de chong - va lan nay no o trong chinh
        # duong ong cua du an. Xem them phep kiem KHOA LA o duoi.
        tac_nhan_cua_buoc = (b.get("tac_nhan") or []) + (b.get("voi") or [])
        if ten_vi in tac_nhan_cua_buoc or ten_vi in (b.get("chon") or []):
            if b.get("dong_tac") == "tao_hinh":
                la_tac_nhan_tao_hinh = True
            else:
                la_tac_nhan = True
    # Buoc ghi doi_tuong "*" khong neu ten ai, nen mot vi bi buoc ay quet vao se
    # tut xuong `thang` mot cach oan uong. "*" nghia la "moi thu dang duoc che",
    # vay vi nao khong bao gio lam tac nhan thi la vi hop thanh.
    if la_doi_tuong:
        return "hop_thanh"
    if la_vat_chua:
        return "do_dung"
    if co_sao and not (la_tac_nhan or la_tac_nhan_tao_hinh):
        return "hop_thanh"
    if la_tac_nhan_tao_hinh:
        return "ket_dinh"
    if la_tac_nhan:
        return "tac_nhan"
    return "thang"

# TRANG MU - TUYET DOI KHONG DUOC TRICH TRUOC.
#
# Bon trang nay nam trong bo chuyen ta cua nguoi va CHUA duoc may doc. Nguoi go
# lam truoc, may trich sau, va do la phep THU MU dung nghia duy nhat trong toan
# bo thiet ke P25. Trich chung truoc la pha hong phep thu, va khong the vun lai:
# mot khi da doc thi khong the chua doc lai.
#
# Vi vay chot nam o BO KIEM chu khong nam o tri nho. Trich tuan tu tu PDF 45 se
# cham PDF 110 truoc tien.
TRANG_MU = {110: "in 115", 180: "in 185", 250: "in 255", 320: "in 325"}


def ten_vi(v) -> str:
    """Phan tu cua `vi` la chuoi hoac {ten, vai_tro}; lay ten ra."""
    return v if isinstance(v, str) else v.get("ten", "")


def nap_ban_ghi() -> list[dict]:
    if not TRANG.exists():
        return []
    r = []
    for f in sorted(TRANG.glob("*.json")):
        with f.open(encoding="utf-8-sig") as fh:
            d = json.load(fh)
        d["_tep"] = f.name
        r.append(d)
    return r


def kiem_mot(d: dict) -> list[str]:
    loi = []
    tp = d.get("trang_pdf")
    if not isinstance(tp, int):
        return [f"{d.get('_tep')}: thieu trang_pdf"]
    if tp in TRANG_MU:
        loi.append(f"trang {tp} ({TRANG_MU[tp]}): TRANG MU cua bo chuyen ta - "
                   f"KHONG duoc trich truoc khi nguoi go xong. Xoa ban ghi nay.")
    if not (NDTH_BAI_THUOC[0] <= tp <= NDTH_BAI_THUOC[1]):
        loi.append(f"trang {tp}: nam ngoai phan bai thuoc "
                   f"{NDTH_BAI_THUOC[0]}..{NDTH_BAI_THUOC[1]}")

    # LUAT QUAN TRONG NHAT: so trang doc tren anh phai khop ban do trang.
    doc = d.get("trang_in_doc_duoc")
    if not isinstance(doc, int):
        loi.append(f"trang {tp}: thieu trang_in_doc_duoc, tuc chua chep so trang "
                   f"doc tren anh. Khong duoc bo qua truong nay.")
    else:
        try:
            tinh = trang_in(tp)
            if doc != tinh:
                loi.append(f"trang {tp}: so trang DOC TREN ANH la {doc} nhung ban do "
                           f"cho {tinh}. Mot trong hai sai; sua page_map.csv "
                           f"neu anh dung.")
        except ChuaDoTrang:
            pass  # ban do chua toi day; ban ghi chinh la cho bo sung

    loai = d.get("loai_trang", "bai_thuoc")
    if loai not in LOAI_TRANG_HOP_LE:
        loi.append(f"trang {tp}: loai_trang la {loai!r}")
    if not d.get("quyen"):
        loi.append(f"trang {tp}: thieu quyen")

    # NHAN DE QUYEN. Trang bia quyen mang mot dong nhan de PHAN, dat giua
    # 'quyen' va 'chuong': Quyen II la "CAC BENH VE KHI", Quyen III la "CAC
    # BENH XUAT HUYET". Do la mot cap phan loai do CHINH SACH dat ra, va
    # moi chuong benh trong quyen deu thuoc no.
    #
    # Ban ghi trang 077 (bia Quyen II) da ghi nhan xet nay trong `ghi_chu`
    # va tu hen "quyet dinh khi da doc du vai quyen, chu chua them truong
    # voi". Nay co cho thu hai (bia Quyen III, in 113), nen them truong -
    # dung ky luat doi cho lam chung da dung cho tu vung dong tac.
    #
    # De trong thi khong sao (Quyen I khong co dong nhan de nao); nhung neu
    # co thi phai o day chu khong nam trong van xuoi `ghi_chu`, vi mot nhan
    # xet chi nam trong ghi_chu la mot nhan xet KHONG BAO GIO DUOC DOC.
    if d.get("nhan_de_quyen") is not None:
        if loai != "bia_quyen":
            loi.append(f"trang {tp}: `nhan_de_quyen` chi dat tren trang "
                       f"`bia_quyen`, khong dat tren trang {loai!r}")
        elif not str(d["nhan_de_quyen"]).strip():
            loi.append(f"trang {tp}: `nhan_de_quyen` rong")

    if loai != "bai_thuoc":
        # Trang khong phai bai thuoc: khong doi `benh`, nhung PHAI khong co muc
        # nao va PHAI noi ro tren trang co gi. Mot trang duoc khai la rong ma
        # khong ai mo ta thi khong phan biet duoc voi mot trang bi doc sot.
        if d.get("muc"):
            loi.append(f"trang {tp}: loai_trang {loai!r} ma van co "
                       f"{len(d['muc'])} muc")
        if not d.get("mo_ta"):
            loi.append(f"trang {tp}: loai_trang {loai!r} thi phai co `mo_ta` "
                       f"noi tren trang co gi")
        if loai == "hinh_ve":
            hv = d.get("hinh_ve")
            if not isinstance(hv, list) or not hv:
                loi.append(f"trang {tp}: trang hinh ve phai liet ke `hinh_ve`")
            else:
                for i, e in enumerate(hv, 1):
                    # `khong_ghi: true` nghia la BAN IN khong dat ten cho hinh
                    # ay - khac han voi viec nguoi trich chua doc ra. Khong co
                    # khoa nay thi mot hinh khong ten chi con hai duong: bia ra
                    # mot chu thich, hoac bo hinh ay di. Ca hai deu la mot mac
                    # dinh nuot mat mot su vang mat. Them 10/09/2026 sau khi gap
                    # cho dau tien: in 164, Bang IV, hinh hang duoi cot trai.
                    if e.get("khong_ghi"):
                        if "chu_thich" in e:
                            loi.append(f"trang {tp} hinh_ve {i}: khai "
                                       f"`khong_ghi` MA VAN co `chu_thich` - "
                                       f"mot trong hai la sai")
                    elif "chu_thich" not in e:
                        loi.append(f"trang {tp} hinh_ve {i}: thieu chu_thich "
                                   f"(neu ban in that su khong dat ten thi khai "
                                   f"`khong_ghi: true`, dung bia ra mot chuoi)")
                    if e.get("doc_duoc") is False and not e.get("ghi_chu"):
                        loi.append(f"trang {tp} hinh_ve {i}: khai khong doc duoc "
                                   f"thi phai noi ro vi sao trong ghi_chu")
        return loi

    if not d.get("benh"):
        loi.append(f"trang {tp}: thieu benh")

    # Mot trang CO THE bat dau mot muc benh moi o nua duoi. Khi ay tung muc mang
    # truong `benh` rieng, va trang phai khai `benh_khac_tren_trang` de cho chuyen
    # ay hien ra thay vi lan trong du lieu.
    benh_phu = set(d.get("benh_khac_tren_trang") or [])
    for m in d.get("muc", []):
        b = m.get("benh")
        if b and b != d.get("benh") and b not in benh_phu:
            loi.append(f"trang {tp}: muc mang benh {b!r} khac benh cua trang nhung "
                       f"khong khai trong `benh_khac_tren_trang`")
    # CHIEU NGUOC, them 11/09/2026 (luot 19): trang co benh phu ma muc SAU CHO
    # DANH SO LAI (so 1 di sau mot so lon hon) KHONG mang `benh` thi la bo sot -
    # nam trang lien (333, 334, 335, 339, 340) deu sot nhu the va bo kiem im
    # lang, vi no chi kiem `benh` KHI CO. Chi phep doi chieu ranh trang (SUY
    # sai vi benh cua trang) moi lo ra. Mot khoa tuy chon ma vang la mot su
    # vang mat bo kiem phai thay.
    if benh_phu:
        so_truoc = None
        for m in d.get("muc", []):
            so = m.get("so")
            if (isinstance(so, int) and so == 1 and isinstance(so_truoc, int)
                    and so_truoc > 1 and not m.get("benh")):
                loi.append(f"trang {tp}: muc 1 mo chuong moi sau muc {so_truoc} "
                           f"ma khong mang `benh` (trang co benh phu {sorted(benh_phu)})")
            so_truoc = so if isinstance(so, int) else so_truoc

    # KHONG KIEM DUOC TRANG SAU. Truong `tiep_trang_sau` xua nay phai kiem bang
    # cach doc trang ke tiep - da doan sai ba lan roi moi thanh le. Nhung o bon
    # trang lien truoc TRANG MU (109, 179, 249, 319) thi trang ke tiep KHONG
    # DUOC PHEP doc: doc la pha hong phep thu mu.
    #
    # Khi ay khai `true` hay `false` deu la mot phong doan duoc trinh bay nhu mot
    # su that. Khoa `chua_kiem_duoc_tiep` cho phep noi thang la KHONG BIET, va bo
    # kiem buoc phai co ly do. Mot mac dinh khong duoc nuot mat mot su vang mat -
    # va o day su vang mat la chinh cai quyen doc trang sau.
    # CHU THICH CUA BAN IN, them 09/09/2026 tai trang in 129.
    #
    # Trang in 129 la trang DAU TIEN trong 76 trang co chu thich chan trang danh
    # so. Va noi dung cua chung khong phai cua Tue Tinh:
    #
    #   (1) Ba dau: (DOC BANG A) phai che bang cach ep bo het dau sao vang de
    #       giam doc, chi duoc dung uong voi lieu han che 0,05 moi lan.
    #   (2) Ban mieu: (DOC BANG A) CAM DUNG UONG.
    #
    # 'Doc bang A' la mot phan loai duoc chinh cua nha nuoc Viet Nam hien dai -
    # khong the co trong mot van ban the ky 14. Day la loi CANH BAO AN TOAN do
    # nguoi hieu dinh ban 2007 them vao.
    #
    # Vi sao phai co truong rieng, va vi sao dieu nay quan trong hon mot truong.
    # Ban ghi trang in 105 da ghi mot canh bao: bai 'Chi den 5 lang... thuong
    # uong den 2, 3 thang' cho uong CHI trong hai ba thang, va luc ay ket luan la
    # '`cam_ky` khong bat duoc cho nay VI SACH KHONG CAM GI CA'. Ket luan ay dung
    # ve VAN BAN GOC nhung SAI ve BAN IN dang doc: ban in NAY co mot lop canh bao
    # an toan, chi la no khong o cho bai Chi den.
    #
    # Gop chu thich ban in vao `ghi_chu` thi mat han su phan biet giua cai Tue
    # Tinh viet va cai nguoi hieu dinh them - ma toan bo luan diem xuat xu cua
    # P25 dua tren viec giu duoc phan biet ay.
    ct = d.get("chu_thich_ban_in")
    if ct is not None:
        if not isinstance(ct, list) or not ct:
            loi.append(f"trang {tp}: `chu_thich_ban_in` phai la danh sach khong rong")
        else:
            for i, e in enumerate(ct, 1):
                cho = f"trang {tp} chu_thich_ban_in {i}"
                if not isinstance(e.get("so"), int):
                    loi.append(f"{cho}: thieu `so` (so thu tu chu thich tren trang)")
                # MARKER TREO: ban in co dau '(n)' trong dong ma KHONG co chan
                # trang o trang ay lan trang ke. Gap lan dau in 297 (Q.IX, so 2).
                # Khong the chep `nguyen_van` vi khong co chu; cung khong duoc
                # bo qua marker vi no la mot su that cua ban in. Khoa tu choi
                # `khong_co_chan_trang: true` thay cho `nguyen_van` (11/09/2026).
                if e.get("khong_co_chan_trang"):
                    if e.get("nguyen_van"):
                        loi.append(f"{cho}: vua co `nguyen_van` vua khai "
                                   f"`khong_co_chan_trang` - chon mot")
                elif not e.get("nguyen_van"):
                    loi.append(f"{cho}: thieu `nguyen_van` (hoac khai "
                               f"`khong_co_chan_trang: true` neu marker treo)")
                # `vi` la tuy chon (chu thich 3 noi ve mot benh, khong ve vi nao).
                if e.get("vi") is not None and not str(e["vi"]).strip():
                    loi.append(f"{cho}: `vi` rong - bo han khoa di neu chu thich "
                               f"khong noi ve mot vi nao")

    for i, m in enumerate(d.get("muc", []), 1):
        # --- cam ky cap muc (12/09/2026) ---
        ckm = m.get("cam_ky_muc")
        if ckm is not None:
            if not isinstance(ckm, list) or not ckm:
                loi.append(f"trang {tp} muc {i}: `cam_ky_muc` phai la danh sach khong rong")
            else:
                for k, e in enumerate(ckm, 1):
                    cho = f"trang {tp} muc {i} cam_ky_muc {k}"
                    if e.get("loai") not in CAM_KY_HOP_LE:
                        loi.append(f"{cho}: loai la {e.get('loai')!r}")
                    if not e.get("nguyen_van"):
                        loi.append(f"{cho}: thieu `nguyen_van`")
                    if "vi" in e:
                        loi.append(f"{cho}: cap muc dung `ten_vi`, khong dung `vi` "
                                   f"(khong co phuong de doi chieu)")
                    for kh in ("ten_vi", "dieu_kien_nv", "thoi_han", "co_che", "mo_ta"):
                        if kh in e and not (isinstance(e[kh], str) and e[kh].strip()):
                            loi.append(f"{cho}: `{kh}` phai la chuoi khong rong")
                    for kh, hl in (("dieu_kien", DIEU_KIEN_HOP_LE), ("chu_the", CHU_THE_HOP_LE)):
                        v_ = e.get(kh)
                        if v_ is not None and not all(x in hl for x in str(v_).split(";")):
                            loi.append(f"{cho}: {kh} la {v_!r}")
        if "danh_sach_mo" in m and m["danh_sach_mo"] is not True:
            loi.append(f"trang {tp} muc {i}: `danh_sach_mo` chi nhan true (bo khoa neu khong)")
        if m.get("danh_sach_mo") and not m.get("cam_ky_muc"):
            loi.append(f"trang {tp} muc {i}: `danh_sach_mo` ma khong co `cam_ky_muc`")

        if not m.get("chua_kiem_duoc_tiep"):
            continue
        if "tiep_trang_sau" in m:
            loi.append(f"trang {tp} muc {i}: khai `chua_kiem_duoc_tiep` thi "
                       f"KHONG duoc khai `tiep_trang_sau` - khai ca hai la vua "
                       f"noi khong biet vua doan")
        if not m.get("ghi_chu"):
            loi.append(f"trang {tp} muc {i}: khai `chua_kiem_duoc_tiep` thi phai "
                       f"noi ro trong `ghi_chu` vi sao khong kiem duoc")
        if tp + 1 not in TRANG_MU:
            loi.append(f"trang {tp} muc {i}: khai `chua_kiem_duoc_tiep` nhung "
                       f"trang {tp + 1} KHONG phai trang mu - doc no di roi khai "
                       f"`tiep_trang_sau` cho dung")

    for i, m in enumerate(d.get("muc", []), 1):
        if not m.get("tieu_de"):
            loi.append(f"trang {tp} muc {i}: thieu tieu_de")
        ph = m.get("phuong", [])
        # Co muc DANH SO ma thuan ban luan, khong ke phuong nao: trang in 76 muc
        # 28 "Ban ve ruou" chi noi ve tac hai cua ruou roi dan sang cac muc 29-39.
        # Bo qua thi mat mot muc co that trong day so cua sach; nhet phuong gia
        # vao thi bia. Phai khai ro, cung mot le voi `khong_co_vi`.
        if ph == [] and not m.get("tiep_trang_sau") and not m.get("khong_co_phuong"):
            loi.append(f"trang {tp} muc {i}: khong co phuong nao ma cung khong "
                       f"khai `tiep_trang_sau` hay `khong_co_phuong`")
        if ph and m.get("khong_co_phuong"):
            loi.append(f"trang {tp} muc {i}: khai `khong_co_phuong` nhung van co "
                       f"{len(ph)} phuong")
        if not isinstance(ph, list):
            loi.append(f"trang {tp} muc {i}: `phuong` phai la danh sach")
            continue
        for j, p in enumerate(ph, 1):
            vi = p.get("vi")
            # Co bai thuoc KHONG DUNG vi thuoc nao: vi du trang 55 muc 5, "cho
            # uong nuoc nong roi moc co cho mua". Do la mot cach chua, khong phai
            # mot phuong co vi. Cho phep, nhung phai khai `khong_co_vi: true` de
            # cho trong ay la CO Y chu khong phai doc sot. Mot lan nua: mot gia
            # tri mac dinh khong duoc nuot mat mot su vang mat.
            if not isinstance(vi, list):
                loi.append(f"trang {tp} muc {i} phuong {j}: `vi` phai la danh sach")
            elif not vi and not p.get("khong_co_vi"):
                loi.append(f"trang {tp} muc {i} phuong {j}: `vi` rong ma khong khai "
                           f"`khong_co_vi: true`")
            elif vi and p.get("khong_co_vi"):
                loi.append(f"trang {tp} muc {i} phuong {j}: khai `khong_co_vi` "
                           f"nhung van co {len(vi)} vi")
            # Moi phan tu cua `vi` la CHUOI (vai tro de phep suy lo) hoac DOI
            # TUONG {ten, vai_tro} khi phep suy SAI va phai ghi de len.
            for v in (vi if isinstance(vi, list) else []):
                if isinstance(v, str):
                    continue
                if not isinstance(v, dict) or not v.get("ten"):
                    loi.append(f"trang {tp} muc {i} phuong {j}: phan tu cua `vi` "
                               f"phai la chuoi hoac {{ten, vai_tro}}")
                    continue
                vt = v.get("vai_tro")
                if vt not in VAI_TRO_VI_HOP_LE:
                    loi.append(f"trang {tp} muc {i} phuong {j}: vai_tro cua "
                               f"{v['ten']!r} la {vt!r}")
                elif vt == suy_vai_tro(v["ten"], p.get("bao_che")):
                    loi.append(f"trang {tp} muc {i} phuong {j}: {v['ten']!r} ghi tay "
                               f"vai_tro {vt!r} nhung phep suy CUNG cho ra the - bo "
                               f"ghi tay di, de phep suy lo")

            dd = p.get("duong_dung", "")
            if dd and dd not in DUONG_DUNG_HOP_LE:
                loi.append(f"trang {tp} muc {i} phuong {j}: duong_dung la {dd!r}")
            # DUONG DUNG KHONG DUOC IM LANG (12/09/2026). Truoc do mot phuong
            # de trong `duong_dung` di qua bo kiem - 10 bai nhu the tu cac luot
            # dau, truoc khi co khoa `duong_dung_ngoai_tu_vung`. Nay phai co
            # DUNG MOT trong ba: gia tri, `duong_dung_ngoai_tu_vung` (co noi ma
            # khong dat ten duoc), `duong_dung_khong_ghi` (sach khong noi).
            co = [bool(dd), bool(p.get("duong_dung_ngoai_tu_vung")),
                  bool(p.get("duong_dung_khong_ghi"))]
            if sum(co) != 1:
                loi.append(f"trang {tp} muc {i} phuong {j}: duong_dung phai co dung mot "
                           f"trong: gia tri / duong_dung_ngoai_tu_vung / duong_dung_khong_ghi")
            for khoa, hop_le in (("nguoi_lam", NGUOI_LAM_HOP_LE),
                                 ("nguoi_nhan", NGUOI_NHAN_HOP_LE)):
                gt = p.get(khoa)
                if gt is not None:
                    xau = [x for x in str(gt).split(";") if x]
                    if not xau or any(x not in hop_le for x in xau):
                        loi.append(f"trang {tp} muc {i} phuong {j}: {khoa} la {gt!r}")

            # --- lop bao che ---
            # Vang khoa `bao_che` nghia la CHUA TRICH, khac han `khong_co_bao_che`
            # nghia la SACH KHONG NOI gi ngoai cach dung. Mot gia tri mac dinh
            # khong duoc nuot mat mot su vang mat.
            # --- sau khi dung thuoc ---
            sd = p.get("sau_dung_thuoc")
            if sd is not None:
                if not isinstance(sd, list) or not sd:
                    loi.append(f"trang {tp} muc {i} phuong {j}: `sau_dung_thuoc` "
                               f"phai la danh sach khong rong")
                else:
                    for k, e in enumerate(sd, 1):
                        cho = f"trang {tp} muc {i} phuong {j} sau_dung_thuoc {k}"
                        if e.get("loai") not in SAU_DUNG_THUOC_HOP_LE:
                            loi.append(f"{cho}: loai la {e.get('loai')!r}")
                        if not e.get("nguyen_van"):
                            loi.append(f"{cho}: thieu `nguyen_van`")
                        # `vi` VANG va `vi` RONG la hai chuyen: vang = chua
                        # xet, rong = da xet va sach khong neu vi nao. Ca hai deu
                        # hop le KHI VA CHI KHI co `khong_co_vi`. Truoc 10/09
                        # cho nay bat ca ban ghi da khai `khong_co_vi` la loi.
                        v = e.get("vi")
                        if v is None:
                            if not e.get("khong_co_vi"):
                                loi.append(f"{cho}: thieu `vi` ma khong khai "
                                           f"`khong_co_vi: true`")
                        elif not isinstance(v, list):
                            loi.append(f"{cho}: `vi` phai la danh sach")
                        elif not v and not e.get("khong_co_vi"):
                            loi.append(f"{cho}: `vi` rong ma khong khai "
                                       f"`khong_co_vi: true`")

            # --- lieu ghi tay (12/09/2026) ---
            li = p.get("lieu")
            if li is not None:
                if not isinstance(li, list) or not li:
                    loi.append(f"trang {tp} muc {i} phuong {j}: `lieu` phai la danh sach khong rong")
                else:
                    for k, e in enumerate(li, 1):
                        cho = f"trang {tp} muc {i} phuong {j} lieu {k}"
                        if e.get("loai") not in LIEU_LOAI_HOP_LE:
                            loi.append(f"{cho}: loai la {e.get('loai')!r}")
                        if not (isinstance(e.get("gia_tri"), str) and e["gia_tri"].strip()):
                            loi.append(f"{cho}: thieu `gia_tri` (nguyen van)")
                        if e.get("loai") == "quy_tac":
                            if e.get("bien") not in LIEU_BIEN_HOP_LE:
                                loi.append(f"{cho}: quy_tac phai co `bien` trong {sorted(LIEU_BIEN_HOP_LE)}")
                            if not (isinstance(e.get("quy_tac"), str) and e["quy_tac"].strip()):
                                loi.append(f"{cho}: quy_tac phai co `quy_tac` (dien dat lai)")
                        la = set(e) - {"loai", "gia_tri", "bien", "quy_tac", "ghi_chu"}
                        if la:
                            loi.append(f"{cho}: khoa la {sorted(la)}")

            # --- thu thuat (12/09/2026) ---
            tt_ = p.get("thu_thuat")
            if tt_ is not None:
                if not isinstance(tt_, list) or not tt_:
                    loi.append(f"trang {tp} muc {i} phuong {j}: `thu_thuat` phai la "
                               f"danh sach khong rong")
                else:
                    tt_da = []
                    for k, b_ in enumerate(tt_, 1):
                        cho = f"trang {tp} muc {i} phuong {j} thu_thuat {k}"
                        if not isinstance(b_, dict):
                            loi.append(f"{cho}: phai la doi tuong"); continue
                        if not isinstance(b_.get("tt"), int):
                            loi.append(f"{cho}: thieu `tt`")
                        else:
                            tt_da.append(b_["tt"])
                        if b_.get("dong_tac") not in DONG_TAC_THU_THUAT_HOP_LE:
                            loi.append(f"{cho}: dong_tac la {b_.get('dong_tac')!r}")
                        if not (isinstance(b_.get("chi_tiet"), str) and b_["chi_tiet"].strip()):
                            loi.append(f"{cho}: thieu `chi_tiet` - phai chep nguyen van "
                                       f"doan sach noi ve buoc nay")
                        nl = b_.get("nguoi_lam")
                        if nl is not None and not all(x in NGUOI_LAM_HOP_LE
                                                      for x in str(nl).split(";")):
                            loi.append(f"{cho}: nguoi_lam la {nl!r}")
                        for kh in ("vi_tri", "so_moi", "dieu_kien"):
                            if kh in b_ and not (isinstance(b_[kh], str) and b_[kh].strip()):
                                loi.append(f"{cho}: `{kh}` phai la chuoi khong rong")
                        la = set(b_) - {"tt", "dong_tac", "chi_tiet", "vi_tri", "so_moi",
                                        "nguoi_lam", "dieu_kien", "ghi_chu"}
                        if la:
                            loi.append(f"{cho}: khoa la {sorted(la)}")
                    if tt_da != sorted(tt_da) or len(set(tt_da)) != len(tt_da):
                        loi.append(f"trang {tp} muc {i} phuong {j}: `tt` cua thu_thuat "
                                   f"phai tang dan, khong trung")

            # --- cam ky ---
            ck = p.get("cam_ky")
            if ck is not None:
                if not isinstance(ck, list) or not ck:
                    loi.append(f"trang {tp} muc {i} phuong {j}: `cam_ky` phai la "
                               f"danh sach khong rong")
                else:
                    ten_co = {ten_vi(v) for v in (p.get("vi") or [])}
                    for k, e in enumerate(ck, 1):
                        cho = f"trang {tp} muc {i} phuong {j} cam_ky {k}"
                        if e.get("loai") not in CAM_KY_HOP_LE:
                            loi.append(f"{cho}: loai la {e.get('loai')!r}")
                        if not e.get("nguyen_van"):
                            loi.append(f"{cho}: thieu `nguyen_van` - phai chep dung "
                                       f"chu sach viet, khong thi khong kiem lai "
                                       f"duoc loi cam co that khong")
                        # `vi` la tuy chon: vang nghia la loi cam ap cho CA phuong.
                        # Nhung neu co thi phai tro toi mot vi CO THAT, khong thi
                        # loi cam treo lo lung va khong ai thi hanh duoc.
                        v = e.get("vi")
                        if v is not None and v not in ten_co:
                            loi.append(f"{cho}: `vi` {v!r} khong co trong phuong")
                        # Bon thuoc tinh (12/09/2026), deu tuy chon o ban ghi.
                        dk = e.get("dieu_kien")
                        if dk is not None and not all(x in DIEU_KIEN_HOP_LE
                                                      for x in str(dk).split(";")):
                            loi.append(f"{cho}: dieu_kien la {dk!r}")
                        if "dieu_kien_nv" in e and not (isinstance(e["dieu_kien_nv"], str)
                                                        and e["dieu_kien_nv"].strip()):
                            loi.append(f"{cho}: `dieu_kien_nv` phai la chuoi khong rong")
                        ct = e.get("chu_the")
                        if ct is not None and not all(x in CHU_THE_HOP_LE
                                                      for x in str(ct).split(";")):
                            loi.append(f"{cho}: chu_the la {ct!r}")
                        for kh in ("thoi_han", "co_che"):
                            if kh in e and not (isinstance(e[kh], str) and e[kh].strip()):
                                loi.append(f"{cho}: `{kh}` phai la chuoi khong rong "
                                           f"(khong ghi thi bo khoa di)")

            bc = p.get("bao_che")
            if bc is not None and p.get("khong_co_bao_che"):
                loi.append(f"trang {tp} muc {i} phuong {j}: khai `khong_co_bao_che` "
                           f"nhung van co `bao_che`")
            if bc is not None:
                if not isinstance(bc, dict):
                    loi.append(f"trang {tp} muc {i} phuong {j}: `bao_che` phai la "
                               f"doi tuong")
                else:
                    if not bc.get("nguyen_van"):
                        loi.append(f"trang {tp} muc {i} phuong {j}: `bao_che` thieu "
                                   f"`nguyen_van` - phai chep dung cau sach viet, "
                                   f"khong thi khong kiem lai duoc mo hinh co phan "
                                   f"anh sach khong")
                    buoc = bc.get("buoc")
                    if not isinstance(buoc, list) or not buoc:
                        loi.append(f"trang {tp} muc {i} phuong {j}: `bao_che` phai co "
                                   f"`buoc` khong rong")
                    else:
                        ten_co = {ten_vi(v) for v in (p.get("vi") or [])}
                        for k, b in enumerate(buoc, 1):
                            cho = f"trang {tp} muc {i} phuong {j} buoc {k}"
                            if not isinstance(b.get("tt"), int):
                                loi.append(f"{cho}: thieu `tt` (so nguyen)")
                            if b.get("dong_tac") not in DONG_TAC_HOP_LE:
                                loi.append(f"{cho}: dong_tac la {b.get('dong_tac')!r}")
                            dt = b.get("doi_tuong")
                            if dt is not None and dt != "*":
                                if not isinstance(dt, list):
                                    loi.append(f"{cho}: `doi_tuong` phai la '*' hoac "
                                               f"danh sach")
                                else:
                                    # Doi tuong phai la vi CO THAT cua phuong, hoac
                                    # mot vi duoc chinh buoc `them` dua vao truoc do.
                                    da_them = {x for bb in buoc[:k - 1]
                                               if bb.get("dong_tac") == "them"
                                               for x in (bb.get("doi_tuong") or [])}
                                    for v in dt:
                                        if v not in ten_co and v not in da_them:
                                            loi.append(f"{cho}: doi_tuong {v!r} khong "
                                                       f"co trong `vi` cua phuong")
                            if b.get("chon") is not None and not isinstance(b["chon"], list):
                                loi.append(f"{cho}: `chon` phai la danh sach")
                            # KHOA LA TRONG BUOC. Them 10/09/2026, sau khi phat
                            # hien lop bao che da am tham dung HAI ten cho mot y
                            # (`tac_nhan` o cac trang in 84..139, `voi` o cac
                            # trang in 140..202) va `suy_vai_tro` chi doc mot
                            # trong hai suot 56 trang. Mot khoa go sai, hoac doi
                            # ten giua chung, khong lam gi hong ngay: no chi lam
                            # phep suy tra ve mac dinh. Phep kiem nay bien no
                            # thanh mot loi ngay dong dau tien.
                            la = set(b) - KHOA_BUOC_HOP_LE
                            if la:
                                loi.append(f"{cho}: khoa la {sorted(la)} - lop bao "
                                           f"che chi nhan {sorted(KHOA_BUOC_HOP_LE)}")
                            for khoa_ds in ("voi", "tac_nhan"):
                                if b.get(khoa_ds) is not None and not isinstance(b[khoa_ds], list):
                                    loi.append(f"{cho}: `{khoa_ds}` phai la danh sach")
                                for v in (b.get(khoa_ds) or []):
                                    if v not in ten_co:
                                        loi.append(f"{cho}: {khoa_ds} {v!r} khong co "
                                                   f"trong `vi` cua phuong")

    # QUY TAC 5. Cac gach dau dong PHONG BENH trong van xuoi mo chuong khong phai
    # muc chua benh: chung khong danh so va benh chua xay ra. Chung di vao khoa
    # rieng `phong_benh`, va PHAI duoc kiem o day. Mot khoa chi duoc dung tha ma
    # khong bao gio duoc kiem thi som muon cung im lang chua rac.
    #
    # `chan_doan` cung mot le, cho mot loai noi dung khac lai: PHEP THU BENH dung
    # vi thuoc. Trang in 91 mo chuong Sung phoi mu bang mot phep thu - nhai song
    # dau nanh, khong ngui thay mui dau thi la phe ung - kem chu '(cach thu benh)'
    # cua chinh sach. Do la vi thuoc dung de CHAN DOAN, khong phai de chua. Nhet
    # vao `muc` thi sinh canh (Sung phoi mu, Dau nanh) nhu mot cach dieu tri, la
    # sai han y sach; bo di thi mat mot cong dung co that cua mot vi thuoc.
    # PHEP CHUA. Sach doi khi phat bieu thang phep tri, o hai pham vi khac nhau:
    #   chuong  - trong van xuoi mo chuong, ap cho ca chuong benh
    #             (trang in 88: "khong ngoai 3 phep han, ha va hoa giai")
    #   muc     - nam trong chinh tieu de mot muc chung
    #             (trang in 87 muc 11: "phep tri khong ngoai thanh hoa ma thoi")
    # Phan biet nay quan trong: phep o pham vi CHUONG khong duoc gan cho tung muc,
    # vi sach khong noi nhu the ve tung muc. Chi phep o pham vi MUC moi sinh canh.
    pc = d.get("phep_chua")
    if pc is not None:
        if not isinstance(pc, list):
            loi.append(f"trang {tp}: `phep_chua` phai la danh sach")
        else:
            so_muc = {str(m.get("so")) for m in d.get("muc", [])}
            for i, e in enumerate(pc, 1):
                # PHAM VI `quyen`, them 09/09. Trang in 114 mo Quyen III bang mot
                # doan tua CHO CA QUYEN (dat duoi tieu de "CAC BENH XUAT HUYET",
                # truoc chuong I), va doan ay phat bieu phep tri chung cho ca sau
                # benh xuat huyet: "phai Bo am uc duong". Do khong phai phep cua
                # chuong Tho huyet - chuong ay co doan tua rieng ngay duoi.
                #
                # Neu ep vao `chuong` thi gan mot phep cho MOT chuong trong khi
                # sach neu no cho SAU chuong; neu bo thi mat mot phat bieu tri
                # lieu o cap cao nhat sach co.
                if e.get("pham_vi") not in {"quyen", "chuong", "muc"}:
                    loi.append(f"trang {tp} phep_chua {i}: pham_vi phai la "
                               f"'quyen', 'chuong' hoac 'muc'")
                if e.get("the_thuc") not in {"chi_dinh", "cam"}:
                    loi.append(f"trang {tp} phep_chua {i}: the_thuc phai la "
                               f"'chi_dinh' hoac 'cam'")
                if not isinstance(e.get("ten"), list) or not e.get("ten"):
                    loi.append(f"trang {tp} phep_chua {i}: `ten` phai la danh sach "
                               f"khong rong")
                if not e.get("nguyen_van"):
                    loi.append(f"trang {tp} phep_chua {i}: thieu `nguyen_van` - "
                               f"phai chep lai dung cau sach viet, neu khong thi "
                               f"khong kiem lai duoc rang sach co noi that khong")
                # `benh` la tuy chon, va no CAN THIET khi trang mang hai chuong:
                # trang in 101 mo chuong Co truong o giua trang, nen phep chua
                # cua chuong ay phai tu khai `benh`, khong thi bo nap lay
                # `d["benh"]` (= Day ach) va gan phep cho nham chuong. Bo nap da
                # doc khoa nay tu truoc; thieu la thieu cho KIEM no, va mot khoa
                # duoc doc ma khong bao gio duoc kiem thi som muon cung chua rac.
                if e.get("benh") and e["benh"] not in ({d.get("benh")} | benh_phu):
                    loi.append(f"trang {tp} phep_chua {i}: benh {e['benh']!r} khong "
                               f"thuoc trang nay")
                if e.get("pham_vi") == "muc" and str(e.get("muc_so")) not in so_muc:
                    loi.append(f"trang {tp} phep_chua {i}: pham_vi 'muc' nhung "
                               f"muc_so {e.get('muc_so')!r} khong co tren trang")

    for khoa in ("phong_benh", "chan_doan"):
        ds = d.get(khoa)
        if ds is None:
            continue
        if not isinstance(ds, list):
            loi.append(f"trang {tp}: `{khoa}` phai la danh sach")
            continue
        benh_cho_phep = {d.get("benh")} | benh_phu
        for i, e in enumerate(ds, 1):
            if not e.get("mo_ta"):
                loi.append(f"trang {tp} {khoa} {i}: thieu mo_ta")
            if e.get("benh") and e["benh"] not in benh_cho_phep:
                loi.append(f"trang {tp} {khoa} {i}: benh {e['benh']!r} khong "
                           f"thuoc trang nay")
            v = e.get("vi")
            if v is None:
                if not e.get("khong_co_vi"):
                    loi.append(f"trang {tp} {khoa} {i}: thieu `vi` ma khong khai "
                               f"`khong_co_vi: true`")
            elif not isinstance(v, list):
                loi.append(f"trang {tp} {khoa} {i}: `vi` phai la danh sach")
            elif not v and not e.get("khong_co_vi"):
                loi.append(f"trang {tp} {khoa} {i}: `vi` rong ma khong khai "
                           f"`khong_co_vi: true`")
    return loi


KHOA_TU_CHOI = {
    "khong_ghi":                 "sach khong ghi gia tri nay",
    "khong_co_phuong":           "muc danh so ma khong ke bai thuoc nao",
    "khong_co_vi":               "co noi dung ma khong dung vi thuoc nao",
    "khong_co_bao_che":          "sach khong ke buoc che bien nao",
    "chua_kiem_duoc_tiep":       "trang sau la trang mu, khong duoc doc",
    "duong_dung_ngoai_tu_vung":  "co duong dung ma tap gia tri khong chua",
    "duong_dung_khong_ghi":      "sach khong noi duong dung",
    "khong_co_chan_trang":       "ban in co marker chu thich ma khong co chan trang",
}


def dem_khoa_tu_choi(bg: list[dict]) -> None:
    """Dem va IN RA cac khoa TU CHOI TRA LOI, kem trang da dung chung.

    Sau khoa nay khong mo ta du lieu ma mo ta GIOI HAN cua chinh luoc do. Cho
    den luot 11 chung duoc coi thuan tuy la co che phong ve: cho de noi "khong
    biet" thay vi bia mot gia tri.

    Roi trong nam trang in 244..249 gap SAU bai thuoc ma tac dung khong den tu
    duoc tinh - cui nhat mot tram dong tien, cham kim cho dua tre dau ma rut
    vao, ngam toc cho oe mua, phun giam vao mat, thoi Ban ha cho hat hoi, xong
    khoi giay tam dau - va BA trong sau buoc phai khai
    `duong_dung_ngoai_tu_vung`.

    Den lan thu ba thi loi tu choi thoi la mot su co. Ba lan tu choi trong nam
    trang, cung mot ly do, la mot PHEP DO: no do rang `DUONG_DUNG_HOP_LE` thieu
    han mot lop - lop bai thuoc co che co hoc hoac phan xa - va lop ay du lon de
    doi mot ten rieng.

    Nen: mot khoa tu choi tra loi phai duoc DEM VA BAO CAO, khong chi duoc cho
    phep. Tan suat va su tu dam cua no la du lieu ve luoc do, y nhu tan suat mot
    gia tri la du lieu ve ngu lieu. Mot khoa tu choi khong ai dem chi la mot su
    im lang da duoc dat ten. Xem §6.18 tai lieu ly thuyet.
    """
    dem: dict[str, list[int]] = {k: [] for k in KHOA_TU_CHOI}

    def di(o, ti: int) -> None:
        if isinstance(o, dict):
            for k, v in o.items():
                if k in dem and v:
                    dem[k].append(ti)
                else:
                    di(v, ti)
        elif isinstance(o, list):
            for x in o:
                di(x, ti)

    for d in bg:
        di(d.get("muc"), d.get("trang_in_doc_duoc") or d.get("trang_pdf"))
        for khoa in ("phong_benh", "chan_doan", "phep_chua", "chu_thich_ban_in"):
            di(d.get(khoa), d.get("trang_in_doc_duoc") or d.get("trang_pdf"))

    co = {k: v for k, v in dem.items() if v}
    if not co:
        return
    print("KHOA TU CHOI TRA LOI - dem de biet luoc do thieu cho nao (§6.18):")
    for k in sorted(co, key=lambda x: -len(co[x])):
        tr = sorted(set(co[k]))
        goi = ", ".join(f"in {t}" for t in tr[:6])
        them = f" … (+{len(tr) - 6} trang nua)" if len(tr) > 6 else ""
        print(f"  {k:26s} {len(co[k]):4d} lan tren {len(tr):3d} trang  "
              f"[{goi}{them}]")
        print(f"  {'':26s}      {KHOA_TU_CHOI[k]}")


def tinh_trang() -> None:
    bg = nap_ban_ghi()
    da = {d["trang_pdf"] for d in bg if isinstance(d.get("trang_pdf"), int)}
    dau, cuoi = NDTH_BAI_THUOC
    tong = cuoi - dau + 1
    print(f"Phan bai thuoc: PDF {dau}..{cuoi}, {tong} trang.")
    print(f"Da co ban ghi : {len(da)} trang = {len(da) / tong:.1%}")
    if da:
        print(f"  trang da doc: {min(da)}..{max(da)}")
    con = [p for p in range(dau, cuoi + 1) if p not in da]
    print(f"Con lai       : {len(con)} trang")
    if con:
        # TRANG KE TIEP PHAI LA TRANG DOC DUOC. Truoc day dong nay in `con[0]`,
        # tuc trang chua co ban ghi dau tien - va sau khi vuot qua PDF 109 no
        # bat dau chi thang vao PDF 110, la TRANG MU. Mot bo cong cu ma moi lan
        # chay lai bao "doc trang 110 di" trong khi chinh no cam doc trang 110
        # thi som muon cung co nguoi lam theo.
        doc_duoc = [p for p in con if p not in TRANG_MU]
        if doc_duoc:
            print(f"  trang ke tiep can doc: {doc_duoc[0]}")
        bo_qua = [p for p in con if p in TRANG_MU]
        if bo_qua:
            print(f"  (bo qua {len(bo_qua)} trang mu: "
                  f"{', '.join(f'{p} = {TRANG_MU[p]}' for p in bo_qua)})")
        # CANH BAO NAY PHAI DO TU TRANG SAP DOC, KHONG PHAI TU `con[0]`.
        # `con` la moi trang chua co ban ghi, va mot trang mu thi VINH VIEN
        # khong co ban ghi - nen `con[0]` dinh chet o PDF 110 ngay khi vuot qua
        # PDF 109. Suot muoi luot trich sau do dong nay in dung mot cau:
        # "TRANG MU gan nhat: PDF 110 (in 115) - con 0 trang nua", trong khi
        # trang mu that su o phia truoc lan luot la 180, roi 250.
        # Mot canh bao khong phan biet duoc "sap toi trang cam" voi "da di qua
        # trang cam tu lau" thi khong con la canh bao: no keu deu nhau o ca hai
        # canh, va nguoi doc se hoc cach bo qua no. Sua 10/09/2026.
        moc = doc_duoc[0] if doc_duoc else con[0]
        sap = sorted(t for t in TRANG_MU if t >= moc)
        if sap:
            print(f"  ! TRANG MU gan nhat o PHIA TRUOC: PDF {sap[0]} "
                  f"({TRANG_MU[sap[0]]}) - con {sap[0] - moc} trang nua. "
                  f"KHONG duoc trich toi do.")
        else:
            print("  (khong con trang mu nao o phia truoc)")
    khac = [d for d in bg if d.get("loai_trang", "bai_thuoc") != "bai_thuoc"]
    if khac:
        mo = ", ".join(f"{d['trang_pdf']} ({d['loai_trang']})" for d in khac)
        print(f"Trong so do, {len(khac)} trang KHONG phai bai thuoc: {mo}")
    sp = sum(len(m.get("phuong", [])) for d in bg for m in d.get("muc", []))
    # Dem muc chung KHAC NHAU, khong dem theo trang: mot muc trai qua hai trang
    # thi xuat hien o ca hai ban ghi. Dem theo trang se thoi phong con so.
    sm = len({(d.get("benh"), m.get("tieu_de"))
              for d in bg for m in d.get("muc", [])})
    sv = sum(len(p.get("vi", [])) for d in bg for m in d.get("muc", [])
             for p in m.get("phuong", []))
    print(f"\nDa trich: {sm} muc chung, {sp} phuong, {sv} lan nhac vi thuoc.")
    if sp:
        print(f"  trung binh {sv / sp:.2f} vi moi phuong")
    for khoa, nhan in (("phong_benh", "phong benh"), ("chan_doan", "chan doan")):
        ds = [e for d in bg for e in (d.get(khoa) or [])]
        if ds:
            dv = sum(len(e.get("vi", [])) for e in ds)
            print(f"Ngoai ra : {len(ds)} muc {nhan}, {dv} lan nhac vi "
                  f"(dem RIENG, khong gop vao con so tren).")
    dem_khoa_tu_choi(bg)
    benh = sorted({d.get("benh", "") for d in bg} - {""})
    print(f"  benh: {', '.join(benh) if benh else 'chua co'}")


def doi_chieu_noi_trang(bg: list[dict]) -> tuple[list[str], dict]:
    """Doi chieu BA dau hieu doc lap ve mot muc bi cat ngang hai trang in.

    Mot cho noi giua hai trang co ba dau hieu, do ba nguon khac nhau sinh ra:

        (a) SUY   - so muc va ten benh o hai ben ranh gioi. Neu trang N ket o
                    "muc 10 / Trung phong" va trang N+1 mo bang "muc 10 /
                    Trung phong" thi do la MOT muc bi cat doi. Day khong phai
                    mot phep doc: no tinh ra tu chinh cac ban ghi.
        (b) CHAY  - trang N khai `tiep_trang_sau` o muc cuoi.
        (c) NHAN  - trang N+1 khai `tiep_muc_truoc` (o cap trang hoac o muc dau).

    Ba dau hieu ay LE RA phai trung nhau. Do lan dau, 10/09/2026, tren 173 cap
    trang lien tiep (187 ban ghi, PDF 45..233):

        SUY = true  : 65 cap
        CHAY = true : 79 cap
        NHAN = true : 82 cap
        ba dau hieu khong trung nhau: 35 cap (20,2%), theo bon kieu:

            suy=F chay=F nhan=T : 13 cap   chi trang SAU khai
            suy=F chay=T nhan=F : 14 cap   chi trang TRUOC khai
            suy=F chay=T nhan=T :  4 cap   ca hai cung khai, so muc khong lap
            suy=T chay=F nhan=T :  4 cap   so muc CO lap ma trang truoc khong khai

    Phan lon cac cho noi thi ba dau hieu trung nhau. Nhung mot phan nam khong,
    va doc lai cac cap lech thi thay ro hai NGHIA da bi dung lan nhau duoi cung
    mot ten khoa:

        NGHIA A - "chinh muc nay chay sang trang sau", tuc mot muc bi cat doi.
                  Khi ay trang sau mo lai BANG CHINH SO MUC AY.
        NGHIA B - "chuong nay con tiep sang trang sau", tuc trang het cho chu
                  muc thi da xong. Khi ay trang sau mo bang so muc KE TIEP.

    Cap 63->64 la nghia B ro rang (muc 12 -> muc 13, cung chuong Lam chuong).
    Cap 46->47 la nghia A ro rang (muc 10 -> muc 10, cung chuong Trung phong).
    Ca hai deu duoc khai bang cung mot khoa. Va o ba cap - 48->49, 150->151,
    154->155 - trang sau khai `tiep_muc_truoc` trong khi no MO MOT CHUONG MOI
    tu muc 1, tuc khong hop voi ca hai nghia.

    VI SAO KHONG SUA HANG LOAT BAY GIO. Nghia A hay B la mot PHEP DOC mot trang
    in cu the: no tra loi cau "cau van cuoi trang co dut khong". Mot phep doc
    chi duoc thay bang mot phep doc khac O CHINH CHO AY - khong duoc thay bang
    suy dien tu so muc, du suy dien ay manh. Day la ky luat da giu khi khong
    sua "Bao tu heo duc" (in 198) va khi khong suy tuong duong giua cac vi thay
    the (in 235). 35 cho phai doc lai la mot mon no duoc ghi ro, khong phai mot
    cho de may vet qua - va cho nao doc lai xong thi con so 35 kia phai giam,
    nen chinh no la thuoc do tien do.

    HAU QUA XUOI DONG, do duoc va nho: `load_graph.py` dung `tiep_trang_sau`
    o dung hai cho - khong dem lai lan xuat hien cua mot muc `tiep_muc_truoc`,
    va loai muc `tiep_trang_sau` khoi bao cao "chi tro toi ten". Cho thu hai
    dung toi DUNG MOT muc trong 1.195. Nen cai hong nay lam sai mot BAO CAO chu
    chua lam sai do thi.

    Ham tra ve (loi, dem): `loi` chi gom nhung cho SAI KHONG CAN DOC LAI trang
    nao moi biet; `dem` la bang ba dau hieu de bo soat ban thao in ra.
    """
    theo_trang = {d["trang_pdf"]: d for d in bg
                  if d.get("loai_trang", "bai_thuoc") == "bai_thuoc"}
    loi: list[str] = []
    dem = {"cap": 0, "suy": 0, "chay": 0, "nhan": 0, "lech": 0, "cho_lech": [],
           "noi_bang_doan_mo_chuong": 0, "qua_trang_mu": 0}

    def benh_cua(d: dict, m: dict) -> str | None:
        return m.get("benh") or d.get("benh")

    for p_pdf in sorted(theo_trang):
        d = theo_trang[p_pdf]
        sau = None
        qua_trang_mu = False
        for q in range(p_pdf + 1, p_pdf + 5):
            if q in TRANG_MU:
                qua_trang_mu = True
                continue
            if q in theo_trang:
                sau = theo_trang[q]
                break
        # HAI TRANG CACH NHAU MOT TRANG MU thi khong phai hai trang lien tiep:
        # trang truoc khai `chua_kiem_duoc_tiep` (khong duoc doc trang sau),
        # trang sau co the mo giua mot muc ma so va tieu de nam o trang mu. Ca
        # ba dau hieu deu vo nghia o day. Dem rieng, khong so sanh - va in ra.
        if sau is not None and qua_trang_mu:
            dem["cap"] += 1
            dem["qua_trang_mu"] += 1
            continue
        # Mot muc khai `tiep_trang_sau` ma KHONG phai muc cuoi trang thi sai du
        # nghia A hay nghia B: khong co gi nam giua no va ranh gioi trang.
        muc = d.get("muc", [])
        for m in muc[:-1]:
            if m.get("tiep_trang_sau"):
                loi.append(
                    f"trang {p_pdf} (in {d.get('trang_in_doc_duoc')}): muc "
                    f"{m.get('so')} khai `tiep_trang_sau` nhung khong phai muc "
                    f"cuoi cua trang - con {len(muc) - muc.index(m) - 1} muc nua "
                    f"o phia sau no"
                )
        if sau is None or not muc or not sau.get("muc"):
            continue
        # CHO NOI KHONG PHAI LA MOT MUC. Doan mo chuong (`phep_chua`, `chan_doan`)
        # cung chay qua ranh gioi trang duoc: in 245 ket bang doan kieng cu mo
        # chuong VIII va in 246 mo bang cau cuoi cua chinh doan ay. Khi ay trang
        # sau khai `tiep_muc_truoc` mot cach dung dan, trong khi muc cuoi cua
        # trang truoc da het that - va phep so sanh ba dau hieu se bao lech o mot
        # cho khong he sai.
        # Phep thu SUY (so muc lap lai) chi ap duoc cho muc; no khong noi duoc gi
        # ve mot doan mo chuong. Nen o nhung cap trang ay khong so sanh, ma dem
        # rieng. Dem rieng chu khong bo qua: mot cho khong kiem duoc van phai
        # hien ra, khong duoc lang.
        if any(e.get("tiep_trang_sau") for e in (d.get("phep_chua") or [])
               + (d.get("chan_doan") or [])):
            dem["cap"] += 1
            dem["noi_bang_doan_mo_chuong"] += 1
            continue
        la, fb = muc[-1], sau["muc"][0]
        suy = (la.get("so") == fb.get("so")
               and benh_cua(d, la) == benh_cua(sau, fb))
        chay = bool(la.get("tiep_trang_sau"))
        nhan = bool(sau.get("tiep_muc_truoc")) or bool(fb.get("tiep_muc_truoc"))
        dem["cap"] += 1
        dem["suy"] += suy
        dem["chay"] += chay
        dem["nhan"] += nhan
        if not (suy == chay == nhan):
            dem["lech"] += 1
            dem["cho_lech"].append(
                (p_pdf, sau["trang_pdf"], suy, chay, nhan,
                 la.get("so"), fb.get("so"))
            )
    return loi, dem


def main() -> int:
    lenh = sys.argv[1] if len(sys.argv) > 1 else "tinh_trang"
    if lenh == "kiem":
        bg = nap_ban_ghi()
        loi = [x for d in bg for x in kiem_mot(d)]
        loi_noi, dem = doi_chieu_noi_trang(bg)
        loi += loi_noi
        print(f"Kiem {len(bg)} ban ghi trang.")
        print(f"  noi trang: {dem['cap']} cap trang lien tiep · "
              f"SUY {dem['suy']} · CHAY {dem['chay']} · NHAN {dem['nhan']} · "
              f"ba dau hieu khong trung nhau {dem['lech']} cap "
              f"({dem['lech'] / dem['cap']:.1%})"
              + (f" · {dem['noi_bang_doan_mo_chuong']} cap noi bang doan mo "
                 f"chuong, khong so sanh duoc"
                 if dem["noi_bang_doan_mo_chuong"] else "")
              + (f" · {dem['qua_trang_mu']} cap cach nhau mot trang mu, "
                 f"khong so sanh duoc"
                 if dem["qua_trang_mu"] else "")
              + " - xem `doi_chieu_noi_trang`")
        for x in loi:
            print("  -", x)
        print("Dat." if not loi else f"\n{len(loi)} LOI.")
        return 1 if loi else 0
    if lenh == "tinh_trang":
        tinh_trang()
        return 0
    raise SystemExit("lenh: kiem | tinh_trang")


if __name__ == "__main__":
    sys.exit(main())
