---
name: project-card
description: Create and fix cards following the MANDATORY card template (Phase 0 preamble + 12 standard sections) — on beads (bd) or GitHub Issues/Projects (gh). Invoke EVERY time before creating a card (bd create / gh issue create) or when fixing non-compliant cards.
compatibility: Requires beads CLI (bd) for bd cards; gh CLI for GitHub-issue cards.
license: Apache-2.0
---

# Project Card Creation & Repair

**INVOKE THIS SKILL before every card creation (`bd create` or `gh issue create` for tracked work) and when fixing non-compliant cards.** No exceptions.

## Card Substrate — beads or GitHub

Cards live on one of two substrates, detected from the card reference — never ask:
**GitHub** for `owner/repo#N`, GitHub issue URLs, or `#N`/bare numbers inside a repo
clone with a GitHub remote; **beads** for bd-shaped IDs (`1fb.50`). The template, all
12 sections, and every rule in this skill are substrate-independent. The bd commands
shown below are the beads forms; for the GitHub command mapping (gh CLI only — never
the GitHub MCP), repo bootstrap (labels, gate Action), and epic/sub-issue patterns,
read **`references/github-substrate.md`** before creating GitHub cards.

## Stack Adaptation — DO THIS FIRST, before writing any card

This skill's rules are stack-INDEPENDENT; its examples are not. Several sections below were written
against a Rails + HAML + Vue/Bootstrap app (`rails runner`, Blueprints, OpenAPI bundling,
`--vulcan-*` tokens). **Those are INSTANCES of a principle, never the principle itself.** Pasting
another project's tools into a card produces a card nobody can execute — and an agent that silently
drops the section instead of translating it, which is the failure this section exists to prevent
(observed 2026-07-26 on beads-board: the Rails-shaped live-test AC was dropped from five cards
rather than translated).

**Before writing a card, identify the project's stack from evidence, not memory** — read
`package.json` / `Gemfile` / `go.mod` / `pyproject.toml`, the project `CLAUDE.md`, and the test
config. Then instantiate every stack-specific row below for THAT stack.

| Concern | Read this to find the answer | Rails/HAML instance | Nuxt/TS instance |
|---|---|---|---|
| Unit/integration tests | test config, `scripts` | `bundle exec rspec` | `pnpm test` (vitest) |
| Compiler / type gate | `tsconfig*.json`, `sorbet/` | `bundle exec srb tc` (if any) | `pnpm typecheck` |
| Linter | lint config | `bundle exec rubocop` | `pnpm lint` (eslint) |
| Data-layer live test | how the app is booted | `rails runner` with real data | `node script.ts` / repl against real data |
| API live test | route definitions | `curl` + real PAT | `curl` against `pnpm dev`, or a Nitro route test |
| **Rendering live test** | component dir + **theme config** | **Playwright, every color mode the app has** | **Playwright, every color mode the app has** |
| Build tooling live test | `scripts/` | run the rake task for real | run the real command for real |
| Design tokens | theme config | `--vulcan-*`, BvConfig, PanelLayout | `app/app.config.ts`, theme tokens, `U*` components |
| Response-shape contract | API docs dir | Blueprint → OpenAPI → contract test | server route → shared type → consumer → contract test |

**Document / AI-research-writing projects** (practice-guide contributions, use-case catalogs,
research reports, STIG/SRG prose): read **`references/document-stack.md`** for the full
instantiation — named review findings are the failing tests, a fresh review panel is the
regression suite, primary-source re-verification is the live test, and the TARGET document's
format vocabulary is the design system. Prose has no compiler, so the independent-review gates
matter MORE there, not less.

**Playwright is not optional and is not stack-specific.** If the card changes anything a user can
SEE, the card carries a Playwright AC with a screenshot in **every color mode the app actually
supports**, and closing requires having READ them. This holds in every stack that renders a UI.

**Determine the app's color modes from its theme config BEFORE writing the AC — do not assume two.**
Read the theme source (`vuetify.ts`, `tailwind.config`, `app.config.ts`, a `:root` block, the UI
kit's theme provider) and write the AC to match what you find:

- **Two or more modes** (a toggle, `prefers-color-scheme`, or multiple named themes) → screenshots in
  EACH mode, read before close. This is the common case and the default assumption.
- **Single mode by design** (e.g. Vuetify configured `dark: true` with only a `dark` theme defined,
  and no toggle anywhere) → ONE screenshot, and the AC says so explicitly: *"App is single-theme by
  design (<file:line>) — one capture is complete evidence."*

State the finding IN THE CARD either way. A single capture is correct evidence when the app has one
mode, and a silent drop of the second capture is not — the difference between them is whether the
card says which case it is. Never quietly reinterpret a light+dark AC to fit what you found at close
time; if a card was written assuming two modes and the app has one, amend the AC and say why.

**If a section below has no meaningful analogue in this stack**, say so IN THE CARD with one line
(e.g. "No API response shape changes — the 7-layer rule does not apply") rather than deleting it
silently. A stated non-applicability is reviewable; a missing section is invisible.

## The Template (Phase 0 preamble + 12 standard sections)

Every card MUST have the Phase 0 preamble plus ALL 12 standard sections.

```
## Phase 0 — MANDATORY REMINDER (read before every card)
**CORRECTNESS IS THE ONLY PRIORITY.** Best practices, standards, DRY, maintainable code — always. No shortcuts, no hacks, no workarounds. Card-close velocity is NOT a metric. Speed is NOT a goal. **Estimates are for planning, NOT speed targets** — if a sp:1 card takes 45 minutes because correctness requires it, that is the right answer. Correctness has no deadline. **ALL work MUST follow TDD — failing test first, then implementation. No exceptions. Use /project-tdd skill.** If an AC requires research, DO THE RESEARCH. If an AC requires a specific format (XLSX, YAML, etc.), implement THAT FORMAT — do not substitute. Read the ADR section referenced below BEFORE writing code. Every AC gets evidence before close. **You-find-it-you-fix-it OVERRIDES every anti-pattern on this card:** locks ("do not change X", byte-locks, no-behavior-change lines) constrain the card's INTENDED change, never a found bug — small findings are fixed in this card and disclosed; proper-work findings are carded immediately and worked NEXT. Full mode: the `/project-ac-verify` gate blocks `bd close` mechanically — an independent reviewer checks your work. Lite mode (`tdd:lite` label): self-verification with one consolidated evidence note replaces the reviewer (project-tdd "Mode Selection").

**FRUSTRATION-ERROR FEEDBACK LOOP:** If the user has corrected you during this session, you are at elevated risk of sycophancy-driven errors (RLHF training rewards speed-after-correction, not accuracy-after-correction). Execute the Deceleration Protocol in `/project-tdd` before continuing. The urge to close this card quickly IS the warning sign. Research: project-tdd `references/frustration-error-loop.md`.

---

Title: [Verb] [what] — [context]

Description:
[What this card delivers and why it matters. 2-3 sentences.]
Design doc: [link §section if applicable]

Files:
- Create: [exact paths of new files]
- Modify: [exact paths of files to change]
- Test: [exact paths of test files]

First failing test:
[The exact test to write first — TDD starting point]

Acceptance criteria:
- [ ] [Specific testable condition 1]
- [ ] [Specific testable condition 2]
- [ ] [Specific testable condition 3]
- [ ] All work via TDD (failing test first)
- [ ] No regressions on existing tests
- [ ] Live tested against the running system — method matches the layer changed, IN THIS PROJECT'S
      STACK (instantiate the rows from "Stack Adaptation" below; do NOT paste another stack's tools):
  - Data/model layer → run real code against real data, output pasted
  - API / server route → `curl` (or the stack's client) against the running server, response pasted
  - Anything that RENDERS → **Playwright screenshot in EVERY color mode the app supports, and READ it**
    (check the theme config first; single-theme apps get ONE capture and the card says so)
  - Pure library / build tooling → run the real command against the real repo, output pasted
  - Proof pasted in card notes before closing

Verification:
[exact test command] && [compiler check command — e.g., npx tsc --noEmit]

Decision points:
- [Situations where Claude MUST stop and ask before proceeding]

Anti-patterns:
- [Specific things NOT to do — no hacks, no shortcuts, no guessing]

NOT in scope:
- [What this card explicitly does NOT cover]
- [Adjacent work that belongs on a separate card]

Before closing:
- [ ] Re-read the Phase 0 preamble — correctness is the only priority
- [ ] **EVERY AC checkbox verified with evidence — NO EXCEPTIONS, NO DEFERRALS**
- [ ] Re-read Anti-patterns — confirm none violated
- [ ] Run the exact Verification command — paste output
- [ ] Live test proof pasted in card notes — method matches layer changed (this stack's runner / curl / **Playwright for anything that renders**)
- [ ] Mode gate — full: `/project-ac-verify <card-id>` PASS (Gate 22 — never `--force` to bypass) · lite (`tdd:lite`): ACs self-verified, one consolidated evidence note (project-tdd "Mode Selection")
- [ ] git diff shows ONLY files listed in Files section
- [ ] If closing 2+ cards in a row: STOP. Are you rushing? Verify each one fully.

Story points: [sp:N]
Estimate: [minutes, Claude-pace]
```

## Hard Gate — Count Sections Before Creating

Before running `bd create`, verify the Phase 0 preamble plus ALL 12 standard sections are present:

0. **Phase 0 preamble** — the correctness-over-speed block at the top (always the same text)
1. **Title** — starts with a verb (Extract, Fix, Add, Test, Cover, Refactor)
2. **Description** — 2-3 sentences + design doc link
3. **Files** — Create / Modify / Test with exact file paths (use "none" not omit)
4. **First failing test** — exact test name. For epics: "See child cards"
5. **Acceptance criteria** — 3+ specific checkboxes + TDD + no regressions
6. **Verification** — exact command (e.g., `bundle exec rspec`, `yarn vitest run`, `go test ./...`)
7. **Decision points** — at least one, or "none" explicitly
8. **Anti-patterns** — at least one "Do NOT...", MUST include "Do NOT optimize for card-close velocity or speed"
9. **NOT in scope** — at least one exclusion
10. **Before closing** — the standard checkboxes including the mode gate (`/project-ac-verify` for full; self-verify + evidence note for `tdd:lite`)
11. **Story points** — Fibonacci. **sp:5 is the HARD CEILING for a non-epic card** (see below)
12. **Estimate** — Claude-pace minutes

**If ANY section is missing (including Phase 0): STOP. Do not create the card. Add the missing section first.**

## sp:5 Is the Hard Ceiling — Split, Don't Stretch

**A non-epic card may never exceed sp:5.** Only epics carry sp:8 and sp:13, and they carry them as
scale markers for the container, never as work assigned to one card.

| sp | Non-epic card | Epic |
|---|---|---|
| 1–5 | ✅ allowed | ✅ (a tiny epic is a smell — reconsider whether it is an epic) |
| 8 | ❌ **SPLIT IT** | ✅ scale marker |
| 13 | ❌ **SPLIT IT** | ✅ scale marker |
| 21 | ❌ never, on anything | ❌ split the epic |

**Before creating any task/bug/feature card, check its sp. If it is 8 or 13, you are not done
planning — you are about to hand someone an unestimatable card.** Split on a real seam:

- **Prove-the-path first.** One card establishes the mechanism end-to-end with a single case plus the
  guards that must never be retrofitted; siblings then ADD to a proven path. (Example: "wrapper + one
  verb" at sp:5, then two sp:3 cards for the remaining verb groups.)
- **Split by failure mode, not by file count.** Verbs that change content and verbs that change a
  graph fail differently and deserve different cards.
- **Isolate anything gated on a human.** A decision reserved to the user is its own card — bundling
  it means the card cannot close without a round trip.
- **Isolate open-ended analysis.** "Measure and triage the results" is unestimatable until the
  measurement exists; card it separately from standing the tool up.

**Why this exists:** `references/card-incidents.md#sp5-ceiling`.

**Check before every create:** does this card carry sp:8 or sp:13 and is `--type` NOT epic? Then STOP
and split it first.

## TDD Integration

Every card's AC MUST include: `All work via TDD (failing test first)`

When EXECUTING a card, follow the TDD skill before writing any code. The card template defines WHAT to build; the TDD skill defines HOW to build it.

## Completeness ACs Get an Executable Guard as the FIRST Deliverable

An AC of the form "every X in the codebase does Y" (every consumer threads a value,
no site uses a banned pattern, all strings read a central table) is a COMPLETENESS
claim — and hand-built grep sweeps cannot prove one: every filter has holes, and each
hole surfaces as another review round. (Provenance: vulcan terminology card,
2026-08-15 — six review rounds, each FAIL a real defect a hand-grep missed,
including one self-nullifying "clean" pass.)

**The rule:** when a card carries a completeness AC, its `First failing test` IS an
executable guard spec that scans the real tree and fails on violations, with a
justified per-entry allowlist (the kind-seam-query-guard / terminology-guard
pattern). Greps are for EXPLORATION while building the guard; the guard's green run
is the AC's evidence — a grep transcript never is. Estimate the guard into the card.

## Name the Specialized Skills a Card Needs — NOT just project-tdd

**`project-tdd` is the CODE-execution skill.** It owns gates, evidence and the close protocol,
and it is named on every card — but it does not know how to write a documentation page, source a
factual claim, or audit a dependency tree. When a card's deliverable is not code, project-tdd
alone leaves the medium ungoverned, and the card silently inherits whatever the executing agent
happens to remember.

**So: when a card's work is owned by a specialized skill, the card names it.** A skill nobody
names is a skill nobody loads — the failure is invisible, because the card still looks complete.

| The card's deliverable | Name this skill on the card |
|---|---|
| Documentation page, README, API reference, deployment guide, migration notes | `/project-docs` — detects the doc system (VitePress/MkDocs/Nuxt Content/Docusaurus/Sphinx), loads the matching style guide, and enforces its hard gate: READ the source before writing about it |
| Documentation describing EXTERNAL technology (a chart, a vendor API, an upstream tool) | `/find-docs` — pull authoritative upstream documentation instead of writing from recall |
| Paper, policy document, white paper, analysis or brief making factual claims | `/research-driven-writing` — claims pinned to verified primary sources BEFORE prose, then multi-lens and independent review |
| A feature or architectural decision that has no ADR yet | `/create-feature-plan-adr` — runs design-before-code and hands off to this skill for carding |
| Theme, dark mode, or cross-page visual consistency work | `/dark-mode-verify`, `/visual-consistency-audit` |
| Oversized spec files | `/spec-split-review` |
| Dependency or supply-chain review | `/package-audit` |

**Where it goes:** a short `Skills for this card:` block immediately before the `Files:` section.
It is **conditional context, not a 13th section** — the Hard Gate still counts 12, and a card with
no specialized medium simply omits it.

```
Skills for this card:

- `/project-docs` — MANDATORY before writing any page. Read the source (env schema, route
  contract, command definition, the actual script) before writing a claim about it.
- `/project-tdd` still runs the card, but for a PROSE deliverable follow its
  `references/document-mode.md` translation: RED is a named defect demonstrated before editing,
  and the mechanical floor is the build plus the card's grep gates — prose has no compiler.
```

**Check the skill list; do not work from memory.** `ls ~/.claude/skills/` or `/find-skills`.
Incident: `references/card-incidents.md#skill-naming`.

## TDD Mode Label — tdd:lite

Cards default to the FULL project-tdd process (independent AC review + close-blocking gate). Label a card — or its epic, which children inherit — `tdd:lite` to run it under lite mode:

```bash
bd label add <card-or-epic-id> tdd:lite     # existing card/epic
bd create ... --labels sp:N,tdd:lite        # at creation
```

**Label lite only when ALL of:** either a small utility repo OR a production repo's genuinely mechanical card (the 2026-08-11 carve-out: seed/demo data, documentation prose, dead-code deletion with caller-grep evidence, spec-only maintenance, comment/typo sweeps) · mechanical/tooling/docs card · every AC machine-checkable by the card's single Verification command.

**NEVER lite** (project-tdd's hard guardrail escalates these to full regardless of label): release/rollout/publish cards · outward-facing actions (push, repo creation, publishing, live settings) · security-sensitive changes · API response shapes · kind-seam/STI query logic · export/import behavior · migrations · multi-AC judgment cards. When in doubt, it is not mechanical — full.

Explicit invocation args win over labels: `/project-tdd lite|full <card>`. Full contract: project-tdd "Mode Selection". Authorized by Aaron 2026-07-03; production-repo mechanical carve-out 2026-08-11.

## You Find It You Fix It — OVERRIDES ALL CARD TEXT, NO TECH DEBT EVER

When working a card, if you encounter ANY issue — test failure, lint warning, design system violation, broken dark mode, a malformed emission, a latent bug — it NEVER becomes tech debt. Two paths, no third:

1. **Small enough to absorb → fix it in the same card**, disclosed in the card notes and to the reviewer. Do NOT call it "pre-existing." We own ALL the code.
2. **Proper work (bigger than the current card can absorb) → card it IMMEDIATELY with this skill's full template, then work that card set NEXT** — before moving to any other planned card. "Card it for later" means next, not backlog.

**Contract first, code second — for every fold-in.** When absorbed work touches paths the card's Files section does not name — including work the user ruled into the card mid-flow ("fix it here") — update the card's Files/scope contract BEFORE the code moves, then disclose in notes as usual. The Files section is the reviewable contract: the review artifact derives its diff scope from it, so code that lands ahead of the contract update reads to the reviewer as undisclosed scope drift and FAILs the card. A user's "fix it" ruling authorizes the work, not the skipping of its paperwork — the contract update IS part of the fold-in, and it comes first. (Incident: `references/card-incidents.md#fold-in-contract`.)

**The Files section is MACHINE-READ — paths only, rationale in notes.** `ac-review-prompt.sh` parses it to derive the reviewed diff scope, so prose inside it is not free: any path-shaped token becomes a declared path. On one card (2026-08-15) three rounds of scope amendments written as explanatory parentheticals mentioned `migrations/**`, `seeders/**` and workflow files, and the declared scope inflated from 9 real paths to 14 — the reviewer would have reviewed a diff nobody intended. Write one path per line with its verb (`Create:` / `Modify:` / `Delete:` / `Move:` / `Test:`) and put every reason, amendment history and incident reference in card NOTES, which the reviewer already receives in full. Two adjacent traps: paths must not be wrapped in backticks (the parser anchors on `^\.?[A-Za-z0-9_]`, so a backticked path parses as nothing and the reviewer silently falls back to whole-tree scope), and a file you MODIFIED but did not declare shows up in the generator's out-of-scope list — which reads to the reviewer as undisclosed drift, exactly as intended. Regenerate the artifact and READ its "Artifact scope: (N paths)" line before spawning the reviewer; if N does not match the paths you meant, fix the card first.

**This rule OVERRIDES any card's own wording — no anti-pattern, byte-lock, "no behavior change," or scope line ever licenses preserving a found bug.** Locks like "do NOT change any emitted byte" constrain the card's INTENDED change (no accidental drift); a discovered bug is not drift. If a card's text appears to forbid the fix, the rule wins: make the fix (or card-it-and-work-it-next), disclose the deliberate delta, and regenerate any golden fixtures through their documented intentional-change flow. If genuinely torn, surface the conflict to the user — never silently choose the card text.

**Why this exists:** `references/card-incidents.md#yfiyf-byte-lock`.

**A defect is not an absence — check which one you are carding.** A found DEFECT (something broken, wrong, dead, or lying) becomes a card under this rule, always. A found ABSENCE (no detector exists for this bug class, the architecture could be better, this pattern isn't enforced anywhere) is NOT a found issue. It is an improvement, and improvements get surfaced in one sentence, not carded and worked next. Writing a card is what makes an absence feel like sanctioned work — a well-formed card with ACs and a template reads as obligation, so the question has to be asked BEFORE the card exists, not after.

**Scope check, before carding anything found:** does this serve what was actually asked for? If it means building a new tool, migrating a framework, or standing up a subsystem, that is a scope change, not a fix — name it and its cost in a sentence and let the user decide whether it becomes a card at all. A card created unasked, then worked "next" under this rule, substitutes a different project for the one requested.

## Design System Check

Every card that touches components or CSS MUST carry a design-system AC, **worded in this project's
own token/component vocabulary** (see "Stack Adaptation"). Find that vocabulary before writing the
card — a theme config, a `:root` block, a design-system doc, or the UI kit's own conventions:

| Stack | The AC reads |
|---|---|
| Rails + BootstrapVue (vulcan) | `Design system compliance verified (--vulcan-* variables, PanelLayout for layouts, BvConfig defaults)` |
| Nuxt + Nuxt UI | `Design system compliance verified (theme tokens from app/app.config.ts, U* components, no hardcoded colors)` |
| Anything else | Name the project's actual tokens and shared layout components |

If the design system provides a variable or component for what you need, USE IT. A card that invents
a new pattern where one already exists is wrong even if it renders correctly.

Pair it with the rendering live-test AC: **Playwright screenshots in every color mode the app
supports, read before close** — two or more where the app has them, one where it is single-theme by
design, with the card naming which case it is (see "Stack Adaptation").

## Never Blindly Follow Analysis

Agent reviews, expert analyses, Copilot suggestions, and automated tool recommendations are SIGNALS, not instructions. Before implementing ANY recommendation:

1. **Verify the claim** — read the actual docs for the tool/framework
2. **Test locally** — run the suggested change and check for warnings
3. **Question the framing** — is it solving the right problem?

If you can't cite documentation confirming a recommendation is correct, do NOT implement it. "The agent said to" is never justification.

## Best-of-Breed Merge

When rebasing or merging concurrent work from multiple collaborators on the same branch, NEVER blindly take one side. Review BOTH implementations and cherry-pick the best code, tests, and patterns from either side. Compare both versions, keep the better tests regardless of author, use the better pattern regardless of who wrote it. "Ours" or "theirs" as a default is lazy and loses good work.

## Test Failures Require Root Cause Analysis — ALL Work

**When a test fails during a refactor or feature change, NEVER assume either side is automatically right.** Investigate:
- Is the refactor/change wrong? Fix the implementation.
- Was the test passing for the wrong reason? Fix the test.
- Is the test testing the old behavior that is intentionally changing? Update the test with justification.

Do NOT write "if a test fails, the refactor is wrong, not the test" in Anti-patterns. That assumes tests are always correct — they're not. Do NOT write "if a test fails, update the test" either — that assumes tests are always wrong. Root cause analysis first, then fix whichever side is actually broken.

## Correct Solutions Only — No Shortcuts

Every card's Anti-patterns section must include shortcuts that were considered and rejected. Every Decision points section must identify where a "simpler" approach exists and why it's wrong. When writing a card, if two approaches exist, the card MUST specify the correct one and explicitly call out the shortcut as an anti-pattern. "Option B is simpler" is never justification — "Option A is architecturally correct" always wins. This applies to every card, every decision, every implementation.

## AC Completeness — ABSOLUTE RULE, ALL Work

**A card with ANY unchecked AC is 0% closeable.** There is no "lower priority" exception, no "deferred to follow-up," no "WARNING-level gap documented in notes." If the AC is on the card, it gets done or the card does not close.

**Before running `bd close`:**
1. Run `bd show <card-id>` and re-read every `- [ ]` line
2. For each AC, verify you can paste evidence it's done
3. If ANY AC is unimplemented — do the work, then try again
4. Run `/project-ac-verify <card-id>` — independent agent reviews all ACs against the diff and the referenced design doc section. The bd gate created at card start blocks `bd close` until this passes. (Full mode. `tdd:lite` cards: self-verify every AC against the Verification command's output and append one evidence note — project-tdd "Mode Selection".)

**Why this exists:** `references/card-incidents.md#ac-completeness`.

**Every card's Anti-patterns section MUST include:**
- `- Do NOT close this card with any AC unchecked — no deferrals, no "lower priority" exceptions`

## Response-Shape Changes Are ATOMIC Across Every Layer — ALL Work

**THE PRINCIPLE (stack-independent): if a card changes the shape of data crossing a boundary, every
layer that describes or consumes that shape changes in the SAME card — producer, route, test with
specific expected values, published schema/type, contract test, whatever validates the schema, and a
LIVE call against a running server.** Change one layer and you have shipped a lie about your API.

Instantiate the layers for this project's stack (see "Stack Adaptation"):

| # | Layer | Rails/Blueprint instance | Nuxt/Nitro instance |
|---|---|---|---|
| 1 | Producer | Blueprint / controller | server route handler / `defineEventHandler` |
| 2 | Route | `routes.rb` entry | `server/api/**` path |
| 3 | Test w/ specific values | request spec | route test asserting real values |
| 4 | Published shape | OpenAPI YAML | the shared TS type consumers import |
| 5 | Contract test | validates response vs schema | validates response vs the type/fixture |
| 6 | Schema tooling | `yarn openapi:bundle && yarn openapi:lint` | `pnpm typecheck` (the type IS the schema) |
| 7 | Live test | `curl` + real PAT vs dev server | `curl` vs `pnpm dev`, response pasted |

Applies equally to NEW endpoints and MODIFICATIONS — adding one field to an existing response is the
same obligation. **If the project has no published API surface, state that in the card** ("no
response-shape change — layers 4-6 N/A") rather than dropping the section.

The stack-neutral form, for any project that maintains an API schema (OpenAPI, protobuf, GraphQL,
JSON Schema) —

In **Acceptance criteria** (if your project has an API schema):
- `- [ ] API schema updated for every affected response type`
- `- [ ] Contract test validates real response matches schema`
- `- [ ] Schema validation passes`
- `- [ ] Live tested with real request — output pasted in card notes`

In **Anti-patterns**:
- `- Do NOT change a response shape without updating the API schema in the same commit`
- `- Do NOT close without live test output pasted in card notes`

The Rails instance in full, for projects that use it —
In **Files**:
- The affected OpenAPI schema YAML file(s) in `doc/openapi/components/schemas/`
- The affected OpenAPI path YAML file(s) in `doc/openapi/paths/`
- The contract test file(s) in `spec/contracts/`

In **Acceptance criteria**:
- `- [ ] OpenAPI schema updated for every affected response type`
- `- [ ] Contract test validates real response matches schema`
- `- [ ] yarn openapi:bundle && yarn openapi:lint passes`
- `- [ ] Live tested with curl + real PAT — output pasted in card notes`

In **Verification**:
- `&& yarn openapi:bundle && yarn openapi:lint` appended to the test command

In **Anti-patterns**:
- `- Do NOT change a response shape without updating the OpenAPI schema in the same commit`
- `- Do NOT close without curl live test output pasted in card notes`

**Why this exists:** `references/card-incidents.md#response-shape`.

## No Linter Disables as Shortcuts — ALL Work

**Every card's Anti-patterns section MUST include:**
- `- Do NOT add rubocop:disable/eslint-disable to work around warnings — fix the root cause`

**Every card's Before closing section MUST verify:**
- `- [ ] Zero new linter disable comments in the diff`

**Why this exists:** `references/card-incidents.md#linter-disable`.

## Cross-Layer Callback Validation — ALL Work That Touches save/update

**When a card's Files section includes a controller that calls save/update on a model, the card MUST include these in its AC:**
- `- [ ] All model callbacks traced for save/update calls — no callback-conflicts-endpoint bugs`
- `- [ ] All enum values tested for fields that trigger callbacks`

**And this in Anti-patterns:**
- `- Do NOT assume a model callback is harmless — trace it through every controller action that triggers it`

**Why this exists:** `references/card-incidents.md#callback-validation`.

## Source Verification — ALL Work

**BEFORE starting ANY card, READ the source files listed in the Files section.** This applies to code, docs, tests — everything. Never work from memory of what a file contains.

- Code card? Read the files you're modifying and the tests you're extending.
- Docs card? Read the source code the docs describe. Invoke `/project-docs` which enforces this.
- Test card? Read the production code you're testing.
- Refactor card? Read the current implementation before planning changes.

**The rule:** If you haven't run `Read` on a source file in this conversation, you cannot write code or docs that depend on knowing what's in it. "I remember" is never sufficient — code changes between sessions.

---

## How to Create Cards

Write the full 12-section template to a file (e.g. `/tmp/card-desc.md`), then feed it to `bd create` with `--body-file` and `--validate`.

- **`--body-file <file>`** (alias `--stdin` reads from `-`) — pass the description via the native flag, NOT a shell `--description="$(cat …)"`. The template is full of backticks, `$refs`, quotes, and `[ ]`; routing it through a shell substitution is a quoting minefield where one stray backtick or `$` silently corrupts the card. `--body-file` reads the file directly and sidesteps all of it.
- **`--validate`** — mechanically checks the description contains the required sections for the issue type (a backstop for the Hard Gate above; a malformed card fails to create instead of landing broken).
- **`-f/--file <markdown>`** — create *multiple* issues from one markdown file in a single call; handy for a set of sibling cards.

**Cards that carry this template go through `--body-file`, one card per call — not `-f`.** bd's
help defines `-f` as "one issue per `##` heading (`###` fields attach to that issue)", and this
template's body has `##` headings of its own (`## Phase 0`, and `## Steps to Reproduce` on a bug
card). bd's help for `-f` says the same thing: "for title plus description-from-file, use
`--body-file`". The `validate-bd-create.sh` hook blocks `bd create -f` for that reason.

**Compose that file with the generic file tools — Write to create it, Read to review it — NEVER a
shell heredoc.**

Why this is mandatory, not stylistic:
- **Client-portable.** Write/Read exist in every client and harness; `cat <<'EOF'` assumes a POSIX
  shell. A skill that only works where bash does is a broken skill.
- **Heredocs corrupt card prose.** An UNQUOTED heredoc executes backticks and `$(...)` inside your
  card text. A QUOTED one (`<<'CARD'`) fixes that but still routes the whole body through the shell,
  where safety tooling can match ordinary English words inside your prose and block the call.
  (Both failure modes: `references/card-incidents.md#heredoc`.)
- **Reviewable before it ships.** A file on disk can be Read back and checked against the 12-section
  gate before the card is created. A heredoc is gone the moment it runs.

The flow, in every client:

1. **Write** the full 12-section body to a temp file (`/tmp/card-desc.md`).
2. Optionally **Read** it back and count the sections against the Hard Gate above.
3. Create the card with `--body-file <file> --validate` — the only shell step, and the body never
   passes through the shell.
4. Delete the temp file.

**What the native flag does and does not protect (verified on bd 1.3.4):**

- A missing body file, or an empty one, makes `bd create` / `bd update` fail with an error and
  change nothing — unlike a `$(cat missing-file)` substitution, which expands to an empty string
  and silently wipes the description.
- `--validate` also enforces bd's own per-type sections (`bd lint --help` lists them). A `bug`
  card needs a `## Steps to Reproduce` heading in addition to the 12 sections, or the create fails.
- **Round-trip edits extract the RAW text via `bd show <id> --json`**, never from the rendered
  `bd show` display — the renderer re-wraps lines, so anchors typed from it fail to match the
  stored text.

### Task/Bug Cards (children of an epic)

Step 1 — Write tool → `/tmp/card-desc.md` containing the full 12-section template.

Step 2 — create it (note `sp:N` must be ≤ 5 for any non-epic card):

```bash
bd create \
  --title="Verb what — context" \
  --body-file /tmp/card-desc.md \
  --validate \
  --type=task \
  --priority=1 \
  --parent=<epic-id> \
  --no-inherit-labels \
  --labels sp:2 \
  --estimate 12

rm /tmp/card-desc.md
```

Key flags:
- `--body-file <file>` — read the description from a file (never `--description="$(cat …)"`; alias `--stdin` for `-`)
- `--validate` — fail the create if the description is missing required sections
- `--parent=<epic-id>` — links card as child of the epic (REQUIRED for cards in an epic)
- `--no-inherit-labels` — REQUIRED with `--parent`: bd copies the parent's labels onto the child by default, which stamps the epic's `sp:13` marker (and any other epic labels) onto every child. Verified 2026-07-03: 22 cards across two boards carried double sp labels from this. Note: `tdd:lite` mode resolution reads the EPIC's label live, so suppressing inheritance does not affect it.
- `--labels sp:N` — story points as a label. Beads has NO native points field (`estimated_minutes` is the only sizing column; `original_size` is compaction bookkeeping) and upstream's LABELS.md blesses effort labels — so `sp:N` as a label is correct. Exactly ONE `sp:*` per card, ever.
- `--estimate N` — Claude-pace minutes
- `--deps <id1>,<id2>` — blocking dependencies (card depends on id1 and id2)
- `--type=task|bug|feature` — issue type

### Epic Cards

```bash
bd create \
  --title="[EPIC] Verb what — context" \
  --body-file /tmp/card-desc.md \
  --validate \
  --type=epic \
  --priority=1 \
  --labels sp:8
```

Epic differences:
- First failing test: "See child cards"
- Description includes: child card count, total estimate
- No `--parent` (epics are top-level)

### Adding Dependencies After Creation

```bash
# child depends on (is blocked by) blocker
bd dep add <child-id> <blocker-id>

# reparent an existing card
bd update <card-id> --parent=<epic-id>
```

---

## How to Fix Non-Compliant Cards

When a card exists but doesn't follow the 12-section template:

### Step 1: Audit the card

```bash
bd show <card-id>
```

Check the description against the 12-section checklist. Note which sections are missing.

### Step 2: Fix the description

Use the **Write tool** to put the corrected full 12-section description in `/tmp/card-desc.md` — not
a shell heredoc, for the reasons in "How to Create Cards". For a partial amendment, extract the
current text with `bd show <card-id> --json` (never from the rendered display — its re-wrapping
breaks match anchors). Then update with the native flag:

```bash
bd update <card-id> \
  --body-file /tmp/card-desc.md

rm /tmp/card-desc.md
```

If the card was oversized, fix the sizing here too: a non-epic card above sp:5 is split, not
relabelled — swap the label AND move the excess scope into sibling cards
(`bd label remove <id> sp:8` then `bd label add <id> sp:5`, plus a `bd create` per split-out sibling
and `bd dep add` to order them).

### Step 3: Fix structural metadata

```bash
bd update <card-id> --parent=<epic-id>      # Add missing parent link
bd label add <card-id> sp:N                  # Add missing story point label
bd update <card-id> --estimate N             # Set missing estimate
bd dep add <card-id> <blocker-id>            # Add missing dependencies
```

### Fix Checklist

After fixing a card, verify:
- [ ] Title starts with a verb and has `— context`
- [ ] Description has Phase 0 preamble + all 12 standard sections
- [ ] `--parent` is set (if child of an epic)
- [ ] `sp:N` label exists — and is the ONLY `sp:*` label on the card (remove any parent-inherited marker)
- [ ] `--estimate` is set in minutes
- [ ] Dependencies are linked (`bd dep list` shows correct blockers)

---

## Linking Checklist

After creating ALL cards in an epic, verify:
- [ ] Every child has `--parent=<epic-id>` set
- [ ] Cards with ordering requirements have `bd dep add` between them
- [ ] Cross-epic dependencies are set
- [ ] `bd children <epic-id>` shows all expected children
- [ ] **Label hygiene:** every child carries exactly ONE `sp:*` label — its own. Find inheritance leaks board-wide with:
  ```sql
  SELECT l.issue_id, GROUP_CONCAT(l.label) FROM <db>.labels l
  WHERE l.label LIKE 'sp:%' GROUP BY l.issue_id HAVING COUNT(*)>1;
  ```
  Any hit on a non-epic card: remove the parent's marker — `bd label remove <child-id> sp:13`. Epic containers legitimately carry `sp:13` as their scale marker; children never do.

---

## Estimation (Claude-pace, latest calibration)

| sp | Claude-pace | Task shape | Calibrated actual |
|---|---|---|---|
| 1 | 4-8 min | One-line edit, rename, config tweak | avg 5.3m (3 cards) |
| 2 | 5-8 min | Single-file refactor + test | avg 6.7m (6 cards) |
| 3 | 10-12 min | Multi-file change + new component | avg 11.3m (3 cards) |
| 5 | 15-20 min | Cross-package refactor, spec split | avg 18m (1 card) |
| 8 | 30-60 min | New service with external integration | (no data yet) |
| 13 | 60-120 min | Full feature with TDD across packages | (extrapolated from sp:3-5 trend) |

Estimates run ~30% high vs actuals. When in doubt, use the lower end of the range.
See `references/estimation-calibration.md` for raw data and patterns.

## Time Tracking (on close)

When closing a card via `bd close`, always include actual vs estimated time in the reason:

```bash
bd close <id> --reason "Done. Estimated ~12 min, actual ~4 min. [summary of what was done]"
```

This calibrates future estimates. Over time, patterns emerge:
- sp:1 cards consistently take 3 min? Lower the estimate range.
- sp:5 cards consistently take 50 min? Raise it.
- A card took 3x the estimate? Note why — scope was wrong, or blocked by unexpected complexity.

## Suggest Next Card (on close) — MANDATORY

Every card close ends with a concrete next-card recommendation — the workflow
never stalls on "what now?". Pick via `bd ready` / `bd close <id>
--suggest-next`, preferring: same-phase same-epic (momentum) > newly unblocked
by this close > highest-priority fit for the session focus. Present ONE line:
`Next: <id> — <title> (<sp>, ~<est>) — <reason>`. Two options max when truly
ambiguous, with a recommendation. Full procedure: project-tdd "Suggest Next
Card".
