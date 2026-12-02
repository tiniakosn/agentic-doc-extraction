"""Document-level evaluation metrics (EVALUATION_PROTOCOL.md).

Compares system predictions with verified annotations, field by field.

Two views are reported:

1. Extraction quality (ignores accept/review):
   - tp: gold present, predicted present, values match
   - wrong: gold present, predicted present, values differ (counts as FP and FN)
   - fp: gold not_present, predicted present (hallucinated value)
   - fn: gold present, predicted not_present / uncertain / missing
   - tn: gold not_present, predicted not_present
   - abstain: gold not_present, predicted uncertain (neither right nor wrong)
   Precision = tp / (tp + wrong + fp), Recall = tp / (tp + wrong + fn).

2. Trust / selective prediction (uses the system's accept/review decision):
   - coverage: share of fields the system accepted automatically
   - false acceptance rate (FAR): share of accepted fields that are not correct
   A field is "correct" if its outcome is tp or tn.

Gold fields with status "uncertain" are excluded from scoring.

Prediction file format (written by the runners):
    {"system": "S3", "documents": {"<ADA>": {"fields": {
        "<field>": {"status": "present", "value": "...", "action": "accept"}}}}}
"""
import argparse
import json
import math
import random
import re
from pathlib import Path

from src.evaluation.normalization import normalized, normalized_value

FIELDS = (
    "document_type",
    "issuing_authority",
    "recipient",
    "contractor",
    "contractor_tax_id",
)
ACCEPT_ACTIONS = {"accept", "accept_with_evidence"}
CORRECT_OUTCOMES = {"tp", "tn"}

# Words that end the "Lenient: ..." part of an annotation note.
_LENIENT_STOP = re.compile(r"(?:\.\s+|\s+)(?:Distractor|Παγίδα|Σε άλλα|Υπογράφει|Στο |Το «)")


# ---------------------------------------------------------------- loading

def load_annotations(directory):
    """Verified annotations: {document_id: fields}."""
    gold = {}
    for path in sorted(Path(directory).glob("*.json")):
        data = json.loads(path.read_text(encoding="utf-8"))
        if (data.get("review") or {}).get("status") != "verified":
            continue
        gold[data["document"]["document_id"]] = data["fields"]
    return gold


def load_predictions(path):
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    documents = data.get("documents", data)
    return {
        doc_id: (doc.get("fields", doc) if isinstance(doc, dict) else {})
        for doc_id, doc in documents.items()
    }


# ---------------------------------------------------------------- matching

def lenient_aliases(notes):
    """Alternative accepted values written as 'Lenient: A / B' in annotation notes."""
    if not notes or "Lenient:" not in notes:
        return []
    text = notes.split("Lenient:", 1)[1]
    text = _LENIENT_STOP.split(text, maxsplit=1)[0]
    text = text.strip().rstrip(".").strip()
    return [alias.strip() for alias in text.split(" / ") if alias.strip()]


def _tokens(value):
    return set(re.findall(r"\w+", normalized(value) or ""))


def _tax_digits(value):
    return re.sub(r"\D", "", str(value or ""))


def values_match(field, predicted, gold, notes=None, mode="strict"):
    if predicted is None or gold is None:
        return False

    if field == "contractor_tax_id":
        return _tax_digits(predicted) == _tax_digits(gold) != ""

    if normalized_value(field, predicted) == normalized_value(field, gold):
        return True

    if mode != "lenient" or field == "document_type":
        return False

    pred_norm = normalized(predicted)
    if any(pred_norm == normalized(alias) for alias in lenient_aliases(notes)):
        return True

    # One value's words contained in the other's, covering at least half
    # of the longer value (e.g. "ΔΗΜΟΣ ΛΗΜΝΟΥ" vs "Δήμος Λήμνου Νομού Λέσβου").
    pred_tokens, gold_tokens = _tokens(predicted), _tokens(gold)
    small, large = sorted((pred_tokens, gold_tokens), key=len)
    return bool(small) and small <= large and len(small) * 2 >= len(large)


# ---------------------------------------------------------------- scoring

def field_outcome(field, gold_field, pred_field, mode="strict"):
    gold_status = gold_field.get("status")
    if gold_status not in ("present", "not_present"):
        return "excluded"

    pred_field = pred_field or {}
    pred_status = pred_field.get("status")
    pred_value = pred_field.get("value")
    if pred_status == "present" and not pred_value:
        pred_status = "uncertain"

    if pred_status == "present":
        if gold_status == "not_present":
            return "fp"
        if values_match(field, pred_value, gold_field.get("value"),
                        gold_field.get("notes"), mode):
            return "tp"
        return "wrong"

    if pred_status == "not_present":
        return "tn" if gold_status == "not_present" else "fn"

    # uncertain or missing prediction
    return "abstain" if gold_status == "not_present" else "fn"


def score(gold, predictions, mode="strict"):
    """Per (document, field) records."""
    records = []
    for doc_id, gold_fields in gold.items():
        pred_fields = predictions.get(doc_id, {})
        for field in FIELDS:
            gold_field = gold_fields.get(field, {})
            pred_field = pred_fields.get(field)
            outcome = field_outcome(field, gold_field, pred_field, mode)
            if outcome == "excluded":
                continue
            records.append({
                "document_id": doc_id,
                "field": field,
                "outcome": outcome,
                "correct": outcome in CORRECT_OUTCOMES,
                "accepted": (pred_field or {}).get("action") in ACCEPT_ACTIONS,
                "missing_document": doc_id not in predictions,
            })
    return records


def _ratio(num, den):
    return num / den if den else None


def summarize(records):
    counts = {k: 0 for k in ("tp", "wrong", "fp", "fn", "tn", "abstain")}
    for r in records:
        counts[r["outcome"]] += 1

    tp, wrong, fp, fn = counts["tp"], counts["wrong"], counts["fp"], counts["fn"]
    precision = _ratio(tp, tp + wrong + fp)
    recall = _ratio(tp, tp + wrong + fn)
    if precision is None or recall is None:
        f1 = None
    elif precision + recall == 0:
        f1 = 0.0
    else:
        f1 = 2 * precision * recall / (precision + recall)

    n = len(records)
    accepted = [r for r in records if r["accepted"]]
    wrong_accepted = sum(1 for r in accepted if not r["correct"])

    return {
        "n": n,
        **counts,
        "precision": precision,
        "recall": recall,
        "f1": f1,
        "accuracy": _ratio(sum(r["correct"] for r in records), n),
        "coverage": _ratio(len(accepted), n),
        "review_rate": _ratio(n - len(accepted), n),
        "false_acceptance_rate": _ratio(wrong_accepted, len(accepted)),
        "accepted_accuracy": _ratio(len(accepted) - wrong_accepted, len(accepted)),
    }


def summarize_by_field(records):
    result = {"overall": summarize(records)}
    for field in FIELDS:
        result[field] = summarize([r for r in records if r["field"] == field])
    return result


# ---------------------------------------------------------------- statistics

def bootstrap_ci(records, metric, iterations=2000, seed=2026, alpha=0.05):
    """Percentile CI, resampling whole documents (fields of a document are not independent)."""
    by_doc = {}
    for r in records:
        by_doc.setdefault(r["document_id"], []).append(r)
    doc_ids = sorted(by_doc)
    if not doc_ids:
        return None

    rng = random.Random(seed)
    values = []
    for _ in range(iterations):
        sample = [r for d in (rng.choice(doc_ids) for _ in doc_ids) for r in by_doc[d]]
        value = summarize(sample)[metric]
        if value is not None:
            values.append(value)
    if not values:
        return None

    values.sort()
    lo = values[int(len(values) * alpha / 2)]
    hi = values[min(len(values) - 1, int(len(values) * (1 - alpha / 2)))]
    return (lo, hi)


def mcnemar_exact(records_a, records_b):
    """Exact two-sided McNemar test on paired per-field correctness."""
    key = lambda r: (r["document_id"], r["field"])
    correct_b = {key(r): r["correct"] for r in records_b}
    b = c = 0
    for r in records_a:
        other = correct_b.get(key(r))
        if other is None:
            continue
        if r["correct"] and not other:
            b += 1
        elif other and not r["correct"]:
            c += 1
    n = b + c
    if n == 0:
        return {"a_only_correct": 0, "b_only_correct": 0, "p_value": 1.0}
    tail = sum(math.comb(n, k) for k in range(min(b, c) + 1)) / 2 ** n
    return {"a_only_correct": b, "b_only_correct": c, "p_value": min(1.0, 2 * tail)}


# ---------------------------------------------------------------- CLI

def _fmt(value):
    return "-" if value is None else f"{value:.3f}"


def print_table(name, summary):
    print(f"\n== {name}")
    print(f"{'field':20} {'n':>4} {'P':>6} {'R':>6} {'F1':>6} {'cov':>6} {'FAR':>6}")
    for field, s in summary.items():
        print(f"{field:20} {s['n']:>4} {_fmt(s['precision']):>6} {_fmt(s['recall']):>6} "
              f"{_fmt(s['f1']):>6} {_fmt(s['coverage']):>6} {_fmt(s['false_acceptance_rate']):>6}")


def main():
    parser = argparse.ArgumentParser(description="Document-level evaluation metrics")
    parser.add_argument("--annotations", required=True)
    parser.add_argument("--predictions", required=True, nargs="+")
    parser.add_argument("--out", help="Write full results as JSON")
    args = parser.parse_args()

    gold = load_annotations(args.annotations)
    results = {"annotations": args.annotations, "documents": len(gold), "systems": {}}
    strict_records = {}

    for path in args.predictions:
        predictions = load_predictions(path)
        name = Path(path).stem
        system = {}
        for mode in ("strict", "lenient"):
            records = score(gold, predictions, mode)
            summary = summarize_by_field(records)
            summary["overall"]["f1_ci95"] = bootstrap_ci(records, "f1")
            summary["overall"]["far_ci95"] = bootstrap_ci(records, "false_acceptance_rate")
            system[mode] = summary
            print_table(f"{name} [{mode}]", summary)
            if mode == "strict":
                strict_records[name] = records
        missing = sorted(set(gold) - set(predictions))
        system["missing_documents"] = missing
        if missing:
            print(f"  ! {len(missing)} documents without predictions (scored as fn/abstain)")
        results["systems"][name] = system

    names = list(strict_records)
    results["mcnemar_strict"] = {
        f"{a} vs {b}": mcnemar_exact(strict_records[a], strict_records[b])
        for i, a in enumerate(names) for b in names[i + 1:]
    }
    for pair, test in results["mcnemar_strict"].items():
        print(f"\nMcNemar {pair}: {test}")

    if args.out:
        Path(args.out).parent.mkdir(parents=True, exist_ok=True)
        Path(args.out).write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8")
        print("\nSaved:", args.out)


if __name__ == "__main__":
    main()
