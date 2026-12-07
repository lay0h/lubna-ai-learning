"""Prepare T12 V2 educator-review exports; never emits assessment keys."""

import json
from pathlib import Path

BASE = Path(__file__).parent / "LABNA_T12_World5_Codex_Pack"
OUT = Path(__file__).parent / "rag-review"
VERSION = "1.1.0-draft.t12v2.1"


def read(relative: str):
    return json.loads((BASE / relative).read_text(encoding="utf-8"))


def write(name: str, value):
    (OUT / name).write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    journey = read("content/journey_copy.draft.json")
    source = read("knowledge/rag_knowledge.draft.json")
    misconceptions = read("knowledge/misconceptions.draft.json")
    objectives = read("objectives.json")
    mapping = read("knowledge/scenario_mapping.review.json")
    scenarios = read("content/scenarios.draft.json")["items"]
    stations = {entry["id"]: entry for entry in journey["stations"]}

    chunks = []
    for index, chunk in enumerate(source["chunks"]):
        station = stations.get(chunk["station"])
        text = "\n".join(part for part in (
            chunk["title"], chunk["explanation_ar"], f"مثال آخر: {chunk['alternate_example_ar']}"
        ) if part)
        chunks.append({
            "id": chunk["id"].lower(),
            "sourcePointer": f"rag_knowledge.draft.json#/chunks/{index}",
            "textAr": text,
            "conceptId": chunk["id"],
            "sourceIds": chunk.get("source_refs", []),
            "scope": {
                "version": journey["content_version"],
                "worldId": journey["world"],
                "lessonKey": station["id"] if station else None,
                "activityId": station["activity_id"] if station else None,
                "objectiveId": chunk["objective_id"],
            },
            "scopeType": "activity" if station else "world",
            "visibility": "draft_only_not_runtime",
            "allowedContexts": chunk["allowed_contexts"],
            "reviewStatus": "draft_pending_educator_review",
        })
    corpus = {
        "version": VERSION, "contentVersion": journey["content_version"],
        "worldId": journey["world"], "reviewStatus": "draft_pending_educator_review",
        "runtimeAllowed": False, "visibility": "draft_only_not_runtime", "chunks": chunks,
    }
    write("corpus.draft.json", corpus)

    misconception_export = {
        "version": VERSION, "contentVersion": journey["content_version"],
        "worldId": journey["world"], "reviewStatus": "draft_pending_educator_review",
        "runtimeAllowed": False, "visibility": "server_only_review_draft",
        "profiles": [{
            **entry,
            "lessonKey": entry["station"],
            "activityId": stations[entry["station"]]["activity_id"],
            "reviewStatus": "draft_pending_educator_review",
            "note": "Hypothesis only; never infer a learner trait from one response.",
        } for entry in misconceptions["misconceptions"]],
    }
    write("misconceptions.draft.json", misconception_export)

    objective_export = {
        "version": VERSION, "contentVersion": journey["content_version"],
        "worldId": journey["world"], "reviewStatus": "draft_pending_educator_review",
        "runtimeAllowed": False, "objectives": objectives["objectives"],
    }
    write("objectives.draft.json", objective_export)

    mapping_export = {
        **mapping,
        "releaseVersion": journey["content_version"],
        "runtimeAllowed": False,
        "review_status": "draft_pending_educator_review",
        "mappings": [{**entry, "lesson_id": entry["station_id"],
                      "activity_id": stations[entry["station_id"]]["activity_id"],
                      "student_index": False} for entry in mapping["mappings"]],
    }
    write("scenario_mapping.t03.review.json", mapping_export)
    crosswalk = {
        "version": VERSION, "reviewStatus": "draft_pending_educator_review", "worldId": journey["world"],
        "upstreamLessonIdsPreserved": [entry["id"] for entry in journey["stations"]],
        "activityIdsPreserved": {entry["id"]: entry["activity_id"] for entry in journey["stations"]},
        "itemIds": [{"itemId": item["id"], "lessonId": item["station_id"],
                     "activityId": stations[item["station_id"]]["activity_id"],
                     "objectiveId": item["objective_id"], "type": item["type"]}
                    for item in scenarios],
        "objectiveLinks": [{"id": item["id"], "upstreamObjectiveId": item.get("upstream_objective_id"),
                            "reviewStatus": "draft"} for item in objectives["objectives"]],
        "notes": ["No historical release was changed.",
                  "Item IDs are scoped to this proposal release and do not rewrite earlier attempts.",
                  "PL-01 / PL-02 links remain proposals pending team review."],
    }
    write("objective_crosswalk.review.json", crosswalk)

    mapping_ids = {entry["item_id"] for entry in mapping_export["mappings"]}
    scenario_ids = {item["id"] for item in scenarios}
    chunk_ids = {chunk["id"] for chunk in chunks}
    mc_ids = {profile["id"] for profile in misconception_export["profiles"]}
    objective_ids = {entry["id"] for entry in objectives["objectives"]}
    for entry in mapping_export["mappings"]:
        assert entry["item_id"] in scenario_ids
        assert entry["objective_id"] in objective_ids
        assert set(entry["knowledge_chunk_ids"]) <= {chunk["conceptId"] for chunk in chunks}
        assert set(entry["misconception_ids"]) <= mc_ids
    assert len(chunks) == 20 and len(mc_ids) == 14 and len(objective_ids) == 7
    assert mapping_ids == scenario_ids and len(mapping_export["mappings"]) == 14
    assert all(not chunk["scope"].get("answerKey") for chunk in chunks)
    assert all(chunk["visibility"] == "draft_only_not_runtime" for chunk in chunks)
    write("VALIDATION.local.json", {
        "version": VERSION, "result": "passed", "scope": "structural mappings only",
        "curriculumVersion": journey["content_version"], "runtimeAllowed": False,
        "chunks": len(chunks), "misconceptions": len(mc_ids), "objectives": len(objective_ids),
        "scenarioMappings": len(mapping_ids), "protectedAnswerKeyIncluded": False,
        "educatorApproval": "pending",
    })


if __name__ == "__main__":
    main()
