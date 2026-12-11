"""Print the most recent locally measured synthetic fault-injection report."""

from __future__ import annotations

import json
from pathlib import Path

REPORT = (
    Path(__file__).resolve().parents[1]
    / "benchmarks"
    / "reports"
    / "offline-fault-injection-latest.json"
)


def main() -> None:
    if not REPORT.exists():
        raise SystemExit("No offline report exists. Run `make benchmark` first.")
    data = json.loads(REPORT.read_text())
    if data.get("benchmark") != "offline-fault-injection" or "synthetic" not in data.get(
        "data_type", ""
    ):
        raise SystemExit("Report metadata is missing or does not identify the synthetic benchmark.")
    print(f"{data['benchmark']} — {data['data_type']}")
    print(
        f"Trials: {data['trial_count']}; expected decisions matched: "
        f"{data['correct_decision_count']}"
    )
    print(f"Decision accuracy: {data['decision_accuracy']:.3f}")
    print(f"Measured latency (ns): p50={data['latency_ns']['p50']} p95={data['latency_ns']['p95']}")
    print(f"Policy: {data['policy_version']}; generated: {data['generated_at']}")
    print("These fixture results are not OSWorld task scores.")


if __name__ == "__main__":
    main()
