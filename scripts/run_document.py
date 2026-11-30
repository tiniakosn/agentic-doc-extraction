"""Run the multimodal workflow on a whole (multi-page) PDF."""
import argparse
import json
from datetime import datetime, timezone
from pathlib import Path

from benchmark_v1.scripts.run_workflow_pilot import invoke_with_rate_limit_retry
from src.document_pipeline import run_document
from src.multimodal_graph import build_multimodal_graph


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--pdf", required=True)
    parser.add_argument("--max-pages", type=int, default=6)
    parser.add_argument("--no-reflection", action="store_true")
    parser.add_argument("--no-vlm-escalation", action="store_true")
    parser.add_argument("--no-cross-modal", action="store_true")
    args = parser.parse_args()

    pdf_path = Path(args.pdf)
    if not pdf_path.is_file():
        raise FileNotFoundError(pdf_path)

    flags = {
        "reflection_enabled": not args.no_reflection,
        "vlm_escalation_enabled": not args.no_vlm_escalation,
        "cross_modal_enabled": not args.no_cross_modal,
    }

    graph = build_multimodal_graph()

    print("Document:", pdf_path.name, flush=True)

    result = run_document(
        pdf_path,
        invoke=lambda state: invoke_with_rate_limit_retry(graph, state)[0],
        max_pages=args.max_pages,
        flags=flags,
    )
    result["config"] = {**flags, "max_pages": args.max_pages}

    run_id = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    output_dir = Path("evaluation_results/documents")
    output_dir.mkdir(parents=True, exist_ok=True)
    output_path = output_dir / f"{pdf_path.stem}_{run_id}.json"
    output_path.write_text(
        json.dumps(result, ensure_ascii=False, indent=2, default=str) + "\n",
        encoding="utf-8",
    )

    print("Pages processed:", result["pages_processed"], "| skipped:", len(result["pages_skipped"]))
    print("Document status:", result["status"])
    for field, decision in result["document_decisions"].items():
        doc_field = result["document_extraction"]["fields"][field]
        print(f"  {field:18} {doc_field['status']:12} {str(doc_field.get('value'))[:45]:45} → {decision['final_action']}")
    print("Saved:", output_path)


if __name__ == "__main__":
    main()