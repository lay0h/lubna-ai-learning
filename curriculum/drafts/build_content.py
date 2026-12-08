"""Build a review package. Called manually, never by the published curriculum loader."""

import argparse
import ast
from collections import Counter
from hashlib import sha256
from itertools import combinations
import json
from pathlib import Path
import re

REPO = Path(__file__).resolve().parents[2]
SCOPE_FIELDS = ("contentVersion", "worldId", "lessonId", "objectiveId", "activityId")


def require(condition, message):
    if not condition:
        raise ValueError(message)


def table(path, names):
    result = []
    for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        if not line.strip() or line.startswith("#"):
            continue
        fields = [value.strip() for value in line.split("|")]
        require(len(fields) == len(names) and all(fields), f"{path.name}:{number}: invalid row")
        result.append(dict(zip(names, fields, strict=True)))
    return result


def practice_rows(folder, package, knowledge):
    rows = table(folder / "practice.txt", (
        "family", "interest", "concept", "difficulty", "context", "aiTitle", "aiMechanism",
        "fixedTitle", "fixedMechanism", "hint",
    ))
    linked_misconceptions = {row["id"]: row["misconceptions"] for row in knowledge}
    feedback = {row["concept"]: row for row in table(folder / "feedback.txt", ("concept", "ai", "fixed"))}
    result = []
    for row in rows:
        visual, separator, hint = row["hint"].rpartition(". ")
        require(separator and hint.endswith("؟"), f"Expected a visual action and a guiding question: {row['family']}")
        for prefix, label in (("ai", "ai"), ("fixed", "not-ai")):
            title = row[f"{prefix}Title"]
            mechanism = row[f"{prefix}Mechanism"]
            concept = row["concept"]
            explanation = f"{mechanism}."
            result.append({
                "id": f"da01-p-{row['family']}-{label}", "semanticFamily": row["family"],
                "title": title, "scenario": f"{mechanism}.",
                "scenarioType": "hypothetical", "interestTags": [] if row["interest"] == "general" else [row["interest"]],
                "conceptIds": [concept], "difficulty": int(row["difficulty"]), "mechanism": mechanism,
                "classification": label, "explanation": explanation,
                "misconceptionIds": linked_misconceptions[concept],
                "feedback": {"afterCorrect": explanation, "afterIncorrect": feedback[concept][prefix]},
                "hint": hint,
                "visual": f"{visual}.",
                "context": row["context"], "contentVersion": package["contentVersion"], "reviewStatus": "draft",
            })
    return result


def assessments(path, mastery):
    fields = ("id", "semanticFamily", "concept", "type", "dimension" if mastery else "misconception",
              "prompt", "c1", "c2", "c3", "correct", "rationale")
    result = table(path, fields if mastery else (*fields[:-1], "distractor", "rationale"))
    for row in result:
        row["scenarioType"] = "hypothetical"
        row["options"] = [{"id": str(i), "label": row.pop(f"c{i}")} for i in range(1, 4)]
    return result


def load(folder):
    package = json.loads((folder / "package.json").read_text(encoding="utf-8"))
    teach = table(folder / "learn.txt", (
        "id", "context", "aiTitle", "aiDialogue", "fixedTitle", "fixedDialogue", "visual", "synthesis",
    ))
    knowledge = table(folder / "knowledge.txt", (
        "id", "title", "scientific", "child", "boundary", "related", "misconceptions", "example",
        "teachingGuidance", "studentQuestion", "sourceIds",
    ))
    mis = table(folder / "misconceptions.txt", (
        "id", "concepts", "evidence", "reasoning", "objective", "strategy", "reassessment", "fallback",
    ))
    for row in teach:
        row.update(scenarioType="hypothetical", speaker="لَبِنة")
    for row in knowledge:
        for key in ("related", "misconceptions", "sourceIds"):
            row[key] = row[key].split(",")
        row.update(scope=scope(package), reviewStatus="draft", tutorVisibility="draft-review-only")
    for row in mis:
        row["concepts"] = row["concepts"].split(",")
        row["knowledgeIds"] = row["concepts"].copy()
    return package, teach, knowledge, mis, practice_rows(folder, package, knowledge), (
        assessments(folder / "formative.txt", False), assessments(folder / "protected/mastery.txt", True)
    )


def scope(package):
    return {field: package[field] for field in SCOPE_FIELDS}


def tutor_projection(package, knowledge, trusted_scope, *, phase, active_item=None):
    """Draft offline use. The future server must supply the resolved scope and phase."""
    if trusted_scope != scope(package) or phase not in {"review", "support"} or active_item is not None:
        return []
    return [
        {
            "id": f"{package['objectiveId']}-k-{row['id']}", "scope": scope(package),
            "visibility": row["tutorVisibility"], "status": "draft", "title": row["title"],
            "text": "\n".join(row[key] for key in ("scientific", "child", "boundary", "teachingGuidance")),
            "sourceIds": row["sourceIds"], "conceptIds": [row["id"], *row["related"]],
        }
        for row in knowledge if row["tutorVisibility"] == "draft-review-only" and row["scope"] == trusted_scope
    ]


def select_practice(package, bank, interests, session_seed):
    """Choose one real comparison pair and six items from different families."""
    interests = set(interests)
    require(interests <= set(package["interestKeys"]), "Unknown onboarding interest")
    if not session_seed:
        raise ValueError("Use a server-generated opaque seed")
    order = lambda row: sha256(f"{session_seed}:{row['id']}".encode()).digest()
    ranked = sorted(bank, key=order)
    size = package["practice"]["size"]
    require(size == 8 and package["practice"]["maxInterestShare"] == 0.5, "Unsupported selector policy")
    match = lambda item: bool(interests.intersection(item["interestTags"]))
    families = {}
    for row in ranked:
        families.setdefault(row["semanticFamily"], []).append(row)
    pair = next(items for items in families.values() if len(items) == 2 and not match(items[0]))
    selected = list(pair)
    used_families = {pair[0]["semanticFamily"]}
    labels = ("ai", "not-ai")
    pairs_to_pick = 3
    # With the required independent comparison pair, four remaining items can be matches.
    for matched, rounds in ((True, 2 if interests else 0), (False, pairs_to_pick - (2 if interests else 0))):
        for _ in range(rounds):
            for label in labels:
                row = next((item for item in ranked if item["classification"] == label and match(item) == matched
                            and item["semanticFamily"] not in used_families), None)
                if row is None and matched:
                    row = next(item for item in ranked if item["classification"] == label and not match(item)
                               and item["semanticFamily"] not in used_families)
                require(row is not None, "Insufficient independent practice material")
                selected.append(row)
                used_families.add(row["semanticFamily"])
    exercises = [{"mode": "paired-comparison", "itemIds": [item["id"] for item in pair]}]
    for index, item in enumerate(selected[2:]):
        exercises.append({"mode": "classification" if index % 2 == 0 else "reason-selection", "itemIds": [item["id"]]})
    return {
        "contentVersion": package["contentVersion"],
        "exercises": [
            {**exercise, "optionIds": practice_question(exercise, bank, session_seed)[2]}
            for exercise in exercises
        ],
    }


def practice_question(exercise, bank, session_seed=None):
    """Return the prompt, server answer ID and internal option order separately."""
    by_id = {item["id"]: item for item in bank}
    rows = [by_id[id_] for id_ in exercise["itemIds"]]
    first = rows[0]
    mode = exercise["mode"]
    if mode == "classification":
        options = {"ai": "تستخدم الذكاء الاصطناعي", "not-ai": "ما تستخدم الذكاء الاصطناعي"}
        prompt, answer = "هل الأداة تستخدم الذكاء الاصطناعي عشان تسوي هذا الشي؟", first["classification"]
    else:
        options = {"appearance": "نعرف من شكل الجهاز", "speed": "نعرف من سرعة الجواب"}
        if mode == "reason-selection":
            counterpart = next(item for item in bank if item["semanticFamily"] == first["semanticFamily"]
                               and item["id"] != first["id"])
            options.update({"mechanism": first["mechanism"], "other-mechanism": counterpart["mechanism"]})
            prompt, answer = "وش اللي تسويه الأداة عشان تعطينا هذا الجواب أو الحركة؟", "mechanism"
        else:
            options["compare"] = f"الأداة الأولى: {first['mechanism']}. الأداة الثانية: {rows[1]['mechanism']}."
            prompt, answer = "الأداتين قدّامك. وش الفرق في طريقة شغلهم؟", "compare"
    ids = exercise.get("optionIds")
    if ids is None:
        require(bool(session_seed), "A new practice question needs a seed")
        ids = sorted(options, key=lambda id_: sha256(f"{session_seed}:{first['id']}:{id_}".encode()).digest())
    require(len(ids) == len(options) and set(ids) == options.keys(), "Invalid saved option order")
    # Use positional option IDs so the component cannot infer the answer from a semantic key.
    return {
        "prompt": prompt, "items": [{"id": item["id"], "scenario": item["scenario"]} for item in rows],
        "options": [{"id": str(index), "label": options[id_]} for index, id_ in enumerate(ids, 1)],
    }, str(ids.index(answer) + 1), ids


def resume_practice(package, bank, snapshot):
    """Resolve a trusted stored plan without recomputing it from student interests."""
    require(snapshot["contentVersion"] == package["contentVersion"], "Load the pinned draft version first")
    questions = []
    for exercise in snapshot["exercises"]:
        question, server_answer, _ = practice_question(exercise, bank)
        questions.append((question, server_answer))
    return questions


def provisional_support(formative, catalog, accepted_attempts):
    """Accept server-validated item/option IDs only. Reports candidate signals."""
    items = {item["id"]: item for item in formative}
    evidence = {}
    for item_id, option_id in accepted_attempts:
        item = items.get(item_id)
        if item and option_id == item["distractor"]:
            evidence.setdefault(item["misconception"], set()).add(item_id)
    return [
        {
            "candidateId": row["id"], "conceptIds": row["concepts"], "knowledgeIds": row["knowledgeIds"],
            "objective": row["objective"], "observations": row["evidence"],
            "evidenceItemIds": sorted(evidence[row["id"]]), "recheck": row["reassessment"],
            "confidence": "candidate",
        }
        for row in catalog if len(evidence.get(row["id"], ())) >= 2
    ]


def validate(bundle):
    package, teach, knowledge, mis, bank, (formative, mastery) = bundle
    published = json.loads((REPO / "curriculum/grade-4/release-1.0.0.json").read_text(encoding="utf-8"))
    onboarding = ast.parse((REPO / "backend/app/schemas/access.py").read_text(encoding="utf-8"))
    interests = next(node.value.slice.elts for node in onboarding.body
                     if isinstance(node, ast.Assign) and any(isinstance(t, ast.Name) and t.id == "Interest" for t in node.targets))
    require(package["interestKeys"] == [key.value for key in interests], "Onboarding IDs drifted")
    lesson = published["lessons"][package["lessonId"]]
    require(any(world["id"] == package["worldId"] for world in published["worlds"])
            and package["baseRelease"] == published["version"] and package["objectiveId"] == lesson["objectiveId"]
            and package["activityId"] == lesson["activity"], "Published lesson identity drifted")
    require(package["schemaVersion"] == 1 and package["reviewStatus"] == "draft"
            and re.fullmatch(r"\d+\.\d+\.\d+-draft\.[a-z0-9.]+", package["contentVersion"]), "Invalid draft metadata")
    require(len(teach) == 3 and len(knowledge) == 14 and len(mis) == 6 and len(bank) == 96, "Incomplete package")
    require(len(package["introduction"]) == 2 and all(
        "يستخدم الذكاء الاصطناعي" in row["aiDialogue"]
        and re.search(r"(?:ما|لا) يستخدم الذكاء الاصطناعي", row["fixedDialogue"]) for row in teach
    ), "Introductory comparisons must explain the two outcomes")
    require(Counter(item["difficulty"] for item in bank) == {1: 58, 2: 28, 3: 10},
            "Expected the reviewed introductory, intermediate and advanced allocation")
    require(all(not re.search(r"\b(?:نموذج|تدرب|معاملات|استدلال)\b", item["scenario"]) for item in bank),
            "Avoid technical cue words in practice prompts")
    ids = [row["id"] for group in (teach, knowledge, mis, bank, formative, mastery) for row in group]
    require(len(ids) == len(set(ids)) and all(re.fullmatch(r"[a-z0-9-]+", id_) for id_ in ids), "Duplicate or invalid IDs")
    known = {row["id"] for row in knowledge}
    misconceptions = {row["id"] for row in mis}
    for row in knowledge:
        require(set(row["related"]) <= known and set(row["misconceptions"]) <= misconceptions
                and set(row["sourceIds"]) <= package["sources"].keys(), f"Broken knowledge references: {row['id']}")
    for row in mis:
        require(set(row["concepts"] + row["knowledgeIds"]) <= known, f"Broken adaptive references: {row['id']}")
    for row in bank:
        require(row["difficulty"] in (1, 2, 3) and set(row["conceptIds"]) <= known
                and set(row["misconceptionIds"]) <= misconceptions, f"Invalid practice metadata: {row['id']}")
    for tag in [[], *([key] for key in package["interestKeys"])]:
        require(Counter(item["classification"] for item in bank if item["interestTags"] == tag)
                == dict.fromkeys(("ai", "not-ai"), 8 if not tag else 5), f"Unbalanced tag {tag}")
    bank_families = {row["semanticFamily"] for row in bank}
    other_families = [row["id"] for row in teach] + [row["semanticFamily"] for row in formative + mastery]
    require(not bank_families.intersection(other_families) and len(set(other_families)) == len(other_families),
            "Semantic family reused across stages")
    require(len({row["mechanism"] for row in bank}) == len(bank), "Repeated practice mechanism")
    for row in formative + mastery:
        require(row["concept"] in known and row["correct"] in {x["id"] for x in row["options"]}, "Invalid assessment")
        if "distractor" in row:
            require(row["distractor"] != row["correct"] and row["misconception"] in misconceptions, "Invalid adaptive distractor")
    require(all(count >= 2 for count in Counter(row["misconception"] for row in formative).values())
            and {row["misconception"] for row in formative} == misconceptions, "Missing independent adaptive signals")
    require({row["dimension"] for row in mastery} == set(package["mastery"]["dimensions"]), "Mastery dimensions incomplete")
    texts = [value for row in teach for key, value in row.items() if key.endswith("Dialogue")] + [
        row["mechanism"] for row in bank] + [row["prompt"] for row in formative]
    tokens = lambda value: set(re.findall(r"[\u0621-\u064a]+", value))
    for row in mastery:
        target = tokens(row["prompt"])
        require(all(len(target & tokens(t)) / len(target | tokens(t)) < 0.55 for t in texts), f"High overlap: {row['id']}")
    for value in [row["title"] for row in bank + knowledge] + [row["prompt"] for row in formative + mastery]:
        require(tokens(value) and not re.search(r"[A-Za-z]", value), f"Arabic text expected: {value}")
    return bundle


def export_json(path, data):
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("folder", type=Path, default=Path(__file__).parent / "da-01", nargs="?")
    parser.add_argument("--write-review", action="store_true")
    args = parser.parse_args()
    bundle = validate(load(args.folder))
    package, _, knowledge, _, bank, (formative, mastery) = bundle
    by_id = {row["id"]: row for row in bank}
    keys = package["interestKeys"]
    checked = 0
    for length in range(len(keys) + 1):
        for interests in combinations(keys, length):
            for seed in ("synthetic-avatar-a", "synthetic-avatar-b"):
                plan = select_practice(package, bank, interests, seed)
                assert plan == select_practice(package, list(reversed(bank)), interests, seed)
                ids = [id_ for exercise in plan["exercises"] for id_ in exercise["itemIds"]]
                chosen = [by_id[id_] for id_ in ids]
                assert len(set(ids)) == 8 and len({row["semanticFamily"] for row in chosen}) == 7
                assert sum(bool(set(row["interestTags"]).intersection(interests)) for row in chosen) <= 4
                assert Counter(row["classification"] for row in chosen) == {"ai": 4, "not-ai": 4}
                assert {step["mode"] for step in plan["exercises"]} == set(package["practice"]["requiredModes"])
                saved = json.loads(json.dumps(plan))
                resumed = resume_practice(package, list(reversed(bank)), saved)
                assert resumed == resume_practice(package, bank, plan)
                for question, answer in resumed:
                    assert answer in {option["id"] for option in question["options"]}
                    assert set(question) == {"prompt", "items", "options"}
                    assert all(set(item) == {"id", "scenario"} for item in question["items"])
                checked += 1
    trusted = scope(package)
    projection = tutor_projection(package, knowledge, trusted, phase="review")
    assert len(projection) == 14
    for phase in ("practice", "mastery", "formative", "unknown"):
        assert tutor_projection(package, knowledge, trusted, phase=phase) == []
    assert tutor_projection(package, knowledge, trusted, phase="support", active_item="any") == []
    for field in SCOPE_FIELDS:
        assert tutor_projection(package, knowledge, {**trusted, field: "wrong"}, phase="support") == []
    projected = json.dumps(projection, ensure_ascii=False)
    assert all(row["prompt"] not in projected and row["rationale"] not in projected for row in formative + mastery)
    mis = bundle[3]
    assert not provisional_support(formative, mis, [("f-02", "2"), ("f-02", "2")])
    assert provisional_support(formative, mis, [("f-02", "2"), ("f-08", "2")])[0]["candidateId"] == "automatic"
    if args.write_review:
        from review_content import write_review
        write_review(args.folder / "REVIEW.ar.md", bundle)
        export_json(args.folder / "tutor-corpus.json", projection)
    else:
        assert json.loads((args.folder / "tutor-corpus.json").read_text(encoding="utf-8")) == projection
    print(f"PASS — {len(bank)} practice items, {len(knowledge)} knowledge records, {len(formative)} formative, "
          f"{len(mastery)} mastery, {checked} synthetic practice plans and scoped RAG.")


if __name__ == "__main__":
    main()
