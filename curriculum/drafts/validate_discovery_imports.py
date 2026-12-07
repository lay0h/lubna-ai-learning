"""Validate the Discovery interchange packages offline. No runtime imports this file."""

import ast
from collections import Counter
import json
from pathlib import Path
import re
from runpy import run_path

from build_content import REPO, load as load_da01, require, validate as validate_da01


ROOT = Path(__file__).resolve().parent
SCOPE = ("version", "worldId", "lessonKey", "activityId", "objectiveId")
ALIASES = {"art": "art_design", "robot": "robotics"}
KNOWLEDGE_FIELDS = ("titleAr", "scientificExplanationAr", "childExplanationAr", "boundariesAr", "teachingGuidanceAr")
FORBIDDEN = {"correctOptionId", "correctReasonOptionId", "assessmentRubric", "explanationAr", "hintAr", "incorrectFeedbackAr"}


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def by_id(rows, key="id"):
    mapped = {row[key]: row for row in rows}
    require(len(mapped) == len(rows), f"Duplicate {key}")
    return mapped


def onboarding_keys():
    tree = ast.parse((REPO / "backend/app/schemas/access.py").read_text(encoding="utf-8"))
    return {x.value for node in tree.body if isinstance(node, ast.Assign)
            and any(isinstance(t, ast.Name) and t.id == "Interest" for t in node.targets)
            for x in node.value.slice.elts}


def to_package_interests(selected, package_aliases):
    """Translate T01 profile keys without modifying the authored tag vocabulary."""
    by_profile = {ALIASES.get(tag, tag): tag for tag in package_aliases}
    require(set(selected) <= by_profile.keys(), "Unknown profile interest")
    return {by_profile[key] for key in selected}


def fields(value):
    if isinstance(value, dict):
        for key, child in value.items():
            yield key
            yield from fields(child)
    elif isinstance(value, list):
        for child in value:
            yield from fields(child)


def project_assigned_item(item, saved, *, stage="action"):
    """Review projection only. The future server must supply an authorized, saved assignment."""
    require(saved["itemId"] == item["id"] and stage == saved.get("stage", "action"), "Wrong assignment or stage")
    if stage == "reason":
        require(saved.get("action") in by_id(item["options"]), "Reason stage requires a recorded action")
        prompt, options, order = item["reasonPromptAr"], item["reasonOptions"], saved["reasonOrder"]
    else:
        require(stage == "action", "Assessment is closed")
        prompt, options = item["promptAr"], item["options"]
        order = saved["actionOrder"] if "actionOrder" in saved else saved["optionOrder"]
    indexed = by_id(options)
    require(set(order) == indexed.keys() and len(order) == len(indexed), "Invalid pinned option order")
    return {"itemId": item["id"], "promptAr": prompt,
            "options": [{"id": id_, "label": indexed[id_]["textAr"]} for id_ in order]}


def draft_tutor_projection(files, trusted_scope, *, phase, active_item):
    """Exact-scope, offline review only. Active items block all knowledge."""
    lesson = files["content/lesson.json"]
    if phase != "review" or active_item is not None or trusted_scope != {key: lesson[key] for key in SCOPE}:
        return []
    if "tutor/knowledge-base.json" not in files:
        return []
    records = files["tutor/knowledge-base.json"]["records"]
    return [
        {"id": row["id"], "scope": dict(trusted_scope), "visibility": "draft_only_not_runtime",
         "textAr": "\n".join(row[key] for key in KNOWLEDGE_FIELDS), "sourceIds": row["sourceIds"]}
        for row in records
        if row["scope"] == trusted_scope and row["tutorVisibility"] == "eligible_after_educator_approval"
    ]


def assert_denied(action):
    try:
        action()
    except ValueError:
        return
    raise AssertionError("Expected validation error")


def validate_package(folder, published, interest_keys):
    files = {path.relative_to(folder).as_posix(): read(path) for path in folder.rglob("*.json")
             if path.relative_to(folder).parts[0] != "short-visual"}
    lesson = files["content/lesson.json"]
    trusted_scope = {key: lesson[key] for key in SCOPE}
    objective = lesson["objectiveId"]
    require(lesson["publication"] is False, "Draft must not be published")
    world = next(world for world in published["worlds"] if world["id"] == lesson["worldId"])
    require(lesson["lessonKey"] in {node["id"] for node in world["lessons"]}
            and lesson["lessonKey"] not in published["lessons"], "Unexpected published node mapping")
    for name, data in files.items():
        if name != "VALIDATION.json":
            require(all(data.get(key) == value for key, value in trusted_scope.items()), f"Scope mismatch: {name}")
    all_items = {}
    if objective == "DA-04":
        banks = [("assessment-bank", "assessment-keys", 36)]
    else:
        banks = [("practice-bank", "practice-keys", 96), ("formative-assessment", "formative-keys", 12),
                 ("mastery-assessment", "mastery-keys", 8)]
    for bank, key_file, count in banks:
        items = by_id(files[f"content/{bank}.json"]["items"])
        keys = by_id(files[f"server-review/{key_file}.json"]["items"], "itemId")
        require(len(items) == count and items.keys() == keys.keys() and not all_items.keys() & items.keys(), bank)
        require(not FORBIDDEN.intersection(fields(list(items.values()))), f"Protected content in {bank}")
        all_items.update(items)
        for id_, item in items.items():
            key = keys[id_]
            action_ids = list(by_id(item["options"]))
            require(key["correctOptionId"] in action_ids and all(re.fullmatch(r"opt-[0-9a-f]+", opt) for opt in action_ids), id_)
            saved = {"itemId": id_, "actionOrder": list(reversed(action_ids))}
            shown = project_assigned_item(item, saved)
            require(set(shown) == {"itemId", "promptAr", "options"} and not FORBIDDEN.intersection(fields(shown)), id_)
            assert_denied(lambda: project_assigned_item(item, {**saved, "itemId": "different"}))
            assert_denied(lambda: project_assigned_item(item, {**saved, "actionOrder": action_ids[:-1]}))
            if objective == "DA-04":
                reason_ids = list(by_id(item["reasonOptions"]))
                require(key["correctReasonOptionId"] in reason_ids and not set(action_ids) & set(reason_ids)
                        and all(re.fullmatch(r"opt-[0-9a-f]+", opt) for opt in reason_ids), id_)
                assert_denied(lambda: project_assigned_item(item, saved, stage="reason"))
                saved.update(stage="reason", action=action_ids[0], reasonOrder=reason_ids)
                require(project_assigned_item(item, saved, stage="reason")["promptAr"] == item["reasonPromptAr"], id_)
                assert_denied(lambda: project_assigned_item(item, {**saved, "action": None}, stage="reason"))

    projection = draft_tutor_projection(files, trusted_scope, phase="review", active_item=None)
    if objective == "DA-04":
        require(not projection and not any(name.startswith("tutor/") for name in files), "Synthesis has no tutor corpus")
    else:
        practice = files["content/practice-bank.json"]
        mapped = {ALIASES.get(tag, tag) for tag in practice["interestTagAliases"]}
        require(mapped == interest_keys and len(mapped) == len(practice["interestTagAliases"]), "Interest mapping drift")
        require(to_package_interests(mapped, practice["interestTagAliases"]) == practice["interestTagAliases"].keys(),
                "Profile interests do not round-trip")
        assert_denied(lambda: to_package_interests({"unknown"}, practice["interestTagAliases"]))
        require(all(set(item["interestTags"]) <= practice["interestTagAliases"].keys()
                    for item in practice["items"]), "Unknown practice interest tag")
        require(Counter(row["difficulty"] for row in practice["items"]) ==
                {"introductory": 58, "intermediate": 28, "advanced": 10}, "Difficulty distribution drift")
        sources = by_id(files["tutor/sources.json"]["sources"])
        records = by_id(files["tutor/knowledge-base.json"]["records"])
        profiles = by_id(files["server-review/misconceptions.json"]["profiles"])
        fallbacks = by_id(files["tutor/fallback-messages.json"]["messages"])
        scenes = by_id(files["content/teaching-scenes.json"]["scenes"])
        require(set(lesson.get("sceneIds", lesson.get("storyIds", []))) == scenes.keys(), "Lesson scene references drifted")
        for row in records.values():
            require(set(row["relatedKnowledgeIds"]) <= records.keys()
                    and set(row["misconceptionIds"]) <= profiles.keys(), row["id"])
        for row in profiles.values():
            require(row["fallbackId"] in fallbacks and set(row["knowledgeIds"]) <= records.keys(), row["id"])
        for row in [*fallbacks.values(), *scenes.values()]:
            require(set(row["knowledgeIds"]) <= records.keys(), row["id"])
        corpus = files["tutor/corpus.draft.json"]
        require(corpus["runtimeAllowed"] is False and len(projection) == len(records) == len(corpus["chunks"]) == 14,
                "Unreviewed knowledge projection")
        for row, chunk in zip(projection, corpus["chunks"], strict=True):
            require(row["scope"] == chunk["scope"] and row["visibility"] == chunk["visibility"]
                    and set(row["sourceIds"]) == set(chunk["sourceIds"]) <= sources.keys()
                    and row["textAr"] == chunk["textAr"], "Tutor allowlist or source mismatch")
        require(not FORBIDDEN.intersection(fields(projection)), "Protected field in tutor projection")
        require(all(row["promptAr"] not in chunk["textAr"] for row in all_items.values() for chunk in projection),
                "Assessment prompt in tutor projection")
        for phase in ("mastery", "formative", "practice", "runtime"):
            require(not draft_tutor_projection(files, trusted_scope, phase=phase, active_item=None), phase)
        require(not draft_tutor_projection(files, trusted_scope, phase="review", active_item=next(iter(all_items))),
                "Active item allowed tutor access")
        for field in SCOPE:
            require(not draft_tutor_projection(files, {**trusted_scope, field: "wrong"}, phase="review", active_item=None), field)
    print(f"PASS {objective}: {len(all_items)} item/key joins, assigned payload and {len(projection)} draft-only tutor chunks")
    return all_items


def normalize(text):
    return " ".join(re.findall(r"[\u0621-\u064a]+", text))


def validate_da02_bounds(folder, interests):
    reference = run_path(str(folder / "tools/validate_and_select.py"))
    mapped = to_package_interests(interests, reference["TAGS"])
    selector = reference["choose_plan"]
    assert_denied(lambda: selector(mapped, 2, allowed_bands=set()))
    compliant = rejected = 0
    for band in ("introductory", "intermediate", "advanced"):
        try:
            plan = selector(mapped, 2, band=band, allowed_bands={band})
        except ValueError:
            rejected += 1
            continue
        require(all(row["difficulty"] == band for row in reference["resume"](plan)), "Teacher bound relaxed")
        compliant += 1
    mixed = selector(mapped, 2, allowed_bands={"introductory", "intermediate"})
    require(all(row["difficulty"] != "advanced" for row in reference["resume"](mixed)), "Mixed bound relaxed")
    print(f"PASS DA-02 hard bounds: {compliant} singleton plans, {rejected} explicit rejections, mixed bound honored, empty bound rejected")


def main():
    published = read(REPO / "curriculum/grade-4/release-1.0.0.json")
    interests = onboarding_keys()
    first = validate_da01(load_da01(ROOT / "da-01"))
    earlier = {"DA-01": ({row["id"] for row in first[2]}, {row["id"] for row in first[3]})}
    previous = {normalize(row["scenario"]) for row in first[4]}
    previous.update(normalize(row["prompt"]) for group in first[5] for row in group)
    for number in (2, 3, 4):
        folder = ROOT / f"da-{number:02}"
        items = validate_package(folder, published, interests)
        lesson = read(folder / "content/lesson.json")
        require(set(lesson["prerequisiteObjectiveIds"]) == earlier.keys(), "Prerequisite scope drift")
        if number < 4:
            earlier[lesson["objectiveId"]] = (
                {row["conceptId"] for row in lesson["proposedExpandedOutcomes"]},
                set(by_id(read(folder / "server-review/misconceptions.json")["profiles"])),
            )
            if number == 2:
                validate_da02_bounds(folder, interests)
        else:
            for row in read(folder / "server-review/assessment-keys.json")["items"]:
                concepts, misconceptions = earlier[row["sourceObjectiveId"]]
                require(set(row["sourceConceptIds"]) <= concepts
                        and set(row["candidateMisconceptionIds"]) <= misconceptions, row["itemId"])
        current = {normalize(item["promptAr"]) for item in items.values()}
        require(len(current) == len(items) and not current.intersection(previous), "Exact Arabic prompt reused")
        previous.update(current)
    print("PASS DA-01–04: normalized exact prompt separation. Semantic independence requires review.")


if __name__ == "__main__":
    main()
