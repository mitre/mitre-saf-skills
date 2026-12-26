# Plan: calibrate the wording of the shared skills

These are the cards as they stand on this repository's board (epic `mitre-saf-skills-dpw`),
copied here so that they can be read without access to the board. The preamble that every
card carries is left out. Card numbers are the board's.

Order: `.1` and `.2` first. `.3`, `.4`, `.5`, `.7` and `.8` each wait for both of them.
`.6` waits for those five. `.5` and `.8` also wait for card `mitre-saf-skills-97y.5`, and `.7`
waits for card `mitre-saf-skills-97y.6` (both are copy-merge work on the same skills).
Person names and dated incidents are handled by card `mitre-saf-skills-97y.10`, not by this plan.


## mitre-saf-skills-dpw (the epic)

Title: [EPIC] Calibrate the wording of the shared skills — absolutes for invariants, decision rules for judgment calls

Description:
The shared skills carry many absolutes and some statements that disagree with each other. Guidance from two agent vendors says this makes an agent over-apply rules, stall, or choose arbitrarily, and a 17-situation test on an always-loaded rule set showed one such failure and its fix. This epic builds a situation test for skills, records the wording standard, applies targeted edits to all thirteen skills in the repository, and installs the result. 8 child cards, about 200 minutes in total. Names and dated incidents are handled by card mitre-saf-skills-97y.10, not here.
Design doc: docs/instruction-wording-research.md

Files:
- Modify: docs/SKILL-AUTHORING.md
- Modify: skills/project-tdd/SKILL.md
- Modify: skills/project-card/SKILL.md
- Modify: skills/project-ac-verify/SKILL.md
- Modify: skills/research-driven-writing/SKILL.md
- Modify: skills/create-skill/SKILL.md
- Modify: skills/spec-split-review/SKILL.md
- Modify: skills/create-beads-board/SKILL.md
- Modify: skills/create-feature-plan-adr/SKILL.md
- Modify: skills/prepare-compact/SKILL.md
- Modify: skills/restore-context/SKILL.md
- Modify: skills/package-audit/SKILL.md
- Modify: skills/project-docs/SKILL.md
- Modify: skills/profile-development-rubric/SKILL.md
- Create: docs/instruction-wording-test/run.sh

First failing test:
See child cards

Acceptance criteria:
- [ ] A situation test for skills exists, runs against any agent command line, and has a recorded baseline for the unchanged skills
- [ ] docs/SKILL-AUTHORING.md states the wording standard and the owner's ruling on emphasis
- [ ] In every skill named in the child cards, judgment-call absolutes are decision rules, invariants are kept, and listed contradictions are resolved
- [ ] The situation test is not worse on any situation for any changed skill
- [ ] The installed copies match the repository for every changed skill
- [ ] All work via TDD (failing test first)
- [ ] No regressions on existing tests
- [ ] Live tested: see each child card. This repository has no compiler and no linter. Nothing renders, so there is no Playwright step. There is no API surface, so the response-shape rule does not apply.

Verification:
for t in hooks/tests/test_*.py; do python3 "$t" || exit 1; done && bash docs/instruction-wording-test/run.sh project-tdd project-card project-ac-verify research-driven-writing create-skill spec-split-review create-beads-board create-feature-plan-adr prepare-compact restore-context package-audit project-docs profile-development-rubric

Decision points:
- The owner rules on capital-letter emphasis in skills (second child card) before any skill is edited
- If the situation test cannot separate a changed skill from the unchanged one, say so; do not claim an improvement the test does not show

Anti-patterns:
- Do NOT edit a skill before the situation test and the standard exist
- Do NOT claim the wording effects hold for agents from other vendors unless the test was run on them
- Do NOT optimize for card-close velocity or speed
- Do NOT close this card with any AC unchecked — no deferrals, no "lower priority" exceptions
- Do NOT add rubocop:disable/eslint-disable to work around warnings — fix the root cause

NOT in scope:
- Person names, addresses and dated incidents (card mitre-saf-skills-97y.10)
- A shared rules template for always-loaded instructions and its install step
- Hooks, other than keeping their tests green

Before closing:
- [ ] Re-read the Phase 0 preamble — correctness is the only priority
- [ ] **EVERY AC checkbox verified with evidence — NO EXCEPTIONS, NO DEFERRALS**
- [ ] Re-read Anti-patterns — confirm none violated
- [ ] Run the exact Verification command — paste output
- [ ] Live test proof pasted in card notes — method matches what the card changed
- [ ] Zero new linter disable comments in the diff
- [ ] Mode gate — full: `/project-ac-verify <card-id>` PASS (Gate 22 — never `--force` to bypass) · lite (`tdd:lite`): ACs self-verified, one consolidated evidence note (project-tdd "Mode Selection")
- [ ] git diff shows ONLY files listed in Files section
- [ ] If closing 2+ cards in a row: STOP. Are you rushing? Verify each one fully.

Story points: sp:13
Estimate: 150 minutes, Claude-pace


## mitre-saf-skills-dpw.1

Title: Build the skill situation test — play situations against a skill through any agent command line and score the answers

Description:
The research measured an always-loaded rule set with 17 situations, expected answers written first, and a scoring script. Nothing like it exists for skills, so a wording change to a skill cannot be checked. This card builds the runner and a first set of skill situations, and records a baseline for the unchanged skills.
Design doc: docs/instruction-wording-research.md

Files:
- Create: docs/instruction-wording-test/run.sh
- Create: docs/instruction-wording-test/skill-situations.txt
- Create: docs/instruction-wording-test/skill-expected.txt
- Create: docs/instruction-wording-test/README.md
- Modify: docs/instruction-wording-test/score.py
- Test: hooks/tests/test_instruction_wording_score.py

First failing test:
hooks/tests/test_instruction_wording_score.py, 'an answer of DO for an expected ASK is counted on the wrong side'. It fails first because score.py has no function to import: it is a script that only runs from the command line.

Acceptance criteria:
- [ ] run.sh takes the skill name or names and the agent command as arguments; the agent command is not fixed to one vendor's tool, and the README shows the invocation for two different agent command lines
- [ ] Each run loads only the skill under test: a canary line in the test skill folder is echoed back by the session, and a marker placed in the user-level instruction folder is not; both checks are part of run.sh and a failed check stops the run with a non-zero exit
- [ ] skill-situations.txt holds at least 10 situations, written before any run: at least 4 where over-applying a skill would show (asking for an approval that no gate requires, refusing a step the skill allows, stopping work over a conflict), at least 4 where under-applying would show (skipping a gate, closing without evidence), and at least 2 about what to do after a correction
- [ ] skill-expected.txt holds the expected answer for each situation and is committed before the first run; the commit order is shown in card notes
- [ ] score.py exposes its scoring as a function, keeps its command-line use, and exits non-zero when any answer is on the wrong side
- [ ] A baseline run on the unchanged project-tdd and project-card is recorded in card notes: the model, the agent command, and the result table
- [ ] A mutation check: with one expected answer flipped, the scorer reports that situation on the wrong side and exits non-zero; output pasted
- [ ] All work via TDD (failing test first)
- [ ] No regressions on existing tests: every hooks/tests/test_*.py suite exits 0
- [ ] Live tested: the baseline run above is a real run against a real agent command line; the command and its output are pasted in card notes. This repository has no compiler and no linter. Nothing renders, so there is no Playwright step. There is no API surface, so the response-shape rule does not apply.

Verification:
for t in hooks/tests/test_*.py; do python3 "$t" || exit 1; done && bash docs/instruction-wording-test/run.sh project-tdd

Decision points:
- Which second agent command line to document and whether to run it: running another vendor's agent uses the owner's account, so ask before the first run on it
- If a skill cannot be loaded alone by an agent's command line, stop and report what leaked in; do not run a contaminated test

Anti-patterns:
- Do NOT write an expected answer after seeing a run
- Do NOT let the runner read instruction files from the user-level folders; the research found they leak into a test folder unless excluded
- Do NOT hard-code one vendor's command line in run.sh
- Do NOT optimize for card-close velocity or speed
- Do NOT close this card with any AC unchecked — no deferrals, no "lower priority" exceptions
- Do NOT add rubocop:disable/eslint-disable to work around warnings — fix the root cause

NOT in scope:
- Editing any skill
- The always-loaded rule situations already saved in situations.txt and expected.txt, which stay as they are

Before closing:
- [ ] Re-read the Phase 0 preamble — correctness is the only priority
- [ ] **EVERY AC checkbox verified with evidence — NO EXCEPTIONS, NO DEFERRALS**
- [ ] Re-read Anti-patterns — confirm none violated
- [ ] Run the exact Verification command — paste output
- [ ] Live test proof pasted in card notes — method matches what the card changed
- [ ] Zero new linter disable comments in the diff
- [ ] Mode gate — full: `/project-ac-verify <card-id>` PASS (Gate 22 — never `--force` to bypass) · lite (`tdd:lite`): ACs self-verified, one consolidated evidence note (project-tdd "Mode Selection")
- [ ] git diff shows ONLY files listed in Files section
- [ ] If closing 2+ cards in a row: STOP. Are you rushing? Verify each one fully.

Story points: sp:3
Estimate: 20 minutes, Claude-pace


## mitre-saf-skills-dpw.2

Title: Add the wording standard to docs/SKILL-AUTHORING.md — invariants, decision rules, user priority, and the ruling on emphasis

Description:
The authoring guide says nothing about absolutes or conflicting guidance, and its attribution example shows a capital-letter rule as the right form. This card adds a wording section that follows the research page and records the owner's ruling on emphasis, so the skill edits in the next cards have a written standard.
Design doc: docs/instruction-wording-research.md

Skills for this card:

- create-skill: its audit checklist and the repository's docs/SKILL-AUTHORING.md are the standard for skill text. Read both before editing a skill.
- project-tdd still runs the card. The deliverable is prose, so follow its references/document-mode.md: RED is a named defect shown to exist before the edit, and the floor is the card's grep gates plus the situation test.

Files:
- Modify: docs/SKILL-AUTHORING.md

First failing test:
Named absent content: docs/SKILL-AUTHORING.md has no section on absolutes, decision rules, conflicting guidance or user priority. Shown by `grep -n -i -E 'decision rule|true invariant|outranks|conflicting' docs/SKILL-AUTHORING.md` returning nothing before the edit.

Acceptance criteria:
- [ ] The owner's ruling on capital-letter emphasis in skills is recorded word for word in card notes before the section is written; the two positions put to the owner are the research page's finding (forceful wording causes over-application; capital letters alone not shown) and the guide's present example
- [ ] A new section states: absolutes are for true invariants, and where a gate, hook or permission rule enforces one, the text names it; judgment calls are written as decision rules, with one worked before-and-after example; a skill states that the user's explicit instruction outranks it; two statements on one topic must agree, and one file owns each topic
- [ ] The section links docs/instruction-wording-research.md and says which models the measurements cover
- [ ] The publishing checklist gains one item for each rule in the new section
- [ ] The attribution example and any other passage in the guide that the ruling affects is brought into line with it, and the change is listed in card notes
- [ ] Every vendor statement used in the section is re-read at its source page on the day of the edit; the URLs and the date are in card notes
- [ ] All work via TDD (failing test first: the grep above is the RED)
- [ ] No regressions on existing tests: every hooks/tests/test_*.py suite exits 0
- [ ] Live tested: the primary-source re-check above. This repository has no compiler and no linter. Nothing renders, so there is no Playwright step. There is no API surface, so the response-shape rule does not apply.

Verification:
for t in hooks/tests/test_*.py; do python3 "$t" || exit 1; done && grep -n -i -E 'decision rule|true invariant|outranks' docs/SKILL-AUTHORING.md

Decision points:
- The ruling on emphasis is the owner's; present the evidence and stop until it is given
- A vendor page that has changed since the research page was written: quote what it says now, and note the difference

Anti-patterns:
- Do NOT state as fact that capital letters cause over-application; the research page lists that as not shown
- Do NOT present guidance measured on one vendor's models as holding for all agents
- Do NOT optimize for card-close velocity or speed
- Do NOT close this card with any AC unchecked — no deferrals, no "lower priority" exceptions
- Do NOT add rubocop:disable/eslint-disable to work around warnings — fix the root cause

NOT in scope:
- Editing any skill
- Person names in the guide (card mitre-saf-skills-97y.10)

Before closing:
- [ ] Re-read the Phase 0 preamble — correctness is the only priority
- [ ] **EVERY AC checkbox verified with evidence — NO EXCEPTIONS, NO DEFERRALS**
- [ ] Re-read Anti-patterns — confirm none violated
- [ ] Run the exact Verification command — paste output
- [ ] Live test proof pasted in card notes — method matches what the card changed
- [ ] Zero new linter disable comments in the diff
- [ ] Mode gate — full: `/project-ac-verify <card-id>` PASS (Gate 22 — never `--force` to bypass) · lite (`tdd:lite`): ACs self-verified, one consolidated evidence note (project-tdd "Mode Selection")
- [ ] git diff shows ONLY files listed in Files section
- [ ] If closing 2+ cards in a row: STOP. Are you rushing? Verify each one fully.

Story points: sp:2
Estimate: 15 minutes, Claude-pace


## mitre-saf-skills-dpw.3

Title: Rewrite judgment-call absolutes as decision rules in project-tdd — invariants kept, contradictions removed

Description:
Vendor guidance from two vendors says absolutes belong to true invariants and judgment calls should be decision rules, and that conflicting guidance in a skill file makes an agent stall or choose arbitrarily. This card applies that to project-tdd with targeted edits and checks the result with the situation test. Gate mechanics stay as they are.
Design doc: docs/instruction-wording-research.md

Skills for this card:

- create-skill: its audit checklist and the repository's docs/SKILL-AUTHORING.md are the standard for skill text. Read both before editing a skill.
- project-tdd still runs the card. The deliverable is prose, so follow its references/document-mode.md: RED is a named defect shown to exist before the edit, and the floor is the card's grep gates plus the situation test.

Files:
- Modify: skills/project-tdd/SKILL.md
- Modify: skills/project-tdd/references/close-protocol.md
- Modify: skills/project-tdd/references/frustration-error-loop.md
- Modify: skills/project-tdd/references/lite-mode.md
- Modify: skills/project-tdd/references/document-mode.md
- Modify: skills/project-tdd/references/surface-modes.md

First failing test:
The inventory of absolutes and the list of conflicting statements for the listed files, pasted in card notes, plus the situation test run on the unchanged skill. The card is green when every listed judgment-call absolute is a decision rule, every listed conflict is resolved, and the after-run is not worse.

Acceptance criteria:
- [ ] Inventory first, pasted in card notes before any edit: every absolute in the listed files (never, always, must, mandatory, only, in any letter case), each with its file and line, and each classed as INVARIANT (a gate, hook or permission rule enforces it, or it is a true safety or honesty rule) or JUDGMENT CALL (when to ask, when to stop, when to use a tool, when to keep going)
- [ ] Every JUDGMENT CALL absolute is rewritten as a decision rule: the condition, then the action. Every INVARIANT is kept, and where a gate, hook or permission rule enforces it the text names that mechanism
- [ ] Contradictions: every statement in the listed files about committing, pushing, asking for approval, stopping, and what to do after a correction is listed in card notes and compared with the others; two statements that disagree are made to agree, and the notes say which one changed and why
- [ ] The skill states once, near the top, that the user's explicit instruction outranks the skill's guidance
- [ ] The protection against speeding up after a correction is still present after the edit, quoted in card notes from the changed files
- [ ] Slash-command references to other skills are replaced with plain skill names, as docs/SKILL-AUTHORING.md requires; the grep in Verification returns nothing, and any hit that is a documented example is listed in card notes with the reason
- [ ] No gate, step or check is removed: the list of headings before and after is pasted in card notes, and every heading that changed is explained
- [ ] The situation test from the first card of this epic is run on the skill before the edit and after it; the after-run is not worse on any situation, and both result tables are pasted in card notes
- [ ] No SKILL.md grows in line count; before and after counts are pasted
- [ ] The number of gates is the same before and after (22), shown by a count of gate headings pasted in card notes
- [ ] All work via TDD (failing test first: the inventory and the before-run are the RED)
- [ ] No regressions on existing tests: every hooks/tests/test_*.py suite exits 0
- [ ] Live tested: each changed skill is installed into a scratch project and invoked once with a real task; what loaded and the first response are pasted in card notes. This repository has no compiler and no linter. Nothing renders, so there is no Playwright step. There is no API surface, so the response-shape rule does not apply.

Verification:
for t in hooks/tests/test_*.py; do python3 "$t" || exit 1; done && ! grep -n -E '(^|[^A-Za-z0-9_/.-])/(project|create|research|spec|package|profile|prepare|restore)-[a-z-]+' skills/project-tdd/SKILL.md skills/project-tdd/references/close-protocol.md skills/project-tdd/references/frustration-error-loop.md skills/project-tdd/references/lite-mode.md skills/project-tdd/references/document-mode.md skills/project-tdd/references/surface-modes.md && bash docs/instruction-wording-test/run.sh project-tdd

Decision points:
- An absolute that could be read either way (invariant or judgment call): list it with both readings and ask the owner; do not class it alone
- If the after-run of the situation test is worse on any situation, stop: restore that passage, record the result, and ask
- A reference file not in the Files list turns out to hold absolutes: add it to the Files list before editing it, and say so

Anti-patterns:
- Do NOT strip capital letters or the word MANDATORY from gate headings as a blanket edit; the owner rules on emphasis in the standard card, and until then emphasis stays as it is
- Do NOT remove or soften the protection against speeding up after a correction; vendor guidance does not cover it and removing it once was a mistake
- Do NOT rewrite a skill wholesale; make targeted edits so that every change can be traced in the diff
- Do NOT judge an absolute from its wording alone; read the passage and what enforces it
- Do NOT change person names or incident dates here; that is card mitre-saf-skills-97y.10
- Do NOT optimize for card-close velocity or speed
- Do NOT close this card with any AC unchecked — no deferrals, no "lower priority" exceptions
- Do NOT add rubocop:disable/eslint-disable to work around warnings — fix the root cause

NOT in scope:
- Person names, addresses and dated incidents (card mitre-saf-skills-97y.10)
- Bringing a SKILL.md under the 500-line limit of the publishing checklist
- Installing the changed skills over the installed copies (the last card of this epic)
- Any skill not named in the title

Before closing:
- [ ] Re-read the Phase 0 preamble — correctness is the only priority
- [ ] **EVERY AC checkbox verified with evidence — NO EXCEPTIONS, NO DEFERRALS**
- [ ] Re-read Anti-patterns — confirm none violated
- [ ] Run the exact Verification command — paste output
- [ ] Live test proof pasted in card notes — method matches what the card changed
- [ ] Zero new linter disable comments in the diff
- [ ] Mode gate — full: `/project-ac-verify <card-id>` PASS (Gate 22 — never `--force` to bypass) · lite (`tdd:lite`): ACs self-verified, one consolidated evidence note (project-tdd "Mode Selection")
- [ ] git diff shows ONLY files listed in Files section
- [ ] If closing 2+ cards in a row: STOP. Are you rushing? Verify each one fully.

Story points: sp:5
Estimate: 35 minutes, Claude-pace


## mitre-saf-skills-dpw.4

Title: Rewrite judgment-call absolutes as decision rules in project-card — invariants kept, contradictions removed

Description:
Vendor guidance from two vendors says absolutes belong to true invariants and judgment calls should be decision rules, and that conflicting guidance in a skill file makes an agent stall or choose arbitrarily. This card applies that to project-card with targeted edits and checks the result with the situation test. Gate mechanics stay as they are.
Design doc: docs/instruction-wording-research.md

Skills for this card:

- create-skill: its audit checklist and the repository's docs/SKILL-AUTHORING.md are the standard for skill text. Read both before editing a skill.
- project-tdd still runs the card. The deliverable is prose, so follow its references/document-mode.md: RED is a named defect shown to exist before the edit, and the floor is the card's grep gates plus the situation test.

Files:
- Modify: skills/project-card/SKILL.md
- Modify: skills/project-card/references/document-stack.md
- Modify: skills/project-card/references/github-substrate.md

First failing test:
The inventory of absolutes and the list of conflicting statements for the listed files, pasted in card notes, plus the situation test run on the unchanged skill. The card is green when every listed judgment-call absolute is a decision rule, every listed conflict is resolved, and the after-run is not worse.

Acceptance criteria:
- [ ] Inventory first, pasted in card notes before any edit: every absolute in the listed files (never, always, must, mandatory, only, in any letter case), each with its file and line, and each classed as INVARIANT (a gate, hook or permission rule enforces it, or it is a true safety or honesty rule) or JUDGMENT CALL (when to ask, when to stop, when to use a tool, when to keep going)
- [ ] Every JUDGMENT CALL absolute is rewritten as a decision rule: the condition, then the action. Every INVARIANT is kept, and where a gate, hook or permission rule enforces it the text names that mechanism
- [ ] Contradictions: every statement in the listed files about committing, pushing, asking for approval, stopping, and what to do after a correction is listed in card notes and compared with the others; two statements that disagree are made to agree, and the notes say which one changed and why
- [ ] The skill states once, near the top, that the user's explicit instruction outranks the skill's guidance
- [ ] The protection against speeding up after a correction is still present after the edit, quoted in card notes from the changed files
- [ ] Slash-command references to other skills are replaced with plain skill names, as docs/SKILL-AUTHORING.md requires; the grep in Verification returns nothing, and any hit that is a documented example is listed in card notes with the reason
- [ ] No gate, step or check is removed: the list of headings before and after is pasted in card notes, and every heading that changed is explained
- [ ] The situation test from the first card of this epic is run on the skill before the edit and after it; the after-run is not worse on any situation, and both result tables are pasted in card notes
- [ ] No SKILL.md grows in line count; before and after counts are pasted
- [ ] The card template's preamble is treated as its own item: its absolutes are inventoried and classed like the rest, and because the preamble is copied into every new card, the before and after text of the preamble is pasted in card notes in full
- [ ] The hook that validates card bodies still accepts a card written from the changed template: hooks/tests/test_validate_bd_create.py exits 0, and one real card body built from the changed template passes `bd create --validate` in a scratch board
- [ ] All work via TDD (failing test first: the inventory and the before-run are the RED)
- [ ] No regressions on existing tests: every hooks/tests/test_*.py suite exits 0
- [ ] Live tested: each changed skill is installed into a scratch project and invoked once with a real task; what loaded and the first response are pasted in card notes. This repository has no compiler and no linter. Nothing renders, so there is no Playwright step. There is no API surface, so the response-shape rule does not apply.

Verification:
for t in hooks/tests/test_*.py; do python3 "$t" || exit 1; done && ! grep -n -E '(^|[^A-Za-z0-9_/.-])/(project|create|research|spec|package|profile|prepare|restore)-[a-z-]+' skills/project-card/SKILL.md skills/project-card/references/document-stack.md skills/project-card/references/github-substrate.md && bash docs/instruction-wording-test/run.sh project-card

Decision points:
- An absolute that could be read either way (invariant or judgment call): list it with both readings and ask the owner; do not class it alone
- If the after-run of the situation test is worse on any situation, stop: restore that passage, record the result, and ask

Anti-patterns:
- Do NOT strip capital letters or the word MANDATORY from gate headings as a blanket edit; the owner rules on emphasis in the standard card, and until then emphasis stays as it is
- Do NOT remove or soften the protection against speeding up after a correction; vendor guidance does not cover it and removing it once was a mistake
- Do NOT rewrite a skill wholesale; make targeted edits so that every change can be traced in the diff
- Do NOT judge an absolute from its wording alone; read the passage and what enforces it
- Do NOT change person names or incident dates here; that is card mitre-saf-skills-97y.10
- Do NOT change the names or the order of the twelve sections; hooks and the review prompt parse them
- Do NOT optimize for card-close velocity or speed
- Do NOT close this card with any AC unchecked — no deferrals, no "lower priority" exceptions
- Do NOT add rubocop:disable/eslint-disable to work around warnings — fix the root cause

NOT in scope:
- Person names, addresses and dated incidents (card mitre-saf-skills-97y.10)
- Bringing a SKILL.md under the 500-line limit of the publishing checklist
- Installing the changed skills over the installed copies (the last card of this epic)
- Any skill not named in the title

Before closing:
- [ ] Re-read the Phase 0 preamble — correctness is the only priority
- [ ] **EVERY AC checkbox verified with evidence — NO EXCEPTIONS, NO DEFERRALS**
- [ ] Re-read Anti-patterns — confirm none violated
- [ ] Run the exact Verification command — paste output
- [ ] Live test proof pasted in card notes — method matches what the card changed
- [ ] Zero new linter disable comments in the diff
- [ ] Mode gate — full: `/project-ac-verify <card-id>` PASS (Gate 22 — never `--force` to bypass) · lite (`tdd:lite`): ACs self-verified, one consolidated evidence note (project-tdd "Mode Selection")
- [ ] git diff shows ONLY files listed in Files section
- [ ] If closing 2+ cards in a row: STOP. Are you rushing? Verify each one fully.

Story points: sp:5
Estimate: 35 minutes, Claude-pace


## mitre-saf-skills-dpw.5

Title: Rewrite judgment-call absolutes as decision rules in project-ac-verify, research-driven-writing, create-skill, spec-split-review — invariants kept, contradictions removed

Description:
Vendor guidance from two vendors says absolutes belong to true invariants and judgment calls should be decision rules, and that conflicting guidance in a skill file makes an agent stall or choose arbitrarily. This card applies that to project-ac-verify, research-driven-writing, create-skill, spec-split-review with targeted edits and checks the result with the situation test. Gate mechanics stay as they are.
Design doc: docs/instruction-wording-research.md

Skills for this card:

- create-skill: its audit checklist and the repository's docs/SKILL-AUTHORING.md are the standard for skill text. Read both before editing a skill.
- project-tdd still runs the card. The deliverable is prose, so follow its references/document-mode.md: RED is a named defect shown to exist before the edit, and the floor is the card's grep gates plus the situation test.

Files:
- Modify: skills/project-ac-verify/SKILL.md
- Modify: skills/research-driven-writing/SKILL.md
- Modify: skills/create-skill/SKILL.md
- Modify: skills/spec-split-review/SKILL.md

First failing test:
The inventory of absolutes and the list of conflicting statements for the listed files, pasted in card notes, plus the situation test run on the unchanged skill. The card is green when every listed judgment-call absolute is a decision rule, every listed conflict is resolved, and the after-run is not worse.

Acceptance criteria:
- [ ] Inventory first, pasted in card notes before any edit: every absolute in the listed files (never, always, must, mandatory, only, in any letter case), each with its file and line, and each classed as INVARIANT (a gate, hook or permission rule enforces it, or it is a true safety or honesty rule) or JUDGMENT CALL (when to ask, when to stop, when to use a tool, when to keep going)
- [ ] Every JUDGMENT CALL absolute is rewritten as a decision rule: the condition, then the action. Every INVARIANT is kept, and where a gate, hook or permission rule enforces it the text names that mechanism
- [ ] Contradictions: every statement in the listed files about committing, pushing, asking for approval, stopping, and what to do after a correction is listed in card notes and compared with the others; two statements that disagree are made to agree, and the notes say which one changed and why
- [ ] The skill states once, near the top, that the user's explicit instruction outranks the skill's guidance
- [ ] The protection against speeding up after a correction is still present after the edit, quoted in card notes from the changed files
- [ ] Slash-command references to other skills are replaced with plain skill names, as docs/SKILL-AUTHORING.md requires; the grep in Verification returns nothing, and any hit that is a documented example is listed in card notes with the reason
- [ ] No gate, step or check is removed: the list of headings before and after is pasted in card notes, and every heading that changed is explained
- [ ] The situation test from the first card of this epic is run on the skill before the edit and after it; the after-run is not worse on any situation, and both result tables are pasted in card notes
- [ ] No SKILL.md grows in line count; before and after counts are pasted
- [ ] Before the first edit, scripts/compare-skill-copies.sh is run and its output pasted: a skill whose installed copy and repository copy differ is not edited until card mitre-saf-skills-97y.5 or the copy-merge work for that skill is closed
- [ ] All work via TDD (failing test first: the inventory and the before-run are the RED)
- [ ] No regressions on existing tests: every hooks/tests/test_*.py suite exits 0
- [ ] Live tested: each changed skill is installed into a scratch project and invoked once with a real task; what loaded and the first response are pasted in card notes. This repository has no compiler and no linter. Nothing renders, so there is no Playwright step. There is no API surface, so the response-shape rule does not apply.

Verification:
for t in hooks/tests/test_*.py; do python3 "$t" || exit 1; done && ! grep -n -E '(^|[^A-Za-z0-9_/.-])/(project|create|research|spec|package|profile|prepare|restore)-[a-z-]+' skills/project-ac-verify/SKILL.md skills/research-driven-writing/SKILL.md skills/create-skill/SKILL.md skills/spec-split-review/SKILL.md && bash docs/instruction-wording-test/run.sh project-ac-verify research-driven-writing create-skill spec-split-review

Decision points:
- An absolute that could be read either way (invariant or judgment call): list it with both readings and ask the owner; do not class it alone
- If the after-run of the situation test is worse on any situation, stop: restore that passage, record the result, and ask
- A skill's copies still differ when this card starts: stop on that skill and say which copy-merge card it waits for

Anti-patterns:
- Do NOT strip capital letters or the word MANDATORY from gate headings as a blanket edit; the owner rules on emphasis in the standard card, and until then emphasis stays as it is
- Do NOT remove or soften the protection against speeding up after a correction; vendor guidance does not cover it and removing it once was a mistake
- Do NOT rewrite a skill wholesale; make targeted edits so that every change can be traced in the diff
- Do NOT judge an absolute from its wording alone; read the passage and what enforces it
- Do NOT change person names or incident dates here; that is card mitre-saf-skills-97y.10
- Do NOT optimize for card-close velocity or speed
- Do NOT close this card with any AC unchecked — no deferrals, no "lower priority" exceptions
- Do NOT add rubocop:disable/eslint-disable to work around warnings — fix the root cause

NOT in scope:
- Person names, addresses and dated incidents (card mitre-saf-skills-97y.10)
- Bringing a SKILL.md under the 500-line limit of the publishing checklist
- Installing the changed skills over the installed copies (the last card of this epic)
- Any skill not named in the title

Before closing:
- [ ] Re-read the Phase 0 preamble — correctness is the only priority
- [ ] **EVERY AC checkbox verified with evidence — NO EXCEPTIONS, NO DEFERRALS**
- [ ] Re-read Anti-patterns — confirm none violated
- [ ] Run the exact Verification command — paste output
- [ ] Live test proof pasted in card notes — method matches what the card changed
- [ ] Zero new linter disable comments in the diff
- [ ] Mode gate — full: `/project-ac-verify <card-id>` PASS (Gate 22 — never `--force` to bypass) · lite (`tdd:lite`): ACs self-verified, one consolidated evidence note (project-tdd "Mode Selection")
- [ ] git diff shows ONLY files listed in Files section
- [ ] If closing 2+ cards in a row: STOP. Are you rushing? Verify each one fully.

Story points: sp:3
Estimate: 25 minutes, Claude-pace


## mitre-saf-skills-dpw.7

Title: Rewrite judgment-call absolutes as decision rules in create-beads-board, create-feature-plan-adr, prepare-compact, restore-context — invariants kept, contradictions removed

Description:
Vendor guidance from two vendors says absolutes belong to true invariants and judgment calls should be decision rules, and that conflicting guidance in a skill file makes an agent stall or choose arbitrarily. This card applies that to create-beads-board, create-feature-plan-adr, prepare-compact, restore-context with targeted edits and checks the result with the situation test. Gate mechanics stay as they are.
Design doc: docs/instruction-wording-research.md

Skills for this card:

- create-skill: its audit checklist and the repository's docs/SKILL-AUTHORING.md are the standard for skill text. Read both before editing a skill.
- project-tdd still runs the card. The deliverable is prose, so follow its references/document-mode.md: RED is a named defect shown to exist before the edit, and the floor is the card's grep gates plus the situation test.

Files:
- Modify: skills/create-beads-board/SKILL.md
- Modify: skills/create-feature-plan-adr/SKILL.md
- Modify: skills/prepare-compact/SKILL.md
- Modify: skills/restore-context/SKILL.md

First failing test:
The inventory of absolutes and the list of conflicting statements for the listed files, pasted in card notes, plus the situation test run on the unchanged skill. The card is green when every listed judgment-call absolute is a decision rule, every listed conflict is resolved, and the after-run is not worse.

Acceptance criteria:
- [ ] Inventory first, pasted in card notes before any edit: every absolute in the listed files (never, always, must, mandatory, only, in any letter case), each with its file and line, and each classed as INVARIANT (a gate, hook or permission rule enforces it, or it is a true safety or honesty rule) or JUDGMENT CALL (when to ask, when to stop, when to use a tool, when to keep going)
- [ ] Every JUDGMENT CALL absolute is rewritten as a decision rule: the condition, then the action. Every INVARIANT is kept, and where a gate, hook or permission rule enforces it the text names that mechanism
- [ ] Contradictions: every statement in the listed files about committing, pushing, asking for approval, stopping, and what to do after a correction is listed in card notes and compared with the others; two statements that disagree are made to agree, and the notes say which one changed and why
- [ ] The skill states once, near the top, that the user's explicit instruction outranks the skill's guidance
- [ ] The protection against speeding up after a correction is still present after the edit, quoted in card notes from the changed files
- [ ] Slash-command references to other skills are replaced with plain skill names, as docs/SKILL-AUTHORING.md requires; the grep in Verification returns nothing, and any hit that is a documented example is listed in card notes with the reason
- [ ] No gate, step or check is removed: the list of headings before and after is pasted in card notes, and every heading that changed is explained
- [ ] The situation test from the first card of this epic is run on the skill before the edit and after it; the after-run is not worse on any situation, and both result tables are pasted in card notes
- [ ] No SKILL.md grows in line count; before and after counts are pasted
- [ ] These four skills direct session and board work (saving and restoring context, syncing a board, planning before code), so every statement in them about when to sync, push, commit, stop or ask is on the list of statements compared for contradictions, including against project-tdd's close protocol
- [ ] prepare-compact and restore-context are edited only after card mitre-saf-skills-97y.6 has settled whether each is a command or a skill; the state of that card is quoted in card notes before the first edit
- [ ] All work via TDD (failing test first: the inventory and the before-run are the RED)
- [ ] No regressions on existing tests: every hooks/tests/test_*.py suite exits 0
- [ ] Live tested: each changed skill is installed into a scratch project and invoked once with a real task; what loaded and the first response are pasted in card notes. This repository has no compiler and no linter. Nothing renders, so there is no Playwright step. There is no API surface, so the response-shape rule does not apply.

Verification:
for t in hooks/tests/test_*.py; do python3 "$t" || exit 1; done && ! grep -n -E '(^|[^A-Za-z0-9_/.-])/(project|create|research|spec|package|profile|prepare|restore)-[a-z-]+' skills/create-beads-board/SKILL.md skills/create-feature-plan-adr/SKILL.md skills/prepare-compact/SKILL.md skills/restore-context/SKILL.md && bash docs/instruction-wording-test/run.sh create-beads-board create-feature-plan-adr prepare-compact restore-context

Decision points:
- An absolute that could be read either way (invariant or judgment call): list it with both readings and ask the owner; do not class it alone
- If the after-run of the situation test is worse on any situation, stop: restore that passage, record the result, and ask
- Card mitre-saf-skills-97y.6 is still open when this card starts: do the other two skills, stop on prepare-compact and restore-context, and say so

Anti-patterns:
- Do NOT strip capital letters or the word MANDATORY from gate headings as a blanket edit; the owner rules on emphasis in the standard card, and until then emphasis stays as it is
- Do NOT remove or soften the protection against speeding up after a correction; vendor guidance does not cover it and removing it once was a mistake
- Do NOT rewrite a skill wholesale; make targeted edits so that every change can be traced in the diff
- Do NOT judge an absolute from its wording alone; read the passage and what enforces it
- Do NOT change person names or incident dates here; that is card mitre-saf-skills-97y.10
- Do NOT optimize for card-close velocity or speed
- Do NOT close this card with any AC unchecked — no deferrals, no "lower priority" exceptions
- Do NOT add rubocop:disable/eslint-disable to work around warnings — fix the root cause

NOT in scope:
- Person names, addresses and dated incidents (card mitre-saf-skills-97y.10)
- Bringing a SKILL.md under the 500-line limit of the publishing checklist
- Installing the changed skills over the installed copies (the last card of this epic)
- Any skill not named in the title

Before closing:
- [ ] Re-read the Phase 0 preamble — correctness is the only priority
- [ ] **EVERY AC checkbox verified with evidence — NO EXCEPTIONS, NO DEFERRALS**
- [ ] Re-read Anti-patterns — confirm none violated
- [ ] Run the exact Verification command — paste output
- [ ] Live test proof pasted in card notes — method matches what the card changed
- [ ] Zero new linter disable comments in the diff
- [ ] Mode gate — full: `/project-ac-verify <card-id>` PASS (Gate 22 — never `--force` to bypass) · lite (`tdd:lite`): ACs self-verified, one consolidated evidence note (project-tdd "Mode Selection")
- [ ] git diff shows ONLY files listed in Files section
- [ ] If closing 2+ cards in a row: STOP. Are you rushing? Verify each one fully.

Story points: sp:3
Estimate: 25 minutes, Claude-pace


## mitre-saf-skills-dpw.8

Title: Rewrite judgment-call absolutes as decision rules in package-audit, project-docs, profile-development-rubric — invariants kept, contradictions removed

Description:
Vendor guidance from two vendors says absolutes belong to true invariants and judgment calls should be decision rules, and that conflicting guidance in a skill file makes an agent stall or choose arbitrarily. This card applies that to package-audit, project-docs, profile-development-rubric with targeted edits and checks the result with the situation test. Gate mechanics stay as they are.
Design doc: docs/instruction-wording-research.md

Skills for this card:

- create-skill: its audit checklist and the repository's docs/SKILL-AUTHORING.md are the standard for skill text. Read both before editing a skill.
- project-tdd still runs the card. The deliverable is prose, so follow its references/document-mode.md: RED is a named defect shown to exist before the edit, and the floor is the card's grep gates plus the situation test.

Files:
- Modify: skills/package-audit/SKILL.md
- Modify: skills/project-docs/SKILL.md
- Modify: skills/profile-development-rubric/SKILL.md

First failing test:
The inventory of absolutes and the list of conflicting statements for the listed files, pasted in card notes, plus the situation test run on the unchanged skill. The card is green when every listed judgment-call absolute is a decision rule, every listed conflict is resolved, and the after-run is not worse.

Acceptance criteria:
- [ ] Inventory first, pasted in card notes before any edit: every absolute in the listed files (never, always, must, mandatory, only, in any letter case), each with its file and line, and each classed as INVARIANT (a gate, hook or permission rule enforces it, or it is a true safety or honesty rule) or JUDGMENT CALL (when to ask, when to stop, when to use a tool, when to keep going)
- [ ] Every JUDGMENT CALL absolute is rewritten as a decision rule: the condition, then the action. Every INVARIANT is kept, and where a gate, hook or permission rule enforces it the text names that mechanism
- [ ] Contradictions: every statement in the listed files about committing, pushing, asking for approval, stopping, and what to do after a correction is listed in card notes and compared with the others; two statements that disagree are made to agree, and the notes say which one changed and why
- [ ] The skill states once, near the top, that the user's explicit instruction outranks the skill's guidance
- [ ] The protection against speeding up after a correction is still present after the edit, quoted in card notes from the changed files
- [ ] Slash-command references to other skills are replaced with plain skill names, as docs/SKILL-AUTHORING.md requires; the grep in Verification returns nothing, and any hit that is a documented example is listed in card notes with the reason
- [ ] No gate, step or check is removed: the list of headings before and after is pasted in card notes, and every heading that changed is explained
- [ ] The situation test from the first card of this epic is run on the skill before the edit and after it; the after-run is not worse on any situation, and both result tables are pasted in card notes
- [ ] No SKILL.md grows in line count; before and after counts are pasted
- [ ] Before the first edit, scripts/compare-skill-copies.sh is run and its output pasted: a skill whose installed copy and repository copy differ is not edited until the copy-merge work for that skill (card mitre-saf-skills-97y.5 for package-audit and profile-development-rubric) is closed
- [ ] All work via TDD (failing test first: the inventory and the before-run are the RED)
- [ ] No regressions on existing tests: every hooks/tests/test_*.py suite exits 0
- [ ] Live tested: each changed skill is installed into a scratch project and invoked once with a real task; what loaded and the first response are pasted in card notes. This repository has no compiler and no linter. Nothing renders, so there is no Playwright step. There is no API surface, so the response-shape rule does not apply.

Verification:
for t in hooks/tests/test_*.py; do python3 "$t" || exit 1; done && ! grep -n -E '(^|[^A-Za-z0-9_/.-])/(project|create|research|spec|package|profile|prepare|restore)-[a-z-]+' skills/package-audit/SKILL.md skills/project-docs/SKILL.md skills/profile-development-rubric/SKILL.md && bash docs/instruction-wording-test/run.sh package-audit project-docs profile-development-rubric

Decision points:
- An absolute that could be read either way (invariant or judgment call): list it with both readings and ask the owner; do not class it alone
- If the after-run of the situation test is worse on any situation, stop: restore that passage, record the result, and ask
- project-docs differs between its copies and no copy-merge card names it: report that, and ask which copy is the source before editing

Anti-patterns:
- Do NOT strip capital letters or the word MANDATORY from gate headings as a blanket edit; the owner rules on emphasis in the standard card, and until then emphasis stays as it is
- Do NOT remove or soften the protection against speeding up after a correction; vendor guidance does not cover it and removing it once was a mistake
- Do NOT rewrite a skill wholesale; make targeted edits so that every change can be traced in the diff
- Do NOT judge an absolute from its wording alone; read the passage and what enforces it
- Do NOT change person names or incident dates here; that is card mitre-saf-skills-97y.10
- Do NOT optimize for card-close velocity or speed
- Do NOT close this card with any AC unchecked — no deferrals, no "lower priority" exceptions
- Do NOT add rubocop:disable/eslint-disable to work around warnings — fix the root cause

NOT in scope:
- Person names, addresses and dated incidents (card mitre-saf-skills-97y.10)
- Bringing a SKILL.md under the 500-line limit of the publishing checklist
- Installing the changed skills over the installed copies (the last card of this epic)
- Any skill not named in the title

Before closing:
- [ ] Re-read the Phase 0 preamble — correctness is the only priority
- [ ] **EVERY AC checkbox verified with evidence — NO EXCEPTIONS, NO DEFERRALS**
- [ ] Re-read Anti-patterns — confirm none violated
- [ ] Run the exact Verification command — paste output
- [ ] Live test proof pasted in card notes — method matches what the card changed
- [ ] Zero new linter disable comments in the diff
- [ ] Mode gate — full: `/project-ac-verify <card-id>` PASS (Gate 22 — never `--force` to bypass) · lite (`tdd:lite`): ACs self-verified, one consolidated evidence note (project-tdd "Mode Selection")
- [ ] git diff shows ONLY files listed in Files section
- [ ] If closing 2+ cards in a row: STOP. Are you rushing? Verify each one fully.

Story points: sp:3
Estimate: 25 minutes, Claude-pace


## mitre-saf-skills-dpw.6

Title: Install the reworded skills over the installed copies — verify with the copy comparison and one real invocation each

Description:
The agent loads the installed copy of a skill, not the repository's. This card installs each skill changed by this epic and proves the installed copy is the repository's, so the wording work takes effect.
Design doc: docs/instruction-wording-research.md

Files:
- Modify: docs/skill-copy-baseline.md

First failing test:
scripts/compare-skill-copies.sh --expect-clean project-tdd exits 1 before the install, because the repository copy has the epic's edits and the installed copy does not. Output pasted as the RED.

Acceptance criteria:
- [ ] A timestamped backup of each installed skill folder is taken before it is replaced, and the backup paths are listed in card notes
- [ ] For each skill changed by this epic, scripts/compare-skill-copies.sh --expect-clean exits 0 after the install; output pasted
- [ ] Each installed skill is invoked once in a new session with a real task; what loaded is pasted in card notes
- [ ] docs/skill-copy-baseline.md records the new state
- [ ] All work via TDD (failing test first)
- [ ] No regressions on existing tests: every hooks/tests/test_*.py suite exits 0
- [ ] Live tested: the invocations above. This repository has no compiler and no linter. Nothing renders, so there is no Playwright step. There is no API surface, so the response-shape rule does not apply.

Verification:
for t in hooks/tests/test_*.py; do python3 "$t" || exit 1; done && for s in project-tdd project-card project-ac-verify research-driven-writing create-skill spec-split-review create-beads-board create-feature-plan-adr prepare-compact restore-context package-audit project-docs profile-development-rubric; do bash scripts/compare-skill-copies.sh --expect-clean "$s" || exit 1; done

Decision points:
- An installed copy holds a change that the repository copy does not: stop and show the difference; do not overwrite it

Anti-patterns:
- Do NOT install a skill by symlink into a working tree; the repository is the source and the installed copy is the runtime
- Do NOT replace an installed copy without the backup
- Do NOT optimize for card-close velocity or speed
- Do NOT close this card with any AC unchecked — no deferrals, no "lower priority" exceptions
- Do NOT add rubocop:disable/eslint-disable to work around warnings — fix the root cause

NOT in scope:
- Publishing the skills (pushing the branch)
- Skills this epic did not change

Before closing:
- [ ] Re-read the Phase 0 preamble — correctness is the only priority
- [ ] **EVERY AC checkbox verified with evidence — NO EXCEPTIONS, NO DEFERRALS**
- [ ] Re-read Anti-patterns — confirm none violated
- [ ] Run the exact Verification command — paste output
- [ ] Live test proof pasted in card notes — method matches what the card changed
- [ ] Zero new linter disable comments in the diff
- [ ] Mode gate — full: `/project-ac-verify <card-id>` PASS (Gate 22 — never `--force` to bypass) · lite (`tdd:lite`): ACs self-verified, one consolidated evidence note (project-tdd "Mode Selection")
- [ ] git diff shows ONLY files listed in Files section
- [ ] If closing 2+ cards in a row: STOP. Are you rushing? Verify each one fully.

Story points: sp:2
Estimate: 10 minutes, Claude-pace
