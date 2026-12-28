---
name: project-ac-verify
description: Independent review of card acceptance criteria before close. REQUIRED before every close of a FULL-mode card — beads (bd close) or GitHub Issues (gh issue close); tdd:lite cards close on self-verified evidence instead, and this skill asks for confirmation before reviewing one. Creates a close gate on card start (bd gate, or gate:ac-verify label on GitHub), resolves it only when all ACs pass independent review against the code diff AND the referenced design doc section.
compatibility: Requires beads CLI (bd) for beads cards, or GitHub CLI (gh) for GitHub cards
license: Apache-2.0
---

# AC Verification Gate

**An independent review verifies every acceptance criterion against the actual code diff and the referenced design document before a card can be closed.**

**Card substrate:** works on beads cards (bd-shaped IDs) and GitHub Issue cards
(`owner/repo#N` / issue URL / `#N` in a repo clone). The verification process below is
identical for both; the gate mechanics differ — bd commands shown here, GitHub label
mechanics (`gate:ac-verify` + the reopen-enforcement Action) in
**`references/github-substrate.md`**.

**Card stack:** the mechanism is also identical when the card's diff is PROSE rather than
code (documentation and AI-research-writing projects). What the reviewer checks against a
document diff — exact-phrasing ACs, content-move arrival, trivially-green grep gates,
unfalsifiable hedges, the change-list-as-ADR analogue — is in
**`references/document-mode.md`**. Prose has no compiler, so this gate matters MORE on
document cards, not less.

This skill exists because in a prior incident, cards were closed with incomplete ACs — XLSX substituted with TSV, YAML skipped entirely, tests that asserted `typeof === 'function'` instead of verifying behavior. The implementing agent self-assessed "done" and was wrong. An independent reviewer would have caught every one of these.

## When to Use

- **MANDATORY before every `bd close` of a FULL-mode card** — no exceptions
- **Lite-mode cards** (`tdd:lite` label on the card or its epic, or `/project-tdd lite`) close on self-verified evidence instead — running this skill on one is optional extra assurance, and Step 0 below asks before proceeding
- Invoked automatically by project-tdd and project-card workflows (full mode)
- Can be invoked standalone: `/project-ac-verify <card-id>`

## The Gate Lifecycle

### 1. Gate Creation (at card start — done by project-tdd Gate 0)

When starting a card, create the verification gate:

```bash
bd gate create --blocks <card-id> --type=human \
  --reason="AC verification required — run /project-ac-verify <card-id>"
```

This blocks `bd close <card-id>` until the gate is resolved. The gate is visible in `bd show <card-id>`.

**If you forget to create the gate at card start, create it before running this skill.** The skill checks for an open gate and creates one if missing — **full-mode cards only; never auto-create a gate on a `tdd:lite` card** (lite cards have no close-blocking gate by design; see project-tdd "Mode Selection").

### 2. Verification (when implementation is complete)

Run `/project-ac-verify <card-id>` after:
- All tests pass
- Build passes
- Live testing done (if applicable)
- You believe all ACs are met

**Evidence ordering — notes BEFORE artifact, always.** Where the canonical prompt
generator (`ac-review-prompt.sh`) is in use, the review artifact embeds the card's
notes and binds them by hash — the notes FREEZE at generation time. The mandatory
sequence is therefore:

1. Run ALL verification at the final tree (full suites, lint, live tests)
2. Append that evidence to card notes (`bd update --append-notes`)
3. ONLY THEN generate the review artifact and spawn the reviewer

Evidence produced after generation is invisible to the reviewer and FAILs as
missing; appending notes mid-review invalidates the verdict (the gate's staleness
re-derivation denies it — correct behavior, but it costs a full round). Incident
2026-08-10: a round-2 FAIL was pure evidence-timing — the suites were green but ran
after the hashes froze, so the reviewer could not see them.

### 3. Gate Resolution (only on PASS)

If all ACs pass review:
- Gate is resolved: `bd gate resolve <gate-id> --reason="[AC-VERIFY PASS] ..."`
- Verification note appended to card
- `bd close` is now unblocked

If any AC fails:
- Gate stays open
- Failures reported with specific evidence of what's missing
- Fix the issues and re-run `/project-ac-verify`

## The Verification Process

### Step 0: Lite-Mode Check — "hey, should I really do this?"

Before anything else, check the card AND its parent epic for the `tdd:lite` label:

```bash
bd label list <card-id>
bd label list <epic-id>
```

If either carries `tdd:lite`, this card is on the lite path, which closes on self-verified evidence and normally skips independent review (project-tdd "Mode Selection"). Do not proceed silently — ask the user:

> This card is `tdd:lite` — independent review is normally skipped in lite mode. Run it anyway?

- **Yes** → proceed with Steps 1–5 (extra assurance is always allowed)
- **No** → stop; the close path is the lite protocol (Gate 21 self-verification + one consolidated evidence note)

**Guardrail exception:** if the card matches project-tdd's hard guardrail (release/rollout/publish, outward-facing actions, security-sensitive changes, production-app repo), state the match and run the review WITHOUT asking — guardrail cards are full-mode regardless of label.

### Step 1: Gather Context

Read the card and extract what the reviewer needs:

```bash
# Read the full card
bd show <card-id>
```

From the card description, extract:
- **All acceptance criteria** (`- [ ]` lines)
- **Anti-patterns** section
- **Design doc reference** (e.g., "Design doc: docs/adr-001... §5.3")
- **Files** section (Create/Modify/Test paths)
- **Verification command**
- **ALL card notes** — the reviewer's prompt depends on them: Gate 11 disclosed-fix
  exceptions, pre-applied out-of-band work, and live-test evidence live in notes, not
  the description. A review that skips notes will wrongly FAIL disclosed deltas and
  wrongly PASS undone work that a note says was deferred.

### Step 2: Read the Design Doc Section

If the card references a design document section (e.g., `§5.3`, `§3.4.2`):

```bash
# Read the referenced section of the design doc
# Parse the section number and read that portion of the file
```

This is CRITICAL. The last session failed because the agent cherry-picked from card descriptions instead of reading the actual design doc sections. The reviewer MUST read the referenced section and compare the implementation against it.

### Which base the artifact is compared with

`ac-review-prompt.sh` chooses the base itself; the hooks and the cross-family runner give it
no base. It moves to the top folder of the repository, so it can be started in any folder of
the checkout (worktree) that holds the card's work. In this order:

1. **The branch has an open pull request:** the comparison starts where the base and the
   head of the pull request part, at the two commits GitHub names, and runs to the working
   tree. This is one rule for a stacked pull request and for one against main. It needs
   `gh`. The checkout must contain the pull request's head: pull first when it is behind,
   and push first after a rebase or an amend.
2. **No pull request yet:** the git setting `branch.<name>.gh-merge-base`, when it is set
   (`gh pr create` reads the same setting). It must be the name of a branch. For a stacked
   branch with no pull request yet: `git config branch.<name>.gh-merge-base <the branch below>`.
3. **Otherwise** the fixed list: `origin/<branch>`, `main`, `origin/main`, `master`,
   `origin/master`.

The prompt states the base, what chose it, the pull request, the number of commits under
review, and the files that the pull request changes and that show no change in the working
tree. The generator refuses, and prints why, when the base cannot be read: GitHub cannot be
asked (gh missing, logged out, no answer in 20 seconds), more than one open pull request
with nothing that names one, a commit the repository does not have (fetch it), no common
ancestor, or no branch checked out. Do not pass a base by hand to get past a refusal: the
hooks regenerate the prompt with no base and refuse one that differs.

On a long branch with one pull request and many cards, the artifact of a card is everything
the pull request changes in the card's files, not only what is not pushed yet.

### Step 3: Gather Evidence

```bash
# Get the diff of files listed in the card
git diff HEAD -- <files from card>
# For untracked new files:
git diff --no-index /dev/null <new-file>

# Get test output (should already be run — read from recent output)
# Get build output (should already be run)
```

### Step 4: Independent Review

One reviewer decides a card, and it must be independent of the maker (the model that did
the work). Which reviewer runs is not the maker's choice for one card: it follows from two
settings that the owner of the machine makes once.

**The two settings.** In Claude Code, put them in the `env` section of the settings file
(`~/.claude/settings.json`), so that the gate hook and every session see the same values.
In another harness (a Codex or agy session), set them as variables of the shell that starts
the session, for example in the shell's profile: the runner reads them from the environment
of its own process, and outside Claude Code it refuses to run without `AC_MAKER_FAMILY`.

| Setting | Values | Meaning |
|---|---|---|
| `AC_MAKER_FAMILY` | `anthropic`, `openai`, `google` | The model family of the maker. Absent inside Claude Code: `anthropic`. |
| `AC_REVIEW_POLICY` | `prefer-other` (the default), `require-other`, `same-family` | Which reviewer counts. |

**Which reviewer runs, by policy:**

| Policy | Run | The gate opens on |
|---|---|---|
| `prefer-other` | The runner (below). When it records that no reviewer of another family is usable, also the harness's own reviewer. | A current PASS of a reviewer of another family; or, with the runner's current record that none was usable and none was left out, a current PASS of the harness's own reviewer. |
| `require-other` | The runner. | A current PASS of a reviewer of another family, and nothing else. With none usable, the owner resolves the gate. |
| `same-family` | The harness's own reviewer. | A current PASS of the harness's own reviewer. |

**The runner: a reviewer of another model family.** From the folder that holds the card's
work:

```bash
python3 ~/.claude/hooks/ac_review_run.py <card-id>          # run the review
python3 ~/.claude/hooks/ac_review_run.py --list             # which reviewers are usable here
```

It generates the canonical prompt itself, runs the first usable reviewer whose family is
not the maker's (Codex is `openai`, agy pinned to a Gemini model is `google`, the Claude
CLI is `anthropic`), read-only, and writes `<card>.xfamily.verdict.json` and one line in
`<card>.xfamily.verdicts.log` under `~/.claude/state/ac-review/`. Exit status: 0 PASS,
1 FAIL, 2 nothing recorded (the message says why), 3 no reviewer of another family is
usable (recorded as `NONE`). A card keeps the reviewer of its first round. Reviewers are
subscription command-line tools; nothing runs through an API key.

**One harness only, or a maker that is not Claude.** A person who works in Codex sets
`AC_MAKER_FAMILY=openai`; the runner then never picks Codex and uses agy or the Claude CLI.
A person with no second tool keeps the default `prefer-other`: the runner records that none
is usable, and the harness's own reviewer then counts. A person who wants the review of the
harness's own reviewer in every case sets `same-family`.

**What the maker never does:** choose the reviewer for one card, change the two settings
for one command (the gate reads its own settings and refuses a verdict made under others),
write or relay a verdict, or trim the artifact the generator made.

**After two FAILs of the reviewer that counts,** the gate sends the card to the owner
(Tier 1, flap). Report the open findings; do not start another round to get a PASS.

**The harness's own reviewer** (policy `same-family`, and the fallback of `prefer-other`).
Conduct a SINGLE independent review in a FRESH agent session: a subagent or a separate session that has not seen the maker's work. The maker never reviews its own card in its own session. If the environment has no way to start a fresh session, stop, leave the gate open and tell the owner; do not write a verdict. The reviewer is given the canonical prompt that `ac-review-prompt.sh` generates, unchanged; the structure below shows what that prompt holds, and is not a form for the maker to fill in. The spawn rules below (model, effort, agent type, lifecycle) apply to this reviewer only; the runner sets its own.

```
You are an independent AC reviewer. Your ONLY job is to verify whether 
each acceptance criterion is met by the actual code. You have no 
investment in closing this card. Default to FAIL when evidence is 
ambiguous.

## Card: <card-id> — <title>

## Acceptance Criteria
<paste all AC lines from card>

## Anti-Patterns
<paste anti-patterns section>

## Card Notes (execution history — disclosures, evidence, pre-applied work)
<paste ALL card notes>

## Design Document Requirements
<paste the referenced ADR/design doc section>

## Code Diff
<paste git diff of card files>

## Test Output
<paste test results>

## Build Output  
<paste build results>

## Your Task

For EACH acceptance criterion, respond with:
- **AC**: <the criterion text>
- **Verdict**: PASS or FAIL
- **Evidence**: Cite the specific line in the diff, test name, or build 
  output that proves this AC is met. If FAIL, state exactly what is 
  missing or wrong.

Judge each criterion in ordinary use: the inputs and files that the card's own
tools, and a person who uses them as intended, produce. A way to defeat the
change on purpose does not make a criterion FAIL, unless the criterion itself
says that the change must withstand it. List each such point under design-doc
gaps, beginning with "NOTE, deliberate misuse:". These notes are for the owner
and do not change a verdict.

Then check:
- **Anti-pattern violations**: List any anti-pattern from the card that 
  the diff violates. Cite the specific line. EXCEPTION 
  (2026-07-27): a DISCLOSED you-find-it-you-fix-it fix is NEVER an 
  anti-pattern violation — card locks ("do not change X", byte-locks) 
  constrain the card's INTENDED change, not found bugs. If the card 
  notes disclose a found bug fixed under Gate 11 (with evidence, and 
  regenerated golden fixtures where applicable), verify the disclosure 
  and evidence instead of failing the lock. An UNDISCLOSED deviation 
  from a card lock remains a violation.
- **Design doc gaps**: List any requirement in the design doc section 
  that the implementation does NOT cover. Be specific — quote the 
  requirement and state what's missing in the diff.
- **Type safety**: Any `as any`, `as unknown`, `// @ts-ignore`, or 
  type assertion that bypasses the type system? (Gate 3 violation)
- **Test quality**: Any test that would still pass if the code were 
  broken? (Gate 4 — e.g., `expect(typeof x).toBe('function')` tests 
  nothing about behavior)

## Final Verdict
PASS — all ACs met, no anti-pattern violations, no design doc gaps
FAIL — list every failing item
```

**Review constraints:**
- `schema` option with structured output (pass/fail per AC + overall verdict)
- No file editing permissions — read-only review
- Bounded: one focused task, no exploration
- **`effort: 'medium'` — the DEFAULT for this review, set EXPLICITLY on every
  spawn (2026-08-12).** Never omit it: an omitted effort inherits the
  session's, which is higher than this task needs. AC verification is
  read-and-compare — the criteria, the diff and the design-doc section are all
  handed to the reviewer; it is not deriving anything novel. Raise to `'high'`
  only for a genuinely judgment-heavy card (security-sensitive, or an AC that
  turns on subtle behavioral equivalence), and say why in the same breath.
- **`model: 'opus'` set explicitly** — spawned work never runs on the metered
  flagship tier (2026-08-09). Omitting the model inherits the parent's,
  which is the failure mode.
- **`agentType: 'ac-reviewer'` — REQUIRED, never `general-purpose`.** The
  definition lives at `~/.claude/agents/ac-reviewer.md` and allows exactly
  Read, Grep, Glob, Bash and Write. `general-purpose` is declared `Tools: *`,
  so every tool schema the session has loaded — GitHub, Playwright, Chrome,
  SonarQube, GitGuardian, Context7, ~200 definitions — is injected into the
  system prompt and re-sent on every turn of the agent's loop.

**Cost is baseline × turns, and the baseline dominates (measured 2026-08-12,
on one card):** the artifacts were lean — 14 KB of criteria and 51 KB of
diff, ~16k tokens combined — yet the run cost ~184k over 37 tool calls, and
~70k was spent before the reviewer read anything. That head start is tool
schemas, not review content. Fix the baseline first (`agentType`), then the
turn count (`effort`, and the "spend your turns where they matter" guidance in
the agent definition). Effort alone was tried first and was the weaker lever.

**Never respond to an expensive review by trimming the artifact.** A curated
artifact is the precise failure this gate exists to prevent — the generator
must not choose what the reviewer sees. Cut spawn configuration, never
evidence.

**Spawn lifecycle — NAMELESS, one-shot (2026-08-10, root cause found live):**
- Spawn the reviewer **without a `name` parameter**. A named spawn becomes a persistent
  `in_process_teammate` that writes its verdict and then parks "idle: available" forever —
  no completion, no report delivery, teardown by hand (observed on four reviewer runs
  across two sessions; one ran 50+ minutes past its verdict write). A nameless spawn is a
  one-shot background subagent: it completes, its report arrives automatically as the
  completion notification, and it terminates itself. No addressability is lost that
  matters — the verdict rides the disk artifact and the report rides the notification.
- The disk verdict artifact (`~/.claude/state/ac-review/<card>.verdict.json` +
  `.verdicts.log`) is the GATE's verification channel and the insurance copy — the gate
  re-derives hashes against it at resolve time regardless of how the report arrived. If a
  reviewer ever idles without completing (e.g. a named spawn slipped through), collect the
  verdict from disk rather than waiting or poking.
- Fallback teardown for a lingering agent: `shutdown_request` first, then **`TaskStop` by
  name** — and note `ListAgents` does NOT show in-process reviewers, so absence there is
  NOT evidence of termination; the user's pane is ground truth.

### Step 5: Process the Result

The result that counts is the one the policy names (Step 4): the runner's verdict under
`require-other`; the runner's verdict, or the harness reviewer's beside the runner's record
of `NONE`, under `prefer-other`; the harness reviewer's under `same-family`. A FAIL from a
reviewer of another family is never replaced by a PASS of the harness's own reviewer.
`bd gate resolve` runs through the gate hook, which checks this again from the files and
adds a ledger line with the policy, the reviewer, its family and whether the review was
same-family. When the gate denies, read its message: it names what is missing.

**If overall verdict is PASS:**

```bash
# Find the open gate for this card
bd gate list | grep <card-id>

# Resolve it with verification summary
bd gate resolve <gate-id> --reason="[AC-VERIFY PASS] <N>/<N> ACs verified against <ADR section>. Reviewer: independent review."

# Append verification note to card
bd update <card-id> --append-notes "[$(date +%Y-%m-%d\ %H:%M)] AC-VERIFY PASS: <N>/<N> ACs verified by independent review against <design doc section>. diff:<short-hash>"
```

**If overall verdict is FAIL:**

Report to the user (do NOT resolve the gate):

```
## AC Verification FAILED

Card: <card-id> — <title>

### Failing ACs:
- <AC text> — FAIL: <what's missing>
- <AC text> — FAIL: <what's missing>

### Anti-pattern violations:
- <violation description>

### Design doc gaps:
- <requirement> — not implemented

### Next steps:
Fix the issues above and re-run /project-ac-verify <card-id>
```

## Structured Output Schema

The review MUST produce structured output matching this schema:

```json
{
  "type": "object",
  "required": ["card_id", "overall_verdict", "ac_results", "anti_pattern_violations", "design_doc_gaps", "type_safety_issues", "weak_tests"],
  "properties": {
    "card_id": {"type": "string"},
    "overall_verdict": {"enum": ["PASS", "FAIL"]},
    "ac_results": {
      "type": "array",
      "items": {
        "type": "object",
        "required": ["criterion", "verdict", "evidence"],
        "properties": {
          "criterion": {"type": "string"},
          "verdict": {"enum": ["PASS", "FAIL"]},
          "evidence": {"type": "string"}
        }
      }
    },
    "anti_pattern_violations": {
      "type": "array",
      "items": {"type": "string"}
    },
    "design_doc_gaps": {
      "type": "array",
      "items": {"type": "string"}
    },
    "type_safety_issues": {
      "type": "array",
      "items": {"type": "string"}
    },
    "weak_tests": {
      "type": "array",
      "items": {"type": "string"}
    }
  }
}
```

## Integration with Other Skills

### project-tdd — Gate 0 addition

Add to Gate 0 (Epic Context), after presenting the execution summary:

```
6. Create AC verification gate:
   bd gate create --blocks <card-id> --type=human \
     --reason="AC verification required — run /project-ac-verify <card-id>"
```

### project-tdd — Gate 22: AC Verification

Integrated as the final gate in project-tdd:

```
### Gate 22: Independent AC Verification — MANDATORY

Before running `bd close`, invoke /project-ac-verify <card-id>.

The skill conducts an independent review that checks every AC against 
the code diff and the referenced design document section. The agent has 
no investment in closing the card — its only job is verification.

If the review returns FAIL, fix the issues and re-run. Do NOT use 
`bd close --force` to bypass the gate.

**Check:** Is there a resolved AC verification gate on this card?
```

### project-card — Before closing update

Add to the "Before closing" section template:

```
- [ ] /project-ac-verify <card-id> returned PASS — gate resolved
```

### bd close prevention

The gate created at card start blocks `bd close` mechanically:
- `bd close <card-id>` fails with "unsatisfied gate" error
- `bd close <card-id> --force` bypasses but is auditable
- Gate is visible in `bd show <card-id>` as a blocking dependency

## What This Catches

| Known failure mode | How the reviewer catches it |
|---|---|
| XLSX AC with TSV implementation | No `@e965/xlsx` import in diff → AC FAIL |
| YAML format skipped entirely | No yaml serializer in diff → AC FAIL |
| `typeof === 'function'` test | Assertion tests nothing specific → weak test flag |
| `as unknown` type cast | Type bypass in diff → type safety flag |
| ADR says O(1) index, code does O(n) scan | Design doc gap: "§5.3 requires indexed lookup" |
| Card closed without live test evidence | No test output matching AC → AC FAIL |

## What This Does NOT Replace

- **TDD** — the skill verifies ACs are met, not that TDD was followed
- **Live testing** — the skill reads test output, it doesn't run the app
- **Design review** — the skill checks implementation against an existing design doc, it doesn't evaluate whether the design is good
- **Code quality** — the skill checks AC compliance, not style or DRY

These are handled by other gates in project-tdd.
