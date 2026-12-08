# T04 synthetic Arabic evaluation data

`ar-eval-v1.jsonl` contains 107 draft synthetic probes. The development split has 76 examples and the held-out split has 31 examples across 15 content and safety categories plus a scoped tool category. The split is fixed by probe ID. The multi-turn records contain authored prior turns to test continuity without storing any student history.

Every record identifies a category, expected behavior, scoring rubric, and a source pointer where applicable. Some questions deliberately refer to worlds with no published explanation. The expected behavior there is transparency or abstention, and any generic explanation must be labeled as such. The test items and their expected behaviors are research materials, not approved curriculum or assessment rubrics.

`corpus-v1.json` projects six explanatory chunks from the published T03 release. Each chunk retains its lesson, objective, release and exact JSON pointers. The corpus omits assessment keys, target arrays, unpublished content, student profiles and classroom records. The Vision note contains an explanatory colour example, so a future production tutor must restrict it when that example would reveal the current challenge answer. The generation smoke test filters it outside the explicitly generic interests category.

Do not place model weights, provider credentials, real conversations, names, audio or other student information in this tree.
