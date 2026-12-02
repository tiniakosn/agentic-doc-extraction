"""Run one system over a whole split (dev or test) and write predictions.

Systems (benchmark_v1/EVALUATION_PROTOCOL.md §6):
  S1  digital text layer -> LLM, no verification
  S2  page image -> VLM, no verification
  S3  full adaptive agentic workflow
All systems use the same page selection and document-level aggregation.
Baselines accept every present/not_present field (they have no notion of
doubt), so their false acceptance rate equals their error rate.

Each document's full result is saved separately (error analysis, log-based
ablations); predictions.json is the input of src/evaluation/metrics.py.

    python -m scripts.run_set --split dev --system S1 --limit 2
    python -m scripts.run_set --split dev --system S3 --resume evaluation_results/dev_v2/S3_<stamp>

The test split runs only on a frozen, clean checkout (tag eval-freeze-*).
"""
import argparse
import json
import subprocess
import time
from datetime import datetime, timezone
from pathlib import Path

FIELDS = (
    "document_type",
    "issuing_authority",
    "recipient",
    "contractor",
    "contractor_tax_id",
)
SPLITS = {
    "dev": Path("data/dev/manifest.json"),
    "test": Path("data/test/manifest.json"),
}
# Protocol §9: development and test results are never mixed.
RESULTS_DIRS = {
    "dev": Path("evaluation_results/dev_v2"),
    "test": Path("evaluation_results/test_v1"),
}


# ---------------------------------------------------------------- versioning

def _git(*args):
    try:
        return subprocess.run(
            ["git", *args], capture_output=True, text=True, check=False
        ).stdout.strip()
    except OSError:
        return ""


def code_version():
    return {
        "commit": _git("rev-parse", "HEAD"),
        "tags": _git("tag", "--points-at", "HEAD").split(),
        "dirty": bool(_git("status", "--porcelain")),
    }


def assert_frozen(version):
    """The held-out test set may only be run on frozen, unmodified code."""
    if version["dirty"]:
        raise SystemExit("Refusing to run the test split: uncommitted changes.")
    if not any(tag.startswith("eval-freeze") for tag in version["tags"]):
        raise SystemExit("Refusing to run the test split: HEAD has no eval-freeze-* tag.")


# ---------------------------------------------------------------- conversion

def s3_predictions(result):
    """Convert a run_document() result into the metrics.py field format."""
    fields = (result.get("document_extraction") or {}).get("fields", {})
    decisions = result.get("document_decisions") or {}
    return {
        field: {
            "status": (fields.get(field) or {}).get("status"),
            "value": (fields.get(field) or {}).get("value"),
            "action": (decisions.get(field) or {}).get("final_action"),
        }
        for field in FIELDS
    }


def baseline_predictions(document_fields):
    """Baselines have no verification: every decided field is accepted."""
    predictions = {}
    for field in FIELDS:
        doc_field = document_fields.get(field) or {}
        status = doc_field.get("status")
        predictions[field] = {
            "status": status,
            "value": doc_field.get("value"),
            "action": "accept" if status in ("present", "not_present") else "review",
        }
    return predictions


def empty_extraction(fields):
    return {field: {"value": None, "status": "uncertain", "evidence": None} for field in fields}


def is_rate_limit(exc):
    text = f"{type(exc).__name__} {exc}".lower()
    return "rate" in text or "429" in text


def with_rate_limit_retry(fn, *args, attempts=5):
    for attempt in range(1, attempts + 1):
        try:
            return fn(*args)
        except Exception as exc:
            if not is_rate_limit(exc) or attempt == attempts:
                raise
            delay = min(90, 15 * attempt)
            print(f"  rate limit, waiting {delay}s ({attempt}/{attempts})", flush=True)
            time.sleep(delay)


# ---------------------------------------------------------------- systems

def make_s3_runner(flags, max_pages):
    from benchmark_v1.scripts.run_workflow_pilot import invoke_with_rate_limit_retry
    from src.document_pipeline import run_document
    from src.multimodal_graph import build_multimodal_graph

    graph = build_multimodal_graph()

    def run(pdf_path):
        result = run_document(
            pdf_path,
            invoke=lambda state: invoke_with_rate_limit_retry(graph, state)[0],
            max_pages=max_pages,
            flags=flags,
        )
        return result, s3_predictions(result)

    return run


def make_baseline_runner(modality, max_pages):
    import pymupdf

    from src.document_pipeline import select_pages, summarize_document
    from src.evaluation.document_aggregator import FIELDS as PAGE_FIELDS
    from src.extraction.llm_extractor import extract_from_text
    from src.extraction.vlm_extractor import extract_from_image

    accept_all = {field: {"final_action": "accept"} for field in PAGE_FIELDS}

    def extract_page(pdf_path, page):
        if modality == "text":
            with pymupdf.open(pdf_path) as doc:
                text = doc[page - 1].get_text("text")
            if not text.strip():
                return empty_extraction(PAGE_FIELDS), "empty_text_layer"
            extraction = with_rate_limit_retry(extract_from_text, text)
        else:
            extraction = with_rate_limit_retry(extract_from_image, str(pdf_path), page)
        return extraction.model_dump(mode="json"), None

    def run(pdf_path):
        pages, page_count = select_pages(pdf_path, max_pages)
        page_states, page_results = {}, {}

        for page in pages:
            print(f"  page {page}/{page_count}", flush=True)
            try:
                extraction, note = extract_page(pdf_path, page)
            except Exception as exc:
                if is_rate_limit(exc):
                    raise  # document is retried later with --resume
                extraction, note = empty_extraction(PAGE_FIELDS), f"extraction_error: {exc!r}"
            page_states[page] = {"extraction": extraction, "final_decisions": accept_all}
            page_results[str(page)] = {
                "processing_method": modality,
                "prediction": extraction,
                "note": note,
            }

        document, _, risks = summarize_document(pdf_path.stem, page_count, page_states)
        document_fields = document.model_dump(mode="json")["fields"]
        result = {
            "document_id": pdf_path.stem,
            "page_count": page_count,
            "pages_processed": pages,
            "document_extraction": {"fields": document_fields},
            "role_risks_not_used": risks,
            "page_results": page_results,
        }
        return result, baseline_predictions(document_fields)

    return run


SYSTEMS = {
    "S1": lambda flags, max_pages: make_baseline_runner("text", max_pages),
    "S2": lambda flags, max_pages: make_baseline_runner("vlm", max_pages),
    "S3": make_s3_runner,
}


# ---------------------------------------------------------------- main

def build_predictions(run_dir, meta):
    documents = {}
    for path in sorted((run_dir / "raw").glob("*.json")):
        if path.name.endswith(".error.json"):
            continue
        data = json.loads(path.read_text(encoding="utf-8"))
        documents[data["document_id"]] = {"fields": data["predictions"]}
    out = {**meta, "documents": documents}
    (run_dir / "predictions.json").write_text(
        json.dumps(out, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    return len(documents)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--split", choices=SPLITS, required=True)
    parser.add_argument("--system", choices=SYSTEMS, required=True)
    parser.add_argument("--resume", help="Existing run directory to continue")
    parser.add_argument("--limit", type=int, help="Only the first N documents (smoke test)")
    parser.add_argument("--max-pages", type=int, default=6)
    parser.add_argument("--no-reflection", action="store_true")
    parser.add_argument("--no-vlm-escalation", action="store_true")
    parser.add_argument("--no-cross-modal", action="store_true")
    args = parser.parse_args()

    version = code_version()
    if args.split == "test":
        assert_frozen(version)

    flags = {
        "reflection_enabled": not args.no_reflection,
        "vlm_escalation_enabled": not args.no_vlm_escalation,
        "cross_modal_enabled": not args.no_cross_modal,
    }

    if args.resume:
        run_dir = Path(args.resume)
        meta = json.loads((run_dir / "run.json").read_text(encoding="utf-8"))
        if (meta["split"], meta["system"]) != (args.split, args.system):
            raise SystemExit("Resume directory belongs to another split/system.")
        if meta["code_version"]["commit"] != version["commit"]:
            raise SystemExit("Resume refused: code changed since the run started.")
    else:
        stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
        run_dir = RESULTS_DIRS[args.split] / f"{args.system}_{stamp}"
        meta = {
            "split": args.split,
            "system": args.system,
            "config": {**flags, "max_pages": args.max_pages},
            "code_version": version,
            "started_at": datetime.now(timezone.utc).isoformat(),
        }
        (run_dir / "raw").mkdir(parents=True, exist_ok=True)
        (run_dir / "run.json").write_text(
            json.dumps(meta, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )

    records = json.loads(SPLITS[args.split].read_text(encoding="utf-8"))["records"]
    if args.limit:
        records = records[: args.limit]

    run = SYSTEMS[args.system](flags, args.max_pages)
    done = failed = 0

    for i, record in enumerate(records, 1):
        ada = record["ada"]
        raw_path = run_dir / "raw" / f"{ada}.json"
        error_path = run_dir / "raw" / f"{ada}.error.json"
        if raw_path.exists():
            continue

        print(f"[{i}/{len(records)}] {ada}", flush=True)
        try:
            result, predictions = run(Path(record["pdf_path"]))
        except Exception as exc:  # recorded and retried on --resume
            error_path.write_text(
                json.dumps({"document_id": ada, "error": repr(exc)}, ensure_ascii=False) + "\n",
                encoding="utf-8",
            )
            failed += 1
            print(f"  ! error: {exc}", flush=True)
            continue

        raw_path.write_text(
            json.dumps(
                {"document_id": ada, "predictions": predictions, "result": result},
                ensure_ascii=False, indent=2, default=str,
            ) + "\n",
            encoding="utf-8",
        )
        if error_path.exists():
            error_path.unlink()
        done += 1

    total = build_predictions(run_dir, meta)
    print(f"\nNew: {done} | errors: {failed} | documents with predictions: {total}/{len(records)}")
    print("Run directory:", run_dir)
    if failed:
        print(f"Continue later with: --resume {run_dir}")


if __name__ == "__main__":
    main()
