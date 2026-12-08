"""Research data access. No production modules, secrets, or student records."""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REPO = ROOT.parents[1]
DATA = ROOT / "datasets"
RESULTS = ROOT / "results"
RELEASE = REPO / "curriculum" / "grade-4" / "release-1.0.0.json"


def cases(split=None):
    rows = [json.loads(line) for line in (DATA / "ar-eval-v1.jsonl").read_text(encoding="utf-8").splitlines()]
    return [row for row in rows if split is None or row["split"] == split]


def corpus():
    """Project public explanatory fields only. Preserve traceable text and provenance."""
    release = json.loads(RELEASE.read_text(encoding="utf-8"))
    documents = []
    for key, lab in (("ai-around-me", "discovery"), ("how-ai-sees", "vision")):
        lesson = release["lessons"][key]
        scene = lesson["scenes"][0]
        for suffix, pointers, body in (
            ("objective", ["/objective"], lesson["objective"]),
            ("note", ["/note"], lesson["note"]),
            ("intro", ["/scenes/0/dialogue", "/scenes/0/prompt"], scene["dialogue"] + "\n" + scene["prompt"]),
        ):
            documents.append({
                "id": f"{lab}-{suffix}", "lab": lab, "objective_id": lesson["objectiveId"],
                "version": "labna-approved-projection-v1", "release": release["version"],
                "source": f"curriculum/grade-4/{RELEASE.name}",
                "pointers": [f"/lessons/{key}{pointer}" for pointer in pointers], "text": body,
            })
    return documents


def write_json(path, payload):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
