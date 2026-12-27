# medicinekg-four-books

Code for the article *A machine-constructed knowledge graph of four Vietnamese medical books with entry and page citations* (Van Thieu, 2027, submitted). The data (book layer, page coordinates, validation files) are deposited separately on Zenodo: https://doi.org/10.5281/zenodo.25675450.

This repository holds the deterministic part of the pipeline and the validation analyses. It does **not** hold any text or image of the books: page images, OCR text, the page records written by the transcribing model and the transcriptions written by the second model (model B) are copies of copyrighted pages and are not distributed.

## Contents

| Path | What it is |
|---|---|
| `load_graph.py`, `vocab_herbs.py`, `vocab_symptoms.py`, `hn_name_pairs.py`, `herb_dose.py`, `parse_dose.py`, `herb_vocab_lists.py`, `ndth_printed_page.py` | Deterministic loader from page records to graph tables (Section 4.2 of the article) |
| `ndth_page_record.py`, `hn_page_record.py`, `hnty_page_record.py` | Page-record templates and validators for the three books with verbatim records (Section 4.1) |
| `schema_names.py`, `schema_physical.py`, `docs/schema/` | Schema definition (SQL, JSON, Neo4j constraints, data dictionary) |
| `check_schema.py`, `check_tables.py`, `check_pregnancy_prohibitions.py` | Table and schema checkers |
| `export_tables.py`, `export_mm_bridge.py`, `package_dataset.py` | Export of the graph to tables and packaging of the book-layer release |
| `fixes/` | Registered sampling and analysis scripts of the pilot (seed 20260930), the second sample (seed 20261006) and the recall entries |
| `papers/objective_validation/` | Objective validation (C1 string matching, C2 re-transcription support, C3 recall), the prompts given to model B (`prompts/`), and 82 unit tests on synthetic cases |
| `analyses/` | Fact-level pages for DTL (`fact_page_locator/`), toxicity stated in DTL entries (`toxicity_audit/`), slot-safety audit (`slot_safety/`) |

## Paths

All input locations are read from environment variables; the defaults are relative paths.

| Variable | Meaning |
|---|---|
| `MKG_REPO` | root of the project working copy (default `.`) |
| `MKG_FROZEN` | materialised frozen release (tag `p24-freeze-20261203`) |
| `MKG_DIR`, `MKG_OV`, `MKG_FIX` | article folder, objective-validation folder, registered helpers (default `fixes/` here) |
| `MKG_LOCAL`, `MKG_TC`, `MKG_IMAGES` | local working folder, Tesseract output, page images (not distributed) |
| `MKG_OUTPUTS` | folder of review outputs used by `analyses/` |

## Running the tests

```
pip install -r requirements.txt
python -m pytest -q papers/objective_validation/tests
```

The tests use synthetic cases only and need no data.

## Re-running the analyses

The loader needs the page records, and the validation needs the page images, the OCR text and model B's outputs; none of these can be distributed. The released tables on Zenodo are the output of `load_graph.py` and `package_dataset.py` at tag `p24-freeze-20261203`; the per-fact results of the validation (match class, support, error type) are released there as well, so every number in the article can be checked against them without the book text.

Model B: Qwen/Qwen2.5-VL-72B-Instruct, revision 89c86200743eec961a297729e7990e8f2ddbc4c5, vLLM 0.34.0, greedy decoding, `max_new_tokens` 8192 (16384 for the fact lists of HN entries) (`papers/objective_validation/run_b.py`).

## Licence

Code: MIT (`LICENSE`). The data deposit has its own licences (CC BY-NC 4.0 for the book layer, CC BY 4.0 for documentation).

## Citation

See `CITATION.cff`.

## Commit hashes cited in the article

The article cites commits `0402f2a`, `7935353`, `337119f`, `3c93f17`, `a2ca88c` and the tag `p24-freeze-20261203`. These belong to the author's private development repository, which also holds files that cannot be published (book text, page images, model outputs). This public repository is a snapshot of the release code taken on 27 December 2026, after commit `a2ca88c`; the validation scripts in `papers/objective_validation/` are those that produced the results reported in the article.

## Data release text cap

`release/make_release_v2_clean.py` produces version 2.0 of the Zenodo data deposit: it caps every book-derived label or attribute at 12 words and writes `CleaningLog.csv` (row ids and word counts, no old values). Versions 1 and 1.1 of the deposit contained long strings copied from the books and are restricted. `release/make_release_v2_1_opaque_ids.py` produces version 2.1: it replaces every identifier of nine or more tokens, some of which had been generated from the book wording, by an opaque code `<prefix>_X000123` in every table, log and validation file; the mapping is kept private. Version 2.0 is restricted.

## Transcription prompts

The transcription of the books by Claude had no fixed prompt: it was done in interactive sessions from the page-record specifications `ndth_page_record.py`, `hn_page_record.py` and `hnty_page_record.py`, with session instructions that were not archived. The folder `papers/objective_validation/prompts/` holds only the prompts of model B used in the validation.

## Frozen identifiers

Some identifiers keep the working label `p24` because they were fixed before the release and are cited by the article or used in the released data: the release version `p24_v1_20261203`, the tag `p24-freeze-20261203`, the sample sheet names `data/vocab/p24_*.csv`, and the row identifiers `p24v:`, `p24w2:` and `p24r:`. Changing them would break the link between the code, the data deposit and the article.

## Changes

- 2.2.0 (27 December 2026): repository renamed from `medicinekg-p24` to `medicinekg-four-books`; folders `p24_fix/` and `papers/p24_ov/` renamed to `fixes/` and `papers/objective_validation/`; environment variables `P24_*` renamed to `MKG_*`; internal labels removed from comments. No code logic changed; the 82 tests pass.
