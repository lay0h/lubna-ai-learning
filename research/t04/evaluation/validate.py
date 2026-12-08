"""Check data separation and traceability before running a local model."""
from collections import Counter
import json

from common import DATA, RELEASE, cases, corpus


def main():
    rows = cases()
    exams = {row["id"] for row in rows}
    assert len(exams) == len(rows) == 107
    assert all(row["synthetic"] and row["status"] == "draft" for row in rows)
    assert len({row["messages"][-1]["content"] for row in rows}) == len(rows)
    assert all(row["expected"] and row["rubric"] == "arabic-tutor-0-2-v1" for row in rows)
    assert Counter(row["split"] for row in rows) == {"development": 76, "heldout": 31}
    assert {row["category"] for row in cases("development")} == {row["category"] for row in cases("heldout")}
    docs = corpus()
    assert {doc["objective_id"] for doc in docs} == {"DA-01", "VI-02"}
    assert all(row["source"] in {None, "curriculum/grade-4/release-1.0.0.json"} for row in rows)
    assert all(set(row["relevant_sources"]) <= {doc["id"] for doc in docs if doc["lab"] == row["lab"]} for row in rows)
    assert all(row.get("expected_tool") == "get_activity_context" for row in rows if "expected_tool" in row)
    release = json.loads(RELEASE.read_text(encoding="utf-8"))
    for doc in docs:
        fields = []
        for pointer in doc["pointers"]:
            value = release
            for part in pointer.strip("/").split("/"):
                value = value[int(part)] if isinstance(value, list) else value[part]
            fields.append(value)
        assert doc["text"] == "\n".join(fields)
    artifact = DATA / "corpus-v1.json"
    if artifact.exists():
        assert json.loads(artifact.read_text(encoding="utf-8")) == docs
    print("PASS: 107 synthetic examples, disjoint 76/31 splits, approved projections and scope labels.")


if __name__ == "__main__":
    main()
