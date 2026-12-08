"""Run bounded local T15 generation evaluations and write public review reports."""

import argparse
import csv
import json
import math
import statistics
import sys
from collections import Counter, defaultdict
from pathlib import Path
from time import perf_counter

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))

from app.config import Settings
from app.services.micro_challenges import (
    Blueprint,
    GenerationTrace,
    HostedProvider,
    MockProvider,
    grade,
    provider_for,
)
from app.services.micro_generation_v2 import SKILLS, MockV2Provider, generate

MAX_HOSTED_REQUESTS = 10


def plans(size):
    # Cycle the same known reference skills in both versions. Each five-item
    # block visits every world once and rotates through difficulty and role.
    for index in range(size):
        skill, (lab, _) = list(SKILLS.items())[index % len(SKILLS)]
        block, position = divmod(index, len(SKILLS))
        level = (position + block) % 3 + 1
        role = ("guided", "independent", "followup")[(position + block) % 3]
        action = {
            "guided": "guided_practice",
            "independent": "independent_check",
            "followup": "harder_challenge",
        }[role]
        yield Blueprint(skill, lab, role, level), action


def verify(public, scoring):
    """The private deterministic key passes, and changing every part fails it."""
    key = scoring["answer"]
    _, correct, maximum = grade(public, scoring, key)
    if correct != maximum or maximum != len(public["parts"]):
        return False
    for part in public["parts"]:
        ident = part["id"]
        options = [option["id"] for option in part["options"]]
        if len(options) != len(set(options)):
            return False
        if part["type"] == "number":
            wrong = str(int(key[ident]) + 1)
        elif part["type"] == "set":
            wrong = sorted(
                [
                    key[ident][0],
                    next(option for option in options if option not in key[ident]),
                ]
            )
        else:
            wrong = next(option for option in options if option != key[ident])
        if grade(public, scoring, {**key, ident: wrong})[1] != maximum - 1:
            return False
    return True


def evaluate(version, provider, size, *, hosted=False, request_cap=10, rates=None):
    if isinstance(provider, HostedProvider) and not hosted:
        raise ValueError("Hosted providers require explicit opt-in.")
    if hosted and not 5 <= size <= request_cap <= MAX_HOSTED_REQUESTS:
        raise ValueError(
            "Hosted runs require 5–10 samples within the explicit request cap."
        )
    if not 5 <= size <= 100:
        raise ValueError("Use 5–100 samples to cover all five labs.")
    rows = []
    served_ids = defaultdict(set)
    for number, (plan, action) in enumerate(plans(size), start=1):
        seen = served_ids[plan.skill]
        trace = GenerationTrace()
        started = perf_counter()
        result = generate(
            plan, seen, provider, version=version, action=action, trace=trace
        )
        elapsed = round((perf_counter() - started) * 1000, 3)
        public, private, provenance = result if result else (None, None, {})
        distinct = public is not None and public["fingerprint"] not in seen
        if public:
            seen.add(public["fingerprint"])
        cost = None
        if (
            rates
            and trace.usage
            and {"prompt_tokens", "completion_tokens"} <= trace.usage.keys()
        ):
            cost = round(
                (
                    trace.usage["prompt_tokens"] * rates[0]
                    + trace.usage["completion_tokens"] * rates[1]
                )
                / 1_000_000,
                10,
            )
        rows.append(
            {
                "sample": number,
                "lab": plan.lab,
                "skill": plan.skill,
                "difficulty": plan.difficulty,
                "role": plan.role,
                "instructional_action": action,
                "provider_attempted": trace.attempted,
                "provider_responded": trace.responded,
                "hosted_response_success": trace.responded if hosted else None,
                "provider_validation_accepted": trace.accepted,
                "served_question": public is not None,
                "genuine_novelty": distinct
                and provenance.get("genuinely_generated", False),
                "served_facts_unique": distinct,
                "duplicate_proposal": trace.duplicate,
                "fallback": provenance.get("validation", "").endswith("fallback"),
                "rejection_or_error": trace.error
                if trace.error
                else ("no_fresh_assessment" if not public else None),
                "source": provenance.get("source"),
                "validation": provenance.get("validation"),
                "prompt_version": provenance.get("prompt_version"),
                "model": provenance.get("model"),
                "provider_response_model": trace.response_model,
                "skill_aligned": bool(
                    public
                    and (public["lab_id"], public["skill_id"], public["objective_id"])
                    == (plan.lab, plan.skill, plan.skill)
                ),
                "difficulty_aligned": bool(
                    public
                    and (public["difficulty"], public["mode"], len(public["parts"]))
                    == (plan.difficulty, plan.role, plan.difficulty)
                ),
                "deterministic_key_verified": bool(public and verify(public, private)),
                "human_educational_validity": None,
                "provider_latency_ms": trace.provider_ms,
                "total_latency_ms": elapsed,
                "usage": trace.usage,
                "estimated_cost_usd": cost,
                "public_question": {
                    key: value for key, value in public.items() if key != "fingerprint"
                }
                if public
                else None,
            }
        )
    attempts = sum(row["provider_attempted"] for row in rows)
    responded = sum(row["provider_responded"] for row in rows)
    accepted = sum(row["provider_validation_accepted"] for row in rows)
    served = sum(row["served_question"] for row in rows)

    def rate(key, denominator):
        return (
            round(sum(bool(row[key]) for row in rows) / denominator, 4)
            if denominator
            else None
        )

    reported = [row["usage"] for row in rows if row["usage"]]
    costs = [
        row["estimated_cost_usd"]
        for row in rows
        if row["estimated_cost_usd"] is not None
    ]
    latencies = [
        row["provider_latency_ms"]
        for row in rows
        if row["provider_latency_ms"] is not None
    ]
    return {
        "version": version,
        "provider": provider.model,
        "mode": "hosted" if hosted else "mock",
        "sample_size": size,
        "request_cap": request_cap if hosted else None,
        "rates_usd_per_million": {"input": rates[0], "output": rates[1]}
        if rates
        else None,
        "summary": {
            "provider_requests": attempts,
            "provider_responses": responded,
            "provider_response_rate": round(responded / attempts, 4)
            if attempts
            else None,
            "hosted_response_success_rate": round(responded / attempts, 4)
            if hosted and attempts
            else None,
            "validation_accepted": accepted,
            "validation_acceptance_rate_per_response": round(accepted / responded, 4)
            if responded
            else None,
            "accepted_proposals_per_request": rate(
                "provider_validation_accepted", size
            ),
            "served_questions": served,
            "genuine_novelty_rate": rate("genuine_novelty", size),
            "fallback_rate": rate("fallback", size),
            "duplicate_proposal_rate": rate("duplicate_proposal", responded),
            "served_uniqueness_rate": rate("served_facts_unique", served),
            "skill_alignment_rate": rate("skill_aligned", served),
            "difficulty_alignment_rate": rate("difficulty_aligned", served),
            "deterministic_key_verification_rate": rate(
                "deterministic_key_verified", served
            ),
            "rejection_categories": dict(
                Counter(
                    row["rejection_or_error"]
                    for row in rows
                    if row["rejection_or_error"]
                )
            ),
            "median_provider_latency_ms": round(statistics.median(latencies), 3)
            if latencies
            else None,
            "median_total_latency_ms": round(
                statistics.median(row["total_latency_ms"] for row in rows), 3
            ),
            "usage_reported_requests": len(reported),
            "usage_reported_totals": {
                key: sum(item[key] for item in reported if key in item)
                for key in sorted({key for item in reported for key in item})
            }
            or None,
            "estimated_cost_covered_requests": len(costs),
            "estimated_cost_reported_usd": round(sum(costs), 10) if costs else None,
            "human_educational_validity": None,
        },
        "samples": rows,
    }


def write_csv(path, rows):
    with path.open("w", encoding="utf-8-sig", newline="") as output:
        writer = csv.DictWriter(output, fieldnames=list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(
            {
                key: json.dumps(value, ensure_ascii=False)
                if isinstance(value, (dict, list))
                else value
                for key, value in row.items()
            }
            for row in rows
        )


def write_json(path, data):
    path.write_text(
        json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )


def compare(directory):
    a, b = (
        json.loads((directory / f"{version}.json").read_text(encoding="utf-8"))
        for version in ("v1", "v2")
    )
    comparable = ("mode", "sample_size", "rates_usd_per_million")
    if any(a[key] != b[key] for key in comparable):
        raise ValueError(
            "Compare reports using the same mode, sample size, and cost rates."
        )
    if a["mode"] == "hosted" and a["provider"] != b["provider"]:
        raise ValueError("Compare hosted reports using the same model.")
    for report in (a, b):
        summary = report["summary"]
        if "validated_question_rate" in summary:
            summary.setdefault(
                "accepted_proposals_per_request", summary.pop("validated_question_rate")
            )
    rows = [
        {"metric": key, "v1": value, "v2": b["summary"][key]}
        for key, value in a["summary"].items()
    ]
    write_json(
        directory / "comparison.json",
        {
            "mode": a["mode"],
            "sample_size_per_version": a["sample_size"],
            "metrics": rows,
        },
    )
    write_csv(directory / "comparison.csv", rows)
    return rows


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--version", choices=("v1", "v2"), default="v2")
    parser.add_argument("--sample-size", type=int, default=10)
    parser.add_argument("--hosted", action="store_true")
    parser.add_argument(
        "--request-cap", type=int, help="Required with --hosted; maximum 10."
    )
    parser.add_argument(
        "--output-dir", type=Path, default=Path("t15-generation-reports")
    )
    parser.add_argument(
        "--compare",
        action="store_true",
        help="Compare existing reports without making requests.",
    )
    parser.add_argument("--input-usd-per-million", type=float)
    parser.add_argument("--output-usd-per-million", type=float)
    args = parser.parse_args(argv)
    if args.compare:
        if args.hosted:
            parser.error(
                "--compare reads reports only and cannot be combined with --hosted."
            )
        try:
            print(json.dumps(compare(args.output_dir), ensure_ascii=False, indent=2))
        except (OSError, ValueError) as error:
            parser.error(str(error))
        return
    if not 5 <= args.sample_size <= 100:
        parser.error("--sample-size must be 5–100 to cover all labs.")
    if args.hosted and (
        args.request_cap is None
        or not args.sample_size <= args.request_cap <= MAX_HOSTED_REQUESTS
    ):
        parser.error("Hosted runs require --request-cap between --sample-size and 10.")
    rates = (args.input_usd_per_million, args.output_usd_per_million)
    if any(value is not None for value in rates) and not all(
        value is not None and math.isfinite(value) and value >= 0 for value in rates
    ):
        parser.error("Supply both finite nonnegative token rates or neither.")
    provider = MockV2Provider() if args.version == "v2" else MockProvider()
    if args.hosted:
        settings = Settings()
        if settings.t15_provider != "hosted" or not settings.t15_api_key:
            parser.error(
                "Hosted mode requires the local backend .env and LUBNA_T15_PROVIDER=hosted."
            )
        provider = provider_for(settings)
    args.output_dir.mkdir(parents=True, exist_ok=True)
    report = evaluate(
        args.version,
        provider,
        args.sample_size,
        hosted=args.hosted,
        request_cap=args.request_cap or MAX_HOSTED_REQUESTS,
        rates=rates if rates[0] is not None else None,
    )
    write_json(args.output_dir / f"{args.version}.json", report)
    write_csv(args.output_dir / f"{args.version}.csv", report["samples"])
    print(json.dumps(report["summary"], ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
