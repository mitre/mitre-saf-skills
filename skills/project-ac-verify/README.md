# project-ac-verify

Independent review of a card's acceptance criteria before close. A reviewer with no
investment in closing the card checks every AC against the actual code diff and the
referenced design-doc section, defaulting to FAIL on ambiguous evidence. Required
before every FULL-mode close; `tdd:lite` cards self-verify instead (the skill asks
before reviewing one anyway).

## Substrates (since 2026-07-20)

| Substrate | Gate mechanism | Bypass |
|---|---|---|
| **beads** | `bd gate` blocks `bd close` mechanically | `bd close --force` (auditable) |
| **GitHub Issues** | `gate:ac-verify` label + per-repo reopen Action (auto-reopens any issue closed while labeled) | **none** — label removal without PASS is prohibited; escalate to the user |

On PASS the gate is resolved (bd gate resolve / label removed + `[AC-VERIFY PASS]`
comment). On FAIL the gate stays and the failure report lists what's missing.

## Files

- `SKILL.md` — gate lifecycle, the 5-step verification process, reviewer prompt,
  structured output schema (bd command forms)
- `references/github-substrate.md` — GitHub gate mechanics + the enforcement
  Action YAML (`.github/workflows/ac-verify-gate.yml`)

## Related

Created at card start by `project-tdd` Gate 0; card template hooks in
`project-card`; global rule: `~/.claude/rules/ac-verify-gate.md`.
