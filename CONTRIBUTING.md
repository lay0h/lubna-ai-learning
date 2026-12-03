# Contributing to LUBNA

Agree with the team before claiming a track. Issues stay unassigned until the team chooses ownership. Use a branch such as feature/t07-training-results or docs/t18-api-contracts from current main. Keep the work in a small, testable vertical slice.

Open a PR against main, link the track issue, explain how to verify the change, and include any contract or privacy impact. Invite review when another perspective is useful. Contributors can merge their own PR once CI passes under the agreed team workflow. Resolve conflicts by updating your branch, checking shared contracts and migrations with affected tracks, and rerunning checks.

Run git diff --check locally and verify the files listed in Scaffold CI. The initial workflow needs no app dependencies or external service credentials. Discuss changes to shared contracts, data and privacy boundaries, database migrations, frameworks, and model providers before merging.
