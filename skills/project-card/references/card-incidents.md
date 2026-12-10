# Card-Rule Incident Histories — why each rule exists

Moved out of SKILL.md (token economy: the rules stay in the skill; the
incident histories load on demand).

## sp5-ceiling
On 2026-07-26 an sp:8 card was created for "expose the write verbs" — eight
verbs, an unresolved hosting decision, and the architecture guards, in one
card. It was caught only because the user asked. An sp:8 card is a planning
failure that looks like a plan: it hides the seams where work should have been
ordered, so nobody can tell what "half done" means.

## skill-naming
A documentation epic was carded and half-executed without anyone noticing
`project-docs` existed (2026-08-11) — the cards were template-complete and the
gap was invisible until the owner pointed it out.

## yfiyf-byte-lock
2026-07-26: a formatter refactor card carried "do NOT change any emitted
byte"; a real pre-existing bug (malformed schemaLocation, missing space) was
found mid-card and PRESERVED to satisfy the card text, deferred to a successor
card. Wrong. Card text is a claim about intent written before the bug was
known — the standing rule always wins.

## fold-in-contract
Incident 2026-08-10: a CI-gap fix was ruled into a card mid-flow and worked
immediately; the card's Files section was corrected only afterward, and the
sibling card's review flagged the leak as undisclosed scope drift.

## heredoc
Both heredoc failures happened on 2026-07-26: backticks in a config comment
ran as commands (unquoted heredoc), and a card was rejected because the word
"set" appeared in an ordinary English sentence routed through the shell.

## response-shape
A new field was added to two serializers (layers 1-3) but the API schema,
contract tests, and live test (layers 4-7) were not done, and the card was
closed as "done." If you change one layer you must update all downstream
layers — live-tested with real data.

## linter-disable
A linter disable was added to bypass a validation-skipping warning, but the
fields were already in the model's audit-exception list — the standard save
path was the correct call with no warnings. The disable hid a failure to read
the existing code.

## callback-validation
A `before_save` callback silently undid what a controller action explicitly
set: the endpoint cleared a timestamp field, the callback re-set it because a
status field was terminal. The user saw success but the database reverted.
Tests missed it because they tested one enum value out of five. ORM lifecycle
hook fights controller — invisible to single-layer tests, and it applies to
any stack with lifecycle hooks (Rails callbacks, Django signals, Sequelize
hooks).

## ac-completeness
Cards were closed with "deferred" ACs documented in notes. That breaks trust —
documenting what was skipped is transparent laziness, still laziness. The root
cause was optimizing for card-close velocity instead of AC completeness.
