"""Prints a comparison table from the Locust *_stats.csv files of each phase."""
import csv
import sys
from pathlib import Path

PHASES = [
    ("phase1-normal", "Normal load, 15 users, HPA pinned to 2 replicas"),
    ("phase2-increased-no-scaling", "Increased load, 90 users, HPA pinned to 2 replicas"),
    ("phase3-step-load-hpa", "Step load 10 to 90 users, HPA enabled (2 to 6)"),
    ("phase4-increased-scaled", "Increased load, 90 users, after scaling"),
]


def aggregated(path):
    with open(path) as handle:
        for row in csv.DictReader(handle):
            if row["Name"] == "Aggregated":
                return row
    return None


def main(results_dir):
    lines = ["| Phase | Requests | Failures | RPS | Avg (ms) | Median (ms) | p95 (ms) | p99 (ms) |",
             "|---|---|---|---|---|---|---|---|"]
    for prefix, label in PHASES:
        path = Path(results_dir) / f"{prefix}_stats.csv"
        if not path.exists():
            continue
        r = aggregated(path)
        lines.append(
            f"| {label} | {r['Request Count']} | {r['Failure Count']} | "
            f"{float(r['Requests/s']):.1f} | {float(r['Average Response Time']):.0f} | "
            f"{r['Median Response Time']} | {r['95%']} | {r['99%']} |"
        )
    table = "\n".join(lines)
    print(table)
    (Path(results_dir) / "summary.md").write_text(table + "\n")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "load-results")
