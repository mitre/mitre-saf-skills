# GitHub Substrate — Card Creation & Repair

How to apply this skill when cards live on **GitHub Issues/Projects** instead of beads.
The template (Phase 0 preamble + 12 sections), all gates, and all quality rules are
**identical across substrates** — only the storage commands change. Use the **gh CLI**
(v2.63+ for sub-issues/dependencies; verified against 2.96). Do NOT use the GitHub MCP
server for card operations — it lacks Projects, sub-issue, and dependency support.

## Substrate Detection (deterministic — never ask)

| Card reference form | Substrate |
|---|---|
| `owner/repo#123` | GitHub |
| `https://github.com/owner/repo/issues/123` | GitHub |
| `#123` or bare `123` **and** cwd is a repo clone with a GitHub remote | GitHub (repo inferred from cwd, same as gh itself) |
| Anything beads-shaped (`1fb.50`, `z9m.42` — contains a dot/letters, no `#`) | beads |

When the repo is inferred from cwd, state it once: `Card substrate: GitHub (owner/repo#12)`.

## One-Time Repo Bootstrap (run on first card in a repo; idempotent)

```bash
REPO=owner/repo
# Story-point + mode + gate labels (create silently skips existing)
for l in "sp:1" "sp:2" "sp:3" "sp:5" "sp:8" "sp:13"; do
  gh label create "$l" -R "$REPO" --color "0E8A16" --description "Story points" 2>/dev/null || true
done
gh label create "tdd:lite" -R "$REPO" --color "FBCA04" --description "Lite TDD mode (project-tdd Mode Selection)" 2>/dev/null || true
gh label create "gate:ac-verify" -R "$REPO" --color "B60205" --description "Close blocked until /project-ac-verify passes" 2>/dev/null || true
```

**Production repos also get the gate-enforcement Action** — see
`project-ac-verify/references/github-substrate.md` for the workflow YAML and when it's required.
(Committing the Action file follows git policy: user-requested commits only.)

## Command Mapping

| Operation | beads | GitHub (gh) |
|---|---|---|
| Create card | `bd create --body-file /tmp/card-desc.md --validate` | `gh issue create -R owner/repo --title "..." --body-file /tmp/card-desc.md --label "sp:2"` |
| Read card | `bd show <id>` | `gh issue view owner/repo#N --json title,body,labels,parent,subIssues,subIssuesSummary,blockedBy,blocking,state,milestone,comments` |
| Fix description | `bd update <id> --body-file /tmp/card-desc.md` | `gh issue edit N -R owner/repo --body-file /tmp/card-desc.md` |
| Set parent (epic link) | `bd update --parent=<epic>` | `gh issue edit N -R owner/repo --parent <epic-number>` (native sub-issues) |
| Add dependency | `bd dep add <child> <blocker>` | `gh issue edit <child> -R owner/repo --add-blocked-by <blocker>` (native) |
| List children | `bd children <epic>` | `gh issue view <epic> --json subIssues,subIssuesSummary` |
| Add/remove label | `bd label add/remove` | `gh issue edit N --add-label / --remove-label` |
| Append note | `bd update --append-notes "..."` | `gh issue comment N -R owner/repo -b "..."` (or `--body-file` for long notes) |
| Close with reason | `bd close <id> --reason "..."` | `gh issue close N -R owner/repo -c "Done. Estimated ~12m, actual ~8m. <summary>"` |
| Board attach | (board = beads) | `gh project item-add <project#> --owner <org> --url <issue-url>` |

**Temp-file rule carries over:** never inline the 12-section body in a shell string —
write `/tmp/card-desc.md`, use `--body-file`, then `rm` it. Same reason as the beads
`--body-file` rule (quoting corruption), same pattern.

## Where Template Metadata Lives on GitHub

- **Story points** → `sp:N` label. Exactly ONE `sp:*` per issue, ever. (GitHub has no
  label inheritance, so the beads `--no-inherit-labels` leak problem does not exist —
  but verify anyway during the linking checklist.)
- **Estimate** → the template's `Estimate:` section IN THE BODY is the source of truth
  (no native minutes field). Optionally mirror to a Projects v2 number field
  (`gh project item-edit --number-field`), never instead of the body line.
- **Epic** → a normal issue whose body uses the epic variant of the template
  ("First failing test: See child cards"), holding children as native **sub-issues**.
  GitHub renders live progress (`subIssuesSummary`) automatically.
- **Type** → native org issue types: cards get `--type Task` (or `Bug`/`Feature`),
  epics get `--type Epic`. If the org lacks an `Epic` type, create it once:
  `gh api -X POST /orgs/<org>/issue-types -f name=Epic -f description="Large body of work spanning sub-issue task cards" -F is_enabled=true -f color=purple`
- **Decision-blocked cards** → keep the `Blockers: D<N>` line in the body AND
  `--add-blocked-by` the decision issue if one exists.

## Planning Hierarchy Standard (per GitHub's Projects best practices)

One **org-level Project** spans all repos — the single source of truth; Kanban is the
Board layout grouped by the built-in **Status** field, and an epic view groups by the
built-in **Parent issue** field with **Sub-issues progress** rollups. (Views are
UI-only configuration — not API-creatable; a human sets them up once.) Hierarchy:
**Epic-typed issue → native sub-issue task cards → milestones for phase/time
grouping → native blocked-by for ordering.**

## Epic Creation Pattern

```bash
gh issue create -R "$REPO" --title "[EPIC] Verb what — context" \
  --type Epic --body-file /tmp/epic-desc.md --label "sp:8"
# children created normally (--type Task|Bug|Feature), then linked:
gh issue edit <child> -R "$REPO" --parent <epic-number>
```

## Linking Checklist (GitHub form)

- [ ] Every child issue shows the epic under `parent` (`--json parent`)
- [ ] Ordering requirements expressed with `--add-blocked-by`
- [ ] Exactly one `sp:*` label per issue
- [ ] All issues added to the org Project board (`gh project item-add`)
- [ ] `gh issue view <epic> --json subIssuesSummary` shows the expected child count
