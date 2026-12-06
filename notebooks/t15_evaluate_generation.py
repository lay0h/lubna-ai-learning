"""Reproducible T15 generator evaluation. Run from the repository root."""

import argparse
import json
import statistics
import sys
from pathlib import Path
from time import perf_counter

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))

from app.api.adaptive import T15_SKILLS
from app.config import Settings
from app.services.micro_challenges import (
    Blueprint,
    MockProvider,
    choose,
    grade,
    provider_for,
)


def evaluate(provider):
    samples = []
    for skill in T15_SKILLS.values():
        for role in ("guided", "independent", "followup"):
            for level in (1, 2, 3):
                plan = Blueprint(skill["id"], skill["labId"], role, level)
                started = perf_counter()
                public, scoring, provenance = choose(plan, set(), provider)
                elapsed = (perf_counter() - started) * 1000
                _, score, maximum = grade(public, scoring, scoring["answer"])
                samples.append(
                    {
                        "lab": plan.lab,
                        "level": level,
                        "role": role,
                        "scope_match": (
                            public["skill_id"],
                            public["difficulty"],
                            public["mode"],
                        )
                        == (plan.skill, plan.difficulty, plan.role),
                        "verified": score == maximum and "answer" not in public,
                        "fallback": provenance["validation"].endswith("fallback"),
                        "accepted": provenance["validation"]
                        == "verified-closed-variant",
                        "source": provenance["source"],
                        "ms": elapsed,
                    }
                )

    fresh_count = 0
    for skill in T15_SKILLS.values():
        plan = Blueprint(skill["id"], skill["labId"], "independent", 1)
        used = set()
        while result := choose(plan, used):
            public, _, _ = result
            assert public["fingerprint"] not in used
            used.add(public["fingerprint"])
        fresh_count += len(used)

    return {
        "provider": provider.model,
        "samples": len(samples),
        "labs": sorted({row["lab"] for row in samples}),
        "accepted_structured_samples": sum(row["accepted"] for row in samples),
        "deterministic_verification_passes": sum(row["verified"] for row in samples),
        "catalog_scope_matches": sum(row["scope_match"] for row in samples),
        "fallbacks": sum(row["fallback"] for row in samples),
        "distinct_bank_cases_drained_once": fresh_count,
        "median_generation_ms": round(
            statistics.median(row["ms"] for row in samples), 3
        ),
        "token_usage": None,
        "cost": None,
        "human_review_results": None,
        "evaluates_learner_outcomes": False,
    }


if __name__ == "__main__":
    args = argparse.ArgumentParser()
    args.add_argument(
        "--hosted",
        action="store_true",
        help="Make one paid API request per matrix cell.",
    )
    config = args.parse_args()
    provider = provider_for(Settings()) if config.hosted else MockProvider()
    if config.hosted and (provider is None or isinstance(provider, MockProvider)):
        args.error(
            "Hosted evaluation requires LUBNA_T15_PROVIDER=hosted and a configured API key."
        )
    print(json.dumps(evaluate(provider), ensure_ascii=False, indent=2))
