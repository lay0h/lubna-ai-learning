"""Build a shareable, aggregate-only report from local hosted JSON or CSV files."""

import argparse
import csv
import json
import math
import statistics
from pathlib import Path

MAX_BYTES = 8_000_000
LABS = {
    "discover_ai",
    "visual_intelligence",
    "language_lab",
    "ai_detective",
    "prompt_lab",
}
FLAGS = (
    "provider_attempted",
    "provider_responded",
    "provider_validation_accepted",
    "genuine_novelty",
    "fallback",
    "served_question",
    "skill_aligned",
    "difficulty_aligned",
    "deterministic_key_verified",
    "duplicate_proposal",
)
TOKENS = ("prompt_tokens", "completion_tokens", "total_tokens")


def load_rows(path, version):
    if path.stat().st_size > MAX_BYTES:
        raise ValueError("Input exceeds the file size limit.")
    if path.suffix.lower() == ".json":
        obj = json.loads(path.read_text(encoding="utf-8-sig"))
        if obj.get("mode") != "hosted" or obj.get("version") != version:
            raise ValueError(
                "A JSON input must be a hosted report for the selected version."
            )
        rows = obj["samples"]
    elif path.suffix.lower() == ".csv":
        with path.open(encoding="utf-8-sig", newline="") as source:
            rows = list(csv.DictReader(source))
    else:
        raise ValueError("Use a JSON or CSV input.")
    if not isinstance(rows, list) or not 1 <= len(rows) <= 1000:
        raise ValueError("Expected 1–1000 samples.")
    return [project(row) for row in rows]


def project(row):
    if row.get("lab") not in LABS or row.get("hosted_response_success") not in (
        True,
        False,
        "True",
        "False",
    ):
        raise ValueError("Expected hosted sample rows with known laboratories.")
    flags = {}
    for key in FLAGS:
        value = row[key]
        if type(value) is bool:
            flags[key] = value
        elif value in ("True", "False"):
            flags[key] = value == "True"
        else:
            raise ValueError("Invalid boolean in a metric field.")
    if (row["hosted_response_success"] in (True, "True")) != flags[
        "provider_responded"
    ]:
        raise ValueError("Hosted response counters disagree.")
    if (flags["provider_validation_accepted"] and not flags["provider_responded"]) or (
        flags["provider_responded"] and not flags["provider_attempted"]
    ):
        raise ValueError("Provider counters disagree.")
    raw_ms = row.get("provider_latency_ms")
    ms = None if raw_ms in (None, "") else float(raw_ms)
    if ms is not None and not (math.isfinite(ms) and 0 <= ms <= 600_000):
        raise ValueError("Invalid latency.")
    usage = row.get("usage")
    if isinstance(usage, str):
        usage = json.loads(usage) if usage else None
    counts = {}
    for key in TOKENS:
        n = usage.get(key) if isinstance(usage, dict) else None
        if n is not None:
            if type(n) is not int or not 0 <= n <= 10_000_000:
                raise ValueError("Invalid token count.")
            counts[key] = n
    return flags, ms, counts


def summarize(rows):
    counts = {key: sum(flags[key] for flags, _, _ in rows) for key in FLAGS}
    times = [ms for _, ms, _ in rows if ms is not None]
    totals = [
        tokens["total_tokens"] for _, _, tokens in rows if "total_tokens" in tokens
    ]
    return {
        "requests": len(rows),
        "provider_calls": counts["provider_attempted"],
        "provider_responses": counts["provider_responded"],
        "accepted_proposals": counts["provider_validation_accepted"],
        "novel_fact_sets": counts["genuine_novelty"],
        "fallbacks": counts["fallback"],
        "served_questions": counts["served_question"],
        "skill_matches": counts["skill_aligned"],
        "difficulty_matches": counts["difficulty_aligned"],
        "verified_keys": counts["deterministic_key_verified"],
        "duplicate_proposals": counts["duplicate_proposal"],
        "median_provider_latency_ms": statistics.median(times) if times else None,
        "reported_tokens": sum(totals) if totals else None,
        "token_reported_requests": len(totals),
    }


def write_report(v1, v2, output):
    versions = {"v1": summarize(v1), "v2": summarize(v2)}
    output.mkdir(parents=True, exist_ok=True)
    (output / "hosted.json").write_text(
        json.dumps(
            {"source": "sanitized-hosted-aggregate", "versions": versions}, indent=2
        )
        + "\n",
        encoding="utf-8",
    )
    with (output / "hosted.csv").open("w", encoding="utf-8-sig", newline="") as file:
        writer = csv.DictWriter(
            file, fieldnames=["version", *versions["v1"]], lineterminator="\n"
        )
        writer.writeheader()
        for version, values in versions.items():
            writer.writerow({"version": version, **values})


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--v1", required=True, type=Path)
    parser.add_argument("--v2", required=True, type=Path)
    parser.add_argument("--output-dir", required=True, type=Path)
    args = parser.parse_args()
    try:
        write_report(
            load_rows(args.v1, "v1"), load_rows(args.v2, "v2"), args.output_dir
        )
    except (OSError, ValueError, TypeError, KeyError, AttributeError, csv.Error):
        parser.exit(
            2,
            "Import failed. Check the file format, version and hosted metric fields.\n",
        )
    print("Wrote aggregate-only hosted.json and hosted.csv.")


if __name__ == "__main__":
    main()
