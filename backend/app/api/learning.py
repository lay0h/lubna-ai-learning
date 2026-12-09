"""T03 releases and classroom-scoped lesson transitions."""

import json
from datetime import UTC, datetime
from functools import lru_cache
from pathlib import Path
from typing import Annotated, Literal
from uuid import UUID, uuid4

from fastapi import APIRouter, Request
from pydantic import BaseModel, ConfigDict, Field, StrictInt
from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert

from app.api import vision_lab, vision_stations
from app.api.access import Database, SchoolSlug, SessionToken
from app.config import TEAM_TESTING_RESEARCH_USERNAME
from app.database.learning import ActivityAttempt, ActivityHint, LessonProgress
from app.services.access import authenticate
from app.services.access_errors import AccessError
from app.services.journey_rewards import achievements
from app.services.profiles import get_profile
from app.services.world_progression import (
    LOCK_CODES,
    STATION_WORLDS,
    record_station_completion,
    require_world_access,
    world_states,
)

router = APIRouter(prefix="/v1/schools/{school_slug}/learning", tags=["T03 learning"])
CURRENT = "1.0.0"
RELEASES = Path(__file__).resolve().parents[3] / "curriculum" / "grade-4"


@lru_cache
def release(version=CURRENT):
    # A stored version is selected only from registered, immutable releases.
    if version == vision_stations.VERSION:
        original = release()
        drafts = vision_stations.definitions()
        return {
            **original, "version": version, "lessons": drafts,
            "worlds": [{
                **world, "lessons": [
                    {"id": key, "title": lesson["title"]} for key, lesson in drafts.items()
                ],
            } for world in original["worlds"] if world["id"] == "visual_intelligence"],
        }
    if version == vision_lab.VIRTUAL_RELEASE:
        original = release()
        lab = json.loads((RELEASES / "vi-01-1.1.0.json").read_text(encoding="utf-8"))
        return {**original, "lessons": {**original["lessons"], vision_lab.LESSON: lab}}
    if version != CURRENT:
        raise AccessError(
            409, "RELEASE_UNAVAILABLE", "The pinned lesson release is unavailable."
        )
    return json.loads(
        (RELEASES / f"release-{version}.json").read_text(encoding="utf-8")
    )


@lru_cache
def roadmap(version=CURRENT):
    """Expose unreleased lessons through the same gate as published lessons."""
    content = release(version)
    if version != CURRENT:
        return content["worlds"]
    pending = json.loads(
        (RELEASES / f"approval-gated-roadmap-{version}.json").read_text(encoding="utf-8")
    )
    worlds = []
    for world in content["worlds"]:
        nodes = {node["id"]: node for node in world["lessons"]}
        drafts = pending.get(world["id"], [])
        if any(draft["id"] in content["lessons"] for draft in drafts):
            raise ValueError("The approval-gated roadmap lists a published lesson.")
        for draft in drafts:
            key = draft["id"]
            base = nodes.get(key, {})
            requires = list(dict.fromkeys([*base.get("requires", []), *draft.get("requires", [])]))
            nodes[key] = {**base, **draft, "requires": requires, "approval": "curriculum-release"}
        published = [node["id"] for node in world["lessons"] if node["id"] in content["lessons"]]
        ordered = [nodes.pop(key) for key in published]
        ordered.extend(nodes.pop(draft["id"]) for draft in drafts)
        worlds.append({**world, "lessons": [*ordered, *nodes.values()]})
    return worlds


class Checkpoint(BaseModel):
    model_config = ConfigDict(extra="forbid")
    scene: Annotated[str, Field(pattern=r"^[a-z0-9-]{1,32}$")]
    revision: Annotated[StrictInt, Field(ge=1)]
    runId: UUID | None = None
    comparisonId: UUID | None = None


Channel = Annotated[StrictInt, Field(ge=0, le=255)]


class Attempt(BaseModel):
    model_config = ConfigDict(extra="forbid")
    event: UUID
    revision: Annotated[StrictInt, Field(ge=1)]
    item: Annotated[str, Field(min_length=1, max_length=64)]
    answer: Annotated[str, Field(pattern=r"^[a-z0-9_-]{1,64}$")] | tuple[Channel, Channel, Channel]
    resolution: Literal[4, 8, 16, 32, 64] | None = None


class HintRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    event: UUID
    revision: Annotated[StrictInt, Field(ge=1)]
    item: Annotated[str, Field(min_length=1, max_length=64)]


class AttemptEvidence(BaseModel):
    id: UUID
    itemId: str
    response: Annotated[str, Field(pattern=r"^[a-z0-9_-]{1,64}$")] | tuple[Channel, Channel, Channel]
    correct: bool | None
    recordedAt: datetime


class HintEvidence(BaseModel):
    id: UUID
    itemId: str
    index: int
    recordedAt: datetime


class ActivityResult(BaseModel):
    schemaVersion: Literal[1]
    curriculumVersion: str
    worldId: str
    lessonId: str
    activityId: str
    objectiveIds: list[str]
    evidenceKind: Literal["activity", "practice"]
    activityCompleted: bool
    lessonCompleted: bool
    mastery: bool | None
    updatedAt: datetime
    attempts: list[AttemptEvidence]
    hints: list[HintEvidence]


def principal(db, slug, token):
    return authenticate(db, slug, token, datetime.now(UTC), role="student")


@lru_cache
def lesson_world(lesson):
    return STATION_WORLDS.get(lesson) or next((
        world["id"] for world in release()["worlds"]
        if any(node["id"] == lesson for node in world["lessons"])
    ), None)


def scoped(p):
    return (
        LessonProgress.school_id == p.membership.school_id,
        LessonProgress.classroom_id == p.membership.classroom_id,
        LessonProgress.membership_id == p.membership.id,
    )


def progress(db, p, progress_id, *, write=False):
    query = select(LessonProgress).where(*scoped(p), LessonProgress.id == progress_id)
    row = db.scalar(query.with_for_update() if write else query)
    if row is None or (row.visual_plan is not None and row.release != vision_lab.VIRTUAL_RELEASE):
        raise AccessError(404, "PROGRESS_NOT_FOUND", "Lesson progress is unavailable.")
    require_world_access(db, p, lesson_world(row.lesson))
    if row.release == vision_stations.VERSION and not vision_stations.enabled(
        db.info["settings"], row.lesson
    ):
        raise AccessError(404, "LESSON_UNAVAILABLE", "This lesson is not available.")
    return row


def public_lesson(lesson):
    return {
        **{k: v for k, v in lesson.items() if k not in {"items", "threshold", "vi"}},
        "items": [
            {
                **{k: v for k, v in item.items() if k in {"id", "prompt", "target", "scene", "options", "response"}},
                "hintCount": len(hint_texts(item)),
            }
            for item in lesson["items"]
        ],
    }


def hint_texts(item):
    if "hints" in item:
        return item["hints"]
    return [item[key] for key in ("hint", "detail") if item.get(key)]


def event_scope(model, row):
    return (model.school_id == row.school_id, model.progress_id == row.id)


def activity_events(db, model, row):
    return db.scalars(
        select(model).where(*event_scope(model, row)).order_by(model.created_at, model.event_id)
    ).all()


def view(db, row):
    lesson = release(row.release)["lessons"][row.lesson]
    is_vision = row.release == vision_lab.VIRTUAL_RELEASE
    if is_vision:
        lesson = {**lesson, "items": [
            vision_lab.resolution_item(item, row.visual_plan) if item["id"] == "resolution-guess" else item
            for item in lesson["items"]
        ]}
    attempts = activity_events(db, ActivityAttempt, row)
    hints = activity_events(db, ActivityHint, row)
    tried = {entry.item for entry in attempts}
    correct = {entry.item for entry in attempts if entry.correct}
    items = {item["id"]: item for item in lesson["items"]}
    item_state = {}
    for entry in attempts:
        state = item_state.setdefault(entry.item, {"attempts": 0, "hints": []})
        state.update(lastAnswer=entry.response["answer"], lastCorrect=entry.correct)
        state["attempts"] += 1
        if "resolution" in entry.response:
            state["lastResolution"] = entry.response["resolution"]
    for entry in hints:
        state = item_state.setdefault(entry.item, {"attempts": 0, "hints": []})
        state["hints"].append(hint_texts(items[entry.item])[entry.hint_index])
    practice = lesson["adapter"] == "rgb"
    draft_station = row.release == vision_stations.VERSION
    last = max((*attempts[-1:], *hints[-1:]), key=lambda event: event.created_at, default=None)
    return {
        "id": row.id,
        "release": row.release,
        "scene": row.scene,
        "revision": row.revision,
        "completed": row.completed,
        "skillCandidate": "pixel_vision" if is_vision and all(
            item["id"] in correct for item in items.values() if item["scene"] == "skill-unlocked"
        ) else None,
        "activityCompleted": (
            row.completed if is_vision or draft_station
            else len(correct if practice else tried) == len(items)
        ),
        "vision": vision_lab.public_lab(lesson, row.visual_plan) if is_vision else None,
        "evidenceKind": "practice" if practice else "activity",
        "itemState": item_state,
        "activeItem": last.item if last else None,
        "mastery": (
            len(correct) >= lesson["threshold"]
            if row.completed and "threshold" in lesson
            else None
        ),
        "tried": sorted(tried),
        "correct": sorted(correct),
        "lesson": public_lesson(lesson),
    }


def check_revision(row, version):
    if row.revision != version:
        raise AccessError(409, "PROGRESS_CHANGED", "Reload current lesson progress.")


def advance(row):
    row.updated_at = datetime.now(UTC)
    row.revision += 1


def block_reason(node, rows, *, full_preview=False):
    if full_preview:
        return None
    if any(
        key not in rows or not rows[key].completed for key in node.get("requires", [])
    ):
        return "PREREQUISITES_REQUIRED"
    if node.get("approval"):
        # T16 will provide an authoritative decision for the active membership.
        return "TEACHER_APPROVAL_REQUIRED"
    return None


def scoped_rows(db, p):
    return {
        row.lesson: row for row in db.scalars(select(LessonProgress).where(*scoped(p)))
    }


@router.get("/worlds")
def worlds(school_slug: SchoolSlug, token: SessionToken, db: Database, request: Request):
    from app.services.micro_evidence import assessment_available

    with db.begin():
        p = principal(db, school_slug, token)
        settings = request.app.state.settings
        rows = scoped_rows(db, p)
        journey = journey_roadmap(settings, rows, full_preview=settings.full_journey_preview)
        completed = {key for key, row in rows.items() if row.completed}
        states = world_states(db, p, completed, enqueue=True)
        for world in journey:
            if state := states.get(world["id"]):
                world["access"] = state
                if reason := LOCK_CODES.get(state):
                    world.update(state="locked", reason=reason)
                    world["lessons"] = [
                        {**node, "state": "locked", "reason": reason, "playable": False}
                        for node in world["lessons"]
                    ]
        return {
            "worlds": journey,
            "release": CURRENT,
            "achievements": achievements(journey, completed),
            **({"microAvailable": True} if assessment_available(db) else {}),
            **({"tutorPreview": True} if settings.t04_tutor_preview else {}),
            **(
                {"tutorResearchRequired": True}
                if settings.t04_tutor_preview and settings.t04_reviewed_rag_student_id is not None
                and not settings.allows_reviewed_rag_for(school_slug, p.account.id, p.account.username_key)
                else {}
            ),
            **(
                {"engagementResearch": True}
                if (
                    settings.t14_hosted_camera
                    and settings.allows_hosted_camera_for(school_slug, p.account.id, p.account.username_key)
                )
                or (
                    p.account.id == settings.t14_adult_research_student_id and (
                        settings.full_journey_preview or (
                            settings.team_testing
                            and p.account.username_key == TEAM_TESTING_RESEARCH_USERNAME
                        )
                    )
                )
                else {}
            ),
        }


def journey_roadmap(settings, rows, *, full_preview=False):
    content = release()
    result = []
    integrated_worlds = {
        "discover_ai": settings.discovery_student_flow,
        "visual_intelligence": settings.vision_student_flow,
        "language_lab": settings.language_student_flow,
        "ai_detective": settings.detective_v2_student_flow,
        "prompt_lab": settings.prompt_lab_v2_student_flow,
    }
    base_worlds = {world["id"]: world for world in content["worlds"]}
    for published_world in roadmap():
        key = published_world["id"]
        world = base_worlds[key] if integrated_worlds[key] else published_world
        if settings.detective_v2_student_flow and world["id"] == "ai_detective":
            from app.api.detective_v2 import roadmap as detective_roadmap

            result.append(detective_roadmap(world, rows, full_preview=full_preview))
            continue
        if settings.prompt_lab_v2_student_flow and world["id"] == "prompt_lab":
            from app.api.prompt_lab_v2 import roadmap as prompt_roadmap

            result.append(prompt_roadmap(world, rows, full_preview=full_preview))
            continue
        if settings.language_student_flow and world["id"] == "language_lab":
            from app.api.language_lab import roadmap as language_roadmap

            result.append(language_roadmap(world, rows, full_preview=full_preview))
            continue
        nodes = []
        for node in world["lessons"]:
            if settings.discovery_student_flow and world["id"] == "discover_ai":
                from app.api.discovery_student import roadmap_node

                nodes.append(roadmap_node(node, rows, full_preview=full_preview))
                continue
            row = rows.get(node["id"])
            state = "unfinished"
            reason = block_reason(node, rows, full_preview=full_preview)
            if reason:
                state = "locked"
            elif node["id"] in content["lessons"]:
                state = "available" if row is None else "completed" if row.completed else "current"
            nodes.append({
                **node, "state": state, "reason": reason,
                "playable": state in {"available", "current", "completed"},
            })
        result.append(
            vision_lab.roadmap(world, nodes, {
                key: vision_stations.VERSION for key in vision_stations.STATIONS
                if vision_stations.enabled(settings, key)
            }, rows, ordered=(settings.team_testing or settings.hosted_team_testing) and not full_preview)
            if settings.vision_student_flow and world["id"] == "visual_intelligence"
            else {**world, "lessons": nodes}
        )
    return result


@router.post("/lessons/{lesson_key}/start")
def start(lesson_key: str, school_slug: SchoolSlug, token: SessionToken, db: Database, request: Request):
    with db.begin():
        p = principal(db, school_slug, token)
        require_world_access(db, p, lesson_world(lesson_key))
        rows = scoped_rows(db, p)
        existing = rows.get(lesson_key)
        settings = request.app.state.settings
        station = lesson_key in vision_stations.STATIONS
        if station and not vision_stations.enabled(settings, lesson_key) and (
            existing is None or existing.release == vision_stations.VERSION
        ):
            raise AccessError(404, "LESSON_UNAVAILABLE", "This lesson is not available.")
        if station and (settings.team_testing or settings.hosted_team_testing):
            vision_lab.require_previous_station(
                lesson_key, {key for key, row in rows.items() if row.completed}
            )
        if (existing is not None and existing.visual_plan is not None
                and existing.release != vision_lab.VIRTUAL_RELEASE) or (
            request.app.state.settings.discovery_student_flow and lesson_key in {
                "ai-around-me", "human-vs-ai", "responsible-ai", "explorer-challenge",
            }
        ):
            raise AccessError(409, "USE_DISCOVERY_ACTIVITY", "Open the visual Discovery activity.")
        content = release(
            existing.release if existing else vision_stations.VERSION if station else CURRENT
        )
        node = next(
            (
                node
                for world in roadmap(content["version"])
                for node in world["lessons"]
                if node["id"] == lesson_key
            ),
            {},
        )
        if reason := block_reason(
            node, rows, full_preview=bool(request.app.state.settings.full_journey_preview)
        ):
            raise AccessError(403, reason, "This lesson is locked.")
        if existing is not None:
            return view(db, existing)
        # Only published reference activities and enabled preview stations can start here.
        if lesson_key not in content["lessons"]:
            raise AccessError(
                404, "LESSON_UNAVAILABLE", "This lesson is not published."
            )
        version = (
            vision_stations.VERSION if station else vision_lab.VIRTUAL_RELEASE
            if settings.vision_student_flow and lesson_key == vision_lab.LESSON else CURRENT
        )
        plan = (vision_lab.asset_plan(get_profile(db, p).interests)
                if version == vision_lab.VIRTUAL_RELEASE else None)
        db.execute(
            insert(LessonProgress)
            .values(
                id=uuid4(),
                school_id=p.membership.school_id,
                classroom_id=p.membership.classroom_id,
                membership_id=p.membership.id,
                lesson=lesson_key,
                release=version,
                **({"visual_plan": plan} if plan is not None else {}),
                scene=release(version)["lessons"][lesson_key]["scenes"][0]["id"],
                revision=1,
                completed=False,
            )
            .on_conflict_do_nothing(
                index_elements=["school_id", "membership_id", "lesson"]
            )
        )
        row = db.scalars(
            select(LessonProgress).where(
                *scoped(p), LessonProgress.lesson == lesson_key
            )
        ).one()
        return view(db, row)


@router.get("/progress/{progress_id}")
def resume(
    progress_id: UUID, school_slug: SchoolSlug, token: SessionToken, db: Database
):
    with db.begin():
        return view(db, progress(db, principal(db, school_slug, token), progress_id))


@router.patch("/progress/{progress_id}/checkpoint")
def checkpoint(
    progress_id: UUID,
    data: Checkpoint,
    school_slug: SchoolSlug,
    token: SessionToken,
    db: Database,
):
    with db.begin():
        student = principal(db, school_slug, token)
        row = progress(db, student, progress_id, write=True)
        check_revision(row, data.revision)
        if row.release == vision_stations.VERSION:
            next_scene = {"intro": "challenge" if row.lesson == "vi-vision-mission" else "experiment",
                          "experiment": "challenge"}.get(row.scene)
            if row.scene != data.scene and next_scene != data.scene:
                raise AccessError(409, "INVALID_TRANSITION", "This scene cannot be opened yet.")
            if row.scene == "experiment" and data.scene == "challenge":
                evidence = vision_stations.require_experiment(
                    db, student, row.lesson, data.runId, data.comparisonId,
                )
                db.add(ActivityAttempt(
                    school_id=row.school_id, progress_id=row.id, event_id=uuid4(),
                    activity=row.lesson, item="observe-model", correct=None,
                    response={"answer": "observed", "activityType": "practice",
                              "objectiveId": release(row.release)["lessons"][row.lesson]["objectiveId"],
                              "independent": False, **evidence},
                    created_at=datetime.now(UTC),
                ))
            elif data.runId or data.comparisonId:
                raise AccessError(422, "INVALID_ACTIVITY_RESPONSE", "No experiment belongs here.")
            if row.scene != data.scene:
                row.scene = data.scene
                advance(row)
            return view(db, row)
        if data.runId or data.comparisonId:
            raise AccessError(422, "INVALID_ACTIVITY_RESPONSE", "No experiment belongs here.")
        if row.scene != data.scene:
            scenes = release(row.release)["lessons"][row.lesson]["scenes"]
            keys = [scene["id"] for scene in scenes]
            index = keys.index(row.scene)
            if data.scene not in keys or abs(keys.index(data.scene) - index) != 1:
                raise AccessError(
                    409, "INVALID_TRANSITION", "This scene cannot be opened yet."
                )
            if (
                keys.index(data.scene) > index
                and scenes[index].get("activity")
                and not scenes[index].get("optional")
                and not row.completed
            ):
                raise AccessError(
                    409, "INVALID_TRANSITION", "Finish the required activity."
                )
            row.scene = data.scene
            advance(row)
        return view(db, row)


def require_activity_scene(row, lesson, item):
    scene = next(scene for scene in lesson["scenes"] if scene["id"] == row.scene)
    if scene.get("activity") != lesson["activity"] or item.get("scene", row.scene) != row.scene:
        raise AccessError(409, "INVALID_TRANSITION", "Open the activity scene first.")


@router.post("/progress/{progress_id}/hints")
def hint(progress_id: UUID, data: HintRequest, school_slug: SchoolSlug, token: SessionToken, db: Database):
    with db.begin():
        row = progress(db, principal(db, school_slug, token), progress_id, write=True)
        lesson = release(row.release)["lessons"][row.lesson]
        item = next((item for item in lesson["items"] if item["id"] == data.item), None)
        if item is None:
            raise AccessError(422, "INVALID_ACTIVITY_RESPONSE", "Unknown activity item.")
        texts = hint_texts(item)
        entries = activity_events(db, ActivityHint, row)
        prior = next((entry for entry in entries if entry.event_id == data.event), None)
        if prior is not None:
            if prior.item != data.item:
                raise AccessError(409, "EVENT_CONFLICT", "The event was already used.")
            index = prior.hint_index
        else:
            if db.get(ActivityAttempt, (row.id, data.event)) is not None:
                raise AccessError(409, "EVENT_CONFLICT", "The event was already used.")
            check_revision(row, data.revision)
            require_activity_scene(row, lesson, item)
            index = sum(entry.item == data.item for entry in entries)
            if index >= len(texts):
                raise AccessError(409, "NO_MORE_HINTS", "All hints have been shown.")
            db.add(ActivityHint(school_id=row.school_id, progress_id=row.id,
                                event_id=data.event, item=data.item, hint_index=index,
                                created_at=datetime.now(UTC)))
            advance(row)
        return {"hint": texts[index], "progress": view(db, row)}


@router.get("/progress/{progress_id}/result", response_model=ActivityResult)
def result(progress_id: UUID, school_slug: SchoolSlug, token: SessionToken, db: Database):
    with db.begin():
        row = progress(db, principal(db, school_slug, token), progress_id)
        content = release(row.release)
        lesson = content["lessons"][row.lesson]
        state = view(db, row)
        world = next(w["id"] for w in content["worlds"] if any(
            n["id"] == row.lesson for n in w["lessons"]
        ))
        return {
            "schemaVersion": 1, "curriculumVersion": row.release,
            "worldId": world, "lessonId": row.lesson, "activityId": lesson["activity"],
            "objectiveIds": (
                list(dict.fromkeys(item["objectiveId"] for item in lesson["items"]))
                if row.release == vision_stations.VERSION else
                [entry["id"] for entry in lesson["vi"]["objectives"]]
                if "vi" in lesson else [lesson["objectiveId"]]
            ), "evidenceKind": state["evidenceKind"],
            "activityCompleted": state["activityCompleted"], "lessonCompleted": row.completed,
            "mastery": state["mastery"], "updatedAt": row.updated_at,
            "attempts": [
                {"id": entry.event_id, "itemId": entry.item, "response": entry.response["answer"],
                 "correct": entry.correct, "recordedAt": entry.created_at}
                for entry in activity_events(db, ActivityAttempt, row)
            ],
            "hints": [
                {"id": entry.event_id, "itemId": entry.item, "index": entry.hint_index,
                 "recordedAt": entry.created_at}
                for entry in activity_events(db, ActivityHint, row)
            ],
        }


@router.post("/progress/{progress_id}/attempts")
def attempt(
    progress_id: UUID,
    data: Attempt,
    school_slug: SchoolSlug,
    token: SessionToken,
    db: Database,
):
    with db.begin():
        student = principal(db, school_slug, token)
        row = progress(db, student, progress_id, write=True)
        was_completed = row.completed
        lesson = release(row.release)["lessons"][row.lesson]
        item = next((item for item in lesson["items"] if item["id"] == data.item), None)
        answer = data.model_dump(mode="json")["answer"]
        is_vision = row.release == vision_lab.VIRTUAL_RELEASE
        draft_station = row.release == vision_stations.VERSION
        if is_vision and item and item["id"] == "resolution-guess":
            item = vision_lab.resolution_item(item, row.visual_plan)
        is_rgb = item is not None and "target" in item
        if (item is None or isinstance(data.answer, tuple) != is_rgb
                or (not is_rgb and answer not in {
                    option["id"] for option in item.get("options", lesson.get("options", []))
                })
                or ((data.resolution is not None) != (data.item == "resolution-guess"))):
            raise AccessError(
                422,
                "INVALID_ACTIVITY_RESPONSE",
                "This response does not match the activity.",
            )
        response = {"answer": answer}
        if data.resolution is not None:
            response["resolution"] = data.resolution
        prior = db.scalar(
            select(ActivityAttempt).where(
                ActivityAttempt.school_id == row.school_id,
                ActivityAttempt.progress_id == row.id,
                ActivityAttempt.event_id == data.event,
            )
        )
        if prior is not None:
            if prior.item != data.item or any(prior.response.get(key) != value for key, value in response.items()):
                raise AccessError(409, "EVENT_CONFLICT", "The event was already used.")
            correct = prior.correct
        else:
            if db.get(ActivityHint, (row.id, data.event)) is not None:
                raise AccessError(409, "EVENT_CONFLICT", "The event was already used.")
            check_revision(row, data.revision)
            require_activity_scene(row, lesson, item)
            if draft_station:
                previous = {entry.item for entry in activity_events(db, ActivityAttempt, row)}
                current = next((entry for entry in lesson["items"] if entry["id"] not in previous), None)
                if current is None or current["id"] != data.item:
                    raise AccessError(409, "INVALID_TRANSITION", "Open the next independent question.")
                response.update(
                    curriculumVersion=row.release, questionVersion="t15-missions-v1",
                    worldId="visual_intelligence", lessonId=row.lesson,
                    objectiveId=item["objectiveId"], activityType="independent-assessment",
                    independent=True, attemptNumber=1, hintCount=0,
                    responseDurationMs=max(0, int((datetime.now(UTC) - row.updated_at).total_seconds() * 1000)),
                )
            correct = (
                all(
                    abs(value - target) <= lesson["tolerance"]
                    for value, target in zip(answer, item["target"], strict=True)
                )
                if is_rgb
                else answer == item["answer"] if "answer" in item else None
            )
            if is_vision:
                attempts = activity_events(db, ActivityAttempt, row)
                hints = activity_events(db, ActivityHint, row)
                response.update(
                    curriculumVersion=row.release, worldId="visual_intelligence", lessonId=row.lesson,
                    objectiveId=item.get("objectiveId", "VI-01"), scene=row.scene,
                    activityType=("independent-assessment" if row.scene == "skill-unlocked"
                                  else "teaching" if correct is None else "practice"),
                    independent=row.scene == "skill-unlocked" and not any(
                        event.item == data.item for event in (*attempts, *hints)
                    ),
                    attemptNumber=1 + sum(entry.item == data.item for entry in attempts),
                    hintCount=sum(entry.item == data.item for entry in hints),
                    responseDurationMs=max(0, int((datetime.now(UTC) - row.updated_at).total_seconds() * 1000)),
                )
                if is_rgb:
                    response["target"] = item["target"]
                if row.scene in {"through-eyes", "resolution"}:
                    response["assetVersion"] = "vi01-pack.1"
                    response["assetId"] = row.visual_plan["challenge" if row.scene == "resolution" else "exploration"]
            db.add(
                ActivityAttempt(
                    school_id=row.school_id,
                    progress_id=row.id,
                    event_id=data.event,
                    activity=lesson["activity"],
                    item=data.item,
                    response=response,
                    correct=correct,
                    created_at=datetime.now(UTC),
                )
            )
            advance(row)
            record = view(db, row)
            if is_vision:
                required = {entry["id"] for entry in lesson["items"] if entry["scene"] == "skill-unlocked"}
                row.completed = row.completed or required.issubset(record["tried"])
            elif draft_station:
                row.completed = all(item["id"] in record["tried"] for item in lesson["items"])
            elif not is_rgb:
                row.completed = record["activityCompleted"]
            if row.completed and not was_completed:
                record_station_completion(db, student, row.lesson)
        return {
            "progress": view(db, row),
            "correct": correct,
            "feedback": "تم تسجيل إجابتك." if draft_station else (item.get("response") if correct is None else item["success"]) if correct is not False else (
                "قريب! قارن لونك بالهدف وعدّل الأرقام. يجب أن يكون كل رقم قريبًا من الهدف (±5)."
                if is_rgb else item.get("incorrect") or item["hint"]
            ),
        }
