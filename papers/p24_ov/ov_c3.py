# -*- coding: utf-8 -*-
"""P24 objective validation, C3 (protocol section 5 + Amendment 1 S9, S10): deterministic recall.

Per entry: reference R = B_F (pass P3) minus fabricated facts; matching to the graph's facts of the entry with the
registered one-to-one greedy rule (p24_fix/recall_match.khop_muc, called unchanged); near pairs (same relation,
object Jaccard >= 0.3) adjudicated with T_C (section 4.6 rule).

DECISIONS:
  C3-1 Fabricated B fact (section 5.2, "E1 reversed"): both of its strings (subject, object) have min over the
       entry's T_C pages of s >= 0.35 and neither occurs at L2 in T_A(entry). No T_C page: never fabricated.
       T_A of HNTY / DTL entries is empty, so there T_C alone decides.
  C3-2 Near pair: graph fact k (unmatched) and R fact h (unmatched), same relation, object Jaccard >= 0.3.
       Arbiter on the two object strings: A (graph's reading) wins -> h counts as matched (the graph holds the
       printed fact, B misread); B wins -> not matched; undecided -> not matched and counted as "chưa phân xử".
       Pairs are taken in recall_match's candidate order (highest Jaccard first), each k and h once.
  C3-3 Lexical recall (secondary): herb names = graph herb vocabulary (data/vocab/herb_variants.csv ten_goc /
       ten_chuan with a concept) of >= 2 syllables (one-syllable names collide with common words); meridians =
       ov_norm alias table. An occurrence in T_B(entry) at L1 whose concept has no COMPOSED_OF (herb) or
       ENTERS_MERIDIAN / ACTS_ON_MERIDIAN (meridian) fact in the entry is a candidate miss. Occurrences are counted
       once per (entry, concept).
  C3-4 B_R recall: reference = the B_R facts aligned to the entry (ov_br.units_of_br), same matcher, no
       fabrication filter and no adjudication (it isolates transcription omissions, section 5.2).
  C3-5 Bootstrap by entry: statistic = sum matched / sum |R| over the resampled entries (Chapman: sum of N^).
"""
from __future__ import annotations

from collections import Counter, defaultdict

import ov_estimate as E
import ov_norm as N
from ov_c2 import adjudicate_pages, min_s


def as_h(facts: list[dict], rm) -> list[tuple]:
    """B facts -> recall_match H tuples (idx, chu_the, rel_goc, rel, doi_tuong, line)."""
    out = []
    for f in facts:
        rc = rm.rel_chuan(f["quan_he"])
        if not rc:
            continue
        out.append((len(out), f["chu_the"], f["quan_he"], rc, f["doi_tuong"], f"{f['chu_the']} | {f['quan_he']} | {f['doi_tuong']}"))
    return out


def prepare_k(K: list[dict], rm, ch) -> list[dict]:
    out = []
    for r in K:
        r = dict(r)
        r["_rel"] = "CAM" if r["quan_he"] == "TMProhibition" else r["quan_he"].split("·")[0]
        if r["_rel"] == "LISTED_IN_INDEX_GROUP":
            r["_rel"] = "INDICATED_FOR"
        r["_khoa"] = ch.do_thi(rm.LOAI_DOI_TUONG[r["_rel"]], r.get("doi_tuong_id", ""), r["doi_tuong"])
        out.append(r)
    return out


def fabricated(h: tuple, tc_pages: list[list[str]], ta_l2: list[str]) -> bool:
    for s in (h[1], h[4]):
        v = min_s(s, tc_pages)
        if v is None or v < 0.35:
            return False
        if N.contains_seq(N.syl(s, 2), ta_l2):
            return False
    return True


def recall_entry(B: list[dict] | None, K: list[dict], rm, ch, tc_pages, ta_text: str = "") -> dict:
    """One entry. K = graph facts prepared by prepare_k(). Returns counts and the unmatched graph facts."""
    if B is None:
        return {"b_thieu": True, "n1": len(K), "nB": 0, "nR": 0, "auto_all": 0, "auto_R": 0, "adj_A": 0, "adj_B": 0,
                "adj_und": 0, "fab": 0, "matched_R": 0, "unmatched_k": list(range(len(K)))}
    H = as_h(B, rm)
    cap_all, _ = rm.khop_muc(H, K, ch)
    ta_l2 = N.norm_l2(ta_text).split()
    fab = {h[0] for h in H if fabricated(h, tc_pages, ta_l2)}
    R = [h for h in H if h[0] not in fab]
    R = [(i, *h[1:]) for i, h in enumerate(R)]
    cap, gan = rm.khop_muc(R, K, ch)
    used_h = {hi for hi, _, _ in cap}
    used_k = {kj for _, kj, _ in cap}
    a_win = b_win = und = 0
    cand = sorted(((-jj, hi, kj) for hi, lst in gan.items() for kj, jj in lst), key=lambda x: (x[0], x[1], x[2]))
    for _, hi, kj in cand:
        if hi in used_h or kj in used_k:
            continue
        w = adjudicate_pages(K[kj]["doi_tuong"], R[hi][4], tc_pages)
        used_h.add(hi)
        if w == "A":
            used_k.add(kj); a_win += 1
        elif w == "B":
            b_win += 1
        else:
            und += 1
    return {"b_thieu": False, "n1": len(K), "nB": len(H), "nR": len(R), "auto_all": len(cap_all), "auto_R": len(cap),
            "adj_A": a_win, "adj_B": b_win, "adj_und": und, "fab": len(fab), "matched_R": len(cap) + a_win,
            "m_chapman": len(cap) + a_win, "unmatched_k": [j for j in range(len(K)) if j not in used_k],
            "R": R}


def recall_summary(per: dict[str, dict], book_of: dict[str, str]) -> dict:
    """Per book and pooled: primary recall (Wilson + entry bootstrap), lower bound, Chapman, entry-weighted."""
    out = {}
    books = sorted({book_of[e] for e in per}) + ["(gop)"]
    for b in books:
        es = [e for e in per if b == "(gop)" or book_of[e] == b]
        ok = [e for e in es if not per[e]["b_thieu"]]
        x = sum(per[e]["matched_R"] for e in ok); n = sum(per[e]["nR"] for e in ok)
        lx = sum(per[e]["auto_all"] for e in ok); ln = sum(per[e]["nB"] for e in ok)
        items = [(e, (per[e]["matched_R"], per[e]["nR"])) for e in ok]
        ratio = lambda xs: (sum(a for a, _ in xs) / sum(c for _, c in xs)) if sum(c for _, c in xs) else None
        boot = E.cluster_boot(items, ratio)
        ch = {e: E.chapman(per[e]["n1"], per[e]["nR"], per[e]["m_chapman"]) for e in ok}
        Nhat = sum(ch.values())
        n1 = sum(per[e]["n1"] for e in ok)
        cboot = E.cluster_boot([(e, ch[e]) for e in ok], lambda xs: sum(xs))
        ew = [per[e]["matched_R"] / per[e]["nR"] for e in ok if per[e]["nR"]]
        ewboot = E.cluster_boot([(e, per[e]["matched_R"] / per[e]["nR"]) for e in ok if per[e]["nR"]],
                                lambda xs: sum(xs) / len(xs) if xs else None)
        out[b] = {"entries": len(es), "b_thieu": len(es) - len(ok), "R": n, "matched": x, "recall": E.wilson(x, n), "boot": boot,
                  "lower": E.wilson(lx, ln), "fabricated": sum(per[e]["fab"] for e in ok),
                  "adj": (sum(per[e]["adj_A"] for e in ok), sum(per[e]["adj_B"] for e in ok), sum(per[e]["adj_und"] for e in ok)),
                  "chapman": Nhat, "chapman_boot": cboot, "cov_graph": n1 / Nhat if Nhat else float("nan"),
                  "cov_B": n / Nhat if Nhat else float("nan"),
                  "entry_weighted": sum(ew) / len(ew) if ew else float("nan"), "entry_weighted_boot": ewboot}
    return out


def h4(summary: dict) -> str:
    p = summary["(gop)"]["recall"][0]
    if p != p:
        return "khong_tinh_duoc"
    return "truot" if p < 0.60 else "yeu" if p < 0.70 else "dat"


def lexical(tb_text: str, K: list[dict], herb_names: dict[str, set], ch) -> dict:
    """C3-3. herb_names: L1 name (>= 2 syllables) -> concept keys. Returns occurrences and candidate misses."""
    t = N.norm_l1(tb_text).split()
    have_h = set()
    have_k = set()
    for k in K:
        if k["_rel"] == "COMPOSED_OF":
            have_h |= k["_khoa"]
        if k["_rel"] in ("ENTERS_MERIDIAN", "ACTS_ON_MERIDIAN"):
            mk = N.meridian_key(k.get("doi_tuong_id", ""), k["doi_tuong"])
            if mk:
                have_k.add(mk)
    maxlen = max((len(x.split()) for x in herb_names), default=0)
    occ_h, miss_h = set(), set()
    for i in range(len(t)):
        for L in range(2, maxlen + 1):
            w = " ".join(t[i:i + L])
            if w in herb_names:
                c = frozenset(herb_names[w])
                occ_h.add(c)
                if not (herb_names[w] & have_h):
                    miss_h.add(c)
    occ_k = {k for k in N.MERIDIANS if any(N.contains_seq(a, t) for a in N.meridian_aliases(k))}
    return {"herb_occ": len(occ_h), "herb_miss": len(miss_h), "kinh_occ": len(occ_k), "kinh_miss": len(occ_k - have_k)}
