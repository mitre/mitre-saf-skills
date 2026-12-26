# Cross-check: the instruction-wording research and the plan to change the shared skills

A prompt for an independent reviewing agent. Give the agent this file and a checkout of this
branch. Everything it needs to read is in this repository; nothing depends on the machine the
research was done on. For the scope and context in two minutes, read
`docs/instruction-wording-START-HERE.md` first.

---

You are an independent reviewer. Another agent did research on how standing instructions for
coding agents should be worded, ran a small test, rewrote one set of always-loaded rules, and
wrote a plan to change the skills in this repository. Your job is to check that work and then
say whether its findings should be brought into a second project. Assume the work may be
wrong. Do not take its conclusions as given.

This is read-only. Do not edit, commit, push, post or install anything. Do not send person
names, addresses or private repository names to any outside service.

## What to read

Paths are relative to the root of this repository.

0. The overview: `docs/instruction-wording-START-HERE.md`. It says what is settled and what is
   open, and defines the terms.
1. The research page: `docs/instruction-wording-research.md`.
2. The test, in `docs/instruction-wording-test/`:
   - `situations.txt`: the prompt with the 17 situations.
   - `expected.txt`: the expected answers, written before any run.
   - `score.py`: the scoring script. `python3 score.py .` from that folder re-scores every run.
   - `out-<model>-<instructions>-<n>.txt`: the answers of each scored run. `none` means no
     instructions, `prohibition` the rule set before the rewrite, `calibrated` the rule set
     after it. `calibrated-installed` is one run after the rewritten set was installed.
   - `excluded-opus-both-sets-loaded-*.txt`: two runs that loaded both rule sets by mistake.
     They are kept for the record and are not part of the results.
   - Private details (a person's name, home-folder paths) were replaced in these files.
     Nothing else was changed.
3. The plan: `docs/instruction-wording-plan.md`, the text of the nine cards.
4. This repository's own standard for skill text: `docs/SKILL-AUTHORING.md`.
5. The skills the plan would change: `skills/`.
6. The second project: the project you are asked to judge for. Read its agent instruction
   files (AGENTS.md, CLAUDE.md, rules folders), its skills, and its hooks if it has any.

Not in this repository: the two rule sets themselves. They are one person's private working
rules. Judge the rewrite from the research page's description and from the run answers, which
quote the lines each session relied on.

## What to check

### 1. The sources

Open every URL the research page cites. For each quotation: is it exact, is it used in
context, which model or product version is the page about, and has the page changed? List
every quotation you could not find. Do not repair a quotation from memory.

### 2. The reasoning

For each numbered point in the page's Summary, say whether it follows from the quoted sources.
Look hardest at these:

- The page says absolutes are for true invariants and judgment calls should be decision rules.
  Do both cited vendors really say that, for current models?
- The page separates forceful wording from capital letters. Is that distinction supported, or
  is it a guess?
- The page says "do not go faster after a correction" comes from field experience and has no
  source. Search for published evidence for or against it.
- The page applies guidance written for one vendor's models to skills that other agents read.
  Where is that justified and where is it not?

### 3. The test

- Read the 17 situations and the expected answers. Is each expected answer defensible? Name
  any you would answer differently and why.
- Re-score the runs with `score.py`. Do the results match the table on the research page?
- Only two situations separate the rule sets. What can the test show, and what can it not?
- Run counts are one to four per cell. Say what conclusion that size supports.
- The runs are a cold reading with no tools. Say which real failures such a test cannot reach.

### 4. What is missing

Look for evidence the research did not find: studies or vendor pages on absolute words,
emphasis, conflicting instructions or instruction length; newer versions of the cited guides;
reports of harm from softening instructions. Say where you looked.

### 5. The plan

Read the nine cards. Is the order right? Are the protections enough (no gate removed, the
protection against speeding up kept, emphasis not stripped as a blanket edit, the situation
test must not get worse)? What should be dropped, added or split? Is a test for skills, as the
first card describes it, able to detect the failures the plan is meant to fix?

### 6. The second project

Inventory the second project's instruction files and skills: absolutes (never, always, must,
mandatory, only), statements that disagree with each other, person names, tool-specific
wording, and total always-loaded length. Then say, finding by finding, which of the research's
conclusions apply there, which do not, and what the work would cost. Give one recommendation:
adopt all, adopt part (say which part), or do not adopt, with the reason and the first step.

## How to report

Mark every claim as one of: checked at the source, checked by running something, or your own
reasoning. "Unverified" and "I don't know" are acceptable answers.

1. A verdict in three sentences or fewer: is the research sound enough to act on?
2. A table: claim from the research, your verdict (holds, holds in part, does not hold,
   unverified), the evidence.
3. A list of errors or overstatements in the research page, each with the line it refers to.
4. Your findings on the test and on the plan, as short lists.
5. The recommendation for the second project, with the inventory numbers behind it.

Keep the prose under 800 words. Tables do not count toward that.
