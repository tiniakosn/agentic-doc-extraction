# MSc Thesis — Project Status

**Title:** Multimodal Agentic Workflows for Information Extraction from Unstructured Documents
**University:** Technical University of Crete — MSc Intelligent Systems
**Supervisor:** N. Papadakis | **Committee:** Tsafarakis, Daras
**Last updated:** 2026-12-02

> One-page snapshot. Full history: `docs/research_log.md`. Weekly supervisor updates: `docs/weekly_updates.md`.
> Update this file after every milestone.

## 1. System (active implementation)

`src/multimodal_graph.py` (LangGraph, page-level) + `src/document_pipeline.py` (document-level):

    load → route → [process] → extract → verify → semantic_verify → cross_modal_check → correction → (retry | reflect | escalate | end)

- Routing: digital text / Tesseract OCR by page-quality rules.
- Correction cascade (max 2): modality retry → reflection with verifier feedback → escalation OCR→VLM. Each method once.
- Verification: value & evidence grounding (inflection-tolerant, Greek/Latin confusable folding), document_type as
  classification, AFM checksum, absence check, LLM role verification, cross-modal OCR↔VLM agreement on OCR pages.
- Document level: cue-based page selection (max 6), aggregation, conflict & role-risk checks.
- Ablation switches: --no-reflection, --no-vlm-escalation, --no-cross-modal.

## 2. Data

- Discovery corpus: 57 Diavgeia PDFs, 379 pages (`data/discovery`, `data/metadata`).
- Dev v1 (pilot): 9 pages / 8 PDFs (`benchmark_v1/pilot_annotations`).
- **Dev v2: 18 documents, verified** (`data/dev`, `benchmark_v1/dev_annotations`). Seed 2027; test documents
  and test organizations excluded.
- **Held-out test: 40 documents, verified** (`data/test`, `benchmark_v1/test_annotations`). Seed 2026;
  5 strata (assignments, awards, tenders, contracts, hard 2012–14).
- Annotation: document-level, evidence-backed (page + verbatim text + source kind); LLM-assisted drafts,
  every field checked against the PDF by the annotator (declared in the protocol).

## 3. Development results (dev v1 only — not held-out accuracy)

| Strategy | Field agreement (n=45) |
|---|---|
| Digital + LLM | 30/45 (66.7%) |
| Direct VLM | 24/45 (53.3%) |
| Adaptive workflow | 32/45 (71.1%) |

Verification after absence check: review 20 → 6, pages completed 0/9 → 3/9,
false acceptance 7/25 (strict). Cross-modal: false acceptance 29% → 24% (dev v4→v5).
Index of result files: `evaluation_results/benchmark_v1/README.md`.

## 4. Key findings so far

1. Validation ≠ grounding ≠ correctness.
2. Direct VLM assigned a mobile number as contractor AFM and fabricated matching evidence;
   AFM checksum + OCR retry corrected it.
3. Corrupted digital text layers (unassigned Unicode / legacy Greek fonts) look correct on screen but extract as
   garbage; detectable and routed to OCR. Partially corrupted layers also exist (some words correct, others not).
4. OCR reading order can merge header columns, producing wrong authority/recipient that still passes grounding.
5. Grounding against a noisy OCR source confirms OCR errors (e.g. misread surname accepted).
6. Payment beneficiary vs. awarded contractor remains a role-confusion case even with LLM role verification.
7. Reflection is only as good as its verifier: false alarms made the model degrade a correct answer.
8. Errors split into detectable (invalid AFM, ungrounded) and "grounded-but-wrong" (OCR misreads, column merges,
   role confusion); text grounding cannot catch the latter.
9. Cross-modal OCR↔VLM disagreement caught 3 of 4 flagged errors (dev v4→v5).
10. Document-level role-risk check caught recipient = issuing authority (Corinth).
11. (Annotation) Greek/Latin homoglyphs inside Greek words (e.g. «ΑΝΑΤIΘETAI», «AEΒΕ», «∆» U+2206) break exact
    grounding → confusable folding added.
12. (Annotation) AFM checksum is a signal, not a verdict: a 9-digit material code passes Mod-11 (ΟΣΕ), while real
    AFMs in documents can fail it (typo) or have 8 digits.
13. (Annotation) Diavgeia metadata is not reliable ground truth (e.g. amendment filed as "contract", budget
    commitment titled "direct award").
14. (Annotation) Schema limitation: some documents have multiple contractors/recipients → marked uncertain.

## 5. Timeline (target: core work complete by end of December 2026)

| Week | Dates | Goal | Status |
|---|---|---|---|
| W48 | 23–29 Nov | Cleanup, token logging, absence check, project status | ✅ |
| W49 | 30 Nov–6 Dec | Reflection, VLM fallback, multi-page runner, protocol; test (40) + dev (18) annotated | ✅ (ahead) |
| W50 | 7–13 Dec | Pre-freeze fixes (confusables, AFM context, doc types); metrics; freeze; start test runs | 🔄 |
| W51 | 14–20 Dec | Test runs S1/S2/S3 (nightly, free quota) + noise experiment | ⬜ |
| W52 | 21–27 Dec | Error analysis; write Architecture & Methodology chapters | ⬜ |
| W53 | 28 Dec–3 Jan | Results chapter draft → send to supervisor | ⬜ |
| Jan | — | Introduction, related work, polish, presentation; optional extensions | ⬜ |

## 6. Roadmap

- [x] Cleanup: legacy prototype, superseded synthetic v1/v2, single normalization module
- [x] Token usage logging
- [x] Absence check + text-anchor support in final decisions
- [x] Reflection: error feedback to the LLM on retry
- [x] VLM in adaptive routing / fallback + cross-modal check
- [x] Multi-page runner (per-page graph + document aggregation)
- [x] Pre-registered evaluation protocol (`benchmark_v1/EVALUATION_PROTOCOL.md`)
- [x] Held-out test set (40 docs, stratified, annotated before any run)
- [x] Dev v2 set (18 docs, disjoint from test documents and organizations)
- [ ] Pre-freeze fixes: confusable folding (in progress), AFM context check, identifier exclusion, document types
- [ ] Metrics: per-field P/R/F1, CIs, false-acceptance & review rates, strict + lenient, McNemar
- [ ] Freeze (`eval-freeze-v1`) → test runs S1/S2/S3 + ablations from logs
- [ ] Noise experiment (synthetic degradations of digital pages)
- [ ] Thesis text
- [ ] Optional: out-of-distribution set (e.g. legal documents), ColPali on long documents

## 7. Constraints

- Free tools only. Groq free tier ≈ 200K tokens/day; ~5K tokens/page → ~35–40 pages/day.
- GitHub Codespaces, CPU only, ~8 GB RAM.
- Do not tune on the test set. Pre-freeze fixes are tested on dev only; their motivation (observed during test
  annotation) is logged in the protocol deviations.