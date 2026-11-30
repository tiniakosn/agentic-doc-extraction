"""Document-level processing: page selection, per-page graph runs, aggregation."""
import re
from pathlib import Path
from typing import Callable

import pymupdf

from src.evaluation.document_aggregator import FIELDS, aggregate_document
from src.evaluation.normalization import normalized
from src.schemas.page_extraction import PageExtraction
from src.evaluation.document_role_risks import detect_document_role_risks


# Cues on accent-free, casefolded text.
PAGE_CUES = (
    r"αποφασιζ",
    r"αναδοχ",
    r"αναθετ",
    r"κατακυρ",
    r"α\s?\.?\s?φ\s?\.?\s?μ",
    r"\bπροσ\s*:",
)

ACCEPTING = {"accept", "accept_with_evidence", "repair_evidence"}


def cue_score(text: str) -> int:
    folded = normalized(text or "") or ""
    return sum(len(re.findall(pattern, folded)) for pattern in PAGE_CUES)


def select_pages_from_texts(texts: list[str], max_pages: int = 6) -> list[int]:
    """All pages for short documents; otherwise first, last and cue-rich pages."""
    n = len(texts)

    if n <= max_pages:
        return list(range(1, n + 1))

    chosen = {1, n}

    ranked = sorted(
        ((cue_score(text), index + 1) for index, text in enumerate(texts)),
        key=lambda item: (-item[0], item[1]),
    )

    for score, page in ranked:
        if len(chosen) >= max_pages:
            break
        if score > 0:
            chosen.add(page)

    page = 2
    while len(chosen) < max_pages and page < n:
        chosen.add(page)
        page += 1

    return sorted(chosen)


def select_pages(pdf_path: str | Path, max_pages: int = 6) -> tuple[list[int], int]:
    with pymupdf.open(pdf_path) as doc:
        texts = [page.get_text("text") for page in doc]
    return select_pages_from_texts(texts, max_pages), len(texts)


def summarize_document(
    document_id: str,
    page_count: int,
    page_states: dict[int, dict],
):
    """Aggregate page results and derive document-level decisions."""
    extractions = {
        page: PageExtraction.model_validate(state["extraction"])
        for page, state in page_states.items()
    }

    document = aggregate_document(
        document_id,
        page_count,
        extractions,
        require_all_pages=False,
    )
    risks = detect_document_role_risks(document)
    risky_fields = {risk["field"]: risk for risk in risks}

    decisions = {}

    for field in FIELDS:
        doc_field = document.fields[field]

        page_actions = {
            page: (state.get("final_decisions") or {}).get(field, {}).get("final_action")
            for page, state in page_states.items()
        }

        if doc_field.status == "present":
            source_pages = [source.page_number for source in doc_field.sources]
            accepted = any(page_actions.get(p) in ACCEPTING for p in source_pages)
            reason = (
                "Accepted on at least one source page"
                if accepted else "No source page was accepted"
            )
        elif doc_field.status == "not_present":
            accepted = all(action in ACCEPTING for action in page_actions.values())
            reason = (
                "Absence accepted on all processed pages"
                if accepted else "Absence not verified on every processed page"
            )
        else:
            accepted = False
            reason = f"Document-level status: {doc_field.status}"
        
        if field in risky_fields:
            accepted = False
            reason = risky_fields[field]["reason"]

        decisions[field] = {
            "final_action": "accept" if accepted else "review",
            "reason": reason,
            "page_actions": page_actions,
        }

    return document, decisions, risks


def run_document(
    pdf_path: str | Path,
    *,
    invoke: Callable[[dict], dict],
    max_pages: int = 6,
    flags: dict | None = None,
) -> dict:
    """Run the page-level graph on selected pages and aggregate."""
    pdf_path = Path(pdf_path)
    pages, page_count = select_pages(pdf_path, max_pages)

    page_states = {}

    for page in pages:
        print(f"  page {page}/{page_count}", flush=True)
        page_states[page] = invoke({
            "pdf_path": str(pdf_path),
            "page_number": page,
            "extraction_method": "text",
            "retry_count": 0,
            **(flags or {}),
        })

    document, decisions, risks = summarize_document(pdf_path.stem, page_count, page_states)

    status = (
        "completed"
        if all(d["final_action"] == "accept" for d in decisions.values())
        else "review_required"
    )

    return {
        "document_id": pdf_path.stem,
        "page_count": page_count,
        "pages_processed": pages,
        "pages_skipped": [p for p in range(1, page_count + 1) if p not in pages],
        "status": status,
        "document_extraction": document.model_dump(mode="json"),
        "document_decisions": decisions,
        "role_risks": risks,
        "page_results": {
            str(page): {
                "workflow_status": state.get("status"),
                "processing_method": state.get("processing_method"),
                "prediction": state.get("extraction"),
                "final_decisions": state.get("final_decisions"),
                "cross_modal": state.get("cross_modal"),
                "correction_actions": [
                    entry.get("action") for entry in state.get("correction_history", [])
                ],
                "metrics": state.get("metrics", {}),
            }
            for page, state in page_states.items()
        },
    }