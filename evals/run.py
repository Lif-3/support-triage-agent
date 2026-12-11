"""Run the labelled ticket set and print accuracy, escalation recall, latency.

    python -m evals.run            # uses Claude if ANTHROPIC_API_KEY is set, else the rule baseline
    python -m evals.run --baseline # force the rule baseline (free, no key)
"""
import argparse
import json
import os
import statistics
import sys
from pathlib import Path

from app.classifier import RuleClassifier, get_classifier, timed_triage
from app.policy import decide
from app.schemas import TicketIn

HERE = Path(__file__).parent


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--baseline", action="store_true", help="use the keyword baseline instead of Claude")
    ap.add_argument("--min-category-acc", type=float, default=0.0, help="exit 1 if category accuracy is below this")
    args = ap.parse_args()

    clf = RuleClassifier() if args.baseline else get_classifier()
    rows = [json.loads(l) for l in (HERE / "tickets.jsonl").read_text().splitlines() if l.strip()]

    cat_ok = pri_ok = 0
    esc_tp = esc_fn = esc_fp = 0
    latencies, misses = [], []
    tokens_in = tokens_out = 0
    for r in rows:
        ticket = TicketIn(subject=r["subject"], body=r["body"])
        try:
            t, ms = timed_triage(clf, ticket)
        except Exception as exc:
            misses.append({"subject": r["subject"], "error": str(exc)})
            continue
        d = decide(t)
        latencies.append(ms)
        tokens_in += clf.last_usage[0]
        tokens_out += clf.last_usage[1]
        exp = r["expect"]
        cat_ok += t.category.value == exp["category"]
        pri_ok += t.priority.value == exp["priority"]
        if exp["needs_human"] and d.needs_human:
            esc_tp += 1
        elif exp["needs_human"]:
            esc_fn += 1
        elif d.needs_human:
            esc_fp += 1
        if t.category.value != exp["category"] or d.needs_human != exp["needs_human"]:
            misses.append({"subject": r["subject"], "got": [t.category.value, t.priority.value, d.needs_human],
                           "want": [exp["category"], exp["priority"], exp["needs_human"]]})

    n = len(rows)
    # Prices in USD per million tokens; defaults are Claude Opus 5.5 list prices. Override for other models.
    price_in = float(os.getenv("PRICE_IN_PER_MTOK", "4"))
    price_out = float(os.getenv("PRICE_OUT_PER_MTOK", "20"))
    cost = (tokens_in * price_in + tokens_out * price_out) / 1_000_000
    report = {
        "classifier": clf.name,
        "tickets": n,
        "category_accuracy": round(cat_ok / n, 3),
        "priority_accuracy": round(pri_ok / n, 3),
        "escalation_recall": round(esc_tp / max(esc_tp + esc_fn, 1), 3),
        "unneeded_escalations": esc_fp,
        "median_latency_ms": int(statistics.median(latencies)) if latencies else None,
        "avg_tokens_in": round(tokens_in / n),
        "avg_tokens_out": round(tokens_out / n),
        "cost_per_ticket_usd": round(cost / n, 5),
    }
    print(json.dumps(report, indent=2))
    if misses:
        print(f"\n{len(misses)} misses:")
        for m in misses:
            print(" -", json.dumps(m))
    out = HERE / "results"
    out.mkdir(exist_ok=True)
    (out / f"{clf.name}.json").write_text(json.dumps({"report": report, "misses": misses}, indent=2))
    return 0 if report["category_accuracy"] >= args.min_category_acc else 1


if __name__ == "__main__":
    sys.exit(main())
