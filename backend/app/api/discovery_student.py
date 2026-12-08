"""Short Discovery activities in the normal, authenticated T03 journey."""

from copy import deepcopy
from datetime import UTC, datetime
from typing import Literal
from uuid import UUID, uuid4, uuid5

from fastapi import APIRouter
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert

from app.api.access import Database, SchoolSlug, SessionToken
from app.api.discovery_preview import (
    STAGES, PreviewCommand, compile_plan, compile_visual_da01, compile_visual_da02,
    compile_visual_da03, fail, mutate, view,
)
from app.api.learning import CURRENT, block_reason, principal, release, scoped, scoped_rows
from app.database.learning import ActivityAttempt, LessonProgress
from app.services.profiles import get_profile
from app.services.world_progression import record_station_completion

router = APIRouter(prefix="/v1/schools/{school_slug}/learning/discovery/v1", tags=["T03 Discovery"])
OBJECTIVES = dict(zip(STAGES, ("DA-01", "DA-02", "DA-03", "DA-04"), strict=True))
DA01_CONCEPTS = {
    "translate": "classification", "lamp": "programming", "plant": "classification",
    "alarm": "automation", "draw": "ai", "record": "input-output",
    "vacuum": "classification", "watch": "input-output", "bus": "prediction", "stars": "programming",
}
DA02_CONCEPTS = {
    "imagine": "capability", "sort": "learn", "idea": "capability",
    "cat": "capability", "comfort": "emotion", "word": "learn", "choice": "context",
}


class Command(BaseModel):
    model_config = ConfigDict(extra="forbid")
    command: Literal["start", "resume", "next", "answer", "restart", "explain"]
    event: UUID | None = None
    revision: int | None = Field(default=None, ge=1)
    value: str | None = Field(default=None, max_length=64)


def roadmap_node(node, rows, *, full_preview=False):
    stage = node["id"]
    required = tuple(dict.fromkeys((*node.get("requires", []), *STAGES[:STAGES.index(stage)])))
    reason = block_reason({**node, "requires": required}, rows, full_preview=full_preview)
    row = rows.get(stage)
    state = "locked" if reason else "completed" if row and row.completed else "current" if row else "available"
    return {**node, "presentation": "discovery-v1", "state": state, "reason": reason, "playable": reason is None}


def assignment(stage, interests, entries, run_number, now):
    seed = uuid4().hex
    if stage == STAGES[0]:
        state = compile_visual_da01(seed)
    elif stage == STAGES[1]:
        state = compile_visual_da02(seed, interests)
    elif stage == STAGES[2]:
        state = compile_visual_da03(seed)
    else:
        exposed = {item for entry in entries for item in entry.response.get("assignedItems", [])}
        state = compile_plan(stage, [], seed, exposed)
    state.pop("events", None)
    state.update(run=run_number, openedAt=now.isoformat(), explanationSteps=[])
    return state


def public_state(row):
    state = deepcopy(row.visual_plan)
    state["revision"] = row.revision
    output = view(state)
    output.update(preview=False, mastery=None, progression=False, evidenceKind="student-learning",
                  lessonCompleted=row.completed)
    output.pop("canReassess", None)
    output.pop("previewEvidence", None)
    if step := output.get("step"):
        if result := step.get("practiceResult"):
            explanations = result.pop("explanations", None)
            if explanations is not None:
                step["canExplain"] = True
                if state["index"] in state["explanationSteps"]:
                    result["explanations"] = explanations
    return output


def entries_for(db, row):
    return list(db.scalars(select(ActivityAttempt).where(
        ActivityAttempt.school_id == row.school_id, ActivityAttempt.progress_id == row.id,
    ).order_by(ActivityAttempt.created_at, ActivityAttempt.event_id)))


def record(db, row, state, entries, event, signature, now, item, kind,
           *, action=None, correct=None, subskill=None, part=None, assistance=None, assigned=None, primary=True):
    if subskill is None:
        if item.startswith("da01-v-"):
            subskill = DA01_CONCEPTS.get(item.rsplit("-", 1)[-1])
        elif item.startswith("da02-v-"):
            subskill = DA02_CONCEPTS.get(item.rsplit("-", 1)[-1])
    history = [entry for entry in entries if entry.item == item and entry.response.get("part") == part
               and entry.response.get("activityType") == kind]
    duration = max(0, round((now - datetime.fromisoformat(state["openedAt"])).total_seconds() * 1000))
    response = {
        "schemaVersion": 2, "answer": action, "part": part, "curriculumVersion": state["version"],
        "questionVersion": state["version"], "objectiveId": OBJECTIVES[row.lesson], "subskillId": subskill,
        "worldId": "discover_ai", "lessonId": row.lesson,
        "activityType": kind, "attemptNumber": len(history) + 1, "responseDurationMs": duration,
        "hintCount": 0, "assistance": assistance or [],
        "misconceptionSignals": ([{"type": "incorrect-response", "conceptId": subskill, "status": "unconfirmed"}]
                                  if correct is False and subskill else []),
        "sessionNumber": state["run"],
        "independent": kind == "independent-assessment" and not assistance,
    }
    if primary:
        response["command"] = signature
    if assigned is not None:
        response["assignedItems"] = assigned
    db.add(ActivityAttempt(
        progress_id=row.id, school_id=row.school_id, event_id=event, activity=f"discover-ai.{row.lesson}",
        item=item, response=response, correct=correct, created_at=now,
    ))


def save_response(db, row, previous, state, entries, command, signature, now):
    index = previous["index"]
    step = previous["steps"][index]
    phase = step["phase"]
    item = step.get("id", f"{row.lesson}:{phase}:{index}")
    if command.command in {"next", "explain"} or phase == "human-interests":
        kind = "practice" if phase.endswith("-practice") else "teaching"
        assistance = ["authored_explanation"] if command.command == "explain" else []
        record(db, row, previous, entries, command.event, signature, now, item, kind,
               action=command.value, part=command.command, assistance=assistance)
        return
    if phase.endswith("-practice"):
        selected = command.value.split(",") if command.value else []
        old = previous["answers"].get(str(index), {}).get("practiceAttempts", [])
        assessment = state["answers"][str(index)]["practiceAttempts"][-1]["evidence"]
        for idx, card in enumerate(step["cards"]):
            stable_id = card.get("sourceId", card["id"])
            answer = card["id"] in selected if phase == "visual-practice" else card["optionSources"][selected[idx]]
            record(db, row, previous, entries, command.event if idx == 0 else uuid5(command.event, stable_id),
                   signature, now, stable_id, "practice", action=answer, correct=assessment[stable_id],
                   subskill=card.get("conceptId"), part="answer",
                   assistance=["prior_practice_feedback"] if old else [], primary=idx == 0)
        return
    reason = phase == "synthesis" and "action" in previous["answers"].get(str(index), {})
    part = "reason" if reason else "action"
    option_key = "reasonSources" if reason else "optionSources"
    record(db, row, previous, entries, command.event, signature, now, item,
           "formative-assessment" if phase == "formative" else "independent-assessment",
           action=step[option_key][command.value], correct=state["answers"][str(index)][part],
           subskill=step.get("subskill") or step.get("concept"), part=part)


def authorized_row(db, student, stage, *, create=False):
    if stage not in OBJECTIVES:
        fail("DISCOVERY_UNKNOWN", "Unknown Discovery activity.", 404)
    node = next(n for n in release()["worlds"][0]["lessons"] if n["id"] == stage)
    road = roadmap_node(
        node,
        scoped_rows(db, student),
        full_preview=bool(db.info.get("full_journey_preview")),
    )
    if not road["playable"]:
        fail(road["reason"], "This lesson is locked.", 403)
    member = student.membership
    if create:
        db.execute(insert(LessonProgress).values(
            id=uuid4(), school_id=member.school_id, classroom_id=member.classroom_id,
            membership_id=member.id, lesson=stage, release=CURRENT, scene="visual", revision=1, completed=False,
        ).on_conflict_do_nothing(index_elements=["school_id", "membership_id", "lesson"]))
    row = db.scalar(select(LessonProgress).where(*scoped(student), LessonProgress.lesson == stage).with_for_update())
    if row is None:
        fail("PROGRESS_NOT_FOUND", "Discovery progress is unavailable.", 404)
    return row


def export_events(db, row):
    """Private T03 evidence projection. External consumers need their own scoped authorization."""
    return [
        {"id": entry.event_id, "questionId": entry.item, "correct": entry.correct, "recordedAt": entry.created_at,
         **{key: value for key, value in entry.response.items() if key not in {"command", "assignedItems"}}}
        for entry in entries_for(db, row) if entry.response.get("schemaVersion") == 2
    ]


@router.post("/{stage}")
def run(stage: str, data: Command, school_slug: SchoolSlug, token: SessionToken, db: Database):
    with db.begin():
        student = principal(db, school_slug, token)
        row = authorized_row(db, student, stage, create=data.command == "start")
        now = datetime.now(UTC)
        state = row.visual_plan
        if state is None:
            if data.command != "start":
                fail("PROGRESS_NOT_FOUND", "Start this Discovery activity first.", 404)
            state = assignment(stage, get_profile(db, student).interests, [], 1, now)
            row.visual_plan = state
            row.revision += 1
            record(db, row, state, [], uuid4(), ["assigned"], now, f"{stage}:assignment", "teaching",
                   part="assignment", assigned=[step["id"] for step in state["steps"] if step["phase"] == "synthesis"])
            return public_state(row)
        if data.command in {"start", "resume"}:
            return public_state(row)
        if data.event is None:
            fail("INVALID_ACTIVITY_RESPONSE", "An event is required.", 422)
        signature = [data.command, data.value, data.revision]
        prior = db.get(ActivityAttempt, (row.id, data.event))
        if prior is not None:
            if prior.response.get("command") != signature:
                fail("EVENT_CONFLICT", "The event was already used.")
            return public_state(row)
        if data.revision != row.revision:
            fail("PROGRESS_CHANGED", "Your lesson state has changed.")
        entries = entries_for(db, row)
        if data.command == "restart":
            if state["index"] != len(state["steps"]):
                fail("DISCOVERY_RESTART_DENIED", "Finish the current round before starting another.")
            current = assignment(stage, get_profile(db, student).interests, entries, state["run"] + 1, now)
            record(db, row, current, entries, data.event, signature, now, f"{stage}:assignment", "teaching",
                   part="assignment", assigned=[step["id"] for step in current["steps"] if step["phase"] == "synthesis"])
        else:
            current = deepcopy(state)
            if data.command == "explain":
                if not public_state(row).get("step", {}).get("canExplain"):
                    fail("DISCOVERY_SUPPORT_DENIED", "Explanation is unavailable in this activity.", 403)
                if current["index"] not in current["explanationSteps"]:
                    current["explanationSteps"].append(current["index"])
            else:
                mutate(current, PreviewCommand(command=data.command, value=data.value))
            save_response(db, row, state, current, entries, data, signature, now)
        current["openedAt"] = now.isoformat()
        row.visual_plan = current
        row.revision += 1
        row.updated_at = now
        if not row.completed and current["index"] == len(current["steps"]):
            row.completed = True
            record_station_completion(db, student, stage)
        return public_state(row)


@router.get("/{stage}/evidence")
def evidence(stage: str, school_slug: SchoolSlug, token: SessionToken, db: Database):
    with db.begin():
        row = authorized_row(db, principal(db, school_slug, token), stage)
        events = [
            {key: value for key, value in entry.items()
             if key not in {"correct", "misconceptionSignals", "answer", "questionId"}}
            if entry["activityType"] == "independent-assessment" else entry
            for entry in export_events(db, row)
        ]
        return {"schemaVersion": 2, "subjectMembershipId": row.membership_id, "worldId": "discover_ai",
                "lessonId": stage, "completed": row.completed, "mastery": None, "events": events}
