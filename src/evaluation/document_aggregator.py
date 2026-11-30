
from src.schemas.page_extraction import PageExtraction
from src.evaluation.normalization import normalized_value
from src.schemas.document_extraction import (
    DocumentExtraction,
    DocumentField,
    PageFieldEvidence,
)

FIELDS = (
    "document_type",
    "issuing_authority",
    "recipient",
    "contractor",
    "contractor_tax_id",
)


def aggregate_document(
    document_id: str,
    page_count: int,
    page_extractions: dict[int, PageExtraction],
    *,
    require_all_pages: bool = True,
) -> DocumentExtraction:
    """Conservatively aggregate page-level extraction results.

    With require_all_pages=False, a non-empty subset of pages may be
    aggregated (page selection for long documents).
    """

    expected = set(range(1, page_count + 1))
    supplied = set(page_extractions)

    if require_all_pages and supplied != expected:
        raise ValueError(
            "All document pages must be supplied for aggregation"
        )

    if not supplied or not supplied <= expected:
        raise ValueError(
            "Supplied pages must be a non-empty subset of the document pages"
        )

    fields = {}

    for field_name in FIELDS:
        present = []
        uncertain_found = False

        for page_number, extraction in sorted(
            page_extractions.items()
        ):
            field = getattr(extraction, field_name)

            if field.status == "uncertain":
                uncertain_found = True

            if field.status == "present":
                present.append(
                    PageFieldEvidence(
                        page_number=page_number,
                        value=field.value,
                        evidence=field.evidence,
                    )
                )

        distinct_values = {
            normalized_value(field_name, source.value)
            for source in present
        }

        if len(distinct_values) > 1:
            fields[field_name] = DocumentField(
                status="conflict",
                sources=present,
                notes="Conflicting values across pages",
            )

        elif len(distinct_values) == 1:
            fields[field_name] = DocumentField(
                status="present",
                value=present[0].value,
                sources=present,
            )

        elif uncertain_found:
            fields[field_name] = DocumentField(
                status="uncertain",
                notes="At least one page is uncertain",
            )

        else:
            fields[field_name] = DocumentField(
                status="not_present",
                notes="Not established on any reviewed page",
            )

    return DocumentExtraction(
        document_id=document_id,
        page_count=page_count,
        fields=fields,
    )
