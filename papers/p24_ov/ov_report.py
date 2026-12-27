# -*- coding: utf-8 -*-
"""P24 objective validation: fill the manuscript placeholders of protocol section 9 (+ S12) from results.json.

  python -I -X utf8 ov_report.py <results.json> [<report.md>]

Writes a Markdown report: one table placeholder -> value, then the threshold outcomes of section 6.
Numbers only; no book text.

DECISIONS:
  P-1 Percent with one decimal; CIs as [lo; hi]; kappa-type indices with three decimals.
  P-2 A placeholder whose number could not be computed is written "chưa tính được (<reason>)", never left empty.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path


def pc(x):
    return "NA" if x is None or x != x else f"{100 * x:.1f} %"


def ci(t):
    if not t or t[0] is None or t[0] != t[0]:
        return "NA"
    return f"[{100 * t[0]:.1f}; {100 * t[1]:.1f}]"


def k3(x):
    return "NA" if x is None or x != x else f"{x:.3f}"


def wtxt(w):
    if not w:
        return "chưa tính được (không có dữ kiện)"
    return (f"{pc(w['p'])}, KTC 95 % (n_eff sửa {w['neff_sua']:.0f}) {ci(w['ci_sua'])}; "
            f"n_eff gốc {w['neff_goc']:.0f} {ci(w['ci_goc'])}; Wald {ci(w['wald'])}")


def agree_txt(a):
    if not a:
        return "chưa tính được"
    g, c = a["agree"], a["ci"]
    return (f"n = {g['n']}, đồng thuận {pc(g['po'])} {ci(c.get('po'))}, κ {k3(g['kappa'])} [{k3(c['kappa'][0])}; {k3(c['kappa'][1])}], "
            f"AC1 {k3(g['ac1'])} [{k3(c['ac1'][0])}; {k3(c['ac1'][1])}], PABAK {k3(g['pabak'])}")


def placeholders(R: dict) -> list[tuple[str, str]]:
    c1, c2, c3 = R.get("c1", {}), R.get("c2", {}), R.get("c3", {})
    m = R.get("model", {})
    out = [("[[OV_MODEL_B]]", f"{m.get('model')} (revision {m.get('revision')}), vLLM {m.get('vllm_version')}, giải mã tham lam, "
                              f"max_new_tokens {m.get('max_new_tokens')}")]
    p = c2.get("primary", {})
    out += [("[[OV_SUPPORT]]", pc(p.get("primary", {}).get("weighted", {}).get("p") if p.get("primary", {}).get("weighted") else None)),
            ("[[OV_SUPPORT_CI]]", wtxt(p.get("primary", {}).get("weighted"))),
            ("[[OV_SUPPORT_CI_REG]]", "thô: " + wtxt(p.get("raw", {}).get("weighted")) + "; cận trên: " + wtxt(p.get("upper", {}).get("weighted")))]
    for b in ("NDTH", "HN", "HNTY", "DTL"):
        bb = c2.get("by_book", {}).get(b, {}).get("primary", {})
        out.append((f"[[OV_SUPPORT_{b}]]", wtxt(bb.get("weighted"))))
    out.append(("[[OV_SUPPORT_BF]]", wtxt(c2.get("bf_all", {}).get("primary", {}).get("weighted"))))
    s8 = c2.get("s8_new206", {})
    out.append(("[[OV_SUPPORT_NEW206]]", f"n = {s8.get('n')}; " + wtxt(s8.get("est", {}).get("primary", {}).get("weighted"))
                + f"; tầng không có sự kiện mới: {len(s8.get('strata_without_new', {}))} (chiếm {pc(sum(s8.get('strata_without_new', {}).values()))} khung)"))
    cl = c2.get("closed", {}).get("(gop)")
    out += [("[[OV_AB_KAPPA]]", k3(cl["agree"]["kappa"]) if cl else "chưa tính được"),
            ("[[OV_AB_AC1]]", k3(cl["agree"]["ac1"]) if cl else "chưa tính được"),
            ("[[OV_AB_PABAK]]", k3(cl["agree"]["pabak"]) if cl else "chưa tính được"),
            ("[[OV_AB_TABLE]]", "; ".join(f"{k}: {agree_txt(v)}" for k, v in c2.get("closed", {}).items()) or "chưa tính được"),
            ("[[OV_AB_OPEN_FIELDS]]", "; ".join(f"{k}: n {v['n']}, trùng L0/L1 {pc(v['eq_l01'])}, trùng L2 {pc(v['eq_l2'])}, "
                                                f"CER trung vị {k3(v['median_cer'])}" for k, v in c2.get("open", {}).items()) or "chưa tính được")]
    pr = c2.get("pairs", {})
    r1b = pr.get("R1_vs_BF")
    out += [("[[OV_R1_B_KAPPA]]", k3(r1b["agree"]["kappa"]) if r1b else "chưa tính được"),
            ("[[OV_R1_B_AC1]]", k3(r1b["agree"]["ac1"]) if r1b else "chưa tính được")]
    rs = c2.get("resolution", {}).get("total", {})
    out.append(("[[OV_RESOLUTION]]", f"A thắng {rs.get('A', 0)}, B thắng {rs.get('B', 0)}, chưa phân xử được {rs.get('undecided', 0)} "
                                     f"(E3: {c2.get('resolution', {}).get('E3', {})}; trường mở: {c2.get('resolution', {}).get('open_fields', {})})"))
    cb = c1.get("c1b_entry", {})
    out.append(("[[OV_ONPAGE_BY_BOOK]]", "trong mục: " + "; ".join(f"{b} {dict(v)}" for b, v in cb.get("by_book", {}).items())
                + " | trên trang trích: " + "; ".join(f"{b} {dict(v)}" for b, v in c1.get("c1b_page", {}).get("by_book", {}).items())
                + f" | khoảng cách trang: {c1.get('page_distance', {})} | C1a K1: {wtxt(c1.get('c1a_K1'))}"))
    out.append(("[[OV_ERROR_TYPES]]", f"chính: {c2.get('etypes', {}).get('primary', {})}; B_F: {c2.get('etypes', {}).get('bf', {})}; "
                                      f"theo tầng: {c2.get('etypes', {}).get('by_stratum', {})}"))
    out.append(("[[OV_RELATION_MATRIX]]", f"B_F: {c2.get('relation_matrix_bf', {})}; B_R: {c2.get('relation_matrix_br', 'không có')}"))
    th = threshold_lines(R)
    out.append(("[[OV_THRESHOLD_OUTCOME]]", " ".join(th)))
    s = c3.get("summary", {})
    g = s.get("(gop)", {})
    out += [("[[RECALL_N_ENTRIES]]", str(c3.get("n_entries", "NA"))), ("[[RECALL_N_PAGES]]", str(c3.get("n_pages", "NA"))),
            ("[[RECALL_N_FACTS]]", str(g.get("R", "NA"))),
            ("[[RECALL_ALL]]", f"{pc(g.get('recall', [None])[0])} {ci(g.get('recall', [None, None, None])[1:])}; bootstrap mục {ci(g.get('boot'))}")]
    for b in ("NDTH", "HN", "HNTY", "DTL"):
        x = s.get(b, {})
        out.append((f"[[RECALL_{b}]]", f"{pc(x.get('recall', [None])[0])} {ci(x.get('recall', [None, None, None])[1:])}" if x else "NA"))
    out += [("[[RECALL_LOWER]]", f"{pc(g.get('lower', [None])[0])} {ci(g.get('lower', [None, None, None])[1:])}"),
            ("[[RECALL_BR]]", pc((c3.get("br", {}).get("(gop)") or [None])[0]) if c3.get("br") else "chưa tính được (B_R không dựng được)"),
            ("[[RECALL_GRAPH_ONLY]]", str(sum(c3.get("graph_only_types", {}).values()))),
            ("[[RECALL_MISSED_TYPES]]", str(c3.get("graph_only_types", {}))),
            ("[[RECALL_CHAPMAN]]", f"N̂ = {g.get('chapman', float('nan')):.0f} {g.get('chapman_boot')}; độ phủ đồ thị {pc(g.get('cov_graph'))}, B {pc(g.get('cov_B'))}"),
            ("[[RECALL_ENTRY_WEIGHTED]]", f"{pc(g.get('entry_weighted'))} {ci(g.get('entry_weighted_boot'))}"),
            ("[[OV_C1A_K1]]", wtxt(c1.get("c1a_K1"))),
            ("[[OV_C1_CLASS_COUNTS]]", str(c1.get("class_table", {}))),
            ("[[OV_C1B]]", wtxt(cb.get("match"))),
            ("[[OV_C1B_PARTIAL]]", f"{wtxt(cb.get('partial'))}; kiểu phụ {cb.get('partial_subkinds', {})}"),
            ("[[OV_LOADER_STRING_FIDELITY]]", wtxt(c1.get("c1a_K2_fidelity"))),
            ("[[OV_DTL_VERBATIM_SHARE]]", f"{pc((c1.get('dtl_verbatim_share') or [None])[0])} (n = {(c1.get('dtl_verbatim_share') or [0, 0, 0, 0])[3]})"),
            ("[[OV_ARBITER_CALIB]]", str({b: {"flag": v["flag"], "n": v["n_values"], "gop": v["by_kind"].get("(gop)")} for b, v in R.get("s7", {}).items()})),
            ("[[OV_ARBITER_FALLBACK]]", f"CER T_C/P1 theo sách {R.get('arbiter', {}).get('cer_tc_vs_p1')}; đổi trọng tài: {R.get('arbiter', {}).get('fallback_books')}; "
                                        f"không dùng được: {R.get('arbiter', {}).get('unusable_books')}")]
    return out


def threshold_lines(R: dict) -> list[str]:
    c1, c2, c3 = R.get("c1", {}), R.get("c2", {}), R.get("c3", {})
    lab = {"dat": "đạt", "truot": "trượt", "yeu": "yếu", "ban": "một trong hai chỉ số < 0,6: báo và bàn", "khong_tinh_duoc": "chưa tính được"}
    r6 = c2.get("rule6", {})
    r6t = {"khong_ap": "không áp (Dice ≥ 0,7)", "B_doc_kem_hon": "B đọc kém hơn, không mâu thuẫn A", "khong_tai_lap": "chép không tái lập được giữa hai họ mô hình (trượt riêng)"}
    return [f"Luật 1 (H2): {lab.get(c2.get('H2'), c2.get('H2'))}.",
            f"Luật 2 (H3): {lab.get(c2.get('H3'), c2.get('H3'))}.",
            f"Luật 3 (H4): {lab.get(c3.get('H4'), c3.get('H4'))}.",
            f"Luật 4 (H1a): {lab.get(c1.get('H1a'), c1.get('H1a'))}.",
            "Luật 5 (H1b): mô tả, không có ngưỡng.",
            f"Luật 6: {r6t.get(r6.get('outcome'), r6.get('outcome'))} (Dice {k3(r6.get('dice'))}, A thắng {pc(r6.get('a_share'))} trên {r6.get('decided')} ca)."]


def write_report(R: dict, path: Path) -> None:
    L = ["# Kết quả kiểm định khách quan P24 (sinh tự động bởi `ov_report.py`)", "",
         f"Lượt chạy: `{R.get('run')}`; gốc đóng băng: `{R.get('frozen')}`; thời gian chạy {R.get('seconds')} s.",
         f"Tham chiếu chính C2: {R.get('c2', {}).get('primary_note')}; sách bị cờ S7 hoặc không dùng được trọng tài: {R.get('c2', {}).get('flagged_books')}.", "",
         "| Chỗ trống | Giá trị |", "|---|---|"]
    for k, v in placeholders(R):
        L.append(f"| `{k}` | {str(v).replace('|', '/')} |")
    L += ["", "## Ngưỡng (mục 6)", ""] + [f"- {x}" for x in threshold_lines(R)]
    Path(path).write_text("\n".join(L) + "\n", encoding="utf-8")


if __name__ == "__main__":
    R = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
    write_report(R, Path(sys.argv[2]) if len(sys.argv) > 2 else Path(sys.argv[1]).with_name("report_ov.md"))
