# -*- coding: utf-8 -*-
"""P24 objective validation, C1 (protocol section 3 + Amendment 1 S1): string match of each of the 425 facts
against the page text. C1b (primary) uses T_B = model B's raw transcription (pass P1); C1a (secondary) uses
T_A = the verbatim fields of A's page records, by class K1/K2/K3.

Per fact: the values to check (section 3.1), the class (3.3, computed from relation + book + whether T_A of the
unit is empty, before any matching), the event label in the entry and on the cited page (3.4), the true printed
page and the page distance.

DECISIONS:
  C1-1 Values: COMPOSED_OF = herb name (+ the edge quantity when the edge has one); TREATED_BY = indication label +
       formula name; HAS_SYMPTOM = symptom label; INDICATED_FOR = head herb + indication label; ENTERS/ACTS_ON =
       herb + meridian (alias table) (+ role verb bổ/tả/ôn/lương for ACTS_ON); VARIANT_OF = herbs of the variant
       formula that are not in the base formula (frozen COMPOSED_OF, compared at L1) + the edge condition;
       TMProhibition = the prohibited object: herb name, else full_name, else description. Every label first goes
       through ov_norm.strip_loader(); a label that is only loader structure is "structural" and not checked.
  C1-2 A quantity that ov_norm.parse_quantity() cannot read as one (number, unit) pair ("bằng nhau") is checked
       as text.
  C1-3 A fact with no checkable value gets the label "khong_co_gia_tri": it stays in the denominator and never
       counts as "khop" (conservative).
  C1-4 K1 candidates (NDTH COMPOSED_OF / TMProhibition / VARIANT_OF; HN ENTERS / ACTS_ON) whose T_A(entry) is
       empty fall to K2 (their value then comes from a loader-input field). K2 text for C1a ("loader string
       fidelity") = every string field of A's entry on the unit's pages (HN, HNTY, NDTH) or the Table VIII rows
       printed on the page (DTL bang8). K3 = DTL entry facts; counted, no C1a rate.
  C1-5 Pages of the scope without P1 text (missing image or B_thieu) are skipped; a fact none of whose scope pages
       has text gets "khong_kiem_duoc" and is reported apart, outside the C1b denominator (section 3.3, last line).
  C1-6 Meridian value: "khop" when an alias of the meridian occurs at L0/L1, "mot_phan/lech_dau" when it occurs
       only at L2; the role verb is a one-syllable value matched like any text.
  C1-7 Domain estimate for K1 (and for C1b without the khong_kiem_duoc facts): per stratum the domain size is
       N_h * d_h / n_h (d_h sampled facts in the domain), then ov_estimate.weighted().
"""
from __future__ import annotations

from collections import Counter, defaultdict

import ov_norm as N

MATCH, PARTIAL, NOTFOUND = "khop", "mot_phan", "khong_thay"
NOVALUE, UNCHECKABLE = "khong_co_gia_tri", "khong_kiem_duoc"
ROLE_VERB = {"bo": "bổ", "ta": "tả", "on": "ôn", "luong": "lương"}


# ---------------------------------------------------------------- values
def _txt(kind: str, s: str):
    t = N.strip_loader(s)
    return None if t is None else {"kind": kind, "text": t}


def values_of(fact: dict, edge: dict | None, nodes: dict, composed: dict | None = None) -> list[dict]:
    """Values to check for one fact (C1-1). `composed`: formula_id -> set of herb names (frozen COMPOSED_OF)."""
    rel = fact["quan_he"].split("·")[0]
    e = edge or {}
    out = []
    add = lambda v: v and out.append(v)
    if rel == "COMPOSED_OF":
        add(_txt("vi", fact["doi_tuong"]))
        q = (e.get("quantity") or "").strip()
        if q:
            pq = N.parse_quantity(q)
            out.append({"kind": "luong", "text": q, "q": pq} if pq else {"kind": "text", "text": q})
    elif rel == "TREATED_BY":
        add(_txt("chi_dinh", fact["chu_the"]))
        add(_txt("bai", fact["doi_tuong"]))
    elif rel == "HAS_SYMPTOM":
        add(_txt("trieu_chung", fact["doi_tuong"]))
    elif rel == "INDICATED_FOR" or rel == "LISTED_IN_INDEX_GROUP":
        add(_txt("vi", fact["chu_the"]))
        add(_txt("chi_dinh", fact["doi_tuong"]))
    elif rel in ("ENTERS_MERIDIAN", "ACTS_ON_MERIDIAN"):
        add(_txt("vi", fact["chu_the"]))
        k = N.meridian_key(fact["doi_tuong_id"], fact["doi_tuong"])
        if k:
            out.append({"kind": "kinh", "text": fact["doi_tuong"], "kinh": k})
        if rel == "ACTS_ON_MERIDIAN" and e.get("role") in ROLE_VERB:
            out.append({"kind": "vai", "text": ROLE_VERB[e["role"]]})
    elif rel == "VARIANT_OF":
        composed = composed or {}
        base = {N.norm_l1(x) for x in composed.get(fact["doi_tuong_id"], set())}
        for h in sorted(composed.get(fact["chu_the_id"], set())):
            if N.norm_l1(h) not in base:
                add(_txt("vi", h))
        c = (e.get("condition") or "").strip()
        if c:
            add(_txt("dieu_kien", c))
    elif rel == "TMProhibition":
        obj = ""
        if e.get("herb_id"):
            obj = nodes.get(e["herb_id"], {}).get("node_name", "")
        obj = obj or (e.get("full_name") or "").strip() or (e.get("description") or "").strip() or fact.get("doi_tuong", "")
        add(_txt("doi_tuong_cam", obj))
    return [v for v in out if v and v.get("text", "").strip()]


# ---------------------------------------------------------------- matching one value
class Text:
    """A text prepared at the three levels (syllable lists) plus its quantities."""
    def __init__(self, s: str):
        s = s or ""
        self.raw = s
        self.l0 = N.norm_l0(s).split()
        self.l1 = N.norm_l1(s).split()
        self.l2 = N.norm_l2(s).split()
        self.q = N.quantities(s)

    @property
    def empty(self):
        return not self.l0


def match_value(v: dict, T: Text) -> tuple[str, str]:
    """(label, sub-kind) for one value; sub-kind in {"", "lech_dau", "mot_phan_chu", "lech_luong"}."""
    if v["kind"] == "luong" and v.get("q"):
        num, unit = v["q"]
        if (num, unit) in T.q:
            return MATCH, ""
        if any(n == num or u == unit for n, u in T.q):
            return PARTIAL, "lech_luong"
        return NOTFOUND, ""
    if v["kind"] == "kinh":
        al = N.meridian_aliases(v["kinh"])
        if any(N.contains_seq(a, T.l1) or N.contains_seq(a, T.l0) for a in al):
            return MATCH, ""
        if any(N.contains_seq(N.strip_marks(" ".join(a)).split(), T.l2) for a in al):
            return PARTIAL, "lech_dau"
        return NOTFOUND, ""
    s0, s1, s2 = N.syl(v["text"], 0), N.syl(v["text"], 1), N.syl(v["text"], 2)
    if not s0:
        return NOTFOUND, ""
    if N.contains_seq(s0, T.l0) or N.contains_seq(s1, T.l1):
        return MATCH, ""
    if N.contains_seq(s2, T.l2):
        return PARTIAL, "lech_dau"
    k, run = N.longest_common_run(s1, T.l1)
    if k and k >= 0.5 * len(s1) and any(w not in N.FUNC for w in run):
        return PARTIAL, "mot_phan_chu"
    return NOTFOUND, ""


def event_label(labels: list[str]) -> str:
    if not labels:
        return NOVALUE
    if all(x == MATCH for x in labels):
        return MATCH
    if any(x == NOTFOUND for x in labels):
        return NOTFOUND
    return PARTIAL


def match_fact(values: list[dict], T: Text) -> dict:
    res = [match_value(v, T) for v in values]
    return {"label": event_label([r[0] for r in res]), "per_value": res,
            "subkinds": sorted({r[1] for r in res if r[0] == PARTIAL and r[1]})}


def true_page(values: list[dict], pages: list[tuple[int, Text]]):
    """pages: [(printed page, Text)] in reading order. Section 3.4: first page holding all values at "khop";
    else the page with most values at "khop", earliest on ties; else None."""
    if not values:
        return None
    best, best_n = None, 0
    for p, T in pages:
        if T is None or T.empty:
            continue
        n = sum(match_value(v, T)[0] == MATCH for v in values)
        if n == len(values):
            return p
        if n > best_n:
            best, best_n = p, n
    return best


# ---------------------------------------------------------------- class
K1_CAND = {("NDTH", "COMPOSED_OF"), ("NDTH", "TMProhibition"), ("NDTH", "VARIANT_OF"),
           ("HN", "ENTERS_MERIDIAN"), ("HN", "ACTS_ON_MERIDIAN")}


def k_class(book: str, rel: str, ta_nonempty: bool) -> str:
    r = rel.split("·")[0]
    if (book, r) in K1_CAND:
        return "K1" if ta_nonempty else "K2"
    if book == "DTL":
        return "K2" if rel in ("INDICATED_FOR·bang8", "LISTED_IN_INDEX_GROUP") else "K3"
    return "K2"


# ---------------------------------------------------------------- run on all facts
def run_c1(facts: list[dict], values: dict[str, list[dict]], unit_pages: dict[str, list[tuple[int, str]]],
           tb_page: dict[str, str | None], ta_unit: dict[str, str], ta_struct: dict[str, str]) -> list[dict]:
    """facts: ov_common.w2_facts(); values: row_id -> values_of(); unit_pages: unit_id -> [(printed, image)];
    tb_page: image -> P1 text (None when missing/B_thieu); ta_unit: unit_id -> T_A verbatim; ta_struct: unit_id ->
    K2 text. Returns one result row per fact."""
    Tcache = {}

    def T(img):
        if img not in Tcache:
            t = tb_page.get(img)
            Tcache[img] = Text(t) if t is not None else None
        return Tcache[img]

    entry_cache = {}
    out = []
    for f in facts:
        vals = values.get(f["row_id"], [])
        pages = unit_pages.get(f["unit_id"], [])
        ta = ta_unit.get(f["unit_id"], "")
        cls = k_class(f["sach"], f["quan_he"], bool(N.norm_l0(ta)))
        rec = {"row_id": f["row_id"], "sach": f["sach"], "quan_he": f["quan_he"], "unit_id": f["unit_id"], "class": cls,
               "n_values": len(vals)}
        # C1b, entry scope
        texts = [(p, T(img)) for p, img in pages]
        have = [t for _, t in texts if t is not None]
        if not have:
            rec["c1b_entry"] = UNCHECKABLE
        else:
            if f["unit_id"] not in entry_cache:
                entry_cache[f["unit_id"]] = Text("\n".join(t.raw for t in have))
            r = match_fact(vals, entry_cache[f["unit_id"]])
            rec["c1b_entry"], rec["c1b_entry_sub"] = r["label"], ";".join(r["subkinds"])
        # C1b, cited page scope
        ci = T(f["anh_trang"])
        if ci is None:
            rec["c1b_page"] = UNCHECKABLE
        else:
            r = match_fact(vals, ci)
            rec["c1b_page"], rec["c1b_page_sub"] = r["label"], ";".join(r["subkinds"])
        tp = true_page(vals, texts)
        rec["true_page"] = "" if tp is None else tp
        try:
            cited = int(str(f["trang"]).split("-")[0].split("–")[0])
        except ValueError:
            cited = None
        rec["page_distance"] = "" if (tp is None or cited is None) else tp - cited
        # C1a
        if cls == "K1":
            r = match_fact(vals, Text(ta))
            rec["c1a"], rec["c1a_sub"] = r["label"], ";".join(r["subkinds"])
        elif cls == "K2":
            r = match_fact(vals, Text(ta_struct.get(f["unit_id"], "")))
            rec["c1a"], rec["c1a_sub"] = r["label"], ";".join(r["subkinds"])
        else:
            rec["c1a"] = ""
        out.append(rec)
    return out


def domain_cells(rows: list[dict], strata: dict, in_domain, success) -> list[tuple]:
    """C1-7: cells (N_h * d_h / n_h, d_h, x_h) over strata; strata: (sach, quan_he) -> (N_h, n_h)."""
    d, x = Counter(), Counter()
    for r in rows:
        k = (r["sach"], r["quan_he"])
        if in_domain(r):
            d[k] += 1
            x[k] += bool(success(r))
    return [(Nh * d[k] / nh, d[k], x[k]) for k, (Nh, nh) in strata.items() if d[k] > 0]


def class_table(rows: list[dict]) -> dict:
    t = defaultdict(Counter)
    for r in rows:
        t[(r["sach"], r["quan_he"])][r["class"]] += 1
    return t
