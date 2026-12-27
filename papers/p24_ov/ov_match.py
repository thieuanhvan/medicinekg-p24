# -*- coding: utf-8 -*-
"""P24 objective validation: fact-level matching between a graph fact of A and a fact of B (B_F from pass P3, or
B_R from B's page records run through the loader), with the graph's own normalisation (wave-2 protocol section 7,
code p24_fix/recall_match.py, used unchanged through its ChuanHoa class and its object test).

A fact here is a dict with chu_the, doi_tuong, group (ov_common.rel_group) and, for graph facts, chu_the_id /
doi_tuong_id. `Matcher.pair(a, b)` says whether two facts are the same fact; `greedy()` is the one-to-one greedy
pairing of recall_match.khop_muc (score 1 + subject Jaccard).

DECISIONS:
  M1  Object end: recall_match rule unchanged (herb -> herb concept keys, symptom/indication -> symptom concept
      keys, meridian -> organ, formula / indication string -> syllable Jaccard (diacritics stripped) >= 0.5 or one
      contains the other).
  M2  Subject end ("hai đầu cùng khái niệm", section 4.5): when the subject is a herb (INDICATED_FOR,
      ENTERS_MERIDIAN, ACTS_ON_MERIDIAN) it must also match by herb concept keys. Other subjects are formula or
      indication labels, mostly made by the loader ("<title> — phương 2"); for them the shared entry is the
      subject constraint, as in recall_match (subject Jaccard only breaks ties). Stricter than recall_match for
      the three herb-subject relations.
  M3  CAM (prohibition): object = prohibited herb / thing (loai "vi" in recall_match); A's object text follows
      ov_c1.values_of() for TMProhibition.
"""
from __future__ import annotations

from collections import defaultdict

import ov_norm as N

SUBJECT_HERB = {"INDICATED_FOR", "ENTERS_MERIDIAN", "ACTS_ON_MERIDIAN"}


class Matcher:
    def __init__(self, rm, ch=None):
        """rm: the recall_match module (ov_common.registered_helpers()['rm']); ch: a ChuanHoa (built if None)."""
        self.rm = rm
        self.ch = ch or rm.ChuanHoa()
        self.LOAI = dict(rm.LOAI_DOI_TUONG)
        self._ka, self._kb = {}, {}
        self._ma, self._syl = {}, {}

    # cached copies of recall_match.ma() / jac() (same results, called millions of times)
    def ma(self, s):
        s = s or ""
        if s not in self._ma:
            self._ma[s] = self.rm.ma(s)
        return self._ma[s]

    def jac(self, a, b):
        A = self._syl.get(a)
        if A is None:
            A = self._syl[a] = {t for t in self.ma(a).split("_") if t}
        B = self._syl.get(b)
        if B is None:
            B = self._syl[b] = {t for t in self.ma(b).split("_") if t}
        return len(A & B) / len(A | B) if A and B else 0.0

    # concept keys -----------------------------------------------------------
    def keys_a(self, loai, node_id, name):
        k = (loai, node_id, name)
        if k not in self._ka:
            self._ka[k] = self.ch.do_thi(loai, node_id or "", name or "") if node_id else self.ch.nguoi(loai, name or "")
        return self._ka[k]

    def keys_b(self, loai, name):
        k = (loai, name)
        if k not in self._kb:
            self._kb[k] = self.ch.nguoi(loai, name or "")
        return self._kb[k]

    def _str_same(self, a, b):
        jo = self.jac(a, b)
        x, y = self.ma(a), self.ma(b)
        return jo >= 0.5 or bool(x and y and (x in y or y in x)), jo

    def obj_same(self, a: dict, b: dict):
        loai = self.LOAI.get(a["group"], "chuoi")
        if loai == "chuoi":
            return self._str_same(a["doi_tuong"], b["doi_tuong"])
        ka = self.keys_a(loai, a.get("doi_tuong_id"), a["doi_tuong"])
        kb = self.keys_a(loai, b.get("doi_tuong_id"), b["doi_tuong"]) if b.get("doi_tuong_id") else self.keys_b(loai, b["doi_tuong"])
        return bool(ka & kb), self.jac(a["doi_tuong"], b["doi_tuong"])

    def subj_same(self, a: dict, b: dict, group: str | None = None) -> bool:
        g = group or a["group"]
        if g in SUBJECT_HERB:
            ka = self.keys_a("vi", a.get("chu_the_id"), a["chu_the"])
            kb = self.keys_a("vi", b.get("chu_the_id"), b["chu_the"]) if b.get("chu_the_id") else self.keys_b("vi", b["chu_the"])
            return bool(ka & kb)
        return True

    def pair(self, a: dict, b: dict) -> bool:
        if a["group"] != b["group"]:
            return False
        return self.obj_same(a, b)[0] and self.subj_same(a, b)

    def ends_same_any_rel(self, a: dict, b: dict) -> bool:
        """Same end pair whatever the relation (E2): object by the rule of A's relation, subject as M2."""
        bb = dict(b, group=a["group"])
        return self.obj_same(a, bb)[0] and self.subj_same(a, bb, a["group"]) and self.subj_same(bb, a, b["group"])

    def near(self, a: dict, b: dict) -> bool:
        """Near pair (section 5.2): same relation group, object Jaccard >= 0.3."""
        return a["group"] == b["group"] and self.jac(a["doi_tuong"], b["doi_tuong"]) >= 0.3

    # one-to-one -------------------------------------------------------------
    def greedy(self, A: list[dict], B: list[dict]):
        """One-to-one greedy pairing (recall_match.khop_muc order: score = 1 + subject Jaccard, stable)."""
        cand = []
        for i, a in enumerate(A):
            for j, b in enumerate(B):
                if self.pair(a, b):
                    cand.append((1 + self.jac(a["chu_the"], b["chu_the"]), i, j))
        cand.sort(key=lambda x: -x[0])
        ua, ub, out = set(), set(), []
        for d, i, j in cand:
            if i in ua or j in ub:
                continue
            ua.add(i); ub.add(j); out.append((i, j, d))
        return out


def dice(n_pairs: int, na: int, nb: int):
    return {"a_in_b": n_pairs / na if na else float("nan"), "b_in_a": n_pairs / nb if nb else float("nan"),
            "dice": 2 * n_pairs / (na + nb) if (na + nb) else float("nan")}


def align_entries(a_entries: list[dict], b_entries: list[dict]) -> dict:
    """Section 4.5 entry alignment. Each entry: {"id", "book", "pages": set[int], "no": str, "title": str}.
    First (book, shared page, same entry number; ties between candidates broken by title Jaccard, then order); then, for the rest, title syllable Jaccard at L2 >= 0.5 on a
    shared page (highest Jaccard first). Returns {a_id: b_id}."""
    out, used = {}, set()
    by = defaultdict(list)
    for b in b_entries:
        by[b["book"]].append(b)
    for a in a_entries:   # same number on a shared page; several (two chapters on one page): best title Jaccard
        c = [b for b in by[a["book"]] if b["id"] not in used and a["no"] and str(a["no"]) == str(b["no"]) and a["pages"] & b["pages"]]
        if c:
            b = max(c, key=lambda b: (N.jaccard_l2(a["title"], b["title"]), -c.index(b)))
            out[a["id"]] = b["id"]; used.add(b["id"])
    cand = []
    for a in a_entries:
        if a["id"] in out:
            continue
        for b in by[a["book"]]:
            if b["id"] in used or not (a["pages"] & b["pages"]):
                continue
            j = N.jaccard_l2(a["title"], b["title"])
            if j >= 0.5:
                cand.append((-j, a["id"], b["id"]))
    for _, ai, bi in sorted(cand):
        if ai in out or bi in used:
            continue
        out[ai] = bi; used.add(bi)
    return out


def align_values(A: list[str], B: list[str], thr: float = 0.2):
    """Section 4.5: values aligned by normalised Levenshtein at L1 <= 0.2, greedy one-to-one (smallest first,
    then A order, then B order). Returns [(i, j, d)]."""
    a1 = [N.norm_l1(x) for x in A]
    b1 = [N.norm_l1(x) for x in B]
    cand = []
    for i, x in enumerate(a1):
        for j, y in enumerate(b1):
            if not x or not y:
                continue
            if abs(len(x) - len(y)) > thr * max(len(x), len(y)):   # exact lower bound: nlev > thr
                continue
            d = N.nlev(x, y)
            if d <= thr:
                cand.append((d, i, j))
    cand.sort()
    ua, ub, out = set(), set(), []
    for d, i, j in cand:
        if i in ua or j in ub:
            continue
        ua.add(i); ub.add(j); out.append((i, j, d))
    return out
