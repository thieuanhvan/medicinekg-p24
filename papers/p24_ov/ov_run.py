# -*- coding: utf-8 -*-
"""P24 objective validation, step 6 of protocol section 8: run C1, C2, C3 on the outputs of model B and write the
results (labels and numbers only, no book text) plus the filled report.

  python -I -X utf8 ov_run.py --run <outputs/main_<model>> [--calib-run <outputs/calib_<model>>]
                              [--fallback-run <P1 of the second candidate>] [--out <dir>] [--no-br]

Inputs other than the run directories: the frozen root (ov_common.FROZEN), c2_inputs/, p24_fix/, T_C.
Outputs (default OV/results_<YYYYMMDD_HHMM>/): c1_facts.csv, c2_facts.csv, c3_entries.csv, results.json,
report_ov.md (ov_report.py).

DECISIONS:
  R-1 Arbiter fallback (section 7): per book, CER of T_C against B's P1 on that book's calibration pages, pooled
      (sum of edit distances / sum of P1 lengths, both at L0). CER > 0.30: that book's T_C is replaced by the P1
      text of --fallback-run; without --fallback-run the book's adjudication is treated like an S7 flag
      (primary index uses pre-adjudication support) and the report says so.
  R-2 [[OV_RESOLUTION]] and rule 6 pool two kinds of A/B disagreements: E3 cases of the 425 (primary reference)
      and open-field value pairs (A vs B's P2) that are aligned but differ at L1, each adjudicated on its page's T_C.
  R-4 --s7-only runs S7 and the CER check from the calibration run alone, so they can be recorded as an amendment
      before the main-run outputs are opened (Amendment 3, B1).
  R-3 R1 pairs (section 4.7): R1 = R1_nghia_dung == "yes"; "B_F support" = B_F support after adjudication;
      "C1b" = khop in the entry. Facts outside a pair's domain (C1b khong_kiem_duoc) are left out of that pair.
"""
from __future__ import annotations

import argparse
import json
import statistics
import sys
import time
from collections import Counter, defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import ov_br  # noqa: E402
import ov_c1  # noqa: E402
import ov_c2  # noqa: E402
import ov_c3  # noqa: E402
import ov_common as C  # noqa: E402
import ov_estimate as E  # noqa: E402
import ov_match  # noqa: E402
import ov_norm as N  # noqa: E402


def a_fact(f: dict, vals: list[dict] | None = None) -> dict:
    """Graph fact -> matcher dict. TMProhibition object = the C1 object value (C1-1)."""
    rel = f["quan_he"]
    g = C.rel_group(rel if rel != "TMProhibition" else "TMProhibition")
    d = {"chu_the": f["chu_the"], "chu_the_id": f.get("chu_the_id", ""), "doi_tuong": f["doi_tuong"],
         "doi_tuong_id": f.get("doi_tuong_id", ""), "group": g, "quan_he": rel, "fact_key": f.get("fact_key", "")}
    if g == "CAM" and vals:
        v = next((x for x in vals if x["kind"] == "doi_tuong_cam"), None)
        if v:
            d["doi_tuong"], d["doi_tuong_id"] = v["text"], ""
    return d


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--run", required=True)
    ap.add_argument("--calib-run", default="")
    ap.add_argument("--fallback-run", default="")
    ap.add_argument("--out", default="")
    ap.add_argument("--br-work", default="./p24_local/br_work")
    ap.add_argument("--no-br", action="store_true")
    ap.add_argument("--s7-only", action="store_true", help="only the S7 arbiter calibration and the T_C/P1 CER on the 12 "
                    "calibration pages (reads --calib-run, never the main run); writes s7.json and stops")
    a = ap.parse_args(argv)
    t0 = time.time()
    out = Path(a.out) if a.out else C.OV / f"results_{time.strftime('%Y%m%d_%H%M')}"
    out.mkdir(parents=True, exist_ok=True)
    R = {"run": a.run, "calib_run": a.calib_run or a.run, "fallback_run": a.fallback_run, "frozen": str(C.FROZEN)}
    R["frozen_hash_known_diffs"] = C.check_frozen()

    facts = C.w2_facts()
    U = C.units()
    pages = C.page_table()
    UF = C.unit_frame_facts()
    nodes = C.nodes()
    eidx = C.edge_index()
    H = C.registered_helpers()
    rm = H["rm"]
    M = ov_match.Matcher(rm)
    composed = defaultdict(set)
    for r in C.table("COMPOSED_OF"):
        if r.get("record_status") == "active":
            composed[r["source_id"]].add(nodes.get(r["target_id"], {}).get("node_name", r["target_id"]))
    frame = {(r["sach"], r["quan_he"]): (int(r["N_h"]), int(r["n_h"])) for r in C.read_csv(C.P24FIX / "page_check_w2_frame.csv")}
    if a.s7_only:
        crun = C.BRun(Path(a.calib_run or a.run))
        calib = C.read_csv(C.C2IN / "calib_pages.csv")
        s7 = ov_c2.s7_calibration(s7_inputs(crun, calib, H, nodes, eidx), herb_syllables(nodes))
        cer = {}
        for b in C.BOOKS:
            num = den = 0
            for r in calib:
                p1, tc = crun.raw_text(r["image"]), C.tc_text(r["image"])
                if r["book"] == b and p1 is not None and tc is not None:
                    ref = N.norm_l0(p1)
                    num += N.levenshtein(N.norm_l0(tc), ref); den += len(ref)
            cer[b] = num / den if den else None
        (out / "s7.json").write_text(json.dumps(clean({"s7": s7, "cer_tc_vs_p1": cer}), ensure_ascii=False, indent=1, default=_json),
                                     encoding="utf-8")
        print(f"S7 only -> {out / 's7.json'}")
        return 0
    brun = C.BRun(Path(a.run))
    crun = C.BRun(Path(a.calib_run)) if a.calib_run else brun
    R["b_counts"] = {"P1": len(brun.p1), "P2": len(brun.p2), "P3": len(brun.p3),
                     "B_thieu": {p: sum(1 for r in getattr(brun, p.lower()).values() if r.get("status") != "ok") for p in ("P1", "P2", "P3")}}
    first = next(iter(brun.p1.values()), {})
    R["model"] = {k: first.get(k) for k in ("model", "revision", "backend", "vllm_version", "max_new_tokens")}

    # ---------------- texts
    def printed_of(img):
        return pages.get(img, {}).get("printed_l") or []
    unit_pages = {uid: [(printed_of(i)[0] if printed_of(i) else 0, i) for i in u["images_l"]] for uid, u in U.items()}
    all_imgs = sorted({i for u in U.values() for i in u["images_l"]} | {f["anh_trang"] for f in facts})
    tb = {i: brun.raw_text(i) for i in all_imgs}

    # arbiter fallback (R-1)
    calib = C.read_csv(C.C2IN / "calib_pages.csv")
    cer_book, tc_override, arb_unusable = {}, {}, set()
    for b in C.BOOKS:
        num = den = 0
        for r in calib:
            if r["book"] != b:
                continue
            p1, tc = crun.raw_text(r["image"]), C.tc_text(r["image"])
            if p1 is None or tc is None:
                continue
            ref = N.norm_l0(p1)
            num += N.levenshtein(N.norm_l0(tc), ref); den += len(ref)
        cer_book[b] = num / den if den else None
        if cer_book[b] is not None and cer_book[b] > 0.30:
            if a.fallback_run:
                fb = C.BRun(Path(a.fallback_run))
                tc_override[b] = fb
            else:
                arb_unusable.add(b)
    R["arbiter"] = {"cer_tc_vs_p1": cer_book, "fallback_books": sorted(tc_override), "unusable_books": sorted(arb_unusable)}

    def tc_syl(img, book):
        if book in tc_override:
            t = tc_override[book].raw_text(img)
        else:
            t = C.tc_text(img)
        return N.norm_l1(t).split() if t else []
    tc_unit = {uid: [tc_syl(i, u["book"]) for i in u["images_l"]] for uid, u in U.items()}

    # T_A per unit
    bang8 = C.read_csv(C.FROZEN / "data/sources/books/dtl/bang_tra_benh.csv")
    ta_unit, ta_struct = {}, {}
    for uid, u in U.items():
        book = u["book"]
        no = uid.split("|")[4] if uid.startswith("E|") else ""
        nv, st = [], []
        for img in u["images_l"]:
            p = C.record_path(img)
            if p is None or not p.exists():
                continue
            rec = json.loads(p.read_text(encoding="utf-8"))
            if no:
                nv += C.verbatim_of_entry(book, rec, no)
                ents = [e for e in ov_c2.entries_of(book, rec) if str(e.get("so", "")).strip() == no]
            else:
                nv += C.verbatim_of_page(book, rec)
                ents = ov_c2.entries_of(book, rec)
            for e in ents:
                st += [s for s, _ in ov_c2.leaves(e)]
            if book in ("NDTH", "HNTY") and isinstance(rec, dict) and rec.get("benh"):
                st.append(str(rec["benh"]))
        if book == "DTL" and u["kind"] == "bang8_page":
            nums = {Path(i).stem.split("-")[1].lstrip("0") for i in u["images_l"]}
            st += [f"{r['nhom_ten']} {r['ten_vi']}" for r in bang8 if r["pdf_bang"].lstrip("0") in nums]
        ta_unit[uid] = "\n".join(nv)
        ta_struct[uid] = "\n".join(st)

    # ---------------- C1
    print(f"[{time.time() - t0:7.1f} s] C1", flush=True)
    values = {f["row_id"]: ov_c1.values_of(f, eidx.get(f["frozen_key"]), nodes, composed) for f in facts}
    c1 = ov_c1.run_c1(facts, values, unit_pages, tb, ta_unit, ta_struct)
    c1_by = {r["row_id"]: r for r in c1}
    strata = {k: v for k, v in frame.items()}
    c1res = {}
    for scope in ("c1b_entry", "c1b_page"):
        dom = lambda r, s=scope: r[s] != ov_c1.UNCHECKABLE
        c1res[scope] = {
            "match": E.weighted(ov_c1.domain_cells(c1, strata, dom, lambda r, s=scope: r[s] == ov_c1.MATCH)),
            "partial": E.weighted(ov_c1.domain_cells(c1, strata, dom, lambda r, s=scope: r[s] == ov_c1.PARTIAL)),
            "notfound": E.weighted(ov_c1.domain_cells(c1, strata, dom, lambda r, s=scope: r[s] == ov_c1.NOTFOUND)),
            "counts": Counter(r[scope] for r in c1),
            "partial_subkinds": Counter(k for r in c1 for k in (r.get(scope + "_sub") or "").split(";") if k),
            "by_book": {b: Counter(r[scope] for r in c1 if r["sach"] == b) for b in C.BOOKS},
        }
    c1res["c1a_K1"] = E.weighted(ov_c1.domain_cells(c1, strata, lambda r: r["class"] == "K1", lambda r: r["c1a"] == ov_c1.MATCH))
    c1res["c1a_K2_fidelity"] = E.weighted(ov_c1.domain_cells(c1, strata, lambda r: r["class"] == "K2", lambda r: r["c1a"] == ov_c1.MATCH))
    c1res["class_table"] = {f"{k[0]}|{k[1]}": dict(v) for k, v in ov_c1.class_table(c1).items()}
    dist = defaultdict(list)
    for r in c1:
        if r["page_distance"] != "":
            dist[r["sach"]].append(int(r["page_distance"]))
    c1res["page_distance"] = {b: dict(Counter(v)) for b, v in dist.items()}
    dtl_muc = [r for r in c1 if r["sach"] == "DTL" and r["quan_he"] == "INDICATED_FOR·muc" and r["c1b_entry"] != ov_c1.UNCHECKABLE]
    share = []
    for r in dtl_muc:
        vs = [v for v in values[r["row_id"]] if v["kind"] == "chi_dinh"]
        texts = [tb.get(i) for _, i in unit_pages.get(r["unit_id"], []) if tb.get(i) is not None]
        if vs and texts:
            share.append(ov_c1.match_value(vs[0], ov_c1.Text("\n".join(texts)))[0] == ov_c1.MATCH)
    c1res["dtl_verbatim_share"] = E.wilson(sum(share), len(share)) + (len(share),)
    h1a = c1res["c1a_K1"]
    c1res["H1a"] = "khong_tinh_duoc" if not h1a else ("truot" if h1a["p"] < 0.90 else "yeu" if h1a["p"] < 0.95 else "dat")
    R["c1"] = c1res

    # ---------------- B_R
    print(f"[{time.time() - t0:7.1f} s] B_R", flush=True)
    br_info = None
    BR_units = {}
    if not a.no_br:
        br_info = ov_br.build_br(brun, Path(a.br_work))
        if br_info.get("facts") is not None:
            BR_units = ov_br.units_of_br(br_info["facts"], U, ov_match.align_entries)
    R["br"] = {k: (v if k != "facts" else (len(v) if v is not None else None)) for k, v in (br_info or {}).items() if k != "pdf"}
    br_ok = bool(BR_units)

    # ---------------- C2
    print(f"[{time.time() - t0:7.1f} s] C2", flush=True)
    BF = {uid: brun.facts(uid) for uid in U}
    img_units = defaultdict(set)
    for uid, u in U.items():
        for i in u["images_l"]:
            img_units[i].add(uid)

    def others(uid, refs):
        o = set()
        for i in U[uid]["images_l"]:
            o |= img_units[i]
        o.discard(uid)
        return [b for x in sorted(o) for b in (refs.get(x) or [])]

    tbT = {uid: (ov_c1.Text("\n".join(tb[i] for _, i in unit_pages[uid] if tb.get(i) is not None))
                 if any(tb.get(i) is not None for _, i in unit_pages[uid]) else None) for uid in U}
    s7 = ov_c2.s7_calibration(s7_inputs(crun, calib, H, nodes, eidx), herb_syllables(nodes))
    flagged = {b for b, v in s7.items() if v["flag"]} | arb_unusable
    R["s7"] = s7
    rows2 = []
    e3_cases = []
    for f in facts:
        vals = values[f["row_id"]]
        A = a_fact(f, vals)
        uid = f["unit_id"]
        rec = {"row_id": f["row_id"], "sach": f["sach"], "quan_he": f["quan_he"], "dot": f["dot"], "unit_kind": U[uid]["kind"]}
        for tag, refs in (("bf", BF), ("br", BR_units)):
            if tag == "br" and (not br_ok or f["sach"] == "DTL"):
                continue
            ref = refs.get(uid)
            raw = ov_c2.support(A, ref, M)
            et, ex = ("", {}) if raw else ov_c2.error_type(A, vals, ref, others(uid, refs), M, tbT[uid], tc_unit[uid])
            rec[f"{tag}_raw"], rec[f"{tag}_etype"], rec[f"{tag}_winner"] = raw, et, ex.get("winner", "")
            rec[f"{tag}_after"] = ov_c2.supported_after(raw, et, ex)
            rec[f"{tag}_upper"] = ov_c2.supported_upper(raw, et, ex)
        prim = "br" if (br_ok and f["sach"] != "DTL") else "bf"
        rec["primary_ref"] = prim
        for k in ("raw", "etype", "winner", "after", "upper"):
            rec[f"sup_{k}"] = rec[f"{prim}_{k}"]
        if rec["sup_etype"] == "E3":
            e3_cases.append(rec["sup_winner"])
        rows2.append(rec)
    c2res = {"primary": ov_c2.h2(rows2, strata, flagged), "by_book": ov_c2.h2_by_book(rows2, strata, flagged),
             "flagged_books": sorted(flagged), "primary_note": "B_R for NDTH/HN/HNTY, B_F for DTL" if br_ok else "B_R not built: B_F everywhere"}
    bf_rows = [dict(r, sup_raw=r["bf_raw"], sup_after=r["bf_after"], sup_upper=r["bf_upper"]) for r in rows2]
    c2res["bf_all"] = ov_c2.h2(bf_rows, strata, flagged)
    c2res["s8_new206"] = ov_c2.s8_subset(rows2, strata, flagged)
    c2res["etypes"] = {"primary": Counter(r["sup_etype"] for r in rows2 if not r["sup_raw"]),
                       "bf": Counter(r["bf_etype"] for r in rows2 if not r["bf_raw"]),
                       "by_stratum": {f"{k[0]}|{k[1]}": dict(Counter(r["sup_etype"] for r in rows2 if (r["sach"], r["quan_he"]) == k and not r["sup_raw"]))
                                      for k in strata}}
    c2res["a5_page_units"] = Counter((r["sup_after"]) for r in rows2 if r["unit_kind"] != "entry")
    c2res["b_thieu_units"] = sorted(uid for uid, v in BF.items() if v is None)
    A_units = {uid: [a_fact(x, ov_c1.values_of(x, eidx.get(x["fact_key"]), nodes, composed)) for x in fs] for uid, fs in UF.items()}
    c2res["relation_matrix_bf"] = {f"{k[0]}>{k[1]}": v for k, v in ov_c2.relation_matrix(A_units, BF, M).items()}
    if br_ok:
        A3 = {u: v for u, v in A_units.items() if U[u]["book"] != "DTL"}
        c2res["relation_matrix_br"] = {f"{k[0]}>{k[1]}": v for k, v in ov_c2.relation_matrix(A3, BR_units, M).items()}
    primary_ref = {u: (BR_units.get(u) if (br_ok and U[u]["book"] != "DTL") else BF.get(u)) for u in U}
    d_prim = ov_c2.dice_units(A_units, primary_ref, M)
    d_bf = ov_c2.dice_units(A_units, BF, M)
    c2res["dice_primary"] = {k: v for k, v in d_prim.items() if k != "per_unit"}
    c2res["dice_bf"] = {k: v for k, v in d_bf.items() if k != "per_unit"}

    # closed / open fields on page records (A vs P2)
    print(f"[{time.time() - t0:7.1f} s] closed / open fields on page records (A vs P2)", flush=True)
    items, opens, open_adj = [], [], Counter()
    for img, pr in pages.items():
        book = pr["book"]
        if book not in ("NDTH", "HN", "HNTY"):
            continue
        p = C.record_path(img)
        recB = brun.page_record(img)
        if p is None or not p.exists() or recB is None:
            continue
        recA = json.loads(p.read_text(encoding="utf-8"))
        items += ov_c2.closed_items(book, recA, recB, img, ov_match.align_entries, ov_match.align_values)
        ov_ = ov_c2.open_values(book, recA, recB, ov_match.align_entries, ov_match.align_values)
        opens += ov_
        tcs = [tc_syl(img, book)]
        for fld, x, y in ov_:
            if y is not None and N.norm_l1(x) != N.norm_l1(y):
                open_adj[ov_c2.adjudicate_pages(x, y, tcs)] += 1
    c2res["closed"] = {k: {"agree": {kk: vv for kk, vv in v["agree"].items() if kk != "t"} | {"t": {f"{a_}{b_}": n for (a_, b_), n in v["agree"]["t"].items()}},
                           "ci": v["ci"], "n_pages": v["n_pages"]} for k, v in ov_c2.closed_summary(items).items()} if items else {}
    c2res["open"] = ov_c2.open_summary(opens)
    res_counts = Counter(e3_cases) + open_adj
    c2res["resolution"] = {"E3": dict(Counter(e3_cases)), "open_fields": dict(open_adj), "total": dict(res_counts)}
    g = c2res["closed"].get("(gop)", {}).get("agree", {})
    c2res["H3"] = ("khong_tinh_duoc" if not g else "truot" if (g["kappa"] < 0.6 and g["ac1"] < 0.6)
                   else "ban" if (g["kappa"] < 0.6 or g["ac1"] < 0.6) else "dat")
    pw = c2res["primary"]["primary"]["weighted"]
    c2res["H2"] = "khong_tinh_duoc" if not pw else ("dat" if (pw["p"] >= 0.80 and pw["ci_sua"][0] >= 0.75) else "truot")
    dec = res_counts["A"] + res_counts["B"]
    dp = d_prim["pooled"]["dice"]
    c2res["rule6"] = {"dice": dp, "decided": dec, "a_share": res_counts["A"] / dec if dec else float("nan"),
                      "outcome": ("khong_ap" if not (dp == dp and dp < 0.7) else
                                  "B_doc_kem_hon" if (dec and res_counts["A"] / dec >= 0.7) else "khong_tai_lap")}
    # R1 pairs (R-3)
    lab = {r["row_id"]: r for r in C.read_csv(C.P24FIX / "page_check_w2_labels.csv")}
    r1 = {rid: int(lab[rid]["R1_nghia_dung"] == "yes") for rid in lab}
    bfa = {r["row_id"]: int(r["bf_after"]) for r in rows2}
    c1b = {r["row_id"]: int(r["c1b_entry"] == ov_c1.MATCH) for r in c1 if r["c1b_entry"] != ov_c1.UNCHECKABLE}
    pg = {f["row_id"]: f["anh_trang"] for f in facts}

    def pair(x, y):
        ks = sorted(set(x) & set(y))
        its = [(pg[k], (x[k], y[k])) for k in ks]
        g_ = E.agree([i[1][0] for i in its], [i[1][1] for i in its])
        if not g_:
            return None
        return {"agree": {k: v for k, v in g_.items() if k != "t"} | {"t": {f"{a_}{b_}": n for (a_, b_), n in g_["t"].items()}},
                "ci": E.agree_boot_all(its, ("kappa", "ac1", "pabak"))}
    c2res["pairs"] = {"R1_vs_BF": pair(r1, bfa), "R1_vs_C1b": pair(r1, c1b), "C1b_vs_BF": pair(c1b, bfa)}
    R["c2"] = c2res

    # ---------------- C3
    print(f"[{time.time() - t0:7.1f} s] C3", flush=True)
    RF = C.recall_facts()
    rkey = {r["row_id"]: r for r in C.read_csv(C.P24FIX / "recall_key.csv")}
    per, per_br, lex, prec = {}, {}, {}, Counter()
    herb_names = defaultdict(set)
    for r in C.read_csv(C.FROZEN / "data/vocab/herb_variants.csv"):
        if r["khai_niem_id"]:
            for t in (r["ten_goc"], r["ten_chuan"]):
                t1 = N.norm_l1(t)
                if len(t1.split()) >= 2:
                    herb_names[t1].add(r["khai_niem_id"])
    book_of = {}
    for uid, u in U.items():
        rid = u["recall_row"]
        if not rid:
            continue
        K = ov_c3.prepare_k(RF[rid], rm, M.ch)
        book_of[rid] = rkey[rid]["sach"]
        per[rid] = ov_c3.recall_entry(BF.get(uid), K, rm, M.ch, tc_unit[uid], ta_unit[uid])
        if br_ok and u["book"] != "DTL":
            per_br[rid] = ov_c3.recall_entry(BR_units.get(uid) or [], K, rm, M.ch, [], "")
        if tbT[uid] is not None:
            lex[rid] = ov_c3.lexical(tbT[uid].raw, K, herb_names, M.ch)
        # precision cross-check: graph facts not in R
        if not per[rid]["b_thieu"]:
            Rd = [{"chu_the": h[1], "doi_tuong": h[4], "group": C.rel_group(h[2]), "quan_he": h[2]} for h in per[rid]["R"]]
            for j in per[rid]["unmatched_k"]:
                k = RF[rid][j]
                vals = ov_c1.values_of(k, eidx.get(k["fact_key"]), nodes, composed)
                et, _ = ov_c2.error_type(a_fact(k, vals), vals, Rd, [], M, tbT[uid], tc_unit[uid])
                prec[et] += 1
    c3res = {"summary": ov_c3.recall_summary(per, book_of)}
    c3res["H4"] = ov_c3.h4(c3res["summary"])
    if per_br:
        c3res["br"] = {b: v["recall"] for b, v in ov_c3.recall_summary({k: dict(v, matched_R=v["auto_R"]) for k, v in per_br.items()},
                                                                       book_of).items()}
    c3res["lexical"] = {k: sum(v[k] for v in lex.values()) for k in ("herb_occ", "herb_miss", "kinh_occ", "kinh_miss")}
    c3res["graph_only_types"] = dict(prec)
    c3res["n_entries"] = len(per)
    c3res["n_pages"] = len({i for u in U.values() if u["recall_row"] for i in u["images_l"]})
    # secondary set: entries of the 425 facts, unweighted
    sec = {}
    for uid, u in U.items():
        if u["kind"] != "entry" or not u["w2_l"]:
            continue
        K = ov_c3.prepare_k([dict(x, quan_he=x["quan_he"]) for x in UF[uid]], rm, M.ch)
        sec[uid] = ov_c3.recall_entry(BF.get(uid), K, rm, M.ch, tc_unit[uid], ta_unit[uid])
    x = sum(v["matched_R"] for v in sec.values() if not v["b_thieu"]); n = sum(v["nR"] for v in sec.values() if not v["b_thieu"])
    c3res["secondary_425_entries"] = {"entries": len(sec), "recall_unweighted": E.wilson(x, n)}
    R["c3"] = c3res
    R["seconds"] = round(time.time() - t0, 1)

    # ---------------- write
    print(f"[{time.time() - t0:7.1f} s] write", flush=True)
    C.write_csv(out / "c1_facts.csv", c1)
    C.write_csv(out / "c2_facts.csv", rows2)
    C.write_csv(out / "c3_entries.csv", [{"row_id": k, "sach": book_of[k], **{kk: vv for kk, vv in v.items() if kk not in ("R", "unmatched_k")}}
                                         for k, v in sorted(per.items())])
    R = clean(R)
    (out / "results.json").write_text(json.dumps(R, ensure_ascii=False, indent=1, default=_json), encoding="utf-8")
    import ov_report
    ov_report.write_report(R, out / "report_ov.md")
    print(f"done in {R['seconds']} s -> {out}")
    return 0


def clean(o):
    """JSON-safe copy: tuple keys -> 'a|b', sets -> sorted lists, NaN kept as float."""
    if isinstance(o, dict):
        return {("|".join(map(str, k)) if isinstance(k, tuple) else k if isinstance(k, (str, int, float, bool)) or k is None else str(k)): clean(v)
                for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [clean(x) for x in o]
    if isinstance(o, (set, frozenset)):
        return sorted(clean(x) for x in o)
    return o


def _json(o):
    if isinstance(o, (set, frozenset)):
        return sorted(o)
    if isinstance(o, tuple):
        return list(o)
    if isinstance(o, Counter):
        return dict(o)
    return str(o)


def herb_syllables(nodes: dict) -> list[str]:
    s = set()
    for nid, r in nodes.items():
        if nid.startswith("VI_"):
            s.update(N.norm_l0(r.get("node_name", "")).split())
    return sorted(w for w in s if not w.isdigit())


def s7_inputs(crun, calib, H, nodes, eidx) -> dict:
    """C2-10: values of frozen-graph facts printed on each calibration page that occur at L0 in B's P1 there."""
    khung, _ = H["w2s"].build_frame(keep_pilot=True)
    by_img = defaultdict(list)
    for (s, rel), rows in khung.items():
        for f in rows:
            by_img[f["anh_trang"]].append(f)
    out = defaultdict(list)
    for r in calib:
        img, book = r["image"], r["book"]
        p1 = crun.raw_text(img)
        tc = C.tc_text(img)
        if p1 is None or tc is None:
            continue
        p1s = N.norm_l0(p1).split()
        tcs = N.norm_l1(tc).split()
        for f in by_img.get(img, []):
            rel = f["quan_he"].split("·")[0]
            cand = []
            if rel == "COMPOSED_OF":
                cand.append((f["doi_tuong"], "vi"))
                q = (eidx.get(f["fact_key"], {}).get("quantity") or "").strip()
                if q and any(c.isdigit() for c in q):
                    cand.append((q, "luong"))
            elif rel in ("TREATED_BY", "HAS_SYMPTOM", "INDICATED_FOR"):
                lab = N.strip_loader(f["chu_the"] if rel == "TREATED_BY" else f["doi_tuong"])
                if lab:
                    cand.append((lab, "nhan"))
            for v, kind in cand:
                v = N.strip_loader(v) or ""
                if v and N.contains_seq(N.norm_l0(v).split(), p1s):
                    out[book].append((v, kind, img, tuple(tcs)))
    return dict(out)


if __name__ == "__main__":
    sys.exit(main())
