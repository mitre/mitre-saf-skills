# Cross-Family AC Review — Design Note

**Status:** approved by the decision owner (Aaron Lippold), 2026-12-17. A redesign of the
cross-family reviewer's role is proposed and parked on epic mitre-saf-skills-jp3 (2026-12-21).
**Applies to:** `skills/project-ac-verify` and its hooks (`ac-review-prompt.sh`,
`ac-review-agent-block.sh`, `ac-gate-tiered.sh`, `ac-audit-ledger.sh`).
**Builds on:** [multi-runtime-review-design.md](multi-runtime-review-design.md) (assign
review across model families; record the reviewer's runtime in its verdict; open
question 3, the verdict schema for cross-runtime reviewers) and ADR 0001 phase 1 (the
evidence-conditional gate, shipped 2026-08-11).

Every claim carries its status: **(V)** verified on 2026-12-17 by a command or a source
named here, **(R)** from published research, read in summary, **(D)** design reasoning.

## The problem

A full-mode card closes only after an independent reviewer passes every acceptance
criterion. The reviewer today is a fresh Claude subagent (`ac-reviewer`, Opus). It shares
no context with the maker, which is the property the gate's own cited research says
matters most, but it is the same model family as the maker.

- Models favour their own output when they judge it, and the bias grows with how well
  a model recognises its own text (R: Panickssery, Bowman, Feng, "LLM Evaluators Recognize
  and Favor Their Own Generations", NeurIPS 2024; Chen et al. 2025, arXiv 2504.03846).
- A cross-model reviewer alone is not measurably better than a fresh same-model reviewer:
  in a controlled study the F1 was not significantly different, but the two found
  different errors, with a 41.2% overlap (R: "When Does a Second Model Help? Cross-Model
  Review in LLM Verification", arXiv 2610.01471). In a single-team study, 56.5% of the
  confirmed defects were found by exactly one model (R: "LLM Code Reviews", Zenodo
  20519585).

So the gain is in combining reviewers that see differently, not in swapping one for
another (D).

## Decision

1. **Full mode gets two independent reviewers, and both must PASS:** the fresh Claude
   subagent, as today, and one cross-family reviewer. Each one's findings stand on their
   own; a FAIL from either keeps the gate closed. Lite mode is unchanged: no reviewer.
2. **The cross-family reviewer is the first usable one in a fixed order:** Codex (OpenAI
   models), then agy pinned to a Gemini model. agy also offers Claude Opus 5.5 and Sonnet
   5.5 (V: `agy --model <unknown>` lists them), which would make it the maker's family, so
   the model is pinned, never left to the CLI's default.
3. **Usable means detected at run time:** the executable is found, the account is logged
   in (`codex login status` prints "Logged in using ChatGPT", exit 0; `agy usage` prints
   the remaining quota) (V), and the run does not fail. The detection result is recorded.
   Codex has no command that reports its quota, so a used-up Codex quota shows up as a
   failed run: no verdict is recorded and the card waits until the quota resets. The same
   holds for any reviewer that is logged out or misconfigured. Clearing a card's reviewer
   lock is a human decision.
4. **No reviewer shopping:** the order comes from configuration, and every round of a
   card uses the same reviewers. The maker never chooses a different reviewer after a
   FAIL. This carries the gate's rule "the maker cannot curate what the reviewer sees" to
   "the maker cannot choose who reviews" (D).
5. **No cross-family CLI usable:** the gate runs with the Claude reviewer alone, exactly as
   today, and the verdict and the ledger record `cross_family: none`. That is no weaker
   than the current gate, it keeps the skill usable for people without Codex or agy, and
   it is visible in the owner's audit (D).
6. **Subscription CLIs only.** The reviewers run through the CLIs the user is subscribed
   to. No API-key model is a reviewer, and nothing here calls a paid API.
7. **The cross-family reviewer is run by a script, not through PAL.** PAL's `clink` caps a
   response at 20,000 characters and above that returns a `<SUMMARY>` block or a
   4,000-character excerpt (V: `tools/clink.py` in serpro69/pal-mcp-server v1.5.0,
   `MAX_RESPONSE_CHARS`, `_apply_output_limit`), so the verdict at the end of a long
   review can be lost; and the CLI's raw output is a temporary file PAL deletes, so the
   verdict would reach the gate only through the maker. PAL's `listmodels` reports which
   CLIs exist but marks their login "unverified" (V).

## The script: `hooks/ac_review_run.py <card-id>`

Written in Python, standard library only, so the macOS system Python (3.9) runs it
(Aaron, 2026-12-18). The first version was a shell script; it was replaced because
macOS bash 3.2 has no associative arrays, the verdict schema check had to be hand-written
in `jq`, and `timeout` is not part of stock macOS.

- Generates the prompt itself with `ac-review-prompt.sh`, so no model writes or changes it.
- Runs the reviewer CLI read-only, with the verdict schema the skill already defines
  enforced by the CLI, under a time limit: Codex with `-C <repository root>` in its
  read-only sandbox, agy from a fresh empty folder with the repository granted read-only
  (see "What the two checks showed").
- Writes the verdict file and the log line itself from the CLI's structured output, with
  the reviewer's name, CLI version, model and the hashes; keeps the raw output beside it.
- Records a tree snapshot before and after the run (git status, the content of tracked
  changes and of untracked files; git status alone misses a second edit to an already
  changed file) and fails the review if it changed (D: detection, as the gate already
  does for the ledger). Git-ignored paths are not covered.
- Takes the reviewer from configuration only (`AC_REVIEWERS`), with no per-call choice,
  and keeps a card's first-round reviewer for every later round.
- `--list` prints the detection result for every known reviewer.
- The Claude reviewer stays a subagent spawn guarded by `ac-review-agent-block.sh`, as now.

The gate (`ac-gate-tiered.sh`) keeps re-deriving the hashes at resolve time and, in full
mode, requires a matching PASS from the Claude reviewer and, when one is configured and
usable, from the cross-family reviewer.

## What the two checks showed (2026-12-17, on the maintainer's machine)

Both CLIs read the hashed review artifacts of card heimdall2-lmnv.63 and returned the
exact digests (`64673f57…`, `3e30fb7a…`) as schema-shaped JSON. (V)

**Codex 0.178.0** — usable as is:

- `codex exec --sandbox read-only --ephemeral -C <repo> --output-schema <schema> -o <file>`
  ran `shasum` on files outside its working folder and wrote clean JSON to `-o`.
- A `touch` was refused: "Operation not permitted".
- The organisation's approval policy is `on-request`; `codex exec` cannot answer an
  approval, so the read-only rules file (`~/.codex/rules/review-readonly.rules`) is what
  lets read-only commands run.
- **stdin must be closed** (`< /dev/null`). Without it Codex printed "Reading additional
  input from stdin. Close stdin to start the turn." and waited until the time limit.

**agy 1.5.32** — usable only with a review profile:

- `--sandbox` alone does **not** stop writes inside the working folder: a `touch` in the
  repository succeeded (it was refused outside the folder). This matches the earlier
  `__pycache__` incident.
- `--mode plan` in headless mode refuses every command and every file read ("auto-denied")
  and ends the run with no output.
- The profile, passed per run with `--settings <file>`, changed nothing on disk when
  measured in plan mode:
  `--sandbox --mode plan --settings '{"permissions":{"allow":["read_file(*)","command(shasum)"],"deny":["write_file(*)"]}}'`.
  With it agy ran `shasum` and read the files, and a write through its own file tool was
  refused: "Matches user-configured deny rule". Rule syntax per the agy permissions
  documentation: `command()` matches a token prefix (`command(shasum)`, not
  `command(shasum *)`), `read_file(*)` matches all files, deny wins over allow.
- In plan mode, headless, any command outside the allow list ended the run with no output:
  3 of 4 live agy reviews on 2026-12-17 gave no verdict. Aaron's ruling (2026-12-17): run
  agy with `--sandbox --mode auto` and the same profile. Per the agy documentation, auto
  mode runs a command outside the allow list inside the sandbox (the working folder and
  temp folders, no network) instead of ending the run; the deny list and the
  `write_file(*)` deny still apply. A run with no output is still a failed review, never a
  PASS.
- In auto mode agy could still write inside its workspace, and with the repository as the
  workspace that included `.git`: a planted `core.fsmonitor` or filter setting would then
  run when the script's own git commands ran outside the sandbox. Three rounds of checks on
  `.git` files each exposed another path (2026-12-21), so the design changed instead
  (Aaron, 2026-12-21): agy runs from a fresh, empty temporary folder that holds none of the
  script's files, and the repository,
  `~/.claude/state/ac-review` and the git folders are granted only as `read_file` paths.
  Per the agy sandbox documentation, "Workspace folders and paths allowed under
  `write_file` are mounted read-write" and "Paths allowed under `read_file` are mounted
  read-only". Probed on a throwaway repository: `cat` and `git status` worked; `touch`, a
  redirect, `git config` and `git add` failed with "Operation not permitted"; agy's file
  tool was refused by the deny rule; every file was byte-identical afterwards; `curl` could
  not resolve a host. Remaining risk: the documentation says auto mode "automatically
  checks commands that need to run outside the sandbox so safe, reversible commands
  proceed"; none ran outside in the probes, and the deny list stays as the second line of
  defence.
- `--model 'Gemini 4 Neon (Medium)'` worked on 2026-12-17 and 2026-12-18. By 2026-12-20
  agy 1.5.32 no longer recognized that name ("is not recognized as a known model") and
  listed "Gemini Neon (Medium)" and other variants instead, so the script's default
  became "Gemini Neon (Medium)"; the script refused the run and recorded no verdict, as
  designed. Which Gemini variant to pin is a
  configuration value.

## Where it is built

`mitre-saf-skills` owns the skill and the hooks. The live copy of
`skills/project-ac-verify/SKILL.md` in `~/.claude` is newer than this repository's (lite
mode and GitHub cards are only in the live copy), and the live `ac-review-agent-block.sh`
differs in comments only. The two are merged here first; the change is then made here and
installed by copying, as for every hook.

## Test plan

- Stand-in `codex` and `agy` programs on `PATH` cover detection (not installed, not logged
  in, usable), the order, the fallback to `cross_family: none`, a malformed or empty
  answer (no verdict written, the review fails), a changed tree (the review fails), and
  that the prompt the CLI receives is byte-identical to `ac-review-prompt.sh`'s output.
- The gate's existing suites run unchanged, plus cases for a missing or stale
  cross-family verdict.
- Live proof: the second review round of heimdall2-lmnv.63, by both reviewers.

## Open items

1. The exact allow list for the agy profile, from the commands the review prompt names
   (`shasum`, `git diff`, `git show`, `git log`, `grep`, `cat`), each checked under the
   profile.
2. Which Gemini variant and effort to pin.
3. Measuring catch rates by reviewer family on real cards (open question 4 of the
   multi-runtime design).

## Revision of 2026-12-27: one independent reviewer, chosen by policy

Ruled by the owner on 2026-12-27. It replaces Decision items 1 and 5 above; items 2 to 4, 6 and 7 stand.

**Why.** On 2026-12-26 the owner ruled that on his machine a review is done by another model family, never by a
Claude subagent. The gate as built reads only the Claude reviewer's verdict, so a card reviewed by Codex could not be
resolved. And the design above assumed that the maker is Claude and that a second harness exists. A person who works
in Codex, or who has one harness only, could not use the skills. The owner's words: do not make it so strict; a user
may not have another harness, may use Codex and not Claude, and may not have PAL.

**The decision.**

1. **One reviewer decides a card, and it must be independent of the maker.** A reviewer from another model family is
   the preferred kind of independent. A fresh reviewer of the maker's own family is the fallback.
2. **The maker's family is a setting** (`AC_MAKER_FAMILY`: `anthropic`, `openai`, `google`), not an assumption.
3. **Reviewers are one table of subscription CLIs with their family:** Codex (`openai`), agy pinned to a Gemini model
   (`google`), and the Claude CLI (`anthropic`). A reviewer of the maker's own family is never the other-family
   reviewer. Nothing runs through PAL.
4. **One policy setting** (`AC_REVIEW_POLICY`), with three values:
   - `prefer-other`, the default: the first usable reviewer of another family. When none is usable the runner
     records that, and a fresh same-family review then counts.
   - `require-other`: only a PASS from another family opens the gate. When none is usable the gate says so; the
     owner can still resolve a gate himself, as before.
   - `same-family`: a fresh reviewer of the maker's own family, by choice. This is the gate as it worked before.
5. **The gate reads the review that the policy names.** The two verdict files stay (`<card>.verdict.json` from the
   harness's own reviewer, `<card>.xfamily.verdict.json` from the runner), so the hash-bound artifacts and the
   reviewer prompt do not change. Under `prefer-other` a same-family PASS counts only together with the runner's
   record that no other family was usable, so the maker cannot skip a usable reviewer.
6. **The ledger records** the policy, the reviewer, its family, and whether the review was same-family.
7. **Unchanged:** the maker never chooses the reviewer for one card, never writes or relays a verdict, and the
   reviewer sees the artifact the generator made. Lite mode has no reviewer.

**Where it is built.** Cards on epic `mitre-saf-skills-jp3`: `.5` (runner: maker family, reviewer table, policy),
`.6` (same-family review by the runner for a harness with no reviewer subagent), `.3` (gate), `.4` (skill text,
install, a live card). `.2` (the runner as first written) stands.

**Not decided here:** which Gemini variant agy pins (open item 2 above), and measuring catch rates by family (open
item 3).
