"""Release v2 cleaning: cap free-text cells derived from the books at 12 words.

Deterministic. Labels and attributes longer than 12 words are shortened
(clause cut, else first 10 words + '…'); author-written Vietnamese working
notes are reduced to their machine-readable prefix. IDs, edges and counts are
unchanged. Writes CleaningLog.csv (table, column, row id, old length, new length;
no old values)."""
import csv, os, re, sys
ROOT = sys.argv[1]
CAP = 12
def words(v): return len(v.split())
def shorten(v):
    if words(v) <= CAP: return v
    m = re.match(r"^(.*?)\s+—\s+(phương\s+\S+)$", v)          # '<condition> — phương N'
    if m:
        head = m.group(1).split()
        return " ".join(head[:8]) + "… — " + m.group(2)
    v2 = re.sub(r"\s*\([^()]*\)", lambda m: "" if words(m.group(0)) > 6 else m.group(0), v).strip()  # drop long parentheticals
    if not v2: v2 = v
    if 1 <= words(v2) <= CAP: return v2
    cut = re.split(r"[,;:(—]", v2, maxsplit=1)[0].strip()
    if 2 <= words(cut) <= CAP: return cut + "…"
    return " ".join(v2.split()[:10]) + "…"
def prefix(v):
    p = v.split(";")[0].strip()
    return p if words(p) <= CAP else " ".join(p.split()[:10]) + "…"
BC = "book_layer/csv/"
RULES = {
 BC+"TMFormula.csv": {"name": shorten},
 BC+"TMHerb.csv": {"name": shorten, "full_name": shorten, "standard_name": shorten},
 BC+"TMIndication.csv": {"name": shorten, "population": shorten},
 BC+"TMSymptom.csv": {"name": shorten, "full_name": shorten, "standard_name": shorten},
 BC+"TMSymptomConcept.csv": {"name": shorten, "full_name": shorten},
 BC+"TMCondition.csv": {"name": shorten, "full_name": shorten, "printed_title": shorten},
 BC+"TMTheory.csv": {"name": shorten, "full_name": shorten, "other_clauses": shorten},
 BC+"TMTreatmentPrinciple.csv": {"method_name": shorten},
 BC+"VARIANT_OF.csv": {"condition": shorten},
 BC+"COMPOSED_OF.csv": {"quantity": shorten},
 BC+"TMDose.csv": {"rule": shorten},
 BC+"TMProhibition.csv": {"description": shorten},
 BC+"NORMALISED_TO.csv": {"basis": prefix},
 BC+"LISTED_IN_INDEX_GROUP.csv": {"reason": prefix},
 BC+"LISTED_IN_BOOK_CHAPTER.csv": {"reason": prefix},
 BC+"CrossReference.csv": {"note": lambda v: ""},
}
for f in os.listdir(os.path.join(ROOT, "validation/samples")):
    if f.endswith(".csv"):
        RULES["validation/samples/" + f] = {"chu_the": shorten, "muc": shorten, "doi_tuong": shorten}
log = []
for rel, cols in RULES.items():
    p = os.path.join(ROOT, rel)
    if not os.path.exists(p): continue
    with open(p, encoding="utf-8-sig", newline="") as fh:
        rd = csv.DictReader(fh); fields = rd.fieldnames; rows = list(rd)
    idc = fields[0]
    for r in rows:
        for c, fn in cols.items():
            if c in r and r[c]:
                new = fn(r[c])
                if new != r[c]:
                    log.append([rel.split("/")[-1], c, r[idc], words(r[c]), words(new)]); r[c] = new
    with open(p, "w", encoding="utf-8-sig", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=fields); w.writeheader(); w.writerows(rows)
with open(os.path.join(ROOT, BC + "CleaningLog.csv"), "w", encoding="utf-8-sig", newline="") as fh:
    w = csv.writer(fh); w.writerow(["table", "column", "row_id", "words_before", "words_after"]); w.writerows(log)
print("cells changed:", len(log))
