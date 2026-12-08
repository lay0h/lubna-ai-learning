"""T03 releases and classroom-scoped lesson transitions."""

import json
from datetime import UTC, datetime
from functools import lru_cache
from pathlib import Path
from typing import Annotated, Literal
from uuid import UUID, uuid4

from fastapi import APIRouter
from pydantic import BaseModel, ConfigDict, Field, StrictInt
from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert

from app.api.access import Database, SchoolSlug, SessionToken
from app.database.learning import ActivityAttempt, ActivityHint, LessonProgress
from app.services.access import authenticate
from app.services.access_errors import AccessError

router = APIRouter(prefix="/v1/schools/{school_slug}/learning", tags=["T03 learning"])
CURRENT = "1.0.0"
RELEASES = Path(__file__).resolve().parents[3] / "curriculum" / "grade-4"


@lru_cache
def release(version=CURRENT):
    # A stored version is selected only from registered, immutable releases.
    if version not in {CURRENT}:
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


Channel = Annotated[StrictInt, Field(ge=0, le=255)]
Choice = Annotated[str, Field(pattern=r"^[a-z0-9-]{1,64}$")]


class Attempt(BaseModel):
    model_config = ConfigDict(extra="forbid")
    event: UUID
    revision: Annotated[StrictInt, Field(ge=1)]
    item: Annotated[str, Field(min_length=1, max_length=64)]
    answer: Choice | tuple[Channel, Channel, Channel]


class HintRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    event: UUID
    revision: Annotated[StrictInt, Field(ge=1)]
    item: Annotated[str, Field(min_length=1, max_length=64)]


class AttemptEvidence(BaseModel):
    id: UUID
    itemId: str
    response: Choice | tuple[Channel, Channel, Channel]
    correct: bool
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


def scoped(p):
    return (
        LessonProgress.school_id == p.membership.school_id,
        LessonProgress.classroom_id == p.membership.classroom_id,
        LessonProgress.membership_id == p.membership.id,
    )


def progress(db, p, progress_id, *, write=False):
    query = select(LessonProgress).where(*scoped(p), LessonProgress.id == progress_id)
    row = db.scalar(query.with_for_update() if write else query)
    if row is None:
        raise AccessError(404, "PROGRESS_NOT_FOUND", "Lesson progress is unavailable.")
    return row


def public_lesson(lesson):
    return {
        **{k: v for k, v in lesson.items() if k not in {"items", "threshold"}},
        "items": [
            {
                **{k: v for k, v in item.items() if k in {"id", "prompt", "target", "options"}},
                "hintCount": len(hint_texts(item)),
            }
            for item in lesson["items"]
        ],
    }


def hint_texts(item):
    return [item[key] for key in ("hint", "detail") if item.get(key)]


def event_scope(model, row):
    return (model.school_id == row.school_id, model.progress_id == row.id)


def activity_events(db, model, row):
    return db.scalars(
        select(model).where(*event_scope(model, row)).order_by(model.created_at, model.event_id)
    ).all()


def view(db, row):
    lesson = release(row.release)["lessons"][row.lesson]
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
    for entry in hints:
        state = item_state.setdefault(entry.item, {"attempts": 0, "hints": []})
        state["hints"].append(hint_texts(items[entry.item])[entry.hint_index])
    practice = lesson["adapter"] == "rgb"
    last = max((*attempts[-1:], *hints[-1:]), key=lambda event: event.created_at, default=None)
    return {
        "id": row.id,
        "release": row.release,
        "scene": row.scene,
        "revision": row.revision,
        "completed": row.completed,
        "activityCompleted": len(correct if practice else tried) == len(items),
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


def block_reason(node, rows):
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
def worlds(school_slug: SchoolSlug, token: SessionToken, db: Database):
    with db.begin():
        p = principal(db, school_slug, token)
        rows = scoped_rows(db, p)
        content = release()
        result = []
        for world in roadmap():
            nodes = []
            for node in world["lessons"]:
                row = rows.get(node["id"])
                state = "unfinished"
                reason = block_reason(node, rows)
                if reason:
                    state = "locked"
                elif node["id"] in content["lessons"]:
                    state = (
                        "available"
                        if row is None
                        else "completed"
                        if row.completed
                        else "current"
                    )
                nodes.append({
                    **node, "state": state, "reason": reason,
                    "playable": state in {"available", "current", "completed"},
                })
            result.append({**world, "lessons": nodes})
        return {"worlds": result, "release": CURRENT}


@router.post("/lessons/{lesson_key}/start")
def start(lesson_key: str, school_slug: SchoolSlug, token: SessionToken, db: Database):
    with db.begin():
        p = principal(db, school_slug, token)
        rows = scoped_rows(db, p)
        existing = rows.get(lesson_key)
        content = release(existing.release if existing else CURRENT)
        node = next(
            (
                node
                for world in roadmap(content["version"])
                for node in world["lessons"]
                if node["id"] == lesson_key
            ),
            {},
        )
        if reason := block_reason(node, rows):
            raise AccessError(403, reason, "This lesson is locked.")
        if existing is not None:
            return view(db, existing)
        # Only reviewed reference activities are published. Major transitions
        # remain unavailable until an authoritative approval integration exists.
        if lesson_key not in content["lessons"]:
            raise AccessError(
                404, "LESSON_UNAVAILABLE", "This lesson is not published."
            )
        db.execute(
            insert(LessonProgress)
            .values(
                id=uuid4(),
                school_id=p.membership.school_id,
                classroom_id=p.membership.classroom_id,
                membership_id=p.membership.id,
                lesson=lesson_key,
                release=CURRENT,
                scene=content["lessons"][lesson_key]["scenes"][0]["id"],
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
        row = progress(db, principal(db, school_slug, token), progress_id, write=True)
        check_revision(row, data.revision)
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


def require_activity_scene(row, lesson):
    scene = next(scene for scene in lesson["scenes"] if scene["id"] == row.scene)
    if scene.get("activity") != lesson["activity"]:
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
            require_activity_scene(row, lesson)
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
            "objectiveIds": [lesson["objectiveId"]], "evidenceKind": state["evidenceKind"],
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
        row = progress(db, principal(db, school_slug, token), progress_id, write=True)
        lesson = release(row.release)["lessons"][row.lesson]
        item = next((item for item in lesson["items"] if item["id"] == data.item), None)
        answer = data.model_dump(mode="json")["answer"]
        is_rgb = lesson["adapter"] == "rgb"
        if item is None or isinstance(data.answer, tuple) != is_rgb:
            raise AccessError(
                422,
                "INVALID_ACTIVITY_RESPONSE",
                "This response does not match the activity.",
            )
        choices = item.get("options", lesson.get("options", []))
        if not is_rgb and not any(option["id"] == answer for option in choices):
            raise AccessError(
                422,
                "INVALID_ACTIVITY_RESPONSE",
                "This response does not match the activity.",
            )
        prior = db.scalar(
            select(ActivityAttempt).where(
                ActivityAttempt.school_id == row.school_id,
                ActivityAttempt.progress_id == row.id,
                ActivityAttempt.event_id == data.event,
            )
        )
        if prior is not None:
            if prior.item != data.item or prior.response != {"answer": answer}:
                raise AccessError(409, "EVENT_CONFLICT", "The event was already used.")
            correct = prior.correct
        else:
            if db.get(ActivityHint, (row.id, data.event)) is not None:
                raise AccessError(409, "EVENT_CONFLICT", "The event was already used.")
            check_revision(row, data.revision)
            require_activity_scene(row, lesson)
            correct = (
                all(
                    abs(value - target) <= lesson["tolerance"]
                    for value, target in zip(answer, item["target"], strict=True)
                )
                if is_rgb
                else answer == item["answer"]
            )
            db.add(
                ActivityAttempt(
                    school_id=row.school_id,
                    progress_id=row.id,
                    event_id=data.event,
                    activity=lesson["activity"],
                    item=data.item,
                    response={"answer": answer},
                    correct=correct,
                    created_at=datetime.now(UTC),
                )
            )
            advance(row)
            record = view(db, row)
            if not is_rgb:
                row.completed = record["activityCompleted"]
        return {
            "progress": view(db, row),
            "correct": correct,
            "feedback": item["success"] if correct else (
                "قريب! قارن لونك بالهدف وعدّل الأرقام. يجب أن يكون كل رقم قريبًا من الهدف (±5)."
                if is_rgb else item["hint"]
            ),
        }
