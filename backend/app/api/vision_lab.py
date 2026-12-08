"""Server-only content and stimulus projection for the original T06 sequence."""

import base64
import json
from functools import lru_cache
from itertools import pairwise
from pathlib import Path

from app.services.access_errors import AccessError
from app.services.journey_rewards import WORLDS

VIRTUAL_RELEASE = "1.1.0"
LESSON = "how-ai-sees"
PACK = Path(__file__).resolve().parents[3] / "curriculum/drafts/vi-01/LABNA_VI01_Integration_Pack"
ASSETS = PACK / "assets/T06_Interest_Image_Pack"
ALIASES = {"science": "science_experiments", "nature": "animals_nature"}
PREVIOUS_STATION = {following: previous for previous, following in pairwise(
    WORLDS["visual_intelligence"].stations
)}


@lru_cache
def draft(name):
    return json.loads((PACK / "content" / name).read_text(encoding="utf-8"))


@lru_cache
def manifest():
    return json.loads((ASSETS / "manifest.json").read_text(encoding="utf-8"))


def asset_plan(interests):
    mapping = manifest()["interests"]
    for interest in interests:
        match = mapping.get(ALIASES.get(interest, interest))
        if match:
            return {"exploration": match["exploration_asset_id"], "challenge": match["challenge_asset_id"]}
    return {"exploration": None, "challenge": "rocket"}


@lru_cache
def asset_data(asset_id):
    if not asset_id:
        return None
    entry = next(item for item in manifest()["assets"] if item["id"] == asset_id)
    return "data:image/png;base64," + base64.b64encode((ASSETS / entry["path"]).read_bytes()).decode()


def resolution_item(item, plan):
    key = plan["challenge"]
    labels = {entry["id"]: entry["label_ar"] for entry in manifest()["assets"]}
    pool = list(dict.fromkeys(("rocket", "pencil", "tree", "fish", key)))
    if key not in pool[:4]:
        pool[0] = key
        pool = sorted(pool[:4])
    return {
        **item, "answer": key,
        "options": [{"id": option, "text": labels.get(option) or {"tree": "شجرة", "fish": "سمكة"}[option]}
                    for option in pool[:4]],
        "success": "أحسنت! كلما زادت البكسلات ظهرت تفاصيل أكثر.",
    }


def public_lab(lesson, plan):
    return {
        **{key: lesson["vi"][key] for key in (
            "title", "screens", "image", "throughEyes", "pixelDiscovery", "resolution", "assessment",
        )},
        "explorationImage": asset_data(plan["exploration"]),
        "challengeImage": asset_data(plan["challenge"]) if plan["exploration"] else None,
    }


def require_previous_station(key, completed):
    if PREVIOUS_STATION[key] not in completed:
        raise AccessError(403, "PREREQUISITES_REQUIRED", "Finish the previous station first.")


def roadmap(world, nodes, extra, rows, *, ordered=False):
    stations = draft("world_map.draft.json")["stations"]
    ids = [LESSON, "how-ai-recognises", "vi-train-model", "why-ai-makes-mistakes", "vi-vision-mission"]
    existing = {node["id"]: node for node in nodes}
    entries = [{**existing.get(key, {}), "id": key, "title": station["title_ar"],
                "alias": station["alias"], "state": "unfinished", "playable": False}
               for key, station in zip(ids, stations, strict=True)]
    entries[0].update({key: existing[LESSON][key] for key in ("state", "playable", "reason")})
    entries[1]["omitFromSequence"] = True
    if LESSON in rows:
        entries[0]["lastActive"] = rows[LESSON].updated_at.isoformat()
    for entry in entries[1:]:
        key = entry["id"]
        if key in extra:
            if ordered:
                previous = rows.get(PREVIOUS_STATION[key])
                if previous is None or not previous.completed:
                    entry.update(state="locked", reason="PREREQUISITES_REQUIRED")
                    continue
            row = rows.get(key)
            entry.update(
                release=extra[key], presentation="vision-station", playable=True, reason=None,
                state="available" if row is None else "completed" if row.completed else "current",
                **({"lastActive": row.updated_at.isoformat()} if row is not None else {}),
            )
    return {**world, "lessons": entries}
