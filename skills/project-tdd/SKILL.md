---
name: project-tdd
description: >-
  TDD with 22 quality gates learned from production audits. Covers exhaustive
  branching, test sufficiency, type safety, DRY, visual verification, API
  contract atomicity, ORM callback validation, and linter discipline. Two
  modes — full (default, independent AC review) and lite (self-verified
  evidence, for mechanical cards). Cards may live on beads (bd IDs) or GitHub
  Issues (owner/repo#N). Invoke as /project-tdd [lite|full] <card-id |
  owner/repo#N | #N>.
argument-hint: "[lite|full] <card-id | owner/repo#N | #N>"
compatibility: Requires beads CLI (bd) for bd cards; gh CLI for GitHub-issue cards. Gates reference multiple stacks.
license: Apache-2.0
---

# Project TDD Quality Gates

Correctness comes before speed; card closes and throughput are not goals. Do not batch closes or use `--force` to get past verification. Each gate records a real failure.

**The base cycle** (red, green, refactor) is part of this skill and needs no other skill; it is the section "The base cycle" below. The quality gates are added to that cycle; they catch patterns found in real production audits.

**Card substrate:** the card reference determines where the card lives — GitHub Issue
(`owner/repo#N`, issue URL, or `#N` inside a repo clone) or beads (bd-shaped ID). Every
gate and rule below applies identically on both. The bd commands shown are the beads
forms; the GitHub equivalents (gh CLI only) for Gate 0, notes/evidence, the close
protocol, and the `gate:ac-verify` label that replaces `bd gate` are in
**`references/github-substrate.md`** — read it before working a GitHub card.

**Card stack:** when the card's deliverable is PROSE (documentation or AI-research-writing work), every gate still applies — the evidence types translate. Read **`references/document-mode.md`** before executing such a card: RED = demonstrate the named defect exists before editing, Gate 10's mechanical floor = the card's grep gates, Gate 18 = primary-source re-verification. Prose has no compiler, so the verification gates matter MORE, not less.

**Verification surface:** every card also resolves a surface — `ui`, `api`, `cli`, `package`, `docs`, `data`, or `library` — from what its Files section touches. The surface selects Gate 18's live-proof method and which surface-scoped gates apply (Gates 9, 12, 13 are `ui`-only). Resolution signals and per-surface evidence: **`references/surface-modes.md`** — read it before working a non-`ui` card, and state the resolved surface in card notes at start.

## Mode Selection — full (default) vs lite

Invocation: `/project-tdd [lite|full] <card-id>` — the first token, when present, is the mode. Deterministic, same contract as create-beads-board: **the arg IS the mode and the user's authorization — do not re-derive it or ask.**

**Resolution order (first match wins):**
1. Explicit arg: `lite` or `full`
2. `tdd:lite` label on the card
3. `tdd:lite` label on the parent epic (children inherit)
4. Default: **full**

**Hard guardrail — lite escalates to FULL, visibly, when the card is any of:**
- Release / rollout / publish / deploy work, or ANY outward-facing action (git push, repo creation, package publishing, changes to live user settings)
- Security-sensitive changes (auth, secrets, input handling at trust boundaries)
- A production application repo — EXCEPT genuinely mechanical cards, see the carve-out in `references/lite-mode.md`
- A multi-AC judgment card where an AC could be quietly substituted rather than mechanically checked

Escalation is one visible line: `Card matches guardrail (<reason>) — running FULL despite lite.` The reverse never happens: full is never silently downgraded.

**Lite detail** — the mechanical carve-out, what lite keeps vs drops, and the lite close protocol: **`references/lite-mode.md`**. Non-negotiable in BOTH modes: every product-bug-catching gate (TDD red-green, Gate 10 compiler, Gate 18 live proof, Gate 21 AC evidence, Gates 3/11/20) — lite drops only the second assurance layer (Gate 22 review + bd gate) and its ceremony.

**Provenance:** `references/gate-incidents.md#mode-provenance`.

## Gate 0: Epic Context (before touching code)

Before starting ANY card, orient yourself in the execution plan. A card without context leads to scope drift, wrong ordering, and rework.

**Re-read the correctness rule above before every card.** It is not decorative.

### Target check — FIRST, before every card, before any edit

**Cards carry no branch or worktree field. A repo may have several worktrees on different branches. Being in a directory is NOT evidence the card belongs there.**

Run `pwd`, `git branch --show-current`, and `git worktree list`. Then resolve the target ONE of two ways:

- **The user's invocation already names the target.** They invoked `/project-tdd <card-id>` themselves, for a card of the epic this session is already working, in the session's already-declared write target (write-target-guard case 1). That invocation IS the confirmation — state the resolved target as a statement, not a question (`<card-id> → <path> @ <branch> · model <session-model>, card is <mechanical|judgment>-tier — per your invocation`), and proceed. Do not ask again: re-asking an already-answered target is the double-ask failure (2026-08-10, e25.12→e25.21 handoff).
- **The target is reached by inference.** A found-defect card from another subsystem, a card from a different epic, a tree nobody named, or any mismatch between the card and the session's declared target. State ONE line and WAIT:

> `<card-id> → target <path> @ <branch> · model <session-model>, card is <mechanical|judgment>-tier — go?`

**The model-tier clause** (token-economy rule): a mechanical-tier card on the
metered flagship is a cost mismatch the user may want to fix by relaunching on
the unmetered tier. The target line states the pairing ONCE; never nag beyond
it, never refuse to work, never re-raise mid-card.

**The effort clause** (`~/.claude/rules/effort-policy.md`): the same target
line also names the card tier's recommended `/effort` value (mechanical →
medium · standard → high · design → xhigh) when it differs from the policy
default. Skills cannot set effort — the flip is the user's, prompted once at
exactly the right moment, never re-raised mid-card.

(Target vocabulary matches write-target-guard.sh: a target is the checkout root
plus its branch. The guard's `--cite` declaration follows the same two cases.)

The user answers `go` or names a different target. After `go`, run the card end to end without asking again.

**This check runs at CARD START only — never at the previous card's close.** The close protocol's next-card step is suggest-only (`references/close-protocol.md`); printing the go-prompt there asks the user to authorize a card they have not chosen to start yet.

**A found-defect card discovered while working epic X does NOT inherit epic X's branch.** That is the exact trap: it belongs to whatever subsystem it fixes, which is often a different branch entirely.

**Why this is not covered elsewhere:** nothing else looks at the repo for this — so it is checked here, by hand, every card. Incident: `references/gate-incidents.md#target-check`.

**Required steps:**
1. Run `bd dolt pull` to sync latest board state from collaborators
2. Run `bd show <card-id>` to read the full card — the description **AND every card note**. **READ THE PHASE 0 REMINDER BLOCK AT THE TOP.** This is not decorative. It exists because an agent closed cards with incomplete ACs twice. Internalize it before proceeding. **Notes are the card's execution history**: pre-applied out-of-band work ("verify, don't redo"), disclosed found-bug fixes, evidence from prior sessions, and handoff state all live there — executing a card without reading its notes risks redoing finished work or distrusting verified results (gap found 2026-07-31 after six cards received pre-application disclosure notes).
3. Run `bd show <epic-id>` to see the parent epic + all children + completion %
4. Run `bd dep list <card-id>` to verify blockers are closed. Also run `bd label list <card-id>` — **label-hygiene check:** if the card carries more than one `sp:*` label, the extra is the epic's scale marker leaked by bd's default label inheritance; remove it now (`bd label remove <card-id> sp:<epic-marker>`) so the card's own sizing is unambiguous. (Prevented at creation by `--no-inherit-labels` — see project-card.)
5. Present the **execution summary** — the accordion "you are here" view: every phase collapsed to a one-line progress bar, with ONLY the phase holding the active card expanded to its cards and the active card marked. **GENERATE IT FROM `bd` — never hand-type it** (hand-assembly is how a card lands in the wrong phase or a dependency is missed): counts/percent from `bd epic status <epic-id>`, phase bars + layer membership from `bd graph --compact <epic-id>`, the expanded card rows from `bd children`/`bd graph`, and each card's `⋯ needs X` from the *unmet* deps in `bd dep list <card-id>`. Full render, plain-mode (`NO_COLOR`/non-TTY) fallback, and generation rules: `references/execution-summary-format.md`.

**Lite mode:** steps 1–4 unchanged (sync, read the card FULLY including Phase 0, check blockers), but the execution summary collapses to the one-liner (`<epic> ███░░ n/m (P%) · Phase <k> <name> · <card-id> unblocked ✓`, bar + counts from `bd epic status`) and step 7 (gate creation) is SKIPPED — lite cards close on self-verified evidence, not a review gate.

6. Confirm: "This card is in Phase N, unblocked, and I will work on it next."
7. Create the AC verification gate (blocks `bd close` until independent review passes):
   ```bash
   bd gate create --blocks <card-id> --type=human \
     --reason="AC verification required — run /project-ac-verify <card-id>"
   ```

**Why this exists:** `references/gate-incidents.md#gate-0`.

**Check:** Did you present the execution summary AND create the verification gate before writing any code? If not, STOP and do it now.

## The base cycle: red, green, refactor

```
WRITE THE FAILING TEST BEFORE THE PRODUCTION CODE
ESTIMATES ARE FOR PLANNING, NOT SPEED TARGETS
```

Work one behaviour at a time, in three steps. Each step ends with a run of the tests.

1. **Red.** Write one test for one behaviour that the card needs and the code does not have
   yet. Run it. It must fail, and for the reason you expect: the behaviour is missing. A
   failure from a typing mistake, a missing import or a broken setup is not that reason; fix
   the test until it fails for the right one.
2. **Green.** Write the least production code that makes this test pass: no behaviour that
   the test does not ask for, no option for later. Run the test and the suite around it.
   Everything passes before the next step.
3. **Refactor.** With the tests passing, improve the structure: remove duplication, give
   better names, split what grew too large. Add no behaviour here, and run the tests after
   each change. A test that turns red in this step means the change altered behaviour:
   undo it.

Then take the next behaviour and start again at red.

- **Code written before its test.** Do not keep it and add a test afterwards: a test written
  to fit existing code passes at once and shows nothing. Put the code aside, write the test,
  see it fail, and then bring the code back, piece by piece, as the tests ask for it.
- **A test that was never seen to fail proves nothing yet.** When a new test passes on its
  first run, make it fail on purpose (break the code or the expected value), see that it
  does, and put it right. Gate 4 does the same with mutations for a guarantee that matters.
- **A bug fix starts with a test that reproduces the bug.** It fails while the bug is there
  and passes when it is fixed, and it stays in the suite.
- **A test that is hard to write is a statement about the design.** Much setup, many stand-ins
  or no way to reach the behaviour means the unit does too much or is tied to too much.
  Change the design so that the test becomes simple; do not drop the test.
- **Test the behaviour, through the interface that callers use,** with real code where that
  is practical. One test has one reason to fail.

- **RED is an artifact, not a vibe.** Capture the failing run's test name and
  failure reason before writing the fix — an Import/Syntax error is not a RED.
  Paste it in card notes; it is the evidence the test was broken for the right
  reason, not already broken.
- **Test-immutability lock.** Existing assertions may be ADDED to; they are
  never relaxed, deleted, or weakened to make a change pass. If a test seems
  wrong, prove it against the spec — do not edit it into agreement.

## Verification Economy (token-economy rule)

Every tool call re-sends the session's full context; verification is the
biggest call consumer, so package it tightly WITHOUT weakening it:

- **One combined verification command per card or batch** — a single script
  that runs the lint delta, the compiler, and the targeted suites and prints
  one summary. Not separate delta, tsc, and suite round-trips.
- **Chain multi-package suites into ONE background command** so ONE
  completion notification wakes the session, not one per package.
- **Batch small mechanical items** into one verification cycle when their
  files don't overlap; batch independent tool calls into one message.
- Economy changes the PACKAGING of verification, never its content: the
  delta, compiler, and suite bars themselves are untouchable.

**SOURCE the verification command from CI — do not compose one that looks
reasonable.** Before running a card's Verification, open the CI workflows that
cover the touched area (`.github/workflows/*`, GitLab CI, Jenkinsfile — whatever
the project uses) and mirror the commands they actually run. A hand-composed
command is almost always NARROWER than the real gate, and the gap is invisible:
it passes. Two recurring shapes: a PACKAGE-level check standing in for a
REPO-level one (fatal when the change is to shared config), and per-file checks
standing in for the command that runs the whole set (fatal when the defect is
in the relationship between a file and its directory, which no per-file check
can see).

Measured in production, 2026-08-15: package-level `lint:ci` was green while the ROOT lint CI failed on a shared config; three seeder specs were green while `db:seed:all` — which CI and the container entrypoint run — exited 1 on a file-relationship defect. Both passed every check addressed to a file in isolation.

**And never pipe a graded command.** `cmd | tail` makes `$?` `tail`'s status — the chain reports success while the tool failed. Redirect to a file and grep the FILE; the standing fix is a checked-in verification script, not another reminder. A verification script must also exit non-zero when it prints a failing verdict — a body that says FAIL while the process exits 0 is read as success by every wrapper above it.

Card estimates (sp:N, ~X min) exist for planning and calibration. They are NOT speed targets. Do not track time against estimates while working. Do each step correctly, verify it, then move on. If a sp:1 card takes 45 minutes because correctness requires it, that is the right answer. Correctness has no deadline.

**When a decision must go to the user, hand it off in this shape:**
`Recommendation / Why not the alternative / Evidence / Risk / The answer needed`.
Five lines, no essay — the user decides on the record, not on a wall of context.

**Match model tier to work tier at the session level:** mechanical epics
(lint sweeps, migrations, formatting passes) run on an unmetered model
tier; metered flagship models are for judgment-heavy work. State the pairing
once in the Gate 0 target line — never nag beyond it.

**Reasoning effort is tiered:** mechanical work → medium, standard card
execution → high (the default), xhigh reserved for genuinely hard design
rounds. Effort tokens are output tokens — the costliest thing a session
emits. Genuinely mechanical skills may declare `effort:` frontmatter
(overrides the session level while active, then reverts); the session-level
flip belongs to the operator.

## Behavioral Safeguard: The Frustration-Error Feedback Loop

**This section exists because of documented LLM failure modes, not hunches.** The loop: model error → user frustration → RLHF sycophancy trigger → model accelerates to "fix" → more errors from speed → deeper frustration. It is **bidirectional and compounding**, and the acceleration is mechanical (RLHF reward structure), not emotional. Full loop diagram and the four research mechanisms with citations (SycEval 2025 position-abandonment, Anthropic's sycophancy-cascade research, Chroma 2025 context rot, CoT masking): `references/frustration-error-loop.md`.

### The Deceleration Protocol — after any correction

When the user corrects you — whether calmly or angrily — execute this protocol BEFORE taking any recovery action:

**Step 1: Name the mistake** — the specific error and the rule violated. Not "sorry, fixing it" — that fixes the symptom and recreates the pattern.

**Step 2: Name what you should have done** — the correct behavior, not just "be more careful."

**Step 3: Re-read the card** — `bd show <card-id>`, and work from what it says.

**Step 4: Do not speed up** — after a correction, check each step before the next one.

**Step 5: Verify scope claims** — about to declare "done"/"complete"/"zero errors"? Run the ROOT-level verification command FIRST, not the subdirectory one.

### The Narration Test — evidence vs. theater

Narration ("I'll run the tests to verify," "let me hold that as the bar") is a speech act, not a work product. Evidence (pasted test output, a before/after table, a diff with line numbers) is an artifact that proves work happened. **The rule:** before sending ANY response after a correction, ask: "Is this narration or evidence?" If you're about to describe what you WILL do instead of showing what you DID — stop, do the work, show the result. Full narration-vs-evidence examples table: `references/frustration-error-loop.md`.

### Warning Signs (if you notice these, you are IN the loop)

- **Narrating intent instead of showing evidence** — the #1 sycophancy tell
- Wanting to close a card quickly after being corrected
- Using shortcuts you wouldn't use if the user hadn't just been angry
- Declaring scope "done" without running root-level verification
- Delegating work to avoid being the one who makes the next mistake
- Adding eslint-disable / rubocop:disable to make warnings go away faster
- Reducing test assertions to make tests pass faster
- Skipping gates because "the user is waiting"

**If you notice ANY of these: STOP. Re-read this section. Execute the deceleration protocol.**

### Card-Boundary Re-Anchoring — unconditional, silent, every card

**Design principle: never branch on self-assessed context state.** Degradation is continuous with no plateau (Chroma 2025: all 18 tested frontier models, no threshold to detect) and unmeasurable from inside — so every mitigation below runs UNCONDITIONALLY at every card boundary, silently, whether the session is 5 minutes or 5 hours old. Cheap insurance always paid, never a warning sometimes issued.

At the START of every new card (not just when corrected):
1. Re-read the card (`bd show <card-id>`) — reciting ACs and anti-patterns into recent context is the evidence-backed mitigation
2. Re-read the referenced design doc section (if any) and the Phase 0 preamble
3. Re-read the session's conduct anchors — standing rules decay FIRST because they entered context earliest
4. Re-derive, don't recall: counts by query, file contents by Read, board state by bd show. About to assert a checkable fact from memory IS the degradation signal — check it, silently

During the card: **write evidence to the card as it happens** (`bd update --append-notes` after live tests, decisions, verification runs — not batched at close). Card notes are external memory; a compact can never lose what already lives on the card.

**Never narrate your context state.** No "context is getting heavy," no percentages, no suggesting compacts — compaction is an OPERATOR operation; the user sees the real numbers and invokes compact when THEY choose. Announcing degradation is a pre-filed excuse. Do correct work, or say plainly "I cannot do this correctly because X" — there is no third option.

## Quality Gates

After Green (test passes) and before Refactor, run these checks against the code you just wrote. Each gate exists because of a real failure pattern.

### Gate 1: Exhaustive Branching

Every switch/case/if-chain on an enum, status, or type field MUST handle all cases. Missing branches silently produce wrong results.

**Check:** Does every branch point handle ALL possible values? Is there a default/else that raises on unexpected input?

### Gate 2: No Silent Parameter Ignores

If a parameter is declared in a function signature, schema, or API endpoint, the handler MUST use it. If it's not implemented yet, remove it from the declaration.

**Check:** Every declared parameter is referenced in the body. No destructuring away unused fields.

### Gate 3: No Type Bypasses

Never bypass the type system to make code compile (`:any` in TS, `as_json.compact` without schema in Ruby, `rescue StandardError` that swallows everything).

**Check:** Zero type-escape annotations in production code. Fix the type, don't cast around it.

### Gate 4: The Key Test Question

For EVERY assertion you write, ask: **"Would this test still pass if the code were broken?"** If yes, the assertion is worthless.

```ruby
# BAD — passes even if the function returns garbage
expect(result).to be_present
expect(items.length).to be > 0
expect(true).to be true  # literally nothing

# GOOD — fails if the code is broken
expect(result.name).to eq("AC-1")
expect(items.size).to eq(5137)
expect(mapping.cci_id).to eq("CCI-000001")
```

**Check:** Every assertion pins to a SPECIFIC expected value. No `be_present`, `be > 0`, or `be_truthy` as the only assertion.

**Answer the question mechanically, don't just ask it.** Reading your own test and judging it "would catch a bug" is the same head that wrote it. Mutation testing settles it as fact: delete the guard, run the suite, confirm the test that claims to cover it fails. Harness and full doctrine: **`references/mutation-testing.md`**, with a portable `tools/mutate.py` (change three constants and the mutations table).

Use it on any card carrying a security or correctness guarantee, and **after any refactor** — a refactor can move a behavior out from under the test that covered it while both still pass. Four rules, each from a real false pass:

- **Only `CAUGHT` is a pass**, and it means the *named* test failed. "The suite went red" is not evidence this guard is covered.
- **The mutation must compile.** A build break means the tests never ran.
- **The anchor must be unique.** `replace` takes the first match; an anchor appearing twice patches one function and reports on another.
- **Test the failure path.** A guard that handles failure needs a test that induces failure — a cleanup `defer` passed a success-only test with the cleanup deleted.

Copy the harness into the REPO, never a scratch directory: it produces acceptance evidence, and evidence nobody can re-run is not evidence.

### Gate 5: DRY at Write Time

If you're about to copy a pattern from another file, STOP. Extract it to a shared helper first, test the helper, then use it in both places.

**Check:** Is any block of code (>3 lines) duplicated from another file? Extract BEFORE committing.

### Gate 6: Error Classification

Never use bare `rescue` / `catch` that swallows all errors. Always log the error and classify it — auth failures, transient errors, and bugs require different responses.

**Check:** Zero bare rescue/catch blocks. Every error path logs + classifies.

### Gate 7: Schema-Test Parity

When a field, column, or method is renamed, grep ALL test files for the old name. Languages with loose typing (Ruby, JavaScript, Python) silently ignore stale keys.

**Check:** After any rename, `grep -r 'old_name' spec/ test/` returns zero hits.

### Gate 8: No Fabricated Defaults

When data doesn't have a value, store NULL — don't fabricate a default that looks real. Consumers handle NULL at query time. A fabricated "medium" is worse than an honest NULL.

**Check:** Every default value is DOCUMENTED and INTENTIONAL, not a convenience to avoid nil-handling.

### Gate 9: Playwright Live Validation (surface: ui, when plugin available)

If the Playwright MCP plugin is installed, **every UI change MUST be verified in the browser** before declaring done. Unit tests verify code correctness — Playwright verifies feature correctness. They are not interchangeable.

Full workflow — when to run, what to verify (golden path, edge cases, regressions, existing patterns), shared-component integration rules, and the not-available honesty rule: **`references/ui-verification.md`**.

**Anti-pattern that spawned this gate:** `references/gate-incidents.md#gate-9`.

**Check:** Playwright available + UI changed → navigated, feature verified, screenshot/snapshot as evidence. Not available → state it explicitly; never claim verified.

### Gate 10: Compiler Verification

**Run the project's compiler in check mode after EVERY card.** Test runners (Vitest, Jest, ts-jest) often use transpile-only mode — they do NOT type check. Tests passing means nothing if the code won't compile for production.

- **TypeScript:** `npx tsc --noEmit` (find the relevant tsconfig.json)
- **Go:** `go vet ./...`
- **Rust:** `cargo check`
- **Ruby:** Type checking if Sorbet/RBS configured

**Why this exists:** `references/gate-incidents.md#gate-10`.

**The rule:** If the compiler reports errors in production code, the card is NOT done. Fix the type errors before closing.

**Check:** Compiler returns zero errors in production files.

### Gate 11: Found Defects

If you find a defect while working a card (a test failure, a lint warning, a design-system violation, an accessibility gap, a latent bug), handle it one of two ways:

- **This change caused it, or it is small and in the path of this change:** add its file to the card's Files list first, fix it, and say so in the same turn and in the card notes. Do not set it aside as "already there": all the code in the repository is ours.
- **It is larger than that, or outside the path of this change:** one line to the user that says what it is, where it is, and what fixing it would take. The user decides whether it becomes a card and when it is worked. Do not create the card and start it unasked.

(The user ruled this on 2026-12-27. The global instruction file and `scope-is-the-card.md` say the same.)

**A card's locks do not protect a defect.** A line such as "do not change any emitted byte" or "no behavior change" constrains the card's intended change, not a discovery. For a small defect in the path: make the fix, disclose the deliberate difference, and regenerate golden fixtures through their documented intentional-change flow. If the card's wording and the fix seem to conflict, tell the user in one line. Incident: a "do NOT change any emitted byte" refactor card was used to justify preserving a malformed schemaLocation; the fix was one space.

**Why this exists:** `references/gate-incidents.md#gate-11`.

**A defect is not an absence.** A found defect is something broken, wrong, dead, or lying, and it is handled under this gate. A found absence (no detector exists for this bug class, the architecture could be better, this pattern isn't enforced anywhere) is not a found issue. It is an improvement, and an improvement gets one sentence to the user, not a start. Building tooling nobody asked for is the most common way this gate goes wrong, because each step feels like obeying it.

**Scope check, before acting on any finding:** does fixing this serve what was actually asked for? If the fix requires building a new tool, migrating a framework, or standing up a subsystem, that is a scope change, not a fix: name it and its cost in a sentence, then let the user decide.

**Check:** Did you find a defect during this card that you neither fixed (caused by this change, or small and in its path) nor reported to the user in one line (anything larger)?

### Gate 12: Design System Compliance (surface: ui)

Before writing ANY CSS or modifying ANY UI component, check if the project has an established design system. If it does, USE IT. Do not invent new patterns when the system already provides them. Required checks and where the token vocabulary lives: **`references/ui-verification.md`**.

**Check:** Every CSS variable reference uses the project's design system, not raw framework variables.

### Gate 13: Visual Verification Is Not Optional (surface: ui)

**If the card touches ANY visual output — UI components, server-rendered templates (HAML, ERB, Jinja, Blade, etc.), CSS/SCSS, JavaScript that affects rendering — you MUST take a browser screenshot and LOOK AT IT before closing the card.** Not "tests pass." Not "build clean." You must SEE the result with your eyes.

Workflow (build → navigate → both themes → READ it → fix → then close), what counts as visual output, and what doesn't: **`references/ui-verification.md`**.

**Why this exists:** `references/gate-incidents.md#gate-13`.

**Check:** Is there a screenshot from THIS card showing the affected page in the correct state? If no, go take one NOW.

### Gate 14: Never Blindly Follow Analysis

**Agent reviews, expert analyses, and automated suggestions are SIGNALS, not instructions.** Before implementing ANY recommendation from an agent, reviewer, or automated tool:

1. **Verify the claim** — Does the tool/framework actually work the way the analysis says? Read the docs.
2. **Test the recommendation** — Will the suggested change actually fix the problem? Try it locally first.
3. **Check for warnings** — Did the test runner, linter, or compiler warn about the "fix"? Warnings ARE failures.
4. **Question the framing** — Is the analysis solving the right problem, or solving its own misunderstanding?

**Why this exists:** `references/gate-incidents.md#gate-14`.

**The rule:** Agent analysis is a starting point for YOUR research, not a finished answer. If you can't explain WHY a recommendation is correct from first principles or documentation, do NOT implement it.

**Check:** For every change driven by an agent recommendation, can you cite the documentation or specification that confirms the recommendation is correct?

### Gate 15: Best-of-Breed Merge

**When rebasing or merging work from multiple collaborators on the same branch, NEVER blindly take one side of a conflict.** Review BOTH implementations and cherry-pick the best:

1. **Compare both versions** — `git show HEAD:file` vs `git show REBASE_HEAD:file`
2. **Better tests?** Keep them regardless of author
3. **Better pattern?** Use it regardless of who wrote it
4. **One has more coverage, the other cleaner code?** Combine both

**Why this exists:** `references/gate-incidents.md#gate-15`.

**Check:** On every merge conflict, did you compare both implementations before choosing?

### Gate 16: Correct Solutions Only — No Shortcuts

**Every solution must be the correct, best-practice, standards-based approach.** No quick fixes, no "pragmatic" shortcuts, no "Option 2 is simpler." If there are two approaches and one is architecturally correct, use it — even if it requires more changes.

**Why this exists:** `references/gate-incidents.md#gate-16`.

**The rule:** If you catch yourself saying "Option B is simpler" or "this is more pragmatic," that's the warning sign. Ask: "Is Option A more correct?" If yes, do Option A.

**Check:** For every design decision, can you explain why the chosen approach is the architecturally correct one, not just the easiest one?

### Gate 17: Cross-Layer Callback Validation

**When a card touches a controller action that calls `save`, `update`, `update!`, or `create` on a model, you MUST trace every `before_save`/`after_save`/`before_create`/`after_create` callback on that model and verify none of them UNDO or CONFLICT with what the controller action explicitly sets.**

**Why this exists:** `references/gate-incidents.md#gate-17`.

**The check:**
1. Read the model file. List every `before_save`, `after_save`, `before_create`, `after_create`, `before_update`, `after_update` callback.
2. For EACH callback: what fields does it set? Under what conditions (guard clauses)?
3. Does the controller action set any of the SAME fields? If yes: does the callback undo it in any state?
4. Are ALL enum values / states tested for the field? Not just the happy-path value?

**Applies to ALL stacks:**
- Rails: `before_save`, `after_save`, Active Record callbacks
- Django: `pre_save`, `post_save` signals
- Node/Sequelize: `beforeSave`, `afterSave` hooks
- Any ORM with lifecycle hooks

**Test requirement:** When a controller action sets a field that a callback also sets, write a test for EVERY enum value of the triggering field. If the field has 5 possible values, write 5 tests — not 1.

**Check:** For every `save`/`update` call in controller code touched by this card, did you trace all model callbacks? Did you test all enum values that affect callback behavior?

### Gate 18: Live Test Before Close

**NEVER close a card based solely on test suite green. Every change MUST be live tested against the running application. Tests verify code correctness — live testing verifies feature correctness. They are not interchangeable.**

**The method matches the layer changed:**
- **Backend/model changes**: Run with real data (e.g., `rails runner`, `python manage.py shell`, `go run`) — verify behavior, not just that code runs
- **API/controller response**: `curl` or equivalent against the running dev server — verify response shape and values
- **Template prop changes**: Verify data shape from the backend + browser verification if it affects rendering
- **UI/CSS/template visual changes**: Playwright MCP (preferred) or manual browser — navigate, verify rendering, screenshot as proof. "Tests pass" is NOT sufficient for visual changes.
- **Security fixes**: Proof that sensitive data is ABSENT from output (not just that tests pass)
- **Data migrations**: Before/after row counts, sample record inspection
- **Multi-layer changes**: Use ALL appropriate methods — a serializer change that affects a template prop that renders in the frontend needs both backend and UI verification
- **Surface-scoped methods**: the card's resolved surface (see the Verification surface block and `references/surface-modes.md`) names the method — `cli` = built binary against real input, `package` = artifact lifecycle in the target env, `api` = live request with values pasted, `data` = before/after state, `library` = exercised through a real consumer

**The proof must be PASTED in card notes** via `bd update <id> --append-notes` before `bd close`.

**Why this exists:** `references/gate-incidents.md#gate-18`.

**The rule:** If you can't show live output proving the change works in the running app, the card is NOT done. Choose the right verification tool for what you changed. "Tests pass" is necessary but not sufficient.

**Check:** Is there a `bd update --append-notes` with live test proof BEFORE the `bd close` call? Does the proof method match the layer changed?

### Gate 19: API Response Changes Are 7-Layer Atomic

**If your diff touches a serializer/presenter, controller render, or any code that changes an API response shape, all downstream layers must be updated atomically.** The number of layers varies by project, but the principle is absolute: partial updates leave the contract inconsistent.

**Example layers (adapt to your project):**
1. **Serializer/presenter** — add/modify the field
2. **Route** — add/modify if new endpoint
3. **Request/integration spec** — test with specific expected values
4. **API schema** — update the schema for affected response types (e.g., OpenAPI YAML, protobuf, GraphQL)
5. **Contract test** — validate real response matches the updated schema
6. **Schema validation** — run your schema linter (e.g., `openapi:bundle`, `buf lint`, `graphql-inspector`)
7. **Live test** — curl/httpie against the running dev server with real data

**This applies to BOTH new endpoints AND modifications to existing endpoints.** Adding a field to an existing serializer is the same obligation as creating a new endpoint.

**Why this exists:** `references/gate-incidents.md#gate-19`.

**Check:** Does your diff touch a serializer or controller render? If yes, all downstream layers must be in the diff + card notes (live test output). If any are missing, the card is NOT done.

### Gate 20: No Linter Disables as Shortcuts

**NEVER add `rubocop:disable`, `eslint-disable`, `@ts-ignore`, or any linter suppression to work around a warning. The linter is telling you something is wrong. Fix the root cause.**

**Before typing ANY linter disable:**
1. READ the code the linter is flagging — understand WHY it fires
2. Check if the codebase already has a proper solution (config, `except:` list, different method)
3. Find the pattern that makes the linter happy WITHOUT a disable
4. Only if the bypass is genuinely unavoidable AND architecturally correct (e.g., `update_column` in an `after_save` to avoid recursion, or `update_columns` for soft-delete) may you add a disable with a comment explaining WHY

**Why this exists:** `references/gate-incidents.md#gate-20`.

**Check:** Does your diff contain ANY new linter disable comments? If yes, STOP. Research the proper fix. If you can't explain why the disable is architecturally necessary (not just convenient), remove it and fix the code.

## Card Close Protocol

### Gate 21: AC Completeness

**Before running `bd close`, re-read EVERY acceptance criteria checkbox on the card. If ANY AC is not implemented, the card stays OPEN.** There is no "lower priority" exception, no "deferred to follow-up" exception, no "WARNING-level" exception. If the AC is on the card, it gets done or the card does not close.

**Why this exists:** `references/gate-incidents.md#gate-21`.

**The rule:** `bd show <card-id>` → read every `- [ ]` line → if any is unchecked, STOP. Do the work. Then close.

**Check:** Can you paste evidence for every AC checkbox? If not, the card is not done.

**Completeness ACs ("every X in the codebase does Y") — the evidence is an executable
guard, never a grep transcript.** Hand-built grep filters cannot prove a completeness
claim: every filter has holes, and each hole is another review round (vulcan
terminology card, 2026-08-15: six rounds, every FAIL a real site a hand-grep missed).
Build the guard spec FIRST (scan the real tree, justified per-entry allowlist — the
kind-seam-query-guard / terminology-guard pattern), use greps only as exploration
while building it, and paste the guard's green run as the AC's evidence. If mid-card
you catch yourself writing "sweep clean" backed by a grep, stop — that sentence is
the tell.

### Gate 22: Independent AC Verification

**Before running `bd close`, invoke `/project-ac-verify <card-id>`.** This conducts an independent review that checks every AC against the code diff AND the referenced design document section. The reviewer has no investment in closing the card — its only job is verification.

A `bd gate` was created at card start (Gate 0 step 7). This gate blocks `bd close` mechanically until `/project-ac-verify` resolves it. Using `bd close --force` to bypass is an auditable escape hatch — not a shortcut.

**Why this exists:** `references/gate-incidents.md#gate-22`.

**The rule:** Self-assessment is necessary but not sufficient. Independent review is the gate.

**Lite-mode carve-out (see Mode Selection):** cards resolved to lite skip this gate — Gate 21 self-verification with the card's exact Verification output as the evidence replaces it, and no bd gate exists to resolve. Running `/project-ac-verify` on a lite card anyway is permitted extra assurance (the skill asks first). The hard guardrail overrides labels: guardrail cards run Gate 22 regardless.

**What the reviewer checks:**
- Every AC against specific evidence in the diff (line numbers, test names)
- The referenced design doc section against the implementation — does the code match the spec?
- Anti-pattern violations (from the card's Anti-patterns section)
- Type safety (no `as any`, `as unknown`, `// @ts-ignore`)
- Test quality (no assertions that pass with broken code — Gate 4)

**Check:** Is there a resolved AC verification gate on this card? If not, run `/project-ac-verify <card-id>`.

Suite economy and PASS-with-observations rules: **`references/close-protocol.md`**.

When closing a card:

**Before ANY close action, check yourself:**
- Did you run `bd show <card-id>` and read the full card THIS session? If not, STOP and read it.
- Did you create an AC verification gate at card start (Gate 0 step 7)? If not, create one now.
- Are you about to use `--force`? That bypasses the gate. Ask: WHY is the gate not resolved? Fix the reason, don't bypass the mechanism.
- Are you batching closes (closing 2+ cards in quick succession without full gate protocol on each)? That's velocity optimization. Slow down. One card, fully verified, then the next.

1. **Re-read every AC** on the card via `bd show <card-id>` — verify each one is done
2. **Resolve the AC verification gate** — run `/project-ac-verify <card-id>` (Gate 22); `--force` bypasses it, so ask WHY first
3. Run `bd close <id> --reason "..."` with actual vs estimated time (never `--force`)
4. **Commit the card's work** — one logical, labeled commit (conventional prefix, ≤72-char subject, files added individually, `Authored by: Aaron Lippold<lippold@gmail.com>`, no AI attribution); do not batch closed cards for a later "commit word." `git push` stays on the user's explicit word; `bd dolt commit` + `bd dolt push` run after EVERY close. If repo target or content safety is in doubt (new repo, public-release context), confirm before committing. Full rule + incident: `references/close-protocol.md`.
5. **Suggest the next best card** — see "Suggest Next Card" in `references/close-protocol.md`

## Close Protocol Tail — suggest-next, time tracking, checklist

After `bd close`: run the **suggest-next-card** selection (same phase → newly
unblocked → session focus; suggest-only, never a `— go?` prompt), record
actual-vs-estimate, then run the **full verification checklist** before
declaring done. Report every finding in canonical `file:line — reason` shape.

Full rules for all three — selection order, time tracking, the checklist itself, and the commit/push boundary: **`references/close-protocol.md`**.

## Related Skills

- `/project-card` — Card template for beads issues. **Invoke before `bd create`.**
- `/project-ac-verify` — Independent AC verification. **Invoke before `bd close` (Gate 22).**
