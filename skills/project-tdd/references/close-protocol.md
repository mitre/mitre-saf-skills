# Close Protocol — detail behind SKILL.md's Card Close Protocol

SKILL.md holds Gates 21–22 and the close sequence. This file holds the
suggest-next-card rules, time tracking, the full verification checklist, and the
commit/push rule.

## Suggest Next Card (after every close) — MANDATORY

After closing a card, ALWAYS propose the next best card so the workflow never
stalls on "what now?". This is part of the close, not an optional extra.

**How to pick:**
1. Run `bd ready` (or `bd close <id> --suggest-next` to see newly unblocked work)
2. Prefer, in order:
   - The next card in the SAME phase of the SAME epic (momentum + warm context)
   - A card newly unblocked by the close (dependency chain advances)
   - The highest-priority unblocked card that fits the session's focus
3. Present it as a one-line recommendation with the why:
   `Next: <id> — <title> (<sp>, ~<est>) — <reason: same phase / newly unblocked / priority>`
   **Suggest-only — do NOT append the Gate 0 target line or any `— go?` prompt.**
   The target check belongs to the NEXT card's start, triggered by the user's
   own `/project-tdd` invocation; asking for authorization at close time is
   premature double-asking (2026-08-10).
4. If the session focus is ambiguous (e.g., two epics equally active), offer
   the top TWO with a recommendation — never a long menu.

**Check:** Did the close end with a concrete next-card recommendation? If not,
go run `bd ready` and make one.

## Time Tracking

```
Estimated ~12 min, actual ~4 min
```

This calibrates future estimates. Track the timestamp when you mark
`--status in_progress` (start) and when you run `bd close` (end). Over/under
patterns reveal which card shapes are miscalibrated.

## Commit at close — board sync every close, git push on the user's word

In multi-developer workflows the board syncs via `bd dolt push`/`pull`, which is
a separate explicit act — auto-commit is OFF for server mode to prevent
"database is read only" errors under concurrent load.

A closed card is a complete, tested, reviewed unit: commit it NOW as one
logical, labeled commit (conventional prefix, ≤72-char subject, files added
individually, `Authored by: Aaron Lippold<lippold@gmail.com>`, no AI
attribution). Do not batch closed cards for a later "commit word" — waiting is
the failure (2026-08-11: four closed cards piled up as 147 uncommitted files
because this step previously said the opposite; Aaron: the "on my word" gate is
for PUSH, not logically grouped and labeled commits). What stays on the user's
explicit word: `git push`, and any commit of partial / mid-card / unreviewed
work. `bd dolt commit` + `bd dolt push` run after EVERY card close so
collaborators see progress without drift. If repo target or content safety is
in doubt (new repo, public-release context), confirm before committing.

Incident detail: `gate-incidents.md#commit-at-close`.

## Suite economy and PASS-with-observations

The FULL suite runs ONCE per card, at close — that run is the no-regressions
evidence and feeds the review artifact. Mid-card verification uses the targeted
tests for the files being changed. A second full run is warranted only when
shared app code changed after the close run (reviewer-finding fixes to shared
code re-run; test-only or comment-only deltas re-run just the touched files).

A reviewer PASS whose findings are explicitly non-blocking (observations,
coverage notes, convention calls) closes the card on that verdict — the tree
stays as-reviewed. Route each observation forward to a NAMED card (the epic's
verification/sweep card, or a new card) in the same close, so nothing is lost.
Fix-before-close applies to real findings — false claims, broken guards,
missing coverage the reviewer scores as blocking — never to observations;
re-review rounds exist for FAIL verdicts and blocking fixes, not for polishing
a PASS.

## Verification Checklist (run before declaring done)

**Report findings in canonical shape** — every gate failure, AC gap, or review
observation is stated as `file:line — reason`, one per line. Prose paragraphs
bury findings; the canonical shape makes them scannable, countable, and
impossible to lose in narration.

- [ ] **EVERY AC checkbox verified with evidence before close (Gate 21) — NO EXCEPTIONS**
- [ ] `bd dolt pull` run at card start (Gate 0)
- [ ] Epic execution summary presented before starting (Gate 0)
- [ ] Every new function has a test that failed first
- [ ] Every branch point is exhaustive (Gate 1)
- [ ] Every declared parameter is used (Gate 2)
- [ ] Zero type-escape annotations in production code (Gate 3)
- [ ] Every assertion would fail if the code were broken (Gate 4)
- [ ] No copy-pasted patterns — shared helpers first (Gate 5)
- [ ] No bare rescue/catch — classify errors (Gate 6)
- [ ] Test files use current names after any rename (Gate 7)
- [ ] No fabricated defaults hiding missing data (Gate 8)
- [ ] Verification surface resolved and stated in card notes; Gate 18 evidence method matches it (`surface-modes.md`)
- [ ] Live visual verification for UI-surface changes — browser automation or manual, with screenshot evidence (Gate 9, surface: ui)
- [ ] Compiler check passes — zero errors in production code (Gate 10)
- [ ] All issues found during this card were fixed — nothing left behind (Gate 11)
- [ ] Design system variables used — no raw framework vars (Gate 12, surface: ui)
- [ ] Screenshot taken + READ for visual changes — both themes where the project has them (Gate 13, surface: ui)
- [ ] Every agent/reviewer recommendation was independently verified before implementing (Gate 14)
- [ ] All model callbacks traced for save/update calls — no callback-fights-endpoint conflicts (Gate 17)
- [ ] All enum values tested for fields that trigger callbacks — not just happy path (Gate 17)
- [ ] Live test proof pasted in card notes — method matches layer changed (Gate 18)
- [ ] API response changes: all downstream layers done — serializer, route, spec, schema, contract test, validation, live test (Gate 19)
- [ ] Zero new linter disables — every warning fixed at root cause (Gate 20)
- [ ] Independent AC verification passed — `/project-ac-verify <card-id>` returned PASS, gate resolved (Gate 22)
- [ ] All tests pass (run the project's full test suite)
- [ ] Linters clean — run ALL that apply to changed files (zero warnings)
- [ ] **Closed-card work committed at close** — one logical labeled commit per card, files added individually, user authorship line; `git push` ONLY on the user's explicit request; `bd dolt commit` + `bd dolt push` after EVERY close
