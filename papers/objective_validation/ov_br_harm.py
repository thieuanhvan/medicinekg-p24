"""Post-hoc schema harmonisation of model-B page records (sua_doi_6, BR-9 to BR-11).

Added 27/12/2026 AFTER the first run on the main outputs, because the frozen loader stopped on B's P2 records.
The schema is learned from A's frozen page records of the same book (never from B, never from the results):

  BR-9  A key that is present in EVERY object of A at the same path (list indexes ignored) but missing in B's
        object is added with the empty value of A's type ("" for text, [] for lists, {} for objects).
        Exception (BR-11): a missing or non-integer item number ("so"), or a missing herb name ("vi" typed as text
        in A, e.g. HN cong_thuc items), makes the item unusable; the item is dropped (its facts count as not
        supported). Other integer keys that are missing or not integers (e.g. footnote markers) are left absent.
  BR-10 A value whose type differs from A's single type at that path is coerced mechanically: digit string -> int;
        text -> [text] when A has a list; list of text -> "; "-joined text when A has text; anything else that
        cannot be coerced -> the item is dropped (BR-11).
Values are never copied from A by this module; only empty values and type changes are written. Counts of every
action are returned for the report.
"""
from __future__ import annotations

import collections
import json
from pathlib import Path

SKIP_TOP = {"ghi_chu", "_tep"}


def _t(v):
    if isinstance(v, bool):
        return "bool"
    if isinstance(v, int):
        return "int"
    if isinstance(v, str):
        return "str"
    if isinstance(v, list):
        return "list"
    if isinstance(v, dict):
        return "dict"
    return "none"


def root(rec: dict) -> str:
    """Schema root: HN page records have different shapes per "phan", so their paths are keyed by it."""
    return f"<{rec.get('phan')}>" if "phan" in rec and "doan" in rec else ""


def learn(records: list[dict]) -> dict:
    """path -> {"n": objects seen, "keys": Counter(key -> times present), "types": {key: Counter(type)}}"""
    sch: dict = collections.defaultdict(lambda: {"n": 0, "keys": collections.Counter(), "types": collections.defaultdict(collections.Counter)})

    def walk(o, path):
        if isinstance(o, dict):
            s = sch[path]; s["n"] += 1
            for k, v in o.items():
                s["keys"][k] += 1; s["types"][k][_t(v)] += 1
                walk(v, f"{path}.{k}")
        elif isinstance(o, list):
            for x in o:
                walk(x, path + "[]")
    for r in records:
        walk(r, root(r))
    return sch


EMPTY = {"str": "", "list": [], "dict": {}}


def harmonise(rec: dict, sch: dict, cnt: collections.Counter) -> dict:
    def fix(o, path):
        """returns fixed object, or None to drop it"""
        if isinstance(o, dict):
            s = sch.get(path)
            if s and s["n"]:
                for k, c in s["keys"].items():
                    if k in SKIP_TOP or c < s["n"] or k in o:
                        continue
                    tys = s["types"][k]
                    ty = tys.most_common(1)[0][0] if len(tys) == 1 else None
                    if (ty == "int" and k == "so") or (k == "vi" and ty == "str"):
                        cnt[f"BR-11 drop item missing {path}.{k}"] += 1
                        return None
                    if ty == "int":
                        continue   # optional-looking integer (e.g. a footnote number): left absent
                    if ty in EMPTY:
                        o[k] = json.loads(json.dumps(EMPTY[ty])); cnt[f"BR-9 add empty {path}.{k}"] += 1
            out = {}
            for k, v in o.items():
                tys = s["types"].get(k) if s else None
                if tys and len(tys) == 1:
                    want = next(iter(tys)); have = _t(v)
                    if have != want and not (want == "none" or have == "none"):
                        if want == "int" and have == "str" and v.strip().isdigit():
                            v = int(v.strip()); cnt[f"BR-10 str->int {path}.{k}"] += 1
                        elif want == "list" and have == "str":
                            v = [v] if v else []; cnt[f"BR-10 str->list {path}.{k}"] += 1
                        elif want == "str" and have == "list" and all(isinstance(x, str) for x in v):
                            v = "; ".join(v); cnt[f"BR-10 list->str {path}.{k}"] += 1
                        elif want == "int" and k == "so":
                            cnt[f"BR-11 drop item bad int {path}.{k}"] += 1
                            return None
                        elif want == "int":
                            cnt[f"BR-10 drop key bad int {path}.{k}"] += 1
                            continue
                fv = fix(v, f"{path}.{k}")
                if fv is None and isinstance(v, (dict,)):
                    cnt[f"BR-11 drop key {path}.{k}"] += 1
                    continue
                out[k] = fv if fv is not None or v is None else v
            return out
        if isinstance(o, list):
            res = []
            for x in o:
                fx = fix(x, path + "[]")
                if fx is None and isinstance(x, dict):
                    continue
                res.append(fx if fx is not None else x)
            return res
        return o
    r = fix(rec, root(rec))
    return r


def learn_book(folder: Path) -> dict:
    recs = []
    for p in sorted(folder.glob("*.json")):
        try:
            d = json.loads(p.read_text(encoding="utf-8"))
        except Exception:
            continue
        if isinstance(d, dict):
            recs.append(d)
    return learn(recs)
