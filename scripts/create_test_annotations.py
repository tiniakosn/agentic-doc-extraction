"""Create document-level annotation skeletons for the held-out test set.

Never overwrites an existing annotation file. Hints come from Diavgeia
metadata and must be confirmed in the PDF (protocol §4).
"""
import json
from pathlib import Path

MANIFEST = Path("data/test/manifest.json")
META_DIR = Path("data/test/metadata")
OUT_DIR = Path("benchmark_v1/test_annotations")

FIELDS = ("document_type", "issuing_authority", "recipient", "contractor", "contractor_tax_id")


def main():
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    OUT_DIR.mkdir(parents=True, exist_ok=True)

    created = skipped = 0

    for record in manifest["records"]:
        ada = record["ada"]
        path = OUT_DIR / f"{ada}.json"

        if path.exists():
            skipped += 1
            continue

        meta = json.loads((META_DIR / f"{ada}.json").read_text(encoding="utf-8"))
        decision = meta.get("decision", {})
        extra = decision.get("extraFieldValues") or {}

        annotation = {
            "schema_version": "1.0",
            "annotation_id": f"{ada}_test_v1",
            "document": {
                "document_id": ada,
                "pdf_path": record["pdf_path"],
                "sha256": record["sha256"],
                "page_count": record["page_count"],
                "split": "test",
            },
            "scope": "document",
            "page_number": None,
            "fields": {
                field: {"status": "uncertain", "value": None, "evidence": [], "notes": "TODO"}
                for field in FIELDS
            },
            "financial_observations": [],
            "review": {"status": "pending", "reviewer": None, "reviewed_at": None, "notes": ""},
            "annotation_hints": {
                "stratum": record["stratum"],
                "diavgeia_type": record["decision_type"],
                "subject": decision.get("subject"),
                "document_url": decision.get("documentUrl"),
                "metadata_persons": extra.get("person"),
                "warning": "Hints only. Confirm every value in the PDF.",
            },
        }

        path.write_text(json.dumps(annotation, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        created += 1

    print(f"Created {created} skeletons | kept {skipped} existing | folder: {OUT_DIR}")


if __name__ == "__main__":
    main()