"""Collectibles derived from the active membership's saved station completions."""

from dataclasses import dataclass


@dataclass(frozen=True)
class WorldCollectible:
    item: str
    name: str
    stations: tuple[str, ...]


# These are the completion requirements for the integrated journey. Keep an
# existing requirement set eligible when introducing a new world edition.
WORLDS = {
    "discover_ai": WorldCollectible(
        "tool-caddy", "حقيبة البيانات",
        ("ai-around-me", "human-vs-ai", "responsible-ai", "explorer-challenge"),
    ),
    "visual_intelligence": WorldCollectible(
        "goggles", "نظارة البكسل",
        ("how-ai-sees", "vi-train-model", "why-ai-makes-mistakes", "vi-vision-mission"),
    ),
    "language_lab": WorldCollectible(
        "chat-badge", "شارة الكلمات",
        ("ll-01", "patterns", "context", "prediction", "ll-transfer"),
    ),
    "ai_detective": WorldCollectible(
        "status-bar", "مؤشّر الأدلة",
        ("t11v2-science", "t11v2-visual", "t11v2-numbers", "t11v2-secret"),
    ),
    "prompt_lab": WorldCollectible(
        "datapad-book", "دفتر الأوامر",
        ("different-prompts", "add-context", "create-prompt", "prompt-coach", "refine-compare"),
    ),
}
STATIONS_PER_LEVEL = 3
CUBES_PER_STATION = 10


def achievements(worlds, completed: set[str]) -> dict:
    """Project one collectible per stable ID from unique, server-completed rows."""
    titles = {world["id"]: world["title"] for world in worlds}
    world_progress = []
    collectibles = []
    for world_id, award in WORLDS.items():
        total = len(award.stations)
        count = len(completed.intersection(award.stations))
        world_progress.append({
            "id": world_id, "title": titles[world_id], "completed": count, "total": total,
        })
        collectibles.append({
            "id": award.item, "name": award.name, "world": world_id, "earned": count == total,
        })
    collectibles.append({
        "id": "wristband", "name": "سوار المستكشف", "world": None,
        "earned": all(item["earned"] for item in collectibles),
    })
    total = sum(world["total"] for world in world_progress)
    count = sum(world["completed"] for world in world_progress)
    level = 1 + count // STATIONS_PER_LEVEL
    level_start = (level - 1) * STATIONS_PER_LEVEL
    level_size = min(STATIONS_PER_LEVEL, total - level_start)
    next_level = level_start + STATIONS_PER_LEVEL
    return {
        "completed": count, "total": total, "cubes": count * CUBES_PER_STATION, "level": level,
        "levelProgress": (count - level_start) / level_size if level_size else 1,
        "untilNextLevel": next_level - count if next_level <= total else 0,
        "worlds": world_progress, "collectibles": collectibles,
    }
