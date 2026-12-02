"""Stratified random sampling of the development (dev) set from Diavgeia.

Same procedure as scripts/sample_test_set.py (reuses its functions), with:
- a different seed,
- exclusion of every test document (ADA + SHA-256),
- exclusion of every organization that appears in the test set,
so that development work never touches test documents or test organizations.
"""
import argparse
import json
import random
import time
from collections import Counter
from dataclasses import asdict
from datetime import datetime, timezone
from pathlib import Path

from scripts.collect_diavgeia import atomic_write, create_session, fetch_metadata, inspect_pdf
from scripts.sample_test_set import (
    EXCLUDE_ADAS,
    MAX_PAGES,
    MAX_PER_ORG,
    MAX_PER_RESULT_PAGE,
    MAX_RESULT_PAGES,
    download_pdf,
    is_hard,
    load_exclusions,
    page1_quality,
    search,
)

SEED = 2027
OUT = Path("data/dev")
PDF_DIR = OUT / "pdf"
META_DIR = OUT / "metadata"
MANIFEST = OUT / "manifest.json"
TEST_MANIFEST = Path("data/test/manifest.json")

STRATA = [
    {"name": "assignments", "type": "Δ.1", "quota": 6, "from": "2025-01-01", "to": "2025-12-31", "hard": False},
    {"name": "awards", "type": "Δ.2.2", "quota": 3, "from": "2025-01-01", "to": "2025-12-31", "hard": False},
    {"name": "tenders", "type": "Δ.2.1", "quota": 3, "from": "2025-01-01", "to": "2025-12-31", "hard": False},
    {"name": "contracts", "type": "Γ.3.4", "quota": 3, "from": "2025-01-01", "to": "2025-12-31", "hard": False},
    {"name": "hard", "type": "Δ.1", "quota": 3, "from": "2012-01-01", "to": "2014-12-31", "hard": True},
]


def load_test_exclusions():
    """ADAs, hashes and organizations of the held-out test set."""
    manifest = json.loads(TEST_MANIFEST.read_text(encoding="utf-8"))
    records = manifest["records"]
    adas = {r["ada"] for r in records}
    hashes = {r["sha256"] for r in records}
    orgs = {r["organization_id"] for r in records if r.get("organization_id")}
    return adas, hashes, orgs


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--dry-run", action="store_true", help="Only print result counts per stratum")
    parser.add_argument("--delay", type=float, default=1.0)
    args = parser.parse_args()

    rng = random.Random(SEED)
    excluded_adas, excluded_hashes = load_exclusions()
    test_adas, test_hashes, test_orgs = load_test_exclusions()
    excluded_adas |= test_adas
    excluded_hashes |= test_hashes

    seen = set()
    org_counts = Counter()
    records, rejected, shortfall = [], [], {}

    with create_session() as session:
        for stratum in STRATA:
            _, total = search(session, stratum["type"], stratum["from"], stratum["to"], 0)
            print(f"[{stratum['name']}] type={stratum['type']} {stratum['from']}..{stratum['to']} total={total}", flush=True)
            if args.dry_run:
                continue

            n_pages = max(1, min(MAX_RESULT_PAGES, (total or 20) // 20))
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
                    if selected >= stratum["quota"] or taken_here >= MAX_PER_RESULT_PAGE:
                        break
                    ada = item.get("ada")
                    if not ada or ada in seen:
                        continue
                    seen.add(ada)

                    if ada in test_adas:
                        rejected.append({"ada": ada, "stratum": stratum["name"], "reason": "in_test_set"})
                        continue
                    if ada in excluded_adas:
                        rejected.append({"ada": ada, "stratum": stratum["name"], "reason": "seen_in_development"})
                        continue

                    try:
                        decision = fetch_metadata(session, ada)
                        org = decision.get("organizationId")
                        if org in test_orgs:
                            rejected.append({"ada": ada, "stratum": stratum["name"], "reason": "test_organization"})
                            continue
                        pdf_bytes = download_pdf(session, decision)
                        technical = inspect_pdf(pdf_bytes)
                        quality = page1_quality(pdf_bytes)
                    except Exception as exc:
                        rejected.append({"ada": ada, "stratum": stratum["name"], "reason": f"error: {exc}"})
                        continue
                    finally:
                        time.sleep(args.delay)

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
                        "split": "dev",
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
        "version": "dev_v2",
        "protocol": "benchmark_v1/EVALUATION_PROTOCOL.md",
        "created_at": datetime.now(timezone.utc).isoformat(),
        "sampling": {
            "seed": SEED,
            "strata": STRATA,
            "max_pages": MAX_PAGES,
            "excluded_adas": len(excluded_adas),
            "excluded_test_organizations": len(test_orgs),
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