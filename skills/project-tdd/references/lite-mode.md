# Lite Mode — detail behind SKILL.md's Mode Selection

SKILL.md holds the resolution order and the hard guardrail. This file holds the
carve-out rationale, what lite keeps/drops, and the lite close protocol.

## Production-repo mechanical carve-out

Inside a production repo, a card may run lite when it is GENUINELY MECHANICAL —
seed/demo data, documentation prose, dead-code deletion backed by caller-grep
evidence, spec-only maintenance (flake fixes, spec splits), comment/typo sweeps.
NEVER under the carve-out, full always: security/auth/trust-boundary changes,
API response shapes (the 7-layer rule), ORM lifecycle-hook / data-layer query
logic, export/import behavior, migrations, and anything outward-facing. When in
doubt, it is not mechanical — run full.

Rationale: full-mode overhead (independent review rounds + repeated suite runs)
was measured at 3-5x the code time on mechanical cards (2026-08-11), while the
reviewer's measured value concentrates in judgment-heavy work (the 2026-07-03
provenance note). The carve-out restores the lite path exactly where review
found nothing, and keeps full mode exactly where it has caught real defects.

## What lite KEEPS — every gate that catches product bugs, non-negotiable in both modes

TDD red-green for all behavior changes · compiler/vet clean (Gate 10) · lint
zero issues, zero disables (Gate 20) · tests green · live/parity verification
matching the layer changed (Gate 18) · Gate 21 AC-completeness with evidence ·
no type bypasses (Gate 3) · you-find-it-you-fix-it (Gate 11) · commit at card
close, push only on the user's word.

## What lite DROPS — the second assurance layer and its ceremony

- Gate 22's independent review agent AND the close-blocking bd gate (Gate 0
  step 7). Self-verification with evidence replaces them.
- The full execution-summary block → one line:
  `Epic <id> (n/m done) · Phase <k> · <card-id> unblocked ✓`
- RED runs for trivial config/tooling targets (Makefile targets, config files)
  — the base-TDD config-file exception, granted as standing permission on
  2026-07-03 for lite cards. Behavior changes still get failing-test-first,
  no exceptions.
- Repeated mid-card verification. The card's exact Verification command runs
  ONCE at close; its output is the evidence, appended to card notes as ONE
  consolidated note.

## Lite close protocol

Re-read every AC (Gate 21) → run the exact Verification command → append one
evidence note → `bd close` with actual-vs-estimate → suggest next card. If a
close-blocking gate exists anyway (card was started under full), resolve it with
reason `[LITE MODE — authorized 2026-07-03] self-verified: <summary>`
— never `--force`.
