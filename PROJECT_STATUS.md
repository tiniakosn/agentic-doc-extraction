# MSc Thesis — Project Status

**Title:** Multimodal Agentic Workflows for Information Extraction from Unstructured Documents
**University:** Technical University of Crete — MSc Intelligent Systems
**Supervisor:** N. Papadakis | **Committee:** Tsafarakis, Daras
**Last updated:** 2026-11-28

> One-page snapshot. Full history: `docs/research_log.md`. Weekly supervisor updates: `docs/weekly_updates.md`.
> Update this file after every milestone.

## 1. System (active implementation)

`src/multimodal_graph.py` (LangGraph, page-level) + `src/document_pipeline.py` (document-level):

    load → route → [process] → extract → verify → semantic_verify → cross_modal_check → correction → (retry | reflect | escalate | end)

- Routing: digital text / Tesseract OCR by page-quality rules.
- Correction cascade (max 2): modality retry → reflection with verifier feedback → escalation OCR→VLM. Each method once.
- Verification: value & evidence grounding (inflection-tolerant), document_type as classification,
  AFM checksum, absence check, LLM role verification, cross-modal OCR↔VLM agreement on OCR pages.
- Document level: cue-based page selection (max 6), aggregation, conflict & role-risk checks.
- Ablation switches: --no-reflection, --no-vlm-escalation, --no-cross-modal.

## 2. Data

- Corpus: 57 Diavgeia PDFs, 379 pages (`data/discovery`, `data/metadata`).
  Routing v1 distribution: 358 digital / 12 OCR / 9 review (decision distribution, not accuracy).
- Verified dev annotations: 9 pages / 8 PDFs (`benchmark_v1/pilot_annotations`).
- Held-out test set: **not yet created**.

## 3. Development results (dev only — not held-out accuracy)

| Strategy | Field agreement (n=45) |
|---|---|
| Digital + LLM | 30/45 (66.7%) |
| Direct VLM | 24/45 (53.3%) |
| Adaptive workflow | 32/45 (71.1%) |

Verification after absence check: review 20 → 6, pages completed 0/9 → 3/9,
false acceptance 7/25 (strict), 0 introduced by the absence check.
Index of result files: `evaluation_results/benchmark_v1/README.md`.

## 4. Key findings so far

1. Validation ≠ grounding ≠ correctness.
2. Direct VLM assigned a mobile number as contractor AFM and fabricated matching evidence;
   AFM checksum + OCR retry corrected it.
3. Corrupted digital text layers (unassigned Unicode) are detectable and routed to OCR.
4. OCR reading order can merge header columns, producing wrong authority/recipient that still passes grounding.
5. Grounding against a noisy OCR source confirms OCR errors (e.g. misread surname accepted).
6. Payment beneficiary vs. awarded contractor remains a role-confusion case even with LLM role verification.
7. Reflection is only as good as its verifier: false alarms (document_type, Greek inflection) made the model
   degrade a correct answer; after fixing the verifier, no false reflections occurred (dev v3→v4).
8. Errors split into detectable (invalid AFM, ungrounded) and "grounded-but-wrong" (OCR misreads, column merges,
   role confusion); text grounding cannot catch the latter.
9. Cross-modal OCR↔VLM disagreement caught 3 of 4 flagged errors; false acceptance 29% → 24% (dev v4→v5).
10. Document-level role-risk check caught recipient = issuing authority (Corinth).

## 5. Timeline (target: core work complete by end of December 2026)

| Week | Dates | Goal | Status |
|---|---|---|---|
| W48 | 23–29 Nov | Cleanup, token logging, absence check, project status | ✅ |
| W49 | 30 Nov–6 Dec | Reflection, VLM fallback, multi-page runner; freeze evaluation protocol | ⬜ |
| W50 | 7–13 Dec | Collect & annotate held-out test set (~50 pages); metrics module | ⬜ |
| W51 | 14–20 Dec | Main experiments + noise experiment (daily runs within free quota) | ⬜ |
| W52 | 21–27 Dec | Error analysis; write Architecture & Methodology chapters | ⬜ |
| W53 | 28 Dec–3 Jan | Results chapter draft → send to supervisor | ⬜ |
| Jan | — | Introduction, related work, polish, presentation | ⬜ |

## 6. Roadmap

- [x] Cleanup: legacy prototype, superseded synthetic v1/v2, single normalization module
- [x] Token usage logging
- [x] Absence check + text-anchor support in final decisions
- [ ] Reflection: error feedback to the LLM on retry
- [ ] VLM in adaptive routing / fallback
- [ ] Multi-page runner (per-page graph + document aggregation)
- [ ] Held-out test set (~50 pages, stratified, annotated before any run)
- [ ] Metrics: per-field P/R/F1, CIs, hallucination & false-acceptance rates, strict + lenient
- [ ] Noise experiment (synthetic degradations of digital pages)
- [ ] Thesis text

## 7. Constraints

- Free tools only. Groq free tier ≈ 200K tokens/day; ~5K tokens/page → ~35–40 pages/day.
- GitHub Codespaces, CPU only, ~8 GB RAM.
- Do not tune on the test set. Freeze configuration before the held-out run.