# -*- coding: utf-8 -*-
"""P24 objective validation: the fixed text-normalisation rules of protocol section 2 (norm L0/L1/L2),
the quantity rule, the loader-label strip list, the 12-meridian alias table and the string distances
used by C1 (section 3.4), the adjudication score s(x) (section 4.6) and the alignment rules (section 4.5).

Written and tested on synthetic cases before any output of model B was read (protocol section 8, step 2).

DECISIONS (where the protocol is silent; each is the simplest conservative rule):
  N1  Tone-position table: the protocol lists the pairs "oà/òa ... uỵ/ụy"; we map the second form of each pair
      to the first (òa -> oà, ủy -> uỷ). Direction does not change any equality test.
  N2  Decimal numbers: before punctuation is replaced, a comma or dot between two digits becomes "." so that
      "0,5" and "0.5" stay one token. Applied to both sides of every comparison.
  N3  L1 i/y rule: a syllable made of one initial consonant cluster plus a single vowel i or y (with any tone)
      is mapped to i. "uy", "ay", "ây" never match because they have another vowel before y.
  N4  Quantity words: additive reading of the fixed table (mười hai = 12, hai lạng rưỡi = 2.5 lạng);
      "mươi" is not in the table, so "hai mươi" does not parse and the value is compared as text.
  N5  Meridian aliases: single-syllable organ names (phế, vị, tỳ, tâm, can, thận, đởm) are ambiguous in Vietnamese
      ("vị" = taste); they count only as "kinh X" or "X kinh". Two-syllable organ names and the hand/foot names
      (thủ thái âm ...) count alone.
  N6  Function words for partial-match kind (b): a fixed list FUNC below.
  N7  Normalised Levenshtein = edit distance / max(len a, len b) on the joined syllable string (characters).
      rapidfuzz (if installed) computes the same unit-cost distance; tests check it equals levenshtein_py.
"""
from __future__ import annotations

import re
import unicodedata

# ---------------------------------------------------------------- L0
PUNCT = ". , ; : ! ? ( ) [ ] { } \" ' « » “ ” ‘ ’ … – — - / *".split()
_PUNCT_RE = re.compile("[" + re.escape("".join(PUNCT)) + "]")
_FOOTNOTE_RE = re.compile(r"\(\s*\d{1,3}\s*\)")
_DEC_RE = re.compile(r"(?<=\d)[.,](?=\d)")
_SPLIT1 = re.compile(r"(\d)(?=[^\d\s.])")
_SPLIT2 = re.compile(r"(?<=[^\d\s.])(\d)")
TONE_PAIRS = [("oà", "òa"), ("oá", "óa"), ("oả", "ỏa"), ("oã", "õa"), ("oạ", "ọa"),
              ("oè", "òe"), ("oé", "óe"), ("oẻ", "ỏe"), ("oẽ", "õe"), ("oẹ", "ọe"),
              ("uỳ", "ùy"), ("uý", "úy"), ("uỷ", "ủy"), ("uỹ", "ũy"), ("uỵ", "ụy")]


def _nfc(s: str) -> str:
    return unicodedata.normalize("NFC", s or "")


def norm_l0(s: str) -> str:
    t = _nfc(s).lower()
    t = _FOOTNOTE_RE.sub(" ", t)
    t = _DEC_RE.sub("\x00", t)              # protect decimal separators (N2)
    t = _PUNCT_RE.sub(" ", t)
    t = t.replace("\x00", ".")
    t = _SPLIT1.sub(r"\1 ", t)
    t = _SPLIT2.sub(r" \1", t)
    for new, old in TONE_PAIRS:
        t = t.replace(old, new)
    return " ".join(t.split())


# ---------------------------------------------------------------- L1
_I_FORMS = {"y": "i", "ỳ": "ì", "ý": "í", "ỷ": "ỉ", "ỹ": "ĩ", "ỵ": "ị"}
_IY_SYL = re.compile(r"^(b|c|ch|d|đ|g|gh|h|k|kh|l|m|n|ng|ngh|nh|p|ph|r|s|t|th|tr|v|x)([iìíỉĩịyỳýỷỹỵ])$")


def _l1_syl(w: str) -> str:
    m = _IY_SYL.match(w)
    if m:
        v = m.group(2)
        return m.group(1) + _I_FORMS.get(v, v)
    return w


def norm_l1(s: str) -> str:
    return " ".join(_l1_syl(w) for w in norm_l0(s).split())


# ---------------------------------------------------------------- L2
def strip_marks(s: str) -> str:
    s = s.replace("đ", "d").replace("Đ", "D")
    return "".join(c for c in unicodedata.normalize("NFD", s) if not unicodedata.combining(c))


def norm_l2(s: str) -> str:
    return strip_marks(norm_l0(s))


NORM = {0: norm_l0, 1: norm_l1, 2: norm_l2}


def norm(s: str, level: int = 0) -> str:
    return NORM[level](s)


def syl(s: str, level: int = 0) -> list[str]:
    return norm(s, level).split()


def contains_seq(needle: list[str], hay: list[str]) -> bool:
    n = len(needle)
    if n == 0:
        return False
    first = needle[0]
    for i in range(len(hay) - n + 1):
        if hay[i] == first and hay[i:i + n] == needle:
            return True
    return False


def longest_common_run(a: list[str], b: list[str]) -> tuple[int, list[str]]:
    """Longest contiguous run of a that also occurs contiguously in b. Returns (length, run)."""
    best, run = 0, []
    if not a or not b:
        return 0, []
    pos = {}
    for j, w in enumerate(b):
        pos.setdefault(w, []).append(j)
    for i in range(len(a)):
        for j in pos.get(a[i], []):
            k = 0
            while i + k < len(a) and j + k < len(b) and a[i + k] == b[j + k]:
                k += 1
            if k > best:
                best, run = k, a[i:i + k]
    return best, run


FUNC = {"và", "với", "của", "các", "những", "cho", "thì", "thời", "là", "có", "không", "một", "trong", "ra", "vào",
        "lên", "xuống", "bằng", "để", "mà", "hoặc", "hay", "như", "sau", "khi", "lại", "đều", "cũng", "rồi", "nên",
        "đã", "sẽ", "được", "bị", "này", "ấy", "đó", "nào", "ở", "tại", "từ", "đến", "tới", "thêm", "bớt"}

# ---------------------------------------------------------------- quantities (protocol section 2)
NUM_WORDS = {"một": 1, "mốt": 1, "hai": 2, "ba": 3, "bốn": 4, "tư": 4, "năm": 5, "lăm": 5, "sáu": 6, "bảy": 7, "bẩy": 7,
             "tám": 8, "chín": 9, "mười": 10}
UNITS = ["đồng cân", "lạng", "chỉ", "phân", "li", "g", "gam", "gram", "mg", "kg", "ml", "lít", "thăng", "cáp", "bát", "chén",
         "thìa", "quả", "củ", "lát", "miếng", "nắm", "hột", "hạt", "con", "tép", "cái", "lá", "mililit"]
UNIT_CANON = {"gam": "g", "gram": "g", "mililit": "ml"}
_UNIT_SEQ = sorted(([u.split(), u] for u in UNITS), key=lambda x: -len(x[0]))


def _unit_at(toks: list[str], i: int):
    for parts, u in _UNIT_SEQ:
        if toks[i:i + len(parts)] == parts:
            return UNIT_CANON.get(u, u), len(parts)
    return None, 0


def _num_at(toks: list[str], i: int):
    """Number starting at toks[i] (digits or table words). Returns (value, n_tokens) or (None, 0)."""
    t = toks[i]
    if re.fullmatch(r"\d+(\.\d+)?", t):
        return float(t), 1
    val, k, seen = 0.0, i, False
    while k < len(toks):
        w = toks[k]
        if w in NUM_WORDS:
            val += NUM_WORDS[w]; seen = True
        elif w == "trăm" and seen:
            val = (val or 1) * 100
        elif w == "nửa":
            val += 0.5; seen = True
        else:
            break
        k += 1
    return (val, k - i) if seen else (None, 0)


def quantities(text: str) -> list[tuple[float, str]]:
    """All (number, unit) pairs in a text, after L0. "rưỡi" right after a unit adds 0.5."""
    toks = norm_l0(text).split()
    out, i = [], 0
    while i < len(toks):
        v, n = _num_at(toks, i)
        if v is None:
            i += 1
            continue
        u, m = _unit_at(toks, i + n) if i + n < len(toks) else (None, 0)
        if u is None:
            i += n
            continue
        j = i + n + m
        if j < len(toks) and toks[j] == "rưỡi":
            v += 0.5; j += 1
        out.append((v, u))
        i = j
    return out


def parse_quantity(text: str):
    q = quantities(text)
    return q[0] if len(q) == 1 else None


# ---------------------------------------------------------------- loader-made labels
STRIP_SUFFIX = [re.compile(p) for p in (r"\s*—\s*phương\s*\d*\s*$", r"\s*—\s*chỉ định.*$", r"\s*\(gia giảm:[^()]*\)\s*$")]
STRIP_PREFIX = [re.compile(p, re.I) for p in (r"^\s*Bài chữa\s+",)]
STRUCTURAL = [re.compile(p, re.I) for p in (r"^\s*phương\s*\d*\s*$", r"^\s*chương\s+\d+\b", r"^\s*$")]


def strip_loader(label: str) -> str | None:
    """Remove loader-made prefixes/suffixes; None when the label is only loader structure (not matched)."""
    s = _nfc(label or "").strip()
    changed = True
    while changed:
        changed = False
        for r in STRIP_SUFFIX + STRIP_PREFIX:
            t = r.sub("", s)
            if t != s:
                s, changed = t.strip(), True
    if any(r.match(s) for r in STRUCTURAL):
        return None
    return s


# ---------------------------------------------------------------- meridians
MERIDIANS = {  # key: (organ names that count alone, single-syllable organ names, hand/foot names)
    "PHE": ([], ["phế"], ["thủ thái âm"]),
    "DAI_TRUONG": (["đại trường"], [], ["thủ dương minh"]),
    "VI": ([], ["vị"], ["túc dương minh"]),
    "TY": ([], ["tỳ", "tì"], ["túc thái âm"]),
    "TAM": ([], ["tâm"], ["thủ thiếu âm"]),
    "TIEU_TRUONG": (["tiểu trường"], [], ["thủ thái dương"]),
    "BANG_QUANG": (["bàng quang"], [], ["túc thái dương"]),
    "THAN": ([], ["thận"], ["túc thiếu âm"]),
    "TAM_BAO": (["tâm bào", "bào lạc", "tâm bào lạc"], [], ["thủ quyết âm"]),
    "TAM_TIEU": (["tam tiêu"], [], ["thủ thiếu dương"]),
    "DOM": ([], ["đởm", "đảm"], ["túc thiếu dương"]),
    "CAN": ([], ["can"], ["túc quyết âm"]),
}
ROLE_WORDS = {"bo": ["bổ"], "ta": ["tả"], "on": ["ôn"], "luong": ["lương"]}


def meridian_aliases(key: str) -> list[list[str]]:
    alone, single, hf = MERIDIANS[key]
    al = [a for a in alone] + [h for h in hf]
    for s in single:
        al += [f"kinh {s}", f"{s} kinh"]
    return [norm_l1(a).split() for a in al]


def meridian_key(node_id: str, name: str = "") -> str | None:
    """Map a graph meridian node (KINH_...) or a printed name to one of the 12 keys."""
    t = "_" + strip_marks((node_id or "").upper()) + "_"
    for k in sorted(MERIDIANS, key=len, reverse=True):
        if f"_{k}_" in t or t.endswith(f"_{k}_"):
            return k
    s = norm_l1(name).split()
    for k in MERIDIANS:
        if any(contains_seq(a, s) for a in meridian_aliases(k)):
            return k
    for k, (alone, single, hf) in MERIDIANS.items():   # a bare printed name "Phế" (no "kinh") in a meridian cell
        if any(norm_l1(x).split() == s for x in single + alone):
            return k
    return None


# ---------------------------------------------------------------- distances
try:   # same distance (unit costs), C implementation; the pure-Python version below is the reference
    from rapidfuzz.distance import Levenshtein as _RF
except ImportError:   # pragma: no cover
    _RF = None


def levenshtein(a: str, b: str) -> int:
    if _RF is not None:
        return _RF.distance(a, b)
    return levenshtein_py(a, b)


def levenshtein_py(a: str, b: str) -> int:
    if a == b:
        return 0
    if len(a) < len(b):
        a, b = b, a
    prev = list(range(len(b) + 1))
    for i, ca in enumerate(a, 1):
        cur = [i]
        for j, cb in enumerate(b, 1):
            cur.append(min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + (ca != cb)))
        prev = cur
    return prev[-1]


def nlev(a: str, b: str) -> float:
    m = max(len(a), len(b))
    return levenshtein(a, b) / m if m else 0.0


def cer(hyp: str, ref: str) -> float:
    return levenshtein(hyp, ref) / len(ref) if ref else (0.0 if not hyp else 1.0)


def arbiter_score(x: str, text_syl: list[str]) -> float:
    """s(x): smallest normalised Levenshtein between norm_L1(x) and every window of the L1 page text whose
    syllable count is that of x, plus or minus one (section 4.6). 1.0 when nothing to compare."""
    xs = norm_l1(x).split()
    if not xs or not text_syl:
        return 1.0
    xj = " ".join(xs)
    best = 1.0
    n = len(xs)
    for w in (n - 1, n, n + 1):
        if w < 1 or w > len(text_syl):
            continue
        for i in range(len(text_syl) - w + 1):
            win = " ".join(text_syl[i:i + w])
            m = max(len(xj), len(win))
            if m and abs(len(xj) - len(win)) / m >= best:   # exact lower bound of nlev: cannot improve
                continue
            d = nlev(xj, win)
            if d < best:
                best = d
                if best == 0.0:
                    return 0.0
    return best


def adjudicate(a: str, b: str, text_syl: list[str], margin: float = 0.10, cap: float = 0.20) -> str:
    """'A' / 'B' / 'undecided' (section 4.6): winner has the smaller s, gap >= margin and s <= cap."""
    sa, sb = arbiter_score(a, text_syl), arbiter_score(b, text_syl)
    if sa + margin <= sb and sa <= cap:
        return "A"
    if sb + margin <= sa and sb <= cap:
        return "B"
    return "undecided"


def jaccard_l2(a: str, b: str) -> float:
    A, B = set(norm_l2(a).split()), set(norm_l2(b).split())
    return len(A & B) / len(A | B) if A and B else 0.0
