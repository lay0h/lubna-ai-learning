# DA-03 — Short Visual Learning Experience

Implement the short local preview using `visual-lesson.draft.json`, its 11 PNG assets, and the separate server-only keys. Follow the revised DA-01/DA-02 visual style and existing T03 integration. This is an overlay proposal, not a replacement of the existing content package.

## Four sections only
1. **Introduction**: one short LABNA message and button.
2. **اكتشف**: three teaching comparisons (privacy, agency, ethics), two images each, one brief caption per card and a short LABNA line. Put comparisons in one compact section; no required question after each pair.
3. **نجرب مع بعض**: three picture-based choices (one per concept). Render within one shared activity container, not a series of separate pages. Provide brief server-controlled feedback after submission; allow retries and optional explanation. Close with the authored trusted-adult reminder, without a new page.
4. **التحدي**: exactly four new questions, two image-based and two short scenarios. Present one at a time inside one challenge section. No tutor, hints, feedback, or answer exposure during assessment. Record responses separately by concept. Results are provisional evidence only; no approved mastery or unlock credit.

## Design
Use included static images (no complex CSS/SVG device animations), the existing customized 3D LABNA avatar, Arabic RTL, large accessible buttons, muted blue/sage/off-white/warm gray with subtle lavender. Use the exact short Arabic copy in JSON; do not add lectures or mandatory screens. Provide alt text via the authored captions; do not use image color or icons as answer cues. Existing images are crops of generated sheets and some are low-resolution preview art; keep their aspect ratio and use object-fit contain. Do not use the review preview or a contact sheet as a student asset. Never solicit real passwords, addresses, photos, voice recordings or personal information. All scenarios are fictional.

## Architecture
Preserve all 24 stories, 96 practice items, formative/mastery banks, 14 RAG records, misconception definitions, fallback and adaptive policy in existing DA-03. Keep IDs/version pinning for existing drafts. New overlay IDs are separate, not replacements. Optional enrichment/support may use original materials outside assessment subject to existing interest caps, approved policies and distinct items. Keep keys on server; map draft option IDs to opaque runtime option IDs. No key/correctness/feedback in assessment client or tutor payloads; server-authoritative scoring and idempotent checkpoint/resume. Do not infer a confirmed misconception from one response or claim four questions establish mastery; T02/T15 approval and T16 progression remain separate. No actual LLM claims; use authored feedback. Do not expand trust/verification or bias lessons here.

## Verify
Update DA-03 only; preserve DA-01, DA-02, DA-04. Integrate with actual student UI and local developer preview. Check 3 teaching pairs, 3 practice choices, 4 challenge items, resume/reset, correct RTL at phone/iPad/desktop, server key isolation, no tutor during assessment, membership/RLS and production preview exclusion. Verify the local browser experience and provide launch URL, screenshots of four sections, modified files, tests, unresolved decisions. Keep all work local; no publication, deploy, commit, push, merge or shared Supabase changes.
