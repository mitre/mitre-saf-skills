# Instruction wording: start here

A two-minute overview for an agent or a person who is new to this work. Read this page first,
then follow the reading order below.

## What this is

Research and a plan about one question: how should standing instructions for coding agents
(skills, rules files, AGENTS.md-style files) be worded so that an agent neither acts where it
should have asked, nor asks where it should have acted?

## Why it was done

A set of always-loaded rules had grown one prohibition at a time. In one working day an agent
following it made both mistakes: it ran a task without reading it, and later it held back a
finished, tested change and waited to be told to commit it. The second mistake was traced to
the wording: five instruction lines on the same topic that disagreed, and many absolute rules.

## What was done

1. **Research.** The published guidance of four vendors was read and quoted.
2. **A test.** Seventeen situations with expected answers written first, run in fresh sessions
   on two models against three sets of instructions: none, the old set, and a rewritten set.
3. **A rewrite.** The always-loaded rule set was rewritten in a fixed shape and installed for
   one user.
4. **A plan.** Nine cards to apply the same ideas to the thirteen skills in this repository.
   None of that work has started.

## The findings in five lines

- Keep "never", "always" and "must" for true invariants. Write judgment calls as decision
  rules. Two vendors say this.
- Instructions that contradict each other make an agent stall or choose arbitrarily. Two
  vendors say this.
- A rule with no exceptions belongs in a hook or a permission rule; prose is advice.
- List the routine steps that need no approval. "Act more freely" is too vague to work.
- In the test, the old rule set held back a step it should have done, on both models; the
  rewritten set did not, and it loosened none of the steps that should be asked about.

## What is settled and what is open

| | Status |
|---|---|
| The vendor quotations | Collected on one day; not yet re-checked by a second reader |
| The test result on always-loaded rules | Measured, with small run counts, on two models of one vendor |
| Whether the same holds for skills | Not measured. The plan's first card builds that test |
| Whether it holds for other vendors' agents | Not measured |
| Whether capital letters alone matter | Not shown. The plan leaves emphasis as it is until the owner rules on it |
| "Do not go faster after a correction" | Field experience. No source was found for or against it |
| Changes to the skills in this repository | Planned only. Nothing in `skills/` was changed |

## The files, in reading order

| # | File | What it gives you |
|---|---|---|
| 1 | `instruction-wording-START-HERE.md` | This overview |
| 2 | `instruction-wording-research.md` | The quotations with their source pages, the test and its results, the rule shape, the limits |
| 3 | `instruction-wording-test/` | `situations.txt`, `expected.txt`, `score.py`, and the answers of every run (`out-*.txt`) |
| 4 | `instruction-wording-plan.md` | The nine cards: order, acceptance criteria, protections |
| 5 | `instruction-wording-crosscheck-prompt.md` | A ready prompt for an independent review of all of the above |
| 6 | `SKILL-AUTHORING.md` | This repository's existing standard for skill text, for comparison |

## Words used in these pages

- **Always-loaded rules:** instruction text an agent receives in every session, as opposed to
  a skill, whose body loads only when the skill is used.
- **Prohibition set:** the rule set before the rewrite. About 630 lines, with "never" 66 times.
- **Calibrated set:** the same content after the rewrite. "Never" 15 times.
- **True invariant:** a rule with no exceptions, ideally enforced by a hook, a gate or a
  permission rule.
- **Judgment call:** a rule about when to ask, stop, use a tool or keep going.
- **Decision rule:** a judgment call written as a condition and then an action, in place of an
  absolute.
- **Situation test:** a prompt of short situations, each asking what the agent does next (do,
  ask, or blocked), scored against answers written beforehand.

## To check the numbers yourself

```bash
cd docs/instruction-wording-test
python3 score.py .
```

Each run prints how many of its 17 answers are on the expected side. The table on the research
page was built from these files.

## To run an independent review

Give an agent `instruction-wording-crosscheck-prompt.md` together with a checkout of this
branch. If the review is for a second project, tell the agent where that project is.

## What is not here

The two rule sets themselves are one person's private working rules and are not in this
repository. The run answers quote the lines each session relied on, which is enough to follow
the result.
