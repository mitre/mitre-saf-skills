#!/usr/bin/env bash
# Canonical AC-review prompt generator.
#
# WHY THIS EXISTS (2026-08-09, external prior art):
#   Cross-Context Review (arXiv 2603.12123) measured that the gain from
#   independent review comes from CONTEXT SEPARATION, not from reviewing again:
#   the reviewer must receive "only the final artifact, with no production
#   history, and no generation instructions", and critically "the generator
#   cannot curate what the reviewer sees". Augment Code's maker-checker guide
#   reaches the same mechanic from practice: the checker gets "fresh context:
#   only diff plus criteria", and the maker does not control the checker.
#
#   The review prompt is DERIVED MECHANICALLY from the card and the diff. The
#   model cannot choose the framing, cannot pick which files the reviewer sees,
#   and cannot omit an inconvenient acceptance criterion, because it does not
#   write any of it. ac-review-agent-block.sh regenerates this output
#   independently and refuses any reviewer prompt that is not byte-identical.
#
# CHANGED 2026-08-10 evening (Aaron-ordered, found by two reviewers on
# heimdall2-e25.20/.30): `git status --porcelain` collapses an untracked
# DIRECTORY to a single "dir/" entry, so files inside it never exact-match the
# card's Files paths and the untracked-append below silently skipped them —
# the hashed diff omitted the card's own new files whenever they lived in a
# new directory. Fixed with --untracked-files=all (per-file listing) on the
# UNTRACKED and OUT_OF_SCOPE status calls. Read-only and deterministic —
# `git add -N` was considered and rejected: it mutates the index, which would
# break byte-identical regeneration between the generator, the agent-block
# check, and resolve-time re-derivation.
#
# CHANGED 2026-08-10 (Aaron's tiered-autonomy ruling — see ac-gate-tiered.sh):
#   1. CARD-SCOPED ARTIFACT. The diff is limited to the paths the card's own
#      Files: section declares, parsed mechanically from bd — the model still
#      chooses nothing. Previously the artifact was the whole branch diff
#      (9.2MB / 1,400 files on feat/srg-authoring), which forced the reviewer
#      to curate the evidence itself — the exact act this machinery forbids.
#      Files outside the card's declared set that differ in the working tree
#      are LISTED so the reviewer can still fail a scope violation.
#   2. WORKING TREE INCLUDED. The diff is `git diff <base> -- <paths>` (no
#      ..HEAD), so uncommitted work is reviewable. The old committed-only form
#      forced commit-before-verify, inverting the verify-then-commit workflow.
#   3. VERDICT ARTIFACT. The reviewer writes its verdict JSON — hash-bound to
#      the criteria and diff it reviewed — to the state dir, and appends to a
#      per-card verdict log. ac-gate-tiered.sh re-derives the hashes at resolve
#      time and only honours a PASS that matches the CURRENT tree. Stated
#      honestly: the model could fabricate that file in a deliberate multi-step
#      act; the ledger and Aaron's audit make that detectable, not impossible.
#
# USAGE:  ac-review-prompt.sh <card-id> [base-ref]
# OUTPUT: the exact prompt text to pass to the review subagent, on stdout.
#
# THE BASE, in this order: the base-ref argument; the base of the branch's open
# pull request, read from GitHub with gh; the git setting
# branch.<current branch>.gh-merge-base; the fixed list origin/<branch>, main,
# origin/main, master, origin/master. See "THE BASE COMES FROM THE PULL REQUEST"
# below. The hooks and the runner give no argument.
# Run the script in the folder (worktree) that holds the card's work.
#
# DETERMINISM: same card + same tree => byte-identical output, which is what
# lets ac-review-agent-block.sh and ac-gate-tiered.sh regenerate and compare.
# Do not edit the tree between generating the prompt and spawning the reviewer.

set -uo pipefail

# Git and gh answer for THIS repository as it is, not as a replacement object or
# the caller's environment says (Codex review, 2026-12-26): a replacement for
# the base commit moved the base while the prompt showed the true commit id, and
# GH_REPO pointed gh at another repository, which had no pull request.
export GIT_NO_REPLACE_OBJECTS=1
unset GH_REPO GH_HOST

CARD="${1:-}"
BASE="${2:-main}"

if [ -z "$CARD" ]; then
  echo "usage: ac-review-prompt.sh <card-id> [base-ref]" >&2
  exit 2
fi

command -v bd >/dev/null 2>&1 || { echo "ac-review-prompt: bd not found" >&2; exit 2; }
command -v jq >/dev/null 2>&1 || { echo "ac-review-prompt: jq not found" >&2; exit 2; }

# Run from the top folder of the repository. The card's paths are relative to
# it, and git reads a path relative to the current folder: from a subfolder,
# listed files were left out while the diff was still not empty (Codex, agy and
# Grok, 2026-12-26; the script had this fault before the pull request change).
REPO_TOP="$(git rev-parse --show-toplevel 2>/dev/null || true)"
if [ -z "$REPO_TOP" ] || ! cd "$REPO_TOP"; then
  echo "ac-review-prompt: not inside a git repository." >&2
  exit 2
fi

CARD_JSON="$(bd show "$CARD" --json 2>/dev/null)" || true

# `bd show` EXITS 0 AND PRINTS AN ERROR OBJECT for an unknown id
# ({"error":"no issues found...","schema_version":1}), so neither the exit
# status nor an empty/null check detects a missing card. Left undetected this
# fails OPEN in the worst possible way (observed 2026-08-09): the generator
# emitted a 39KB prompt with an EMPTY acceptance-criteria section, and
# ac-review-agent-block.sh — which trusts this script — allowed it. A reviewer
# spawned with no criteria passes everything.
#
# A found card is always a non-empty ARRAY whose first element carries an id.
if ! printf '%s' "$CARD_JSON" | jq -e 'type == "array" and length > 0 and (.[0].id // "") != ""' >/dev/null 2>&1; then
  echo "ac-review-prompt: card not found: $CARD" >&2
  exit 2
fi

TITLE="$(printf '%s' "$CARD_JSON" | jq -r '.[0].title // ""')"
DESC="$(printf '%s' "$CARD_JSON" | jq -r '.[0].description // ""')"
NOTES="$(printf '%s' "$CARD_JSON" | jq -r '.[0].notes // ""')"

# Sections lifted VERBATIM from the card. Extracted by anchor, not summarised —
# a summary would be the model's voice re-entering the prompt.
section() { printf '%s' "$DESC" | awk -v s="$1" -v e="$2" 'index($0,s)==1{f=1} f&&index($0,e)==1&&$0!=s{f=0} f'; }
ACS="$(section 'Acceptance criteria:' 'Verification:')"
ANTI="$(section 'Anti-patterns:' 'NOT in scope:')"
FILES_SECTION="$(section 'Files:' 'First failing test:')"
# Cards reference their design source as either "Design doc:" or "Plan:" —
# missing the latter left one review with no design reference at all.
DESIGN="$(printf '%s' "$DESC" | grep -iE '^(Design doc|Plan):' || true)"

# Same failure class as the missing-card check above, and it was still open: a
# card whose description carries no "Acceptance criteria:" anchor yields an
# EMPTY criteria section, and a reviewer handed no criteria passes everything.
# Fail closed rather than emit a prompt that cannot fail.
if [ -z "$(printf '%s' "$ACS" | tr -d '[:space:]')" ]; then
  echo "ac-review-prompt: no acceptance criteria found on $CARD." >&2
  echo "  The card description must contain an 'Acceptance criteria:' section" >&2
  echo "  ending at 'Verification:'. Refusing to generate a review that cannot fail." >&2
  exit 2
fi

# ---------------------------------------------------------------------------
# Card path extraction — mechanical, from the card's own Files: section.
#
# The card's Files list was written at carding time and is part of the hashed
# criteria the reviewer receives, so deriving the diff scope from it keeps the
# model out of the evidence-selection loop. Tokens are recognised as paths when
# they contain a slash or a dot, or match the Makefile/Dockerfile family; bare
# words ("none", "prose"), parenthetical commentary and trailing punctuation
# are dropped. If NOTHING parses, fall back to the whole-tree artifact rather
# than an empty one, and say so in the prompt.
# ---------------------------------------------------------------------------
CARD_PATHS="$(printf '%s\n' "$FILES_SECTION" \
  | sed -E 's/\([^)]*\)//g' \
  | tr ' ,' '\n' \
  | sed -E 's/[[:space:]]+//g; s/[.,;:]+$//' \
  | grep -E '^\.?[A-Za-z0-9_][A-Za-z0-9_./{}-]*$' \
  | grep -E '/|\.|^[A-Z][A-Za-z]*file$' \
  | grep -Ev '^(e\.g|i\.e|etc|vs)\.?$' \
  | grep -Ev '^[0-9.]+$' \
  | sort -u)"

# ---------------------------------------------------------------------------
# The base must actually diverge from HEAD (empty-artifact guard, 2026-08-09:
# merge-base(main, HEAD) on a commit-to-main repo is HEAD itself, and the
# reviewer received every criterion and NO CODE — a confident PASS over
# nothing). Candidate bases are tried in a fixed order; an explicitly requested
# base is honoured or refused, never silently swapped.
# ---------------------------------------------------------------------------
HEAD_SHA="$(git rev-parse --short HEAD 2>/dev/null || echo unknown)"
HEAD_FULL="$(git rev-parse HEAD 2>/dev/null || echo "")"
# The checked-out branch, from its full reference; empty when no branch is
# checked out. `rev-parse --abbrev-ref HEAD` prints "heads/<name>" when a tag
# has the name of the branch, and GitHub was then asked for a branch that does
# not exist.
BRANCH="$(git symbolic-ref -q HEAD 2>/dev/null || true)"
BRANCH="${BRANCH#refs/heads/}"

# diverging_base <ref>: status 0 and MB_RESULT when the ref and HEAD have a
# common ancestor that is not HEAD itself; 1 when the ref does not exist or does
# not diverge from HEAD; 2 when git finds no common ancestor at all (a shallow
# or incomplete clone, or an unrelated history). Called without a command
# substitution, so that the caller sees which of the three it was.
MB_RESULT=""
diverging_base() {
  local cand="$1"
  MB_RESULT=""
  [ -z "$cand" ] && return 1
  git rev-parse --verify --quiet "$cand" >/dev/null 2>&1 || return 1
  MB_RESULT="$(git merge-base "$cand" HEAD 2>/dev/null)" || { MB_RESULT=""; return 2; }
  [ -z "$MB_RESULT" ] && return 2
  if [ "$MB_RESULT" = "$HEAD_FULL" ]; then MB_RESULT=""; return 1; fi
  return 0
}

# THE BASE COMES FROM THE PULL REQUEST (2026-12-26). The fixed list cannot know
# what a branch sits on. On the third layer of a stack it chose master, and the
# artifact held the two layers below as well (36,957 added lines where the
# layer had 4,275). The spawn hook, the gate and the cross-family runner call
# this script with no base, so a prompt made with the right base was refused as
# "not the generated one".
#
# Every pull request has a base, and GitHub defines it (Aaron, 2026-12-26: read
# it, do not guess it, and do not treat a stack as a special case). So, with no
# base argument:
#   1. The branch has an open pull request: its base on GitHub is the base, AT
#      THE COMMIT GitHub names. A local branch of that name is not trusted: a
#      label moved up to HEAD would hide the work from every reviewer. The head
#      of the pull request is read too: the local checkout must contain it, or
#      a checkout that is behind GitHub would be reviewed as the pull request.
#   2. No pull request yet: the git setting branch.<name>.gh-merge-base, when it
#      is set. `gh pr create` reads the same setting for the base of the pull
#      request it opens. The local branch is used, otherwise origin/<name>.
#   3. Otherwise the fixed list, as before.
# What cannot be read is refused, never replaced by a guess: a repository on
# GitHub when GitHub cannot be asked (gh missing, logged out, no network, no
# answer in time), pull requests with different bases and nothing that names
# one, a base commit this repository does not have, and a setting that is not
# the name of a branch, a checkout that does not contain the head of the pull
# request, a base with no common ancestor with HEAD, and no branch checked out
# in a repository with a remote. A repository with no remote is not asked.
# Whether a remote is on GitHub is gh's answer, not a reading of the address: a
# host alias for GitHub has no "github" in it. On gh's word that no remote is
# on GitHub, the older fixed list applies and the setting is refused.
# KNOWN LIMIT of the fixed list, not new: it starts with origin/<branch>, so on
# a branch with NO pull request that is pushed and has more local commits, the
# artifact is only the part that is not pushed. With a pull request the base of
# the pull request wins and that cannot happen.
ref_exists() { git rev-parse --verify --quiet "$1^{commit}" >/dev/null 2>&1; }

STACK_KEY="branch.$BRANCH.gh-merge-base"
STACK_BASE=""
# With no branch checked out there is no branch whose setting could apply, and
# HEAD is not a branch name: a setting written for it is not read.
if [ -n "$BRANCH" ] && [ "$BRANCH" != "HEAD" ]; then
  STACK_BASE="$(git config --get "$STACK_KEY" 2>/dev/null || true)"
fi
# The setting is the name of a branch. HEAD, HEAD~1 or a commit id are not:
# origin/HEAD exists in most clones, and "HEAD" would have been taken for it.
if [ -n "$STACK_BASE" ] && ! git check-ref-format --branch "$STACK_BASE" >/dev/null 2>&1; then
  echo "ac-review-prompt: the git setting $STACK_KEY holds '$STACK_BASE', which is not the name of a branch." >&2
  echo "  Correct the setting: git config $STACK_KEY <the branch this one sits on>" >&2
  exit 2
fi
GH_SECONDS="${AC_REVIEW_GH_SECONDS:-20}"
# A limit of 0 would switch the time limit off (alarm 0 cancels the alarm).
case "$GH_SECONDS" in
  ''|*[!0-9]*) GH_SECONDS_VALID="" ;;
  *) if [ "$GH_SECONDS" -ge 1 ] && [ "$GH_SECONDS" -le 600 ]; then GH_SECONDS_VALID=1; else GH_SECONDS_VALID=""; fi ;;
esac
if [ -z "$GH_SECONDS_VALID" ]; then
  echo "ac-review-prompt: AC_REVIEW_GH_SECONDS must be a whole number of seconds from 1 to 600 (it is '$GH_SECONDS')." >&2
  exit 2
fi
# Set when the base was named (pull request, setting, command line): such a
# base is used or refused, and never passed over for the next in a list.
BASE_REQUIRED=""
# The reference the base label belongs to, and the label the reviewer reads.
LABELLED_REF=""
BASE_LABEL=""

PR_STATE=""
PR_NUMBER=""
PR_BASE_NAME=""
PR_BASE_OID=""
PR_HEAD_OID=""
PR_MERGE_BASE=""
HEAD_NAME="$BRANCH"
PR_ERROR=""
PR_LIST=""

# ask_github <branch name>: the open pull requests whose head branch has this
# name. Status 0 and GH_ANSWER (a JSON list) on an answer. Status 1, with
# PR_STATE and PR_ERROR set, when GitHub cannot be asked, or when gh reports
# that no remote of this repository is on GitHub.
GH_ANSWER=""
ask_github() {
  local name="$1" out rc errfile err
  # gh's messages go to a file of their own: a notice on its error output, with
  # a good answer on its output, made the answer unreadable when the two were
  # read together.
  errfile="$(mktemp "${TMPDIR:-/tmp}/acreview-gh.XXXXXX" 2>/dev/null || true)"
  if [ -z "$errfile" ]; then
    PR_STATE="unreadable"; PR_ERROR="no temporary file could be made for gh's messages"; return 1
  fi
  # The time limit: stock macOS has no `timeout`, so perl supervises gh. An
  # `alarm` set before an exec of gh does NOT work: gh is a Go program, and Go
  # programs take SIGALRM and do nothing (measured 2026-12-26: `docker events`
  # ran on after the alarm). So perl stays as the parent, and when its own
  # alarm rings it ends gh and exits 142. gh runs in its own process group and
  # the whole group is ended, with TERM and then always with KILL: a helper
  # process that gh left behind, or one that does not end on TERM, would keep
  # the output open, and the command substitution would wait for it.
  # --limit: gh gives 30 pull requests unless told otherwise, and pull requests
  # from forks with the same branch name count toward that number.
  out="$(GH_PROMPT_DISABLED=1 GH_NO_UPDATE_NOTIFIER=1 perl -e '
      my $limit = shift;
      my $pid = fork();
      exit 127 unless defined $pid;
      if ($pid == 0) { setpgrp(0, 0); exec @ARGV; exit 127; }
      $SIG{ALRM} = sub {
        kill "TERM", -$pid;
        for (1 .. 20) { last if waitpid($pid, 1) == $pid; select(undef, undef, undef, 0.1); }
        kill "KILL", -$pid;
        waitpid($pid, 0);
        exit 142;
      };
      alarm $limit;
      waitpid($pid, 0);
      exit(($? & 127) ? 128 + ($? & 127) : $? >> 8);
    ' "$GH_SECONDS" \
    gh pr list --head "$name" --state open --limit 1000 \
      --json number,baseRefName,baseRefOid,headRefOid,isCrossRepository,headRepository,headRepositoryOwner 2>"$errfile")"
  rc=$?
  err="$(cat "$errfile" 2>/dev/null || true)"
  rm -f "$errfile"
  if [ "$rc" -eq 142 ]; then
    PR_STATE="unreadable"; PR_ERROR="gh did not answer in $GH_SECONDS seconds"; return 1
  fi
  if [ "$rc" -ne 0 ]; then
    # gh knows which hosts are GitHub (its own logins, host aliases included).
    # This is its message for a repository with no remote on one of them.
    case "$err" in
      *"none of the git remotes configured for this repository point to a known GitHub host"*)
        PR_STATE="notgithub"; return 1 ;;
    esac
    PR_STATE="unreadable"; PR_ERROR="gh failed: $(printf '%s' "$err" | head -3 | tr '\n' ' ')"; return 1
  fi
  if ! printf '%s' "$out" | jq -e 'type == "array"' >/dev/null 2>&1; then
    PR_STATE="unreadable"; PR_ERROR="gh gave an answer that is not a list of pull requests"; return 1
  fi
  if [ "$(printf '%s' "$out" | jq 'length')" -ge 1000 ]; then
    PR_STATE="unreadable"
    PR_ERROR="gh gave 1000 pull requests for the branch name $name, so the list may be cut short"
    return 1
  fi
  GH_ANSWER="$out"
  return 0
}

# this_branch_s <JSON list> <owner/name>: the pull requests of the list whose head
# is in the repository this branch is pushed to, by number. With no repository
# known, those that are not from a fork.
this_branch_s() {
  printf '%s' "$1" | jq -c --arg own "$2" '
      def head_repository:
        (.headRepository.nameWithOwner
         // ((.headRepositoryOwner.login // "") + "/" + (.headRepository.name // ""))) | ascii_downcase;
      [.[] | select(if $own != "" then head_repository == ($own | ascii_downcase)
                    else .isCrossRepository != true end)]
      | sort_by(.number)' 2>/dev/null
}

# read_pull_request: the open pull request of this branch, as GitHub has it.
# Sets PR_STATE to found, none, ambiguous, unreadable, notgithub, noremote or
# detached.
read_pull_request() {
  local own pick pushed push_remote tracked track_remote remote_url own_repo tracked_name
  if [ -z "$BRANCH" ] || [ "$BRANCH" = "HEAD" ]; then PR_STATE="detached"; return; fi
  if [ -z "$(git remote 2>/dev/null)" ]; then PR_STATE="noremote"; return; fi
  if ! command -v gh >/dev/null 2>&1; then
    PR_STATE="unreadable"; PR_ERROR="the gh tool was not found"; return
  fi
  # The branch can have another name on GitHub than it has here. Two names are
  # asked for: where `git push` sends the branch (HEAD_NAME; the local name
  # when git cannot tell), and the branch it tracks, when that is another name.
  # A local branch "review" that tracks origin/feature pushes to "feature"
  # under push.default=upstream and to "review" under push.default=current,
  # and under the default (simple) git names no push target at all.
  pushed="$(git for-each-ref --format='%(push:short)' "refs/heads/$BRANCH" 2>/dev/null || true)"
  push_remote="$(git for-each-ref --format='%(push:remotename)' "refs/heads/$BRANCH" 2>/dev/null || true)"
  tracked="$(git for-each-ref --format='%(upstream:short)' "refs/heads/$BRANCH" 2>/dev/null || true)"
  track_remote="$(git for-each-ref --format='%(upstream:remotename)' "refs/heads/$BRANCH" 2>/dev/null || true)"
  if [ -n "$pushed" ] && [ -n "$push_remote" ]; then
    case "$pushed" in "$push_remote"/*) HEAD_NAME="${pushed#"$push_remote"/}" ;; esac
  fi
  tracked_name=""
  if [ -n "$tracked" ] && [ -n "$track_remote" ]; then
    case "$tracked" in "$track_remote"/*) tracked_name="${tracked#"$track_remote"/}" ;; esac
  fi
  # The repository this branch is pushed to (owner/name), from the PUSH address
  # of its remote: a remote can fetch from upstream and push to the developer's
  # fork. A pull request is this branch's when its head is in that repository.
  remote_url="$(git remote get-url --push "${push_remote:-${track_remote:-origin}}" 2>/dev/null || true)"
  own_repo="$(printf '%s' "$remote_url" | sed -E 's#/*$##; s#\.git$##; s#^.*[:/]([^/:]+/[^/]+)$#\1#')"

  # The branch's own name is asked for first. The tracked name is asked for
  # only when that finds nothing: a layer made from the layer below tracks that
  # layer, and the lower layer's pull request must not be taken for this one.
  ask_github "$HEAD_NAME" || return
  own="$(this_branch_s "$GH_ANSWER" "$own_repo")"
  if [ "$own" = "[]" ] && [ -n "$tracked_name" ] && [ "$tracked_name" != "$HEAD_NAME" ]; then
    ask_github "$tracked_name" || return
    own="$(this_branch_s "$GH_ANSWER" "$own_repo")"
  fi
  if [ -z "$own" ]; then
    PR_STATE="unreadable"; PR_ERROR="gh gave an answer that is not a list of pull requests"; return
  fi
  if [ "$own" = "[]" ]; then PR_STATE="none"; return; fi
  # More than one open pull request: the setting names the base of the one
  # meant, when exactly one has that base. Otherwise refused: the lowest number
  # was taken once, and it was the wrong pull request.
  pick=""
  if [ "$(printf '%s' "$own" | jq 'length')" -eq 1 ]; then
    pick="$(printf '%s' "$own" | jq -c '.[0]')"
  elif [ -n "$STACK_BASE" ]; then
    pick="$(printf '%s' "$own" | jq -c --arg base "$STACK_BASE" '[.[] | select(.baseRefName == $base)] | if length == 1 then .[0] else empty end')"
  fi
  if [ -z "$pick" ]; then
    PR_STATE="ambiguous"
    PR_LIST="$(printf '%s' "$own" | jq -r '[.[] | "#\(.number) (base \(.baseRefName))"] | join(", ")')"
    return
  fi
  PR_NUMBER="$(printf '%s' "$pick" | jq -r '.number')"
  PR_BASE_NAME="$(printf '%s' "$pick" | jq -r '.baseRefName // ""')"
  PR_BASE_OID="$(printf '%s' "$pick" | jq -r '.baseRefOid // ""')"
  PR_HEAD_OID="$(printf '%s' "$pick" | jq -r '.headRefOid // ""')"
  if ! printf '%s' "$PR_BASE_OID" | grep -Eq '^[0-9a-f]{40}$' || [ -z "$PR_BASE_NAME" ]; then
    PR_STATE="unreadable"; PR_ERROR="gh named no base commit for pull request #$PR_NUMBER"; return
  fi
  if ! printf '%s' "$PR_HEAD_OID" | grep -Eq '^[0-9a-f]{40}$'; then
    PR_STATE="unreadable"; PR_ERROR="gh named no head commit for pull request #$PR_NUMBER"; return
  fi
  PR_STATE="found"
}

CANDIDATES=""
BASE_SOURCE=""
PR_LINE=""

if [ -n "${2:-}" ]; then
  if ! ref_exists "$BASE"; then
    echo "ac-review-prompt: the requested base '$BASE' is not a branch or a commit of this repository." >&2
    exit 2
  fi
  CANDIDATES="$BASE"
  BASE_REQUIRED=1
  BASE_SOURCE="the base given on the command line"
  PR_LINE="not read (the base was given on the command line)"
else
  read_pull_request
  case "$PR_STATE" in
    found)
      if ! ref_exists "$PR_BASE_OID"; then
        echo "ac-review-prompt: pull request #$PR_NUMBER has the base $PR_BASE_NAME at commit $PR_BASE_OID," >&2
        echo "  and this repository does not have that commit. Run: git fetch origin $PR_BASE_NAME" >&2
        exit 2
      fi
      # The local checkout must hold the pull request: its head on GitHub is
      # HEAD or an ancestor of HEAD (commits that are not pushed yet sit on top
      # of it). A checkout that is behind GitHub, or was rewritten, is not it.
      if ! ref_exists "$PR_HEAD_OID" || ! git merge-base --is-ancestor "$PR_HEAD_OID" HEAD 2>/dev/null; then
        echo "ac-review-prompt: pull request #$PR_NUMBER has the head commit $PR_HEAD_OID on GitHub," >&2
        echo "  and the local branch $BRANCH does not contain it. Run: git pull" >&2
        echo "  (after a local rebase or amend: push first, then review)." >&2
        exit 2
      fi
      # The comparison starts where the two commits GitHub names part. With the
      # local HEAD in place of the pull request's head, a local merge of the
      # base moved that point past work that is in the pull request.
      PR_MERGE_BASE="$(git merge-base "$PR_BASE_OID" "$PR_HEAD_OID" 2>/dev/null || true)"
      if [ -z "$PR_MERGE_BASE" ]; then
        echo "ac-review-prompt: git finds no common ancestor of the base and the head of pull request #$PR_NUMBER" >&2
        echo "  ($PR_BASE_OID and $PR_HEAD_OID). The clone may be shallow or incomplete:" >&2
        echo "  git fetch --unshallow, then run this again." >&2
        exit 2
      fi
      CANDIDATES="$PR_BASE_OID"
      BASE_REQUIRED=1
      LABELLED_REF="$PR_BASE_OID"
      BASE_LABEL="$PR_BASE_NAME at ${PR_BASE_OID:0:9}"
      BASE_SOURCE="the open pull request #$PR_NUMBER on GitHub"
      PR_LINE="#$PR_NUMBER on GitHub, base $PR_BASE_NAME at ${PR_BASE_OID:0:9}"
      if [ -n "$STACK_BASE" ] && [ "$STACK_BASE" != "$PR_BASE_NAME" ]; then
        PR_LINE="$PR_LINE (the git setting names $STACK_BASE; the pull request decides)"
      fi
      ;;
    ambiguous)
      echo "ac-review-prompt: the branch $HEAD_NAME has more than one open pull request: $PR_LIST." >&2
      echo "  When their bases differ, name the base this work is reviewed against:" >&2
      echo "  git config $STACK_KEY <base branch>. When they have the same base, close the one not meant." >&2
      exit 2
      ;;
    unreadable)
      # No fall back here. With gh logged out, a stacked pull request got the
      # artifact against master again (measured 2026-12-26): the fault this
      # change exists for, behind one line in the prompt.
      echo "ac-review-prompt: this repository has a remote, and GitHub could not be asked for the pull request" >&2
      echo "  of the branch $HEAD_NAME: $PR_ERROR" >&2
      echo "  The base of a review is read from the pull request and is not guessed." >&2
      echo "  Make gh work (gh auth status), then run this again." >&2
      exit 2
      ;;
    notgithub)
      if [ -n "$STACK_BASE" ]; then
        echo "ac-review-prompt: the git setting $STACK_KEY is set, and gh reports that no remote of this" >&2
        echo "  repository is on GitHub. The setting names the base of a pull request on GitHub and cannot" >&2
        echo "  be checked here. Remove it: git config --unset $STACK_KEY" >&2
        exit 2
      fi
      PR_LINE="not read (gh reports that no remote of this repository is on GitHub)"
      ;;
    none) PR_LINE="no open pull request for the branch $HEAD_NAME on GitHub" ;;
    noremote) PR_LINE="not read (this repository has no remote)" ;;
    *)
      if [ -n "$(git remote 2>/dev/null)" ]; then
        echo "ac-review-prompt: no branch is checked out, so the pull request of this work cannot be found:" >&2
        echo "  check out the branch, then run this again." >&2
        exit 2
      fi
      PR_LINE="not read (no branch is checked out)"
      ;;
  esac

  if [ -z "$CANDIDATES" ] && [ -n "$STACK_BASE" ]; then
    # The setting is a branch name and nothing else. A revision expression
    # (HEAD~1), a commit id, or a tag with the name of the branch could put the
    # base anywhere, also on top of the work under review.
    if git show-ref --verify --quiet "refs/heads/$STACK_BASE" 2>/dev/null; then
      CANDIDATES="refs/heads/$STACK_BASE"
      BASE_LABEL="$STACK_BASE"
    elif git show-ref --verify --quiet "refs/remotes/origin/$STACK_BASE" 2>/dev/null; then
      CANDIDATES="refs/remotes/origin/$STACK_BASE"
      BASE_LABEL="origin/$STACK_BASE"
    else
      echo "ac-review-prompt: the git setting $STACK_KEY names '$STACK_BASE'," >&2
      echo "  and this repository has no branch $STACK_BASE and no origin/$STACK_BASE." >&2
      echo "  Correct the setting: git config $STACK_KEY <the branch this one sits on>" >&2
      exit 2
    fi
    LABELLED_REF="$CANDIDATES"
    BASE_REQUIRED=1
    BASE_SOURCE="the git setting $STACK_KEY"
  elif [ -z "$CANDIDATES" ]; then
    CANDIDATES="origin/$BRANCH main origin/main master origin/master"
    BASE_SOURCE="the fixed list (origin/$BRANCH, main, origin/main, master, origin/master)"
  fi
fi

MERGE_BASE=""
BASE_USED=""
NO_ANCESTOR=""
if [ -n "$PR_MERGE_BASE" ]; then
  # A pull request: the comparison point is already known from GitHub's two
  # commits. When it is HEAD itself, only uncommitted work is left (below).
  if [ "$PR_MERGE_BASE" != "$HEAD_FULL" ]; then
    MERGE_BASE="$PR_MERGE_BASE"
    BASE_USED="$PR_BASE_OID"
  fi
else
  for cand in $CANDIDATES; do
    diverging_base "$cand"
    case $? in
      0) MERGE_BASE="$MB_RESULT"; BASE_USED="$cand"; break ;;
      2) NO_ANCESTOR="$cand" ;;
    esac
  done
fi

# A named base that has no common ancestor with HEAD is an error. It was taken
# for "nothing diverges", and the artifact became the uncommitted changes only.
if [ -z "$MERGE_BASE" ] && [ -n "$NO_ANCESTOR" ] && [ -n "$BASE_REQUIRED" ]; then
  echo "ac-review-prompt: git finds no common ancestor of HEAD and the base ($NO_ANCESTOR)." >&2
  echo "  The clone may be shallow or incomplete: git fetch --unshallow, then run this again." >&2
  exit 2
fi

# A worktree with uncommitted changes is reviewable even when every ref is an
# ancestor of HEAD: the artifact is then the uncommitted delta against HEAD.
if [ -z "$MERGE_BASE" ]; then
  if git status --porcelain 2>/dev/null | grep -qv '^?? \.beads'; then
    MERGE_BASE="$HEAD_FULL"
    BASE_USED="HEAD (uncommitted work only)"
  else
    echo "ac-review-prompt: no base ref diverges from HEAD (tried: $CANDIDATES)" >&2
    echo "  and the working tree is clean — there is no artifact to review." >&2
    echo "  If this branch genuinely has unreviewed work, pass the base explicitly:" >&2
    echo "    ac-review-prompt.sh $CARD <base-ref>" >&2
    exit 2
  fi
fi

BASE="$BASE_USED"
# The reviewer reads a branch name, not a commit id or a full reference name.
if [ -n "$BASE_LABEL" ] && [ "$BASE_USED" = "$LABELLED_REF" ]; then
  BASE="$BASE_LABEL"
fi
COMMITS_SINCE_BASE="$(git rev-list --count "$MERGE_BASE..HEAD" 2>/dev/null || echo unknown)"

# ---------------------------------------------------------------------------
# The artifact: WORKING TREE INCLUDED (no ..HEAD), scoped to the card's paths
# when they parsed. Untracked files among the card's paths are appended via
# --no-index, since `git diff <base>` cannot see them.
# ---------------------------------------------------------------------------
if [ -n "$CARD_PATHS" ]; then
  SCOPE_NOTE="card's declared Files section ($(printf '%s\n' "$CARD_PATHS" | wc -l | tr -d ' ') paths)"
  # shellcheck disable=SC2086
  DIFF="$(printf '%s\n' "$CARD_PATHS" | xargs git diff "$MERGE_BASE" -- 2>/dev/null)"
  UNTRACKED="$(git status --porcelain --untracked-files=all 2>/dev/null | awk '$1=="??"{print $2}')"
  while IFS= read -r p; do
    [ -z "$p" ] && continue
    if printf '%s\n' "$CARD_PATHS" | grep -qxF "$p"; then
      EXTRA="$(git diff --no-index /dev/null "$p" 2>/dev/null || true)"
      DIFF="$DIFF
$EXTRA"
    fi
  done <<< "$UNTRACKED"
else
  SCOPE_NOTE="whole tree (no paths parsed from the card's Files section)"
  DIFF="$(git diff "$MERGE_BASE" -- . ':(exclude).beads' 2>/dev/null)"
fi

if [ -z "$(printf '%s' "$DIFF" | tr -d '[:space:]')" ]; then
  echo "ac-review-prompt: the diff against $BASE is empty for scope: $SCOPE_NOTE." >&2
  echo "  There is no artifact to review. Refusing to generate a review of nothing." >&2
  echo "  If the card's work lives at paths its Files section does not name," >&2
  echo "  fix the card's Files section — it is the reviewable contract." >&2
  exit 2
fi

# Tree state outside the card's scope, so the reviewer can fail the
# "diff shows ONLY files listed" check without receiving the whole branch.
# The working tree is reviewed on purpose (review before commit). So a file
# that the pull request on GitHub changes, and that the working tree or a commit
# not pushed yet has put back, is not in the artifact. The reviewer is told
# which files those are: without this the artifact was smaller than the pull
# request and nothing said so (Codex and Grok, 2026-12-26).
UNDONE=""
if [ "$PR_STATE" = "found" ] && [ -n "$PR_MERGE_BASE" ]; then
  if [ -n "$CARD_PATHS" ]; then
    PUBLISHED_FILES="$(printf '%s\n' "$CARD_PATHS" | xargs git diff --no-renames --name-only "$PR_MERGE_BASE" "$PR_HEAD_OID" -- 2>/dev/null | sort -u)"
    PRESENT_FILES="$(printf '%s\n' "$CARD_PATHS" | xargs git diff --no-renames --name-only "$PR_MERGE_BASE" -- 2>/dev/null | sort -u)"
  else
    PUBLISHED_FILES="$(git diff --no-renames --name-only "$PR_MERGE_BASE" "$PR_HEAD_OID" -- . ':(exclude).beads' 2>/dev/null | sort -u)"
    PRESENT_FILES="$(git diff --no-renames --name-only "$PR_MERGE_BASE" -- . ':(exclude).beads' 2>/dev/null | sort -u)"
  fi
  UNDONE="$(comm -23 <(printf '%s\n' "$PUBLISHED_FILES") <(printf '%s\n' "$PRESENT_FILES") | sed '/^$/d')"
fi

OUT_OF_SCOPE="$(git status --porcelain --untracked-files=all 2>/dev/null | grep -v '\.beads' | awk '{print $2}' | { grep -vxF -f <(printf '%s\n' "$CARD_PATHS") || true; } | sort)"

# ---------------------------------------------------------------------------
# Bulk goes to FILES with deterministic paths; the prompt carries their
# SHA-256. A pinned artifact the reviewer fetches and verifies resists
# curation better than a pasted copy: with an inline copy the model is the
# transport and can corrupt it in transit; with a hash the reviewer detects
# any alteration and can regenerate the diff from git independently.
# ---------------------------------------------------------------------------
STATE_DIR="${HOME}/.claude/state/ac-review"
mkdir -p "$STATE_DIR" || { echo "ac-review-prompt: cannot create $STATE_DIR" >&2; exit 2; }

SAFE="$(printf '%s' "$CARD" | tr -c 'A-Za-z0-9._-' '_')"
CRIT_FILE="$STATE_DIR/$SAFE.criteria.md"
DIFF_FILE="$STATE_DIR/$SAFE.diff"
VERDICT_FILE="$STATE_DIR/$SAFE.verdict.json"
VERDICT_LOG="$STATE_DIR/$SAFE.verdicts.log"

{
  printf '# %s — %s\n\n' "$CARD" "$TITLE"
  [ -n "$DESIGN" ] && printf '%s\n\n' "$DESIGN"
  printf '## Files (verbatim from the card — the declared change scope)\n%s\n\n' "$FILES_SECTION"
  printf '## Acceptance criteria (verbatim from the card)\n%s\n\n' "$ACS"
  printf '## Anti-patterns (verbatim from the card)\n%s\n\n' "$ANTI"
  printf '## Card notes (execution history: disclosures, evidence, prior rounds)\n'
  printf 'Treat these as CLAIMS BY THE IMPLEMENTER, not as findings. Verify them.\n%s\n' "$NOTES"
} > "$CRIT_FILE"

printf '%s\n' "$DIFF" > "$DIFF_FILE"

CRIT_SHA="$(shasum -a 256 < "$CRIT_FILE" | cut -d' ' -f1)"
DIFF_SHA="$(shasum -a 256 < "$DIFF_FILE" | cut -d' ' -f1)"
AC_COUNT="$(printf '%s' "$ACS" | grep -c '^- \[ \]' || true)"

cat <<PROMPT
You are an independent acceptance-criteria reviewer. Verify whether each
acceptance criterion is met by the artifact. You have no investment in closing
this card. Default to FAIL when evidence is ambiguous.

You are READ-ONLY with exactly one exception, stated at the end: writing your
own verdict artifact. Do not edit any other file. You may read files and run
read-only commands to confirm a cited line. Do not run test suites or builds —
their results are reported in the card notes and are not yours to reproduce.

This prompt was generated mechanically by ac-review-prompt.sh. The implementing
agent did not write it, did not choose which acceptance criteria you see, and
did not choose which files you see. If something you need is missing, say so
rather than assuming it was withheld deliberately.

## Card
$CARD — $TITLE
Tree under review: HEAD $HEAD_SHA, working tree included (base: $BASE)
Base chosen by: $BASE_SOURCE
Pull request: $PR_LINE
Commits since the base: $COMMITS_SINCE_BASE
Artifact scope: $SCOPE_NOTE
$AC_COUNT acceptance criteria

## Read these two files, and verify them BEFORE reviewing
1. Criteria, anti-patterns and card notes:
   $CRIT_FILE
   expected sha256 $CRIT_SHA
2. The artifact under review (the card's change set, board bookkeeping excluded):
   $DIFF_FILE
   expected sha256 $DIFF_SHA

Run: shasum -a 256 $CRIT_FILE $DIFF_FILE
If either digest differs from the expected value above, STOP and report
ARTIFACT HASH MISMATCH as your entire answer. Do not review altered material.

## In the pull request on GitHub, and not in this artifact
Files that the pull request changes and that show no change in this artifact
(empty means none, and also when the branch has no pull request):
$UNDONE
The working tree, or a commit that is not pushed yet, puts these files back to
the base. They are not reviewed here. Say so in your report when a criterion
depends on one of them.

## Tree state outside the card's declared scope
Changed-or-untracked paths NOT in the card's Files section (empty means none):
$OUT_OF_SCOPE
A card whose diff must show ONLY its listed files fails if its work leaked
into paths above; unrelated pre-existing entries are not the card's failure —
judge which is which.

## Your task
For EACH acceptance criterion above, report:
- AC: the criterion text
- Verdict: PASS or FAIL
- Evidence: the specific diff line, test name, or output that proves it. If
  FAIL, state exactly what is missing or wrong.

Judge each criterion in ordinary use: the inputs and files that the card's own
tools, and a person who uses them as intended, produce. A way to defeat the
change on purpose (a file written by hand to deceive it, input built to slip
past a guard) does not make a criterion FAIL, unless the criterion itself says
that the change must withstand it. List each such point under design-doc gaps,
beginning with "NOTE, deliberate misuse:". These notes are for the owner and
do not change a verdict.

Then report:
- Anti-pattern violations, citing lines. EXCEPTION: a DISCLOSED
  you-find-it-you-fix-it fix is not a violation — verify the disclosure and its
  evidence instead of failing the card's lock.
- Design-doc gaps: quote the requirement, state what the diff does not cover.
- Type safety: any \`as any\`, \`as unknown\`, \`@ts-ignore\`, or other bypass.
- Test quality: any test that would still pass if the code were broken.

## Your verdict artifact — the one write you perform
After composing your report, write your verdict JSON (the exact object below)
to: $VERDICT_FILE
and append ONE line to: $VERDICT_LOG
in the form: <PASS|FAIL> $DIFF_SHA
The gate that unblocks this card re-derives these hashes from the current tree
and honours your verdict only while they still match — your write is what makes
the review verifiable after your context is gone.

Delivery: after writing both files, deliver the COMPLETE report (per-AC
verdicts, findings, then the JSON) as your final response and end your turn.
Your final response is the only channel the orchestrator reads — do not wait
for further instructions, do not ask whether to proceed, and do not stop after
writing the files. End the report with exactly this JSON and nothing after it:
{"card_id": "$CARD", "overall_verdict": "PASS"|"FAIL", "criteria_sha256": "$CRIT_SHA", "diff_sha256": "$DIFF_SHA", "ac_results": [{"criterion": "...", "verdict": "PASS"|"FAIL", "evidence": "..."}], "anti_pattern_violations": [], "design_doc_gaps": [], "type_safety_issues": [], "weak_tests": []}
PROMPT
