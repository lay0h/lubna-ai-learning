"""Prepare educator-review projections for the local T11 V2 RAG draft.

This script never changes the source packages, application, runtime index, or DB.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path


ROOT = Path(__file__).resolve().parent
SOURCE = ROOT / "LABNA_T11_World4_RAG_Pack"
ACTIVITY = ROOT / "LABNA_T11_World4_Pack"
OUT = ROOT / "rag-review"
VERSION = "t11-v2-proposal.1"
ACTIVITY_ID = "t11-v2-investigation"
REVIEW_STATUS = "draft_pending_educator_review"
ALLOWED_CONTEXTS = {"general_learning", "post_activity_review"}


def read_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def write_json(path: Path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def check(condition: bool, message: str):
    if not condition:
        raise ValueError(message)


def main():
    rag = read_json(SOURCE / "rag_knowledge.draft.json")
    misconceptions = read_json(SOURCE / "misconceptions.draft.json")
    objectives = read_json(SOURCE / "objectives.json")
    source_mapping = read_json(SOURCE / "scenario_mapping.review.json")
    source_validation = read_json(SOURCE / "VALIDATION.json")
    content = read_json(ACTIVITY / "content.v2.json")
    runtime_mapping = read_json(ROOT / "mapping.v2.json")

    inputs = [rag, misconceptions, objectives, source_mapping]
    for package in inputs:
        check(str(package["schema_version"]) == "1.0", "Unexpected source schema version")
        check(package["content_version"] == VERSION, "Draft versions do not match")
        check(package["world"] == "ai_detective", "Draft world must be ai_detective")
        check(package["language"] == "ar" and package["grade"] == 4, "Unexpected language or grade")
        check(package["review_status"] == "draft", "Source content is not marked draft")
    check(content["version"] == VERSION, "Integrated T11 content version mismatch")
    check(runtime_mapping["curriculumVersion"] == VERSION, "Runtime proposal version mismatch")
    source_hash = hashlib.sha256((ACTIVITY / "content.v2.json").read_bytes()).hexdigest()
    check(source_hash == source_validation["source_sha256"], "T11 source validation hash mismatch")

    scenarios = {item["id"]: item for item in content["scenarios"]}
    chunks = {item["id"]: item for item in rag["chunks"]}
    misconceptions_by_id = {item["id"]: item for item in misconceptions["misconceptions"]}
    objectives_by_id = {item["id"]: item for item in objectives["objectives"]}
    mappings_by_id = {item["scenario_id"]: item for item in source_mapping["mappings"]}
    check(len(scenarios) == 18, "Expected 18 integrated scenario IDs")
    check(len(chunks) == 24 and len(rag["chunks"]) == 24, "Expected 24 unique knowledge chunks")
    check(len(misconceptions_by_id) == 18 and len(misconceptions["misconceptions"]) == 18,
          "Expected 18 unique misconception hypotheses")
    check(len(objectives_by_id) == 7 and len(objectives["objectives"]) == 7,
          "Expected seven unique proposed objectives")
    check(len(mappings_by_id) == 18 and set(mappings_by_id) == set(scenarios),
          "Scenario mapping must cover the 18 integrated IDs exactly once")
    check(set(chunks) == {item["id"] for item in rag["chunks"]}, "Duplicate knowledge chunk ID")
    check(set(misconceptions_by_id) == {item["id"] for item in misconceptions["misconceptions"]},
          "Duplicate misconception ID")
    check(set(objectives_by_id) == {item["id"] for item in objectives["objectives"]},
          "Duplicate objective ID")

    stage_objectives = {entry["stage"]: entry["objectiveIds"] for entry in runtime_mapping["stations"]}
    lesson_ids = {entry["stage"]: entry["lessonId"] for entry in runtime_mapping["stations"]}
    check(set(stage_objectives) == {"science", "visual", "numbers"}, "Unexpected T03 stage mapping")
    check(len(set(lesson_ids.values())) == 3, "T03 station lesson IDs must be distinct")

    objective_candidates = {
        "AD-V2-SCI": ["AD-V2-CLAIM-JUDGMENT", "AD-V2-EVIDENCE-SUFFICIENCY"],
        "AD-V2-EVID": ["AD-V2-CLAIM-JUDGMENT", "AD-V2-EVIDENCE-SUFFICIENCY"],
        "AD-V2-UNC": ["AD-V2-EVIDENCE-SUFFICIENCY"],
        "AD-V2-VIS": ["AD-V2-CLAIM-JUDGMENT", "AD-V2-VISUAL-OBSERVATION"],
        "AD-V2-OBS": ["AD-V2-VISUAL-OBSERVATION"],
        "AD-V2-NUM": ["AD-V2-CLAIM-JUDGMENT", "AD-V2-NUMERIC-VERIFICATION"],
        "AD-V2-AGENCY": [],
    }

    source_manifest = {
        "version": VERSION,
        "reviewStatus": REVIEW_STATUS,
        "checkedOn": "2026-12-06",
        "sources": [
            {
                "id": "noaa_marine_mammals",
                "originalUrl": "https://www.noaa.gov/resource-collections/marine-mammals",
                "candidateUrl": "https://www.noaa.gov/education/resource-collections/marine-life/marine-mammals",
                "usedBy": ["AD-K01"],
                "status": "candidate_path_verified_educator_approval_pending",
                "reviewNote": "The supplied URL is stale; the candidate NOAA education page describes whales among marine mammals and their mammalian traits.",
            },
            {
                "id": "nasa_moon",
                "originalUrl": "https://spaceplace.nasa.gov/all-about-the-moon/",
                "candidateUrl": "https://spaceplace.nasa.gov/all-about-the-moon/",
                "usedBy": ["AD-K02", "AD-K06"],
                "status": "claim_match_for_AD-K02_mismatch_for_AD-K06_educator_approval_pending",
                "reviewNote": "NASA directly supports reflected sunlight for AD-K02. It does not substantiate future prediction or evidence sufficiency in AD-K06; omit it from that chunk's retrieval source IDs unless educators supply a relevant source.",
            },
            {
                "id": "smithsonian_ostrich",
                "originalUrl": "https://nationalzoo.si.edu/animals/news/how-fast-ostrich-and-more-fun-facts",
                "candidateUrl": "https://nationalzoo.si.edu/animals/news/how-fast-ostrich-and-more-fun-facts",
                "usedBy": ["AD-K03"],
                "status": "claim_match_educator_approval_pending",
                "reviewNote": "The Smithsonian National Zoo article identifies ostriches as flightless birds and supports the counterexample topic.",
            },
            {
                "id": "nasa_sun",
                "originalUrl": "https://spaceplace.nasa.gov/all-about-the-sun/",
                "candidateUrl": "https://spaceplace.nasa.gov/all-about-the-sun/",
                "usedBy": ["AD-K04"],
                "status": "claim_match_educator_approval_pending",
                "reviewNote": "NASA Space Place describes the Sun as a star.",
            },
            {
                "id": "usgs_water_facts",
                "originalUrl": "https://www.usgs.gov/special-topics/water-science-school/science/facts-about-water",
                "candidateUrl": None,
                "usedBy": ["AD-K05"],
                "status": "reference_does_not_directly_support_freezing_point",
                "reviewNote": "The current USGS page describes water properties but the reviewed page does not directly state the claimed freezing point. Keep out of the draft retrieval source IDs pending an educator-approved replacement.",
            },
            {
                "id": "noaa_freshwater_freezing_candidate",
                "originalUrl": None,
                "candidateUrl": "https://oceanservice.noaa.gov/facts/oceanfreeze.html",
                "usedBy": ["AD-K05"],
                "status": "candidate_claim_match_educator_approval_pending",
                "reviewNote": "NOAA states fresh water freezes at 0 C and contrasts it with seawater; this is a candidate replacement reference, not approved content.",
            },
        ],
        "chunkReviews": [
            {"chunkId": "AD-K01", "sourceIdsForDraft": ["noaa_marine_mammals"], "status": "candidate_source_replacement"},
            {"chunkId": "AD-K02", "sourceIdsForDraft": ["nasa_moon"], "status": "claim_supported"},
            {"chunkId": "AD-K03", "sourceIdsForDraft": ["smithsonian_ostrich"], "status": "claim_supported"},
            {"chunkId": "AD-K04", "sourceIdsForDraft": ["nasa_sun"], "status": "claim_supported"},
            {"chunkId": "AD-K05", "sourceIdsForDraft": [], "candidateSourceIds": ["noaa_freshwater_freezing_candidate"], "status": "original_reference_mismatch"},
            {"chunkId": "AD-K06", "sourceIdsForDraft": [], "status": "original_reference_mismatch_no_candidate"},
        ],
        "educatorApproval": "pending_for_all_sources",
    }
    source_ids_by_chunk = {entry["chunkId"]: entry["sourceIdsForDraft"] for entry in source_manifest["chunkReviews"]}
    source_ids_by_chunk["AD-K05"] = ["noaa_freshwater_freezing_candidate"]

    knowledge_records = []
    corpus_chunks = []
    for index, chunk in enumerate(rag["chunks"]):
        stage = chunk["station"]
        lesson_key = lesson_ids.get(stage) or ("t11v2-secret" if stage == "closing" else None)
        scope = {
            "worldId": "ai_detective",
            "station": stage,
            "lessonKey": lesson_key,
            "activityId": ACTIVITY_ID if stage not in {"closing", "general"} else None,
            "objectiveIdProposal": chunk["objective_id"],
            "version": VERSION,
        }
        source_pointer = f"rag_knowledge.draft.json#/chunks/{index}"
        record = {
            "id": chunk["id"],
            "titleAr": chunk["title"],
            "knowledgeAr": chunk["explanation_ar"],
            "alternateExampleAr": chunk["alternate_example_ar"],
            "keywordsAr": chunk["keywords_ar"],
            "objectiveIdProposal": chunk["objective_id"],
            "station": stage,
            "sourceRefs": chunk["source_refs"],
            "sourceIds": source_ids_by_chunk.get(chunk["id"], []),
            "sourceStatus": chunk["source_status"],
            "sourcePointer": source_pointer,
            "scope": scope,
            "allowedContexts": chunk["allowed_contexts"],
            "reviewStatus": "draft",
        }
        knowledge_records.append(record)
        corpus_chunks.append({
            "id": chunk["id"],
            "sourcePointer": f"knowledge-base.draft.json#/records/{index}",
            "textAr": f"{chunk['title']}\n{chunk['explanation_ar']}\nمثال بديل: {chunk['alternate_example_ar']}",
            "sourceIds": source_ids_by_chunk.get(chunk["id"], []),
            "scope": scope,
            "allowedModes": chunk["allowed_contexts"],
            "visibility": "draft_not_runtime_retrievable",
        })

    knowledge_base = {
        "version": VERSION,
        "worldId": "ai_detective",
        "language": "ar",
        "grade": 4,
        "ageRange": rag["age_range"],
        "lessonKeys": list(lesson_ids.values()) + ["t11v2-secret"],
        "activityId": ACTIVITY_ID,
        "reviewStatus": REVIEW_STATUS,
        "visibility": "draft_not_runtime_retrievable",
        "runtimeAllowed": False,
        "eligibleAfterApproval": False,
        "records": knowledge_records,
    }
    corpus = {
        "version": VERSION,
        "worldId": "ai_detective",
        "language": "ar",
        "grade": 4,
        "ageRange": rag["age_range"],
        "lessonKeys": list(lesson_ids.values()) + ["t11v2-secret"],
        "activityId": ACTIVITY_ID,
        "objectiveIdsProposal": list(objectives_by_id),
        "reviewStatus": REVIEW_STATUS,
        "runtimeAllowed": False,
        "exportPolicy": "Do not index until educator approval, source review and T04 context-gate approval. Never retrieve during active investigations or independent assessment. Never include scenario claims, verdicts, answers, feedback, hints, rubrics or student data.",
        "chunks": corpus_chunks,
    }

    prepared_misconceptions = {
        "sourcePointer": "LABNA_T11_World4_RAG_Pack/misconceptions.draft.json",
        "version": VERSION,
        "worldId": "ai_detective",
        "language": "ar",
        "grade": 4,
        "ageRange": misconceptions["age_range"],
        "reviewStatus": REVIEW_STATUS,
        "runtimeAllowed": False,
        "interpretationPolicy": "Teaching hypotheses only; never diagnose a student from one answer or retrieve a linked hint during independent assessment.",
        "records": misconceptions["misconceptions"],
    }
    prepared_objectives = {
        "sourcePointer": "LABNA_T11_World4_RAG_Pack/objectives.json",
        "version": VERSION,
        "worldId": "ai_detective",
        "language": "ar",
        "grade": 4,
        "ageRange": objectives["age_range"],
        "reviewStatus": REVIEW_STATUS,
        "runtimeAllowed": False,
        "assessmentPolicy": "Proposed objectives only. Do not infer a mastery threshold or use the unscored closing reflection as a score.",
        "records": objectives["objectives"],
    }

    scenario_rows = []
    for scenario_id, mapping in mappings_by_id.items():
        item = scenarios[scenario_id]
        station = mapping["station"]
        proposal_ids = mapping["objective_ids"]
        for objective_id in proposal_ids:
            check(objective_id in objectives_by_id, f"Unknown objective {objective_id} in {scenario_id}")
            check(scenario_id in objectives_by_id[objective_id]["scenario_ids"],
                  f"Objective coverage mismatch for {scenario_id}/{objective_id}")
        check(item["world"] == station, f"Station mismatch for {scenario_id}")
        check(station in lesson_ids, f"Unknown station for {scenario_id}")
        for chunk_id in mapping["knowledge_chunk_ids"]:
            check(chunk_id in chunks, f"Unknown knowledge chunk {chunk_id} in {scenario_id}")
            check(chunks[chunk_id]["station"] == station, f"Knowledge station mismatch for {scenario_id}/{chunk_id}")
        for misconception_id in mapping["misconception_ids"]:
            check(misconception_id in misconceptions_by_id,
                  f"Unknown misconception {misconception_id} in {scenario_id}")
            linked_chunk = misconceptions_by_id[misconception_id]["knowledge_chunk_id"]
            check(linked_chunk in mapping["knowledge_chunk_ids"],
                  f"Misconception knowledge link mismatch for {scenario_id}/{misconception_id}")
        scenario_rows.append({
            "scenarioId": scenario_id,
            "t03ItemId": item["id"],
            "station": station,
            "t03LessonId": lesson_ids[station],
            "objectiveIdsProposal": proposal_ids,
            "runtimeObjectiveCandidates": sorted({
                candidate for proposed in proposal_ids for candidate in objective_candidates[proposed]
            }),
            "knowledgeChunkIds": mapping["knowledge_chunk_ids"],
            "misconceptionIds": mapping["misconception_ids"],
            "formativeHintAr": mapping["formative_hint_ar"],
            "hintSourcePointer": f"LABNA_T11_World4_RAG_Pack/scenario_mapping.review.json#/mappings/{list(mappings_by_id).index(scenario_id)}/formative_hint_ar",
            "hintRetrievalAllowed": False,
            "mappingStatus": "item_id_match_objective_crosswalk_pending_review",
        })

    objective_crosswalk = []
    for objective in objectives["objectives"]:
        candidate_ids = objective_candidates[objective["id"]]
        objective_crosswalk.append({
            "proposalObjectiveId": objective["id"],
            "titleAr": objective["title_ar"],
            "scenarioIds": objective["scenario_ids"],
            "scoredProposal": objective["scored"],
            "candidateRuntimeObjectiveIds": candidate_ids,
            "status": "unscored_reflection_no_runtime_equivalent" if not objective["scored"] else "candidate_crosswalk_requires_owner_approval",
            "masteryPolicyApproved": False,
        })

    protected_corpus_keys = {
        "claim", "verdict", "answer", "gradingKey", "correct", "feedback",
        "hint", "formativeHintAr", "formative_hint_ar", "rubric",
        "scenarioId", "scenarioIds", "scenario_id", "itemId", "item_id",
    }
    declared_source_ids = {entry["id"] for entry in source_manifest["sources"]}
    for chunk in corpus["chunks"]:
        check(not (protected_corpus_keys & set(chunk)), f"Protected field leaked into corpus chunk {chunk['id']}")
        check(not any(url.startswith("http") for url in chunk["textAr"].split()),
              f"Source URL unexpectedly appears in corpus text {chunk['id']}")
        check(set(chunk["allowedModes"]) <= ALLOWED_CONTEXTS, f"Unsafe retrieval context in {chunk['id']}")
        check(set(chunk["sourceIds"]) <= declared_source_ids, f"Unknown source ID in {chunk['id']}")
    corpus_text = json.dumps(corpus, ensure_ascii=False)
    check(not any(scenario_id in corpus_text for scenario_id in scenarios),
          "Assessment item identifiers leaked into the retrieval corpus")
    check("formativeHintAr" not in corpus_text and "formative_hint_ar" not in corpus_text,
          "Scenario hints leaked into the retrieval corpus")
    for item in content["scenarios"]:
        for protected in (item.get("claim"), item.get("feedback"), item.get("evidence")):
            check(not protected or protected not in corpus_text, f"Scenario text leakage for {item['id']}")
    check(len(corpus["chunks"]) == 24, "Corpus projection must preserve all 24 chunks")
    check(len(scenario_rows) == 18 and len({row["t03ItemId"] for row in scenario_rows}) == 18,
          "Prepared scenario crosswalk must contain 18 unique actual T03 item IDs")

    OUT.mkdir(parents=True, exist_ok=True)
    write_json(OUT / "knowledge-base.draft.json", knowledge_base)
    write_json(OUT / "corpus.draft.json", corpus)
    write_json(OUT / "misconceptions.draft.json", prepared_misconceptions)
    write_json(OUT / "objectives.draft.json", prepared_objectives)
    write_json(OUT / "scenario_mapping.t03.review.json", {
        "version": VERSION,
        "worldId": "ai_detective",
        "language": "ar",
        "grade": 4,
        "ageRange": source_mapping["age_range"],
        "reviewStatus": REVIEW_STATUS,
        "sourceMapping": "LABNA_T11_World4_RAG_Pack/scenario_mapping.review.json",
        "runtimeMapping": "mapping.v2.json",
        "mappings": scenario_rows,
    })
    write_json(OUT / "objective_crosswalk.review.json", {
        "version": VERSION,
        "worldId": "ai_detective",
        "reviewStatus": REVIEW_STATUS,
        "sourceRuntimeMapping": "mapping.v2.json",
        "policy": "Candidate relationships only; preserve proposal IDs and do not infer mastery or rewrite historical evidence.",
        "objectives": objective_crosswalk,
    })
    write_json(OUT / "source_review.draft.json", source_manifest)
    write_json(OUT / "VALIDATION.local.json", {
        "version": VERSION,
        "reviewStatus": REVIEW_STATUS,
        "sourceScenarioContentSha256": source_hash,
        "counts": {
            "scenarios": len(scenarios), "knowledgeChunks": len(chunks),
            "misconceptions": len(misconceptions_by_id), "objectives": len(objectives_by_id),
            "scenarioMappings": len(scenario_rows),
        },
        "checksPassed": [
            "source version and hash match integrated T11 V2 proposal",
            "all 18 scenario IDs match actual T03 item IDs exactly once",
            "all scenario stage, knowledge, misconception and objective references resolve",
            "all 24 knowledge chunks are projected with per-station scope",
            "T04 corpus allowlist excludes claim, verdict, answer, correctness, feedback, hint, rubric and assessment item text",
            "RAG contexts exclude active activities and independent assessments",
            "runtime indexing remains disabled",
        ],
        "pending": [
            "educator review of Arabic, age fit, objective coverage and scientific wording",
            "educator approval of all sources and correction of mismatched inherited references",
            "T03/T11/T15 approval of objective crosswalk and any assessment interpretation",
            "T04 approval of a safe post-activity retrieval gate before any indexing",
        ],
    })
    print("Prepared draft artifacts under", OUT)
    print("Validated 24 chunks, 18 misconceptions, 7 objectives, and 18 exact scenario-to-item mappings.")
    print("Runtime retrieval/indexing: disabled; no application, DB, or source package changed.")


if __name__ == "__main__":
    main()
