"""Stratified random sampling of the held-out test set from Diavgeia.

Implements benchmark_v1/EVALUATION_PROTOCOL.md §2. Uses only the Diavgeia
API (no LLM calls). Deterministic given SEED and the API state.
"""
import argparse
import json
import random
import time
from dataclasses import asdict
from datetime import datetime, timezone
from pathlib import Path
from collections import Counter

import pymupdf

from scripts.collect_diavgeia import (
    API_BASE,
    atomic_write,
    create_session,
    fetch_metadata,
    inspect_pdf,
)
from src.ingestion.page_quality import assess_page_quality


SEED = 2026
OUT = Path("data/test")
PDF_DIR = OUT / "pdf"
META_DIR = OUT / "metadata"
MANIFEST = OUT / "manifest.json"

MAX_PAGES = 15
PAGE_SIZE = 20
MAX_RESULT_PAGES = 50
MAX_PER_ORG = 2           # diversity: at most 2 documents per issuing organization
MAX_PER_RESULT_PAGE = 2   # diversity: spread picks across result pages

STRATA = [
    {"name": "assignments", "type": "Δ.1", "quota": 14, "from": "2025-01-01", "to": "2025-12-31", "hard": False},
    {"name": "awards", "type": "Δ.2.2", "quota": 6, "from": "2025-01-01", "to": "2025-12-31", "hard": False},
    {"name": "tenders", "type": "Δ.2.1", "quota": 8, "from": "2025-01-01", "to": "2025-12-31", "hard": False},
    {"name": "contracts", "type": "Γ.3.4", "quota": 6, "from": "2025-01-01", "to": "2025-12-31", "hard": False},
    {"name": "hard", "type": "Δ.1", "quota": 6, "from": "2012-01-01", "to": "2014-12-31", "hard": True},
]

# Legacy prototype documents (doc_001-003) were seen during development.
EXCLUDE_ADAS = {"Ψ00Γ46ΜΤΛΒ-3ΒΖ", "Ρ3ΩΞ4653ΠΩ-3Χ1", "ΡΩ6Α46ΜΤΛΒ-ΚΗΓ"}


def search(session, decision_type, date_from, date_to, page):
    response = session.get(
        f"{API_BASE}/search",
        params={
            "type": decision_type,
            "from_issue_date": date_from,
            "to_issue_date": date_to,
            "size": PAGE_SIZE,
            "page": page,
        },
        timeout=(10, 30),
    )
    response.raise_for_status()
    data = response.json()
    return data.get("decisions", []), (data.get("info") or {}).get("total")


def load_exclusions():
    adas, hashes = set(EXCLUDE_ADAS), set()
    for path in Path("data/metadata").glob("*.json"):
        meta = json.loads(path.read_text(encoding="utf-8"))
        adas.add(meta["ada"])
        hashes.add(meta.get("pdf_sha256"))
    return adas, hashes


def page1_quality(pdf_bytes):
    with pymupdf.open(stream=pdf_bytes, filetype="pdf") as document:
        return assess_page_quality(document[0])


def is_hard(quality):
    return (
        quality.text_chars < 500
        or quality.image_coverage >= 0.5
        or quality.unassigned_char_count > 0
    )


def download_pdf(session, decision):
    url = decision.get("documentUrl") or ""
    if not url.startswith("https://diavgeia.gov.gr/doc/"):
        raise ValueError("Unexpected document URL")
    response = session.get(url, timeout=(10, 90))
    response.raise_for_status()
    return response.content


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--dry-run", action="store_true", help="Only print result counts per stratum")
    parser.add_argument("--delay", type=float, default=1.0)
    args = parser.parse_args()

    rng = random.Random(SEED)
    excluded_adas, excluded_hashes = load_exclusions()
    seen = set()
    org_counts = Counter()

    records, rejected, shortfall = [], [], {}

    with create_session() as session:
        for stratum in STRATA:
            _, total = search(session, stratum["type"], stratum["from"], stratum["to"], 0)
            print(f"[{stratum['name']}] type={stratum['type']} {stratum['from']}..{stratum['to']} total={total}", flush=True)

            if args.dry_run:
                continue

            n_pages = max(1, min(MAX_RESULT_PAGES, (total or PAGE_SIZE) // PAGE_SIZE))
            result_pages = list(range(n_pages))
            rng.shuffle(result_pages)

            selected = 0

            for result_page in result_pages:
                if selected >= stratum["quota"]:
                    break

                decisions, _ = search(session, stratum["type"], stratum["from"], stratum["to"], result_page)
                rng.shuffle(decisions)
                time.sleep(args.delay)
                taken_here = 0

                for item in decisions:
                    if selected >= stratum["quota"]:
                        break
                    if taken_here >= MAX_PER_RESULT_PAGE:
                        break

                    ada = item.get("ada")
                    if not ada or ada in seen:
                        continue
                    seen.add(ada)

                    if ada in excluded_adas:
                        rejected.append({"ada": ada, "stratum": stratum["name"], "reason": "seen_in_development"})
                        continue

                    try:
                        decision = fetch_metadata(session, ada)
                        pdf_bytes = download_pdf(session, decision)
                        technical = inspect_pdf(pdf_bytes)
                        quality = page1_quality(pdf_bytes)
                    except Exception as exc:
                        rejected.append({"ada": ada, "stratum": stratum["name"], "reason": f"error: {exc}"})
                        continue
                    finally:
                        time.sleep(args.delay)

                    org = decision.get("organizationId")
                    reason = None
                    if org_counts[org] >= MAX_PER_ORG:
                        reason = "organization_cap"
                    elif technical["pdf_sha256"] in excluded_hashes:
                        reason = "duplicate_hash"
                    elif technical["page_count"] > MAX_PAGES:
                        reason = "too_long"
                    elif stratum["hard"] and not is_hard(quality):
                        reason = "not_hard"

                    if reason:
                        rejected.append({"ada": ada, "stratum": stratum["name"], "reason": reason})
                        continue

                    PDF_DIR.mkdir(parents=True, exist_ok=True)
                    META_DIR.mkdir(parents=True, exist_ok=True)

                    pdf_path = PDF_DIR / f"{ada}.pdf"
                    atomic_write(pdf_path, pdf_bytes)
                    atomic_write(
                        META_DIR / f"{ada}.json",
                        json.dumps({
                            "source": "diavgeia",
                            "ada": ada,
                            "collected_at": datetime.now(timezone.utc).isoformat(),
                            **technical,
                            "decision": decision,
                        }, ensure_ascii=False, indent=2).encode("utf-8"),
                    )

                    issue_ms = decision.get("issueDate")
                    records.append({
                        "ada": ada,
                        "stratum": stratum["name"],
                        "decision_type": stratum["type"],
                        "issue_date": (
                            datetime.fromtimestamp(issue_ms / 1000, timezone.utc).date().isoformat()
                            if issue_ms else None
                        ),
                        "subject": decision.get("subject"),
                        "page_count": technical["page_count"],
                        "sha256": technical["pdf_sha256"],
                        "pdf_path": str(pdf_path),
                        "page1_quality": asdict(quality),
                        "split": "test",
                        "organization_id": org,
                    })
                    selected += 1
                    org_counts[org] += 1
                    taken_here += 1
                    print(f"  + {ada} ({technical['page_count']} p.) {(decision.get('subject') or '')[:60]}", flush=True)

            if selected < stratum["quota"]:
                shortfall[stratum["name"]] = stratum["quota"] - selected
                print(f"  ! shortfall: {stratum['quota'] - selected}", flush=True)

    if args.dry_run:
        print("Dry run: nothing downloaded")
        return

    OUT.mkdir(parents=True, exist_ok=True)
    MANIFEST.write_text(json.dumps({
        "version": "test_v1",
        "protocol": "benchmark_v1/EVALUATION_PROTOCOL.md",
        "created_at": datetime.now(timezone.utc).isoformat(),
        "sampling": {
            "seed": SEED,
            "strata": STRATA,
            "max_pages": MAX_PAGES,
            "excluded_adas": len(excluded_adas),
            "candidates_seen": len(seen),
            "max_per_org": MAX_PER_ORG,
            "max_per_result_page": MAX_PER_RESULT_PAGE,
        },
        "shortfall": shortfall,
        "records": records,
        "rejected": rejected,
    }, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    print(f"\nSelected {len(records)} documents | rejected {len(rejected)} | shortfall {shortfall or 'none'}")
    print("Manifest:", MANIFEST)


if __name__ == "__main__":
    main()