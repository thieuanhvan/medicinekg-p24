"""Daily dose of a herb monograph in grams (09/12/2026, KG enrichment layer 4).

Reads the 'Liều dùng' sentence of a monograph (Do Tat Loi `lieu_dung`, tracuuduoclieu.vn `dose_sentence`) and returns the first
oral dry amount in a weight unit, converted to grams with the same table as parse_dose.GAM (owner decision 16/09/2026:
1 can = 16 lang = 600 g; 1 lang = 10 dong can = 37.5 g; 1 dong can = 10 phan = 3.75 g; 1 phan = 10 ly = 0.375 g) plus
'chi' = 1 dong can (standard Vietnamese synonym). Volume / count units (ml, vien, qua, la ...) are not converted.

-> None when the sentence has no weight amount, else {"g_min", "g_max", "review"}; review is a ';'-joined list of reasons
(empty = clean): fresh_weight, external_use, child_dose, per_dose_not_per_day, several_parts, several_amounts,
ambiguous_unit_<u> ('phan' / 'dong' / 'ly' can also be non-weight words). The chosen amount is the first one without
fresh / external / child / per-dose flags; if every amount has one, the first amount is used and its flags are kept.
Pure function, no I/O: load_graph.py calls it for DTL_* and WEB_TCDL_* monograph nodes (TMHerb.dose_g_min / dose_g_max / dose_review).
"""
import re
import unicodedata

W = r"(?<![\wÀ-ỹ])"
E = r"(?![\wÀ-ỹ])"
GAM = {"cân": 600.0, "lạng": 37.5, "đồng cân": 3.75, "đồng": 3.75, "chỉ": 3.75, "phân": 0.375, "ly": 0.0375,
       "kg": 1000.0, "g": 1.0, "gam": 1.0, "gram": 1.0, "mg": 0.001}
UNIT_RE = r"(đồng cân|đồng|chỉ|phân|lạng|cân|kg|mg|gam|gram|g|ml|lít|giọt|viên|quả|lá|hạt|con|củ)"
NUM = r"(\d+(?:[.,]\d+)?)"
DOSE_RE = re.compile(NUM + r"(?:\s*(?:[-–—]|đến|tới)\s*" + NUM + r")?\s*" + UNIT_RE + E)
PART_WORDS = ("rễ", "lá", "hoa", "quả", "hạt", "vỏ", "thân", "cành", "củ", "toàn cây", "nhựa", "búp", "mầm", "nụ", "vỏ rễ", "vỏ thân", "lõi")


def _g(x: str, unit: str):
    f = GAM.get(unit)
    return None if f is None else round(float(x.replace(",", ".")) * f, 4)


def lieu_gam(van: str):
    t = " ".join(unicodedata.normalize("NFC", van or "").lower().split())
    if not t:
        return None
    amounts = []
    for seg in re.split(r";", t):
        part = next((p for p in sorted(PART_WORDS, key=len, reverse=True) if re.match(W + re.escape(p) + E, seg.strip())), "")
        for m in DOSE_RE.finditer(seg):
            a, b, u = m.group(1), m.group(2) or m.group(1), m.group(3)
            if GAM.get(u) is None:
                continue
            after = seg[m.end():m.end() + 25]
            fl = []
            if re.search(W + r"tươi" + E, seg): fl.append("fresh_weight")
            if re.search(r"dùng ngoài|bôi|đắp|xoa|ngâm rượu xoa", seg): fl.append("external_use")
            if re.search(r"trẻ em|trẻ con", seg): fl.append("child_dose")
            if re.match(r"\s*(/|một|mỗi)\s*lần", after): fl.append("per_dose_not_per_day")
            if u in ("phân", "đồng", "ly"): fl.append("ambiguous_unit_" + u)
            amounts.append({"g_min": _g(a, u), "g_max": _g(b, u), "part": part, "flags": fl})
    if not amounts:
        return None
    pick = next((d for d in amounts if not set(d["flags"]) & {"fresh_weight", "external_use", "child_dose", "per_dose_not_per_day"}), amounts[0])
    rv = list(pick["flags"])
    if len({d["part"] for d in amounts}) > 1: rv.append("several_parts")
    if len({(d["g_min"], d["g_max"]) for d in amounts}) > 1: rv.append("several_amounts")
    g_min, g_max = sorted((pick["g_min"], pick["g_max"]))
    return {"g_min": g_min, "g_max": g_max, "review": ";".join(rv)}


if __name__ == "__main__":
    for s in ("Ngày dùng 6-12 g dạng thuốc sắc.", "Ngày dùng 2-4 đồng cân.", "Dùng tươi 30-50 g giã đắp.", "Ngày 10 ml", ""):
        print(repr(s), "->", lieu_gam(s))
