# LABNA T06 — Preserve teammate's lesson and add interest-based images

## Scope and integration
The five-stage original T06 experience shown in the reviewed screenshots is the approved pedagogical direction. Integrate it into the authenticated main student learning flow, using the existing LABNA shell, customized companion and Discovery visual language. Preserve its interactions, Arabic learning content, stage order and existing skill contract. Do not replace with the earlier proposed simplified lesson or reduce it to static cards. Inspect the actual teammate branch/worktree and current main integration before editing; use the repository's true paths, identifiers and contracts. Preserve the teammate's original work and avoid unrelated changes.

## Assets and personalization
- Import only `images/` and an allowlisted public manifest into the student asset pipeline; `masters/` and `qa/` are development material. `resolution/` may be used for QA or optional local display cache. Prefer existing Canvas logic.
- Map proposed interest keys and Arabic labels in manifest.json to the canonical onboarding interest IDs; do not introduce new interest IDs or alter profiles. Choose from authorized saved interests, or use the existing default if none. Keep the chosen assets pinned for the active lesson/session, including resume.
- Use the exploration image consistently for stages 1 and 2; use the distinct challenge image for stage 4. Preserve the original rocket assets as fallback if necessary. Do not expose the challenge label before guessing. Use the ungraded practice options draft if compatible; shuffle choices with stable IDs. No answers in alt text or visible filenames for the guessing activity; provide accessible equivalent without spoiling the answer.

## Five stages (keep original structure)
1. Through AI Eyes: original 128x128 image and real RGB values from the selected source region, non-graded prediction. A conventional RGB image stores three channel values per pixel; clarify that pixels are numeric input to vision models, not that AI cannot recognize shapes.
2. Discover Pixel: original image zoom 1/2/4/8x, real pixel grid/position/colour/RGB. Read canonical source pixel, not smoothed view. Preserve correct pointer/touch/keyboard coordinate transforms and RTL.
3. Colour Lab: retain 0–255 red/green/blue sliders, yellow/cyan/white targets, instant colour, check and hints; describe additive light rather than paint.
4. Resolution Challenge: derive 4/8/16/32 (64 optional) levels independently from the same canonical challenge image using area averaging or the existing verified downsampling implementation. Render with nearest-neighbour. Show n × n and n² correctly. Increase/decrease resolution and keep guessing/feedback. Do not upscale a low-resolution image and claim new details were recovered. The packaged BOX variants are reference fixtures, not a demand to change existing resampling algorithms.
5. Unlock Skill: preserve the original three-question pixel/RGB/resolution mastery-check and existing rewards behavior. Route hints/retries as assisted evidence. Server must remain authoritative for persistent rewards/progression. Do not invent a new unlock policy or change teacher-controlled progression.

## Evidence and safety
Reuse T03 evidence APIs/storage, stable objective/item/asset versions, selected answers, RGB challenge attempts, hint usage, and timestamps as appropriate. Log only educationally useful interactions (not each slider movement, mouse coordinate or raw image upload). Separate exploratory/practice evidence from independent assessment. Preserve server-side scoring, RLS, classroom isolation, and preview isolation. Do not include assessment keys in the public asset manifest or tutor context. Keep completion, mastery and teacher approval distinct; if integration is not yet authorized, show a local test flow without awarding real persistent rewards.

## Verification
Check all 16 assets render locally, actual RGB matches qa/rgb_samples.json, correct pixel coordinates at every zoom/touch/DPR, independent resolution dimensions and counts, different exploration/challenge images, fallback and pinned resume, original three color targets, RTL mobile/iPad/desktop and keyboard access, no broken navigation or reward duplicates. Verify no regression in Discovery or authenticated student access. Report files changed, evidence schema/API reuse, test results and blockers; provide the actual local preview URL. Do not publish, deploy, commit, push, merge the original branch, or modify shared Supabase without explicit approval.

The pack is educational artwork only, not the training/test dataset for T07 or T08.
