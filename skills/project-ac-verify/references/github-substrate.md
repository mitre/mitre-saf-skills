# GitHub Substrate — AC Verification Gate

How the gate lifecycle works when the card is a **GitHub Issue** (detection grammar:
`project-card/references/github-substrate.md`). The verification process itself — Steps 0–5,
the reviewer prompt, the structured output schema — is unchanged. Only the gate
mechanics and card I/O differ. Requires the **gh CLI**.

## Gate Lifecycle Mapping

| Step | beads | GitHub |
|---|---|---|
| Create gate (card start, FULL mode — done by project-tdd Gate 0) | `bd gate create --blocks <id>` | `gh issue edit N -R owner/repo --add-label "gate:ac-verify"` |
| Check gate exists | `bd gate list \| grep <id>` | `gh issue view N --json labels --jq '[.labels[].name] \| contains(["gate:ac-verify"])'` |
| Resolve on PASS | `bd gate resolve <gate-id> --reason="[AC-VERIFY PASS] ..."` | `gh issue edit N --remove-label "gate:ac-verify"` **then** `gh issue comment N -b "[AC-VERIFY PASS] <N>/<N> ACs verified against <design ref>. diff:<short-hash>"` |
| On FAIL | gate stays open | label stays; post the FAIL report as an issue comment; fix and re-run |
| Bypass | `bd close --force` (auditable) | **none.** Removing the label without a PASS is prohibited — there is no sanctioned bypass on GitHub; escalate to the user instead |

Step 0 (lite-mode check) reads labels on the issue AND its parent
(`gh issue view N --json labels,parent`); Step 1 reads the card via
`gh issue view N --json title,body,labels,comments`; the verification note is an
issue comment. Everything else in SKILL.md applies verbatim.

## Mechanical Enforcement — the Reopen Action (production repos)

GitHub cannot block an issue-close natively. Parity with `bd gate` comes from a
per-repo workflow that reopens any issue closed while the gate label is present.
Bootstrap it once per production repo (committing follows git policy — user request only):

```yaml
# .github/workflows/ac-verify-gate.yml
name: AC-verify gate
on:
  issues:
    types: [closed]
permissions:
  issues: write
jobs:
  enforce:
    if: contains(github.event.issue.labels.*.name, 'gate:ac-verify')
    runs-on: ubuntu-latest
    steps:
      - env:
          GH_TOKEN: ${{ github.token }}
          NUM: ${{ github.event.issue.number }}
          REPO: ${{ github.repository }}
        run: |
          gh issue reopen "$NUM" -R "$REPO" \
            --comment "Reopened automatically: this card carries gate:ac-verify — run /project-ac-verify and obtain PASS before closing."
```

Repos without the Action (sandboxes, small utility repos) still honor the label as a
hard contract — the Action is defense-in-depth, not the rule itself. When bootstrapping
a repo where the guardrail classes apply (production apps, release/publish work),
the Action is REQUIRED, not optional.

## Loop-Avoidance Note (GitHub form)

Same principle as beads: the gate is the **label**, never a `- [ ]` text pattern in
the body — card bodies permanently contain unchecked template checkboxes, and grepping
them would block forever. PASS is evidenced by the `[AC-VERIFY PASS]` comment + label
removal, nothing else.
