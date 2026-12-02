# Evaluation Protocol — Held-out Test (v1)

**Status:** pre-registered on 2026-11-30, before test-set collection, annotation or any test run.
Changes after this date are recorded in §10 with justification.

## 1. Research questions

- **RQ1 — Accuracy.** How accurately do (a) text-LLM, (b) direct VLM and (c) the adaptive agentic workflow
  extract the five fields from real Greek public-sector documents?
- **RQ2 — Reliability.** Does verification reduce erroneous values that reach the output without human review
  (false acceptance), and at what review cost?
- **RQ3 — Components.** What is the contribution of the correction cascade (retry / reflection / VLM escalation)
  and of the cross-modal OCR↔VLM agreement check?
- **RQ4 — Robustness.** How does performance degrade under controlled visual noise? (Separate protocol: noise experiment.)

## 2. Test set

- **Size:** 40 documents, collected from the Diavgeia OpenData API **after** this protocol is committed.
- **Independence:** no ADA or SHA-256 overlap with `data/discovery/` or any development document.
- **Strata (target):**
  | Stratum | Diavgeia type | Docs | Purpose |
  |---|---|---|---|
  | Awards | Δ.1 | 20 | contractor + AFM positives |
  | Invitations / tenders | Δ.2.1 | 8 | recipients; contractor absent |
  | Contracts | Δ.2.2, Γ.3.4 | 6 | contractual counterparties |
  | Hard | any type, older years or low text layer | 6 | OCR / VLM paths |
- **Sampling:** random result pages of the API search with a fixed seed; the script, seed, query and the
  resulting manifest (ADA, SHA-256, page count, stratum) are committed **before annotation**.
  If a stratum cannot be filled, the shortfall is reported, not silently replaced.

## 3. Unit of evaluation

- **Document-level.** The annotator reviews the **entire PDF**.
- The system processes at most 6 pages per document (first, last and cue-ranked pages; see
  `src/document_pipeline.py`). Information on skipped pages that the system misses counts as a system error.

## 4. Annotation

- Follows `benchmark_v1/ANNOTATION_GUIDELINES.md` (scope = document).
- **Blind:** completed and marked `verified` before any system is run on the test set.
- Diavgeia metadata (e.g. `extraFieldValues.person`) may be consulted as a hint, but every value must be
  confirmed in the PDF itself. Metadata is never used by the system.
- **Single annotator** (limitation). **Intra-annotator check:** 4 randomly chosen documents (10%) are re-annotated
  blind after ≥ 7 days; field-level agreement is reported.

## 5. Frozen configuration

- Git tag `eval-freeze-v1` on `src/` before the first test run. Model `qwen/qwen3.8-27b` (Groq), temperature 0.
- No change to `src/` after the freeze. If a bug invalidating results is found, it is fixed, documented in §10,
  and **all** systems are re-run.

## 6. Systems

| ID | System | Run |
|---|---|---|
| S1 | Text baseline: digital text → LLM, no verification | live |
| S2 | VLM baseline: page image → VLM, no verification | live |
| S3 | Full adaptive agentic workflow | live |
| S3−corr | S3 without correction cascade (first attempt of each page) | derived from S3 logs |
| S3−xm | S3 without cross-modal check (decisions before the check) | derived from S3 logs |

All systems use the same page selection and document-level aggregation.

## 7. Metrics

- **Extraction (RQ1):** per field and micro-averaged precision, recall, F1 over present values;
  status accuracy. **Strict** match (normalized: case, accents, whitespace; AFM digits only) and
  **lenient** match (punctuation, inflection, acronym-with-expansion) reported side by side.
- **Reliability (RQ2):** false acceptance rate = wrong values among accepted fields; review rate;
  automation rate = fields correct and accepted without review.
- **Error taxonomy:** fabrication (value absent from the document), misattribution (value present but wrong
  role/field), reading error (OCR/visual corruption), boundary error (partial/extended value), missed value.
- **Cost:** tokens and latency per document (from logs).

## 8. Statistics

- 95% confidence intervals by **bootstrap over documents** (1,000 resamples, fixed seed).
- Paired comparison S3 vs S1 and S3 vs S2 with **McNemar's test** on field-level correctness.
- n = 40 documents is small: results are reported with intervals and without claims of general superiority.

## 9. Reporting

All results are reported, including negative ones. Development results (`evaluation_results/benchmark_v1/`)
are never mixed with test results (`evaluation_results/test_v1/`).

## 10. Deviations log

| Date | Change | Reason |
|---|---|---|
| 2026-11-30 | Re-sampled with diversity caps: ≤ 2 documents per issuing organization and ≤ 2 per API result page. | First draw had 7/14 assignments from one organization (same template); detected before any document was opened. |
| 2026-11-30 | Verified annotations may keep `uncertain` with a mandatory note; such fields are excluded from scoring. | Genuinely ambiguous ground truth (e.g. distribution lists) should not be forced into a label. |

- 2026-12-02: Pre-freeze fixes (Greek/Latin confusable folding, AFM context check, identifier exclusion, document-type mapping) were motivated by phenomena observed while annotating the test set. They are implemented as general rules, tested on dev only, and no test-set run was performed before the freeze.