"""Produce a deterministic, offline review packet for the five T15 V2 skills."""

import argparse
import json
import re
import sys
import unicodedata
from itertools import combinations
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from app.services.micro_challenges import Blueprint, grade  # noqa: E402
from app.services.micro_generation_v2 import (  # noqa: E402
    ITEM_REVISION,
    SKILLS,
    MockV2Provider,
    generate,
)

# Explicit review fixtures independent of the implementation's answer indices.
# Pin the facts as well as the key so changes to mock sampling are visible.
FIXTURES = {
    "DA-01": (
        {"site": "garden", "learned_tool": "notes", "rule_tool": "password"},
        ("أ وحده؛ لأنه تدرب على أمثلة.", "قد تتغيّر نتيجة أ وحده.", "أجرّب المثال نفسه قبل تدريب أ وبعده."),
    ),
    "t13-class-balance": (
        {"large": 24, "small": 18, "dataset": "wildlife"},
        ("6", "أضيف 6 إلى «أرانب».", "أجمع 6 صور جديدة من «أرانب»."),
    ),
    "t13-word-context": (
        {"word": "مفتاح", "cue": "قفل"},
        (
            "أداة لفتح الباب",
            "يتغيّر إلى «زر يعزف نغمة».",
            "أستبدلها بمعنى «أداة لفتح الباب» في أ، وبمعنى «زر يعزف نغمة» في ب.",
        ),
    ),
    "t13-claim-status": (
        {"claim": 21, "reading": 33, "source": "unrelated"},
        (
            "لا يكفي للتحقّق",
            "يناقض الادعاء",
            "أزن عيّنة لُبنى اليوم وأقارن كتلتها بالرقم المذكور.",
        ),
    ),
    "t13-prompt-improvement": (
        {"goal": "recycling", "audience": "friends", "format": "short_card"},
        (
            "لمن تكتب الشرح.",
            "اشرح فرز النفايات في المدرسة لـ«أصدقاء النادي». الشكل: بطاقة من جملة واحدة.",
            "أبقِ الموضوع والقرّاء. غيّر الشكل إلى «بطاقة من جملة واحدة».",
        ),
    ),
}

REASONING = {
    "DA-01": ("Identify training from examples", "Predict effects of retraining", "Control inputs in a test"),
    "t13-class-balance": ("Compute the count gap", "Balance without removing images", "Balance with a fixed budget of distinct images"),
    "t13-word-context": ("Infer one contextual sense", "Update the sense in a new context", "Disambiguate both sentences without changing meaning"),
    "t13-claim-status": ("Classify an evidence relationship", "Reassess when evidence changes subject", "Design a direct test of the claim"),
    "t13-prompt-improvement": ("Spot an omitted constraint", "Select a prompt meeting all constraints", "Repair one violated constraint without losing satisfied ones"),
}


def normalized(text):
    decomposed = unicodedata.normalize("NFKD", text)
    return re.sub(r"[^\w]", "", decomposed).casefold()


def distinct_choices(question):
    return all(
        len({normalized(choice["label"]) for choice in part["options"]})
        == len(part["options"])
        for part in question["parts"]
    )


def candidate_answers(part, key):
    ids = [choice["id"] for choice in part["options"]]
    if part["type"] == "number":
        number = int(key)
        return [key, str(number - 1), str(number + 1)]
    if part["type"] == "set":
        return [sorted(pair) for pair in combinations(ids, 2)]
    return ids


def alternative_grades(question, private):
    key = private["answer"]
    full_score = len(key)
    for part in question["parts"]:
        part_id = part["id"]
        for candidate in candidate_answers(part, key[part_id]):
            _, earned, possible = grade(question, private, {**key, part_id: candidate})
            expected = full_score - (candidate != key[part_id])
            if possible != full_score or earned != expected:
                return False
    return True


def archived_items():
    archive = ROOT / "docs/t15-generation-mock/v2.json"
    by_skill = {}
    for row in json.loads(archive.read_text(encoding="utf-8"))["samples"]:
        if row.get("public_question"):
            by_skill.setdefault(row["skill"], row["public_question"])
    return by_skill


def evaluate():
    archived = archived_items()
    rows = []
    tiers = {}
    for skill, (lab, _) in SKILLS.items():
        fixture_facts, expected_labels = FIXTURES[skill]
        family = []
        for level, expected in enumerate(expected_labels, start=1):
            question, private, provenance = generate(
                Blueprint(skill, lab, "independent", level),
                set(),
                MockV2Provider(),
                version="v2",
            )
            primary = question["parts"][0]
            key = private["answer"]["decision"]
            label = next(
                (choice["label"] for choice in primary["options"] if choice["id"] == key),
                key,
            )
            family.append((question["fingerprint"], primary["label"]))
            rows.append({
                "lab": lab,
                "skill": skill,
                "difficulty": level,
                "intended_reasoning": REASONING[skill][level - 1],
                "item_revision": provenance.get("item_revision"),
                "checks": {
                    "mock_fixture_and_revision": (
                        provenance.get("source") == "mock-llm"
                        and provenance.get("facts") == fixture_facts
                        and provenance.get("item_revision") == ITEM_REVISION
                    ),
                    "skill_and_level_contract": (
                        question["skill_id"] == question["objective_id"] == skill
                        and question["lab_id"] == lab
                        and question["difficulty"] == len(question["parts"]) == level
                    ),
                    "distinct_normalized_choices": distinct_choices(question),
                    "independent_primary_fixture_key": label == expected,
                    "deterministic_alternative_grading": alternative_grades(question, private),
                },
                "before": archived[skill] if archived[skill]["difficulty"] == level else None,
                "after": question,
                "human_review": "not_run",
            })
        tiers[skill] = {
            "distinct_primary_tasks": len({label for _, label in family}) == 3,
            "same_facts_same_evidence_identity": len({identity for identity, _ in family}) == 1,
        }

    checks = {
        name: sum(row["checks"][name] for row in rows)
        for name in rows[0]["checks"]
    }
    return {
        "before_source": "committed pre-improvement V2 mock report",
        "after_source": "post-improvement V2 deterministic mock fixtures",
        "human_review": "not_run",
        "checks_passed": checks,
        "item_count": len(rows),
        "tier_checks_by_skill": tiers,
        "items": rows,
    }


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--output", type=Path, required=True)
    args = cli.parse_args()
    report = evaluate()
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    passed = all(count == report["item_count"] for count in report["checks_passed"].values())
    tiers_passed = all(
        all(checks.values()) for checks in report["tier_checks_by_skill"].values()
    )
    return 0 if passed and tiers_passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
