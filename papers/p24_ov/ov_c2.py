# -*- coding: utf-8 -*-
"""P24 objective validation, C2 (protocol section 4 + Amendment 1 S2, S7, S8; Amendment 2 A5).

  support()          fact f of the 425 is supported by a reference (B_F or B_R) when the reference has a fact in the
                     same unit with the same relation group and both ends the same concept (ov_match.Matcher.pair).
  error_type()       E1..E5 for a fact that is not supported, in the registered order, first rule that holds.
  arbiter            s(x) and the A/B/undecided rule with T_C (ov_norm.arbiter_score / adjudicate).
  relation_matrix()  A relation x reference relation for every aligned end pair.
  dice_units()       A vs reference fact sets on aligned units.
  closed / open fields on page records (A vs B's P2): closed_items(), open_values().
  s7_calibration()   arbiter noise test on the 12 calibration pages.
  h2()               weighted estimates: raw, after adjudication (primary unless S7 flags the book), upper bound.

DECISIONS:
  C2-1 Primary reference per stratum: B_R for NDTH/HN/HNTY, B_F for DTL (S2). If B_R could not be built (ov_br
       failure), the primary falls back to B_F for those strata and this is written into the report.
  C2-2 Units: B_F is produced per registered P3 unit, so a B_F unit is aligned to the A unit by construction;
       a unit whose P3 record is B_thieu has no reference facts (its facts are "not supported", section 7).
  C2-3 E1 "s >= 0.35 on T_C of every page of the entry": a value v qualifies when min over the unit's pages of
       s(v) >= 0.35 and v does not occur at L2 in T_B(entry). Pages without T_C are skipped; with no T_C page at all
       E1 cannot hold. E1 holds when at least one value qualifies.
  C2-4 E3 "one end the same concept, the other end normalised Levenshtein <= 0.2": compared at L1 on the raw end
       strings; the arbiter compares the two differing strings on each page's T_C and keeps the page with the
       smallest score of the two (min over pages, then the rule). For a herb-subject relation either end may
       differ; for other relations only the object (the subject is constrained by the entry, ov_match M2).
  C2-5 E4 "same fact in another entry on the same pages": another unit that shares at least one image.
  C2-6 E5 "value printed but B silent": every value of f is "khop" in T_B(entry) or has min s <= 0.20 on T_C, and
       the reference has no near fact (same relation group, object Jaccard >= 0.3) in the unit.
       A fact matching none of E1..E5 is "E0" (unclassified) and counts as not supported.
  C2-7 Relation matrix: each A fact is paired with the reference facts of its unit with the same end pair
       (any relation); if one has A's relation group, the cell is (A, same), else the first in B's order.
       Unpaired A facts go to column "(none)".
  C2-8 Closed fields on page records (A vs B's P2, entries aligned by ov_match.align_entries, formulas inside an
       aligned entry aligned by order, herb lines by ov_match.align_values):
         route (each code of the book's closed list, per formula; NDTH, HNTY), entry has a prohibition (NDTH:
         any cam_ky / cam_ky_muc; HNTY: kieng; HN: none in the schema), formula is a variant (HN: "goc" present),
         herb line has a quantity (HN, HNTY), meridian membership (HN kinh pages: herb x 12 meridians) and the
         acting role as four binary items bo/ta/on/luong per (herb, meridian), the cell of each aligned value
         (5 binary items: thanh_phan, chi_dinh, cong_dung, loi_cam, khac).
       The pooled index concatenates all binary items; the bootstrap cluster is the page image.
  C2-9 Open fields: herb name, quantity, title, indication, condition. Rates over A values (an A value without an
       aligned B value counts as unequal) at L0/L1 and at L2; median CER over aligned pairs (B vs A).
  C2-10 S7: reference values = frozen-graph values of facts printed on the calibration page (herb names and
        quantities of COMPOSED_OF, labels of TREATED_BY / HAS_SYMPTOM / INDICATED_FOR) that occur contiguously at
        L0 in B's P1 of that page; dedup by L0 string; sample <= 100 per book with random.Random(20261105).sample on
        the sorted list. Noise (i) tone: one syllable (rng) gets another tone (rng among the other five);
        (ii) herb names only: one syllable replaced by a different syllable from the sorted syllable set of the
        graph's herb names; (iii) quantities only: one digit replaced by another digit. One rng for the whole book,
        used in value order then noise order.
  C2-11 A book with no S7 trial (no reference value on its calibration pages) is flagged like a book that fails
        S7: its primary index uses pre-adjudication support (conservative; the arbiter is uncalibrated there).
"""
from __future__ import annotations

import random
import statistics
import unicodedata
from collections import Counter, defaultdict

import ov_estimate as E
import ov_norm as N
from ov_c1 import MATCH, Text, match_value

E1_S = 0.35
E5_S = 0.20


# ---------------------------------------------------------------- support
def support(fact: dict, ref: list[dict] | None, M) -> bool:
    if not ref:
        return False
    return any(M.pair(fact, b) for b in ref)


def min_s(value_text: str, tc_pages: list[list[str]]) -> float | None:
    ss = [N.arbiter_score(value_text, t) for t in tc_pages if t]
    return min(ss) if ss else None


def adjudicate_pages(a: str, b: str, tc_pages: list[list[str]]) -> str:
    """C2-4: arbiter on the page where the pair scores best."""
    pages = [t for t in tc_pages if t]
    if not pages:
        return "undecided"
    sa = min(N.arbiter_score(a, t) for t in pages)
    sb = min(N.arbiter_score(b, t) for t in pages)
    if sa + 0.10 <= sb and sa <= 0.20:
        return "A"
    if sb + 0.10 <= sa and sb <= 0.20:
        return "B"
    return "undecided"


def error_type(fact: dict, values: list[dict], ref: list[dict] | None, other_unit_refs: list[dict], M,
               tb_entry: Text | None, tc_pages: list[list[str]]):
    """Returns (code, extra) with code in E1..E5 / E0; extra = {"winner": A/B/undecided} for E3."""
    ref = ref or []
    # E1
    for v in values:
        s = min_s(v["text"], tc_pages)
        if s is not None and s >= E1_S:
            in_tb = tb_entry is not None and N.contains_seq(N.syl(v["text"], 2), tb_entry.l2)
            if not in_tb:
                return "E1", {}
    # E2
    for b in ref:
        if b["group"] != fact["group"] and M.ends_same_any_rel(fact, b):
            return "E2", {}
    # E3
    for b in ref:
        if b["group"] != fact["group"]:
            continue
        obj_ok = M.obj_same(fact, b)[0]
        subj_ok = M.subj_same(fact, b)
        if subj_ok and not obj_ok:
            a_s, b_s = fact["doi_tuong"], b["doi_tuong"]
        elif obj_ok and not subj_ok and fact["group"] in ("INDICATED_FOR", "ENTERS_MERIDIAN", "ACTS_ON_MERIDIAN"):
            a_s, b_s = fact["chu_the"], b["chu_the"]
        else:
            continue
        if N.nlev(N.norm_l1(a_s), N.norm_l1(b_s)) <= 0.2:
            return "E3", {"winner": adjudicate_pages(a_s, b_s, tc_pages), "a": a_s, "b": b_s}
    # E4
    for b in other_unit_refs:
        if M.pair(fact, b):
            return "E4", {}
    # E5
    if values:
        printed = True
        for v in values:
            ok = tb_entry is not None and match_value(v, tb_entry)[0] == MATCH
            if not ok:
                s = min_s(v["text"], tc_pages)
                ok = s is not None and s <= E5_S
            if not ok:
                printed = False
                break
        if printed and not any(M.near(fact, b) for b in ref):
            return "E5", {}
    return "E0", {}


def supported_after(raw: bool, etype: str, extra: dict) -> bool:
    """Section 4.7: after adjudication, E3 won by A and E5 count as supported."""
    return raw or etype == "E5" or (etype == "E3" and extra.get("winner") == "A")


def supported_upper(raw: bool, etype: str, extra: dict) -> bool:
    return supported_after(raw, etype, extra) or (etype == "E3" and extra.get("winner") == "undecided")


# ---------------------------------------------------------------- relation matrix, Dice
def relation_matrix(A_by_unit: dict[str, list[dict]], R_by_unit: dict[str, list[dict] | None], M) -> Counter:
    t = Counter()
    for u, A in A_by_unit.items():
        R = R_by_unit.get(u) or []
        for a in A:
            hits = [b for b in R if M.ends_same_any_rel(a, b)]
            if not hits:
                t[(a["group"], "(none)")] += 1
            elif any(b["group"] == a["group"] for b in hits):
                t[(a["group"], a["group"])] += 1
            else:
                t[(a["group"], hits[0]["group"])] += 1
    return t


def dice_units(A_by_unit, R_by_unit, M) -> dict:
    m = na = nb = 0
    per = {}
    for u, A in A_by_unit.items():
        R = R_by_unit.get(u)
        if R is None:
            continue
        p = M.greedy(A, R)
        per[u] = (len(p), len(A), len(R))
        m += len(p); na += len(A); nb += len(R)
    from ov_match import dice
    return {"pooled": dice(m, na, nb), "n_pairs": m, "n_a": na, "n_b": nb, "per_unit": per}


# ---------------------------------------------------------------- H2 estimates
def h2(rows: list[dict], strata: dict, flagged_books: set[str], col_raw="sup_raw", col_after="sup_after",
       col_upper="sup_upper") -> dict:
    """rows: one per fact with sach, quan_he and the three booleans. strata: (sach, quan_he) -> (N_h, n_h).
    Primary = after adjudication, except in S7-flagged books where it is the raw value."""
    def cells(fn):
        x = Counter(); d = Counter()
        for r in rows:
            k = (r["sach"], r["quan_he"]); d[k] += 1; x[k] += bool(fn(r))
        return [(strata[k][0], d[k], x[k]) for k in strata if d[k]]
    prim = lambda r: r[col_raw] if r["sach"] in flagged_books else r[col_after]
    out = {}
    for name, fn in (("raw", lambda r: r[col_raw]), ("after", lambda r: r[col_after]), ("primary", prim),
                     ("upper", lambda r: r[col_upper])):
        w = E.weighted(cells(fn))
        x = sum(bool(fn(r)) for r in rows)
        out[name] = dict(weighted=w, unweighted=E.wilson(x, len(rows)), x=x, n=len(rows))
    return out


def h2_by_book(rows, strata, flagged):
    return {b: h2([r for r in rows if r["sach"] == b], {k: v for k, v in strata.items() if k[0] == b}, flagged)
            for b in sorted({r["sach"] for r in rows})}


def s8_subset(rows: list[dict], strata: dict, flagged: set[str]):
    """S8: the facts drawn fresh on 06/10 (dot == '2'); W_h renormalised over strata with >= 1 new fact."""
    new = [r for r in rows if str(r.get("dot")) == "2"]
    have = {(r["sach"], r["quan_he"]) for r in new}
    sub = {k: v for k, v in strata.items() if k in have}
    Ntot = sum(v[0] for v in strata.values())
    missing = {k: v[0] / Ntot for k, v in strata.items() if k not in have}
    return {"n": len(new), "est": h2(new, sub, flagged), "strata_without_new": missing}


# ---------------------------------------------------------------- page-record fields (A vs B's P2)
ROUTES = {"NDTH": ["bo", "chuom", "cuu", "dan", "dap", "ngam", "nhet", "nho", "phun", "rac", "rua", "tam", "thoi", "uong", "xoa", "xong"],
          "HNTY": ["an", "boi", "boi_huyet", "bop", "chuom", "cuu", "dan", "dap", "diem_mat", "ngam", "nho_mat", "nho_mui", "nho_tai",
                   "nut_mui", "phet_hong", "rac", "rit", "thoi_mui", "thoi_tai", "uong", "xat", "xoa", "xong", "xong_mui"]}
CELLS = ("thanh_phan", "chi_dinh", "cong_dung", "loi_cam", "khac")
_CELL_OF = {"vi": "thanh_phan", "ten": "thanh_phan", "cong_thuc": "thanh_phan", "them": "thanh_phan", "bot": "thanh_phan",
            "tieu_de": "chi_dinh", "chi_dinh": "chi_dinh", "benh": "chi_dinh", "chi_dinh_them": "chi_dinh",
            "cong_dung": "cong_dung", "tac_dung": "cong_dung",
            "cam_ky": "loi_cam", "kieng": "loi_cam", "cam_ky_muc": "loi_cam"}


def entries_of(book: str, rec: dict) -> list[dict]:
    """Entries of one page record: NDTH muc[], HN doan[] (phuong pages: the page itself is one formula), HNTY phuong[]."""
    if not isinstance(rec, dict):
        return []
    if book == "NDTH":
        return [m for m in rec.get("muc") or [] if isinstance(m, dict)]
    if book == "HN":
        return [d for d in rec.get("doan") or [] if isinstance(d, dict)]
    if book == "HNTY":
        return [p for p in rec.get("phuong") or [] if isinstance(p, dict)]
    return []


def entry_title(book: str, e: dict) -> str:
    return str(e.get("tieu_de") or e.get("ten") or e.get("chi_dinh") or "")


def formulas_of(book: str, e: dict) -> list[dict]:
    if book == "NDTH":
        return [p for p in e.get("phuong") or [] if isinstance(p, dict)]
    return [e]


def herb_lines(book: str, f: dict) -> list[tuple[str, str]]:
    """(herb name, quantity text) of one formula."""
    if book == "NDTH":
        return [(v if isinstance(v, str) else str(v.get("ten", "")), "") for v in f.get("vi") or [] if isinstance(v, (str, dict))]
    if book == "HN":
        return [(str(v.get("vi", "")), str(v.get("luong", "") or "")) for v in f.get("cong_thuc") or [] if isinstance(v, dict)]
    if book == "HNTY":
        return [(str(v.get("ten", "")), str(v.get("luong", "") or "")) for v in f.get("vi") or [] if isinstance(v, dict)]
    return []


def routes_of(book: str, f: dict) -> set:
    r = f.get("duong_dung")
    if isinstance(r, str):
        return {r}
    if isinstance(r, list):
        return {str(x) for x in r}
    return set()


def has_prohibition(book: str, e: dict) -> bool:
    if book == "NDTH":
        return bool(e.get("cam_ky_muc")) or any(bool(p.get("cam_ky")) for p in formulas_of(book, e))
    if book == "HNTY":
        return bool(str(e.get("kieng") or "").strip())
    return False


def leaves(obj, path=()):
    """(string, cell) leaves of an entry, cell from the nearest known key on the path (C2-8)."""
    out = []
    if isinstance(obj, dict):
        for k, v in obj.items():
            if k in ("nguyen_van", "buoc", "ghi_chu"):
                continue
            out += leaves(v, path + (k,))
    elif isinstance(obj, list):
        for v in obj:
            out += leaves(v, path)
    elif isinstance(obj, str) and obj.strip():
        cell = next((_CELL_OF[k] for k in reversed(path) if k in _CELL_OF), "khac")
        out.append((obj.strip(), cell))
    return out


def meridian_items(rec: dict) -> dict:
    """HN kinh pages: {(herb L1, meridian key): set(roles)} from kinh[].thuoc."""
    out = defaultdict(set)
    for k in (rec or {}).get("kinh") or []:
        if not isinstance(k, dict):
            continue
        mk = N.meridian_key("", f"kinh {k.get('tang_phu') or ''}") or N.meridian_key("", str(k.get("ten") or ""))
        if not mk:
            continue
        th = k.get("thuoc") or {}
        for role in ("bo", "ta", "on", "luong", "dan_kinh"):
            for h in th.get(role) or []:
                h1 = N.norm_l1(str(h).replace("(đi lên)", "").replace("(đi xuống)", ""))
                if h1:
                    out[(h1, mk)].add(role)
    return out


def closed_items(book: str, recA: dict, recB: dict, page_id: str, align_entries_fn, align_values_fn) -> list[tuple]:
    """Binary items (field, page_id, a, b) for one page (C2-8)."""
    items = []
    EA, EB = entries_of(book, recA), entries_of(book, recB)
    ea = [{"id": i, "book": book, "pages": {0}, "no": str(e.get("so", "")), "title": entry_title(book, e)} for i, e in enumerate(EA)]
    eb = [{"id": i, "book": book, "pages": {0}, "no": str(e.get("so", "")), "title": entry_title(book, e)} for i, e in enumerate(EB)]
    amap = align_entries_fn(ea, eb)
    for ia, ib in amap.items():
        A, B = EA[ia], EB[ib]
        if book in ("NDTH", "HNTY"):
            items.append(("loi_cam", page_id, int(has_prohibition(book, A)), int(has_prohibition(book, B))))
        FA, FB = formulas_of(book, A), formulas_of(book, B)
        for fa, fb in zip(FA, FB):
            if book in ROUTES:
                ra, rb = routes_of(book, fa), routes_of(book, fb)
                for code in ROUTES[book]:
                    items.append(("duong_dung", page_id, int(code in ra), int(code in rb)))
            if book == "HN":
                items.append(("bien_the", page_id, int(bool(fa.get("goc"))), int(bool(fb.get("goc")))))
            if book in ("HN", "HNTY"):
                la, lb = herb_lines(book, fa), herb_lines(book, fb)
                for i, j, _ in align_values_fn([x[0] for x in la], [x[0] for x in lb]):
                    items.append(("co_luong", page_id, int(bool(la[i][1].strip())), int(bool(lb[j][1].strip()))))
        la, lb = leaves(A), leaves(B)
        for i, j, _ in align_values_fn([x[0] for x in la], [x[0] for x in lb]):
            for c in CELLS:
                items.append(("o_gia_tri", page_id, int(la[i][1] == c), int(lb[j][1] == c)))
    if book == "HN":
        ma, mb = meridian_items(recA), meridian_items(recB)
        herbs = sorted({h for h, _ in ma} | {h for h, _ in mb})
        for h in herbs:
            for k in N.MERIDIANS:
                a, b = ma.get((h, k), set()), mb.get((h, k), set())
                items.append(("kinh_quy", page_id, int(bool(a)), int(bool(b))))
                if a or b:
                    for role in ("bo", "ta", "on", "luong"):
                        items.append(("vai_kinh", page_id, int(role in a), int(role in b)))
    return items


def open_values(book: str, recA: dict, recB: dict, align_entries_fn, align_values_fn) -> list[tuple]:
    """(field, a, b or None) for one page (C2-9)."""
    out = []
    EA, EB = entries_of(book, recA), entries_of(book, recB)
    ea = [{"id": i, "book": book, "pages": {0}, "no": str(e.get("so", "")), "title": entry_title(book, e)} for i, e in enumerate(EA)]
    eb = [{"id": i, "book": book, "pages": {0}, "no": str(e.get("so", "")), "title": entry_title(book, e)} for i, e in enumerate(EB)]
    amap = align_entries_fn(ea, eb)
    for ia, A in enumerate(EA):
        B = EB[amap[ia]] if ia in amap else None
        out.append(("tieu_de", entry_title(book, A), entry_title(book, B) if B is not None else None))
        if book in ("HN", "HNTY"):
            out.append(("chi_dinh", str(A.get("chi_dinh") or ""), str(B.get("chi_dinh") or "") if B is not None else None))
        FA = formulas_of(book, A)
        FB = formulas_of(book, B) if B is not None else []
        for n, fa in enumerate(FA):
            fb = FB[n] if n < len(FB) else None
            la = herb_lines(book, fa)
            lb = herb_lines(book, fb) if fb is not None else []
            al = {i: j for i, j, _ in align_values_fn([x[0] for x in la], [x[0] for x in lb])}
            for i, (h, q) in enumerate(la):
                j = al.get(i)
                out.append(("ten_vi", h, lb[j][0] if j is not None else None))
                if q.strip():
                    out.append(("luong", q, lb[j][1] if j is not None else None))
            for g in fa.get("gia_giam") or []:
                if isinstance(g, dict) and g.get("dieu_kien"):
                    gb = None
                    if fb is not None:
                        cands = [str(x.get("dieu_kien") or "") for x in fb.get("gia_giam") or [] if isinstance(x, dict)]
                        al2 = align_values_fn([str(g["dieu_kien"])], cands)
                        gb = cands[al2[0][1]] if al2 else None
                    out.append(("dieu_kien", str(g["dieu_kien"]), gb))
    return [x for x in out if str(x[1]).strip()]


def open_summary(vals: list[tuple]) -> dict:
    by = defaultdict(list)
    for f, a, b in vals:
        by[f].append((a, b))
    res = {}
    for f, ps in sorted(by.items()):
        n = len(ps)
        eq01 = sum(1 for a, b in ps if b is not None and (N.norm_l0(a) == N.norm_l0(b) or N.norm_l1(a) == N.norm_l1(b)))
        eq2 = sum(1 for a, b in ps if b is not None and N.norm_l2(a) == N.norm_l2(b))
        cers = [N.cer(N.norm_l0(b), N.norm_l0(a)) for a, b in ps if b is not None]
        res[f] = {"n": n, "aligned": len(cers), "eq_l01": eq01 / n if n else float("nan"), "eq_l2": eq2 / n if n else float("nan"),
                  "median_cer": statistics.median(cers) if cers else float("nan")}
    return res


def closed_summary(items: list[tuple]) -> dict:
    """Per field and pooled: agree() + page-cluster bootstrap CI of kappa, AC1, PABAK, po."""
    res = {}
    groups = defaultdict(list)
    for f, page, a, b in items:
        groups[f].append((page, (a, b)))
        groups["(gop)"].append((page, (a, b)))
    for f, its in sorted(groups.items()):
        g = E.agree([x[1][0] for x in its], [x[1][1] for x in its])
        ci = E.agree_boot_all(its)
        res[f] = {"agree": g, "ci": ci, "n_pages": len({p for p, _ in its})}
    return res


# ---------------------------------------------------------------- S7 arbiter calibration
TONES = ["", "\u0300", "\u0301", "\u0309", "\u0303", "\u0323"]
_TONE_SET = set(TONES[1:])
_VOWELS = set("aăâeêioôơuưy")


def _groups(syl: str):
    gs = []
    for c in unicodedata.normalize("NFD", syl):
        if unicodedata.combining(c) and gs:
            gs[-1].append(c)
        else:
            gs.append([c])
    return gs


def _set_tone(syl: str, tone: str) -> str:
    """Give one syllable another tone (C2-10, noise kind i). Keeps the old tone position; a syllable without a tone
    gets it on the vowel with a modifier, else on the last vowel when the syllable ends in a consonant, else on the
    second-to-last vowel of a vowel cluster, else on the only vowel."""
    gs = _groups(syl)
    pos = next((i for i, g in enumerate(gs) if any(c in _TONE_SET for c in g)), None)
    gs = [[c for c in g if c not in _TONE_SET] for g in gs]
    vow = [i for i, g in enumerate(gs) if g[0].lower() in "aeiouy"]
    if not vow:
        return syl
    if pos is None:
        mod = [i for i in vow if len(gs[i]) > 1]
        if mod:
            pos = mod[-1]
        elif len(vow) == 1:
            pos = vow[0]
        elif vow[-1] < len(gs) - 1:
            pos = vow[-1]
        else:
            pos = vow[-2]
    if tone:
        gs[pos].append(tone)
    return unicodedata.normalize("NFC", "".join("".join(g) for g in gs))


def tone_of(syl: str) -> str:
    return next((c for c in unicodedata.normalize("NFD", syl) if c in _TONE_SET), "")


def noise_tone(v: str, rng: random.Random) -> str | None:
    s = v.split()
    idx = [i for i, w in enumerate(s) if any(unicodedata.normalize("NFD", c)[0].lower() in _VOWELS for c in w)]
    if not idx:
        return None
    i = idx[rng.randrange(len(idx))]
    cur = tone_of(s[i])
    other = [t for t in TONES if t != cur]
    s[i] = _set_tone(s[i], other[rng.randrange(len(other))])
    return " ".join(s)


def noise_syllable(v: str, rng: random.Random, vocab: list[str]) -> str | None:
    s = v.split()
    if not s or not vocab:
        return None
    i = rng.randrange(len(s))
    cand = [w for w in vocab if w != N.norm_l0(s[i])]
    if not cand:
        return None
    s[i] = cand[rng.randrange(len(cand))]
    return " ".join(s)


def noise_digit(v: str, rng: random.Random) -> str | None:
    pos = [i for i, c in enumerate(v) if c.isdigit()]
    if not pos:
        return None
    i = pos[rng.randrange(len(pos))]
    other = [d for d in "0123456789" if d != v[i]]
    return v[:i] + other[rng.randrange(len(other))] + v[i + 1:]


def s7_calibration(per_book: dict[str, list[tuple[str, str, str, list[str]]]], herb_vocab: list[str],
                   seed: int = E.SEED, cap: int = 100, threshold: float = 0.10, books=("NDTH", "HN", "HNTY", "DTL")) -> dict:
    """per_book: book -> [(value, kind in {vi, luong, nhan}, page image, T_C syllables L1)] (already filtered to
    values occurring at L0 in B's P1 of the page). Returns per book: counts by noise kind and pooled,
    Wilson CIs, n values, flag (noisy chosen >= threshold)."""
    out = {}
    for book in sorted(set(per_book) | set(books)):
        vals = sorted(per_book.get(book, []), key=lambda x: (N.norm_l0(x[0]), x[2]))
        seen, uniq = set(), []
        for v in vals:
            k = N.norm_l0(v[0])
            if k not in seen:
                seen.add(k); uniq.append(v)
        rng = random.Random(seed)
        pick = uniq if len(uniq) <= cap else rng.sample(uniq, cap)
        cnt = defaultdict(Counter)
        for val, kind, img, tc in pick:
            trials = [("tone", noise_tone(val, rng))]
            if kind == "vi":
                trials.append(("syllable", noise_syllable(val, rng, herb_vocab)))
            if kind == "luong":
                trials.append(("digit", noise_digit(val, rng)))
            for nk, noisy in trials:
                if not noisy or N.norm_l1(noisy) == N.norm_l1(val):
                    continue
                r = N.adjudicate(val, noisy, tc)
                lab = {"A": "true", "B": "noisy"}.get(r, "undecided")
                cnt[nk][lab] += 1
                cnt["(gop)"][lab] += 1
        res = {}
        for nk, c in cnt.items():
            n = sum(c.values())
            res[nk] = {k: (c[k], E.wilson(c[k], n)) for k in ("true", "noisy", "undecided")} | {"n": n}
        pooled = cnt["(gop)"]
        n = sum(pooled.values())
        out[book] = {"n_values": len(pick), "n_available": len(uniq), "by_kind": res,
                     "flag": bool(n == 0 or pooled["noisy"] / n >= threshold)}
    return out
