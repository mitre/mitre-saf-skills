#!/usr/bin/env bash
# AC-verify gate enforcement, TIERED — PreToolUse(Bash).
#
# CONTRACT (2026-08-10, Aaron's ruling, replacing 2026-08-09's human-only rule):
#   The 2026-08-09 incident was too-broad SELF-approval; the human-only remedy
#   overcorrected into zero autonomy and made Aaron a rubber stamp — typing
#   resolves on the model's say-so adds friction, not assurance. This hook
#   implements the researched middle ground (graduated oversight: arXiv
#   2606.22484; tiered autonomy per the agent-guardrail literature; GitHub
#   auto-merge-on-green as the software-native precedent):
#
#   TIER 2 — evidence-conditional self-resolution (normal full-mode cards):
#     the model may resolve an AC gate ONLY when this hook can verify, without
#     trusting the model, that the canonical reviewer ran against the CURRENT
#     tree and recorded PASS: a verdict artifact exists, names this card, says
#     PASS, and its embedded hashes match hashes THIS HOOK re-derives by
#     re-running the canonical generator at resolve time. Code changed since
#     review => hashes differ => stale => denied. Every self-resolution is
#     appended to a session ledger for Aaron's audit.
#
#   TIER 1 — Aaron's key, always (his terminal, where hooks do not run):
#     * the card carries the `human-gate` label (applied at carding for
#       security-sensitive, outward-facing, and release work)
#     * the card FLAPPED: >= FLAP_LIMIT recorded FAIL verdicts (momentum
#       failure — repeated fix-until-it-passes needs human eyes)
#     * the CREDIT is spent: >= UNAUDITED_BUDGET self-resolutions on this
#       <repo>@<branch> are still awaiting Aaron's audit (structural
#       anti-momentum brake — a hot streak pauses for audit no matter how good
#       it feels). Credit is returned by his audit, never by the clock:
#       `ac-audit-ledger.sh ack '<repo>@<branch>'`. Corrected 2026-08-11 —
#       this was a bare line count over a session_id-keyed ledger with no drain
#       at all, so a spent budget outlived the audit that should have cleared
#       it and wedged the next day's work. See ac-audit-ledger.sh.
#     * anything this hook cannot positively verify (fail closed)
#
#   STATED HONESTLY: the verdict artifact is written by the reviewer subagent,
#   and no in-process scheme can cryptographically distinguish its writes from
#   the model's — a deliberate multi-step fabrication remains possible. The
#   countermeasures are detection, not impossibility: the ledger records every
#   self-resolution with the evidence it relied on — including skill_marker=,
#   which says whether gate22-mark-skill.sh saw the project-ac-verify SKILL run
#   for that card — and Aaron audits the ledger. Honest-path cheap, bypass
#   auditable — the same philosophy as bd close --force being blocked rather
#   than hidden.
#
#   The marker is EVIDENCE, NEVER A CONDITION. It is written in response to the
#   model's own action, so proof-of-invocation is not proof-of-review, and no
#   marker the model can trigger ever could be — which is why enforcement was
#   moved off it on 2026-08-09. Requiring it would add friction and no
#   assurance. Recording it makes the anomaly visible: an allowed
#   self-resolution with no invocation on record.
#   (Corrected 2026-08-11: this block previously claimed the marker served as an
#   independent cross-check while NOTHING read it — the claim was true of the
#   design's intent and false of the code. It is now read at decision time and
#   written into the ledger line.)
#
# THE REVIEW POLICY (2026-12-27, the owner's ruling; design:
# docs/cross-family-ac-review-design.md, "Revision of 2026-12-27"). One reviewer decides a
# card, and the policy names which one counts:
#   same-family    the harness's own reviewer (<card>.verdict.json): the gate as it worked
#                  before this change.
#   require-other  a reviewer of another model family than the maker, run by
#                  ac_review_run.py (<card>.xfamily.verdict.json). Nothing else opens the gate.
#   prefer-other   (the default) a reviewer of another family; or the harness's own reviewer
#                  when the runner's current record for the card says that no reviewer of
#                  another family was usable and that none was left out of the order.
# The policy and the maker's family are the gate's OWN settings: AC_REVIEW_POLICY and
# AC_MAKER_FAMILY in the environment of this hook's process, which the owner sets in the
# "env" section of the Claude settings file. A value typed on the command that this hook
# inspects never reaches this process, so the maker cannot choose the policy for one card.
# The runner's settings do come from the maker's command, so the gate refuses a verdict
# whose recorded policy or maker's family differs from its own.
# The flap count is of the reviewer that counts. Tier 1 is unchanged.
#
# Board hygiene is preserved: the guard engages only on gates whose stored
# description carries the AC-verify reason written at card start by project-tdd
# Gate 0. Orphaned gates, probe gates and formula gates resolve normally.

set -uo pipefail

UNAUDITED_BUDGET=10 # Aaron, 2026-08-15: raised from 5 — self-resolutions outstanding before he must audit
FLAP_LIMIT=2       # recorded FAIL verdicts on a card before it needs his eyes

# AC_REVIEW_STATE_DIR exists so the behavioral tests can run against a scratch
# state directory instead of the real one. Untested enforcement is how the
# credit defect survived: the committed suite pointed at this hook's deleted
# predecessor, so every DENY case silently reported ALLOW.
STATE_DIR="${AC_REVIEW_STATE_DIR:-${HOME}/.claude/state/ac-review}"
# Siblings are resolved relative to THIS script so the repo copy is self-consistent
# and the installed symlink resolves to the same files.
HOOK_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
GEN="$HOOK_DIR/ac-review-prompt.sh"
LEDGERER="$HOOK_DIR/ac-audit-ledger.sh"

INPUT="$(cat)"
RAW_COMMAND="$(printf '%s' "$INPUT" | jq -r '.tool_input.command // empty' 2>/dev/null)"
SESSION="$(printf '%s' "$INPUT" | jq -r '.session_id // "nosession"' 2>/dev/null)"

[ -z "$RAW_COMMAND" ] && exit 0

# Match only REAL invocations, not the phrase appearing inside a quoted
# argument. Without this, `bd remember "... denies bd gate resolve ..."`
# self-blocks (observed 2026-08-09). A genuine command sits outside quotes.
# A line that ends in a backslash goes on in the next line, so the two are joined first.
COMMAND="$(printf '%s' "$RAW_COMMAND" | perl -0777 -pe "s/\\\\\\n//g; s/'[^'\\n]*'//g; s/\"[^\"\\n]*\"//g")"

POLICY="${AC_REVIEW_POLICY:-prefer-other}"
MAKER="${AC_MAKER_FAMILY:-}"
# As in ac_review_run.py: with no setting, a session inside Claude Code has an anthropic maker.
if [ -z "$MAKER" ] && [ "${CLAUDECODE:-}" = "1" ]; then MAKER="anthropic"; fi

# Each verdict file is read ONCE, into a variable, and every field comes from that one
# reading. The runner publishes a verdict by replacing the file; a gate that read a file
# in steps could take PASS from one revision and the hashes from the next.
# field <json text> <key>: the text of that key; nothing when the key is absent; and
# "!invalid" when the text is not a JSON object or the key holds anything but a plain word
# (letters, digits, dot, underscore, hyphen), so a field of the wrong kind is never read as
# absent, and text with a line end or a space is never read as the word it starts with.
# Every field the gate reads is such a word: a card id, a verdict, a hash, a policy, a
# reviewer, a family.
field() {
  jq -r --arg k "$2" 'if type != "object" then "!invalid" elif has($k) | not then ""
    elif (.[$k] | type) == "string" and .[$k] != "" and (.[$k] | test("[^A-Za-z0-9._-]") | not) then .[$k] else "!invalid" end' <<<"$1" 2>/dev/null \
    || printf '!invalid'
}

# family_of <reviewer>: the family of a reviewer of the runner's table (ac_review_run.py,
# REVIEWERS), or nothing for a name that is not in it.
family_of() {
  case "$1" in
    codex) printf 'openai' ;;
    agy) printf 'google' ;;
    claude) printf 'anthropic' ;;
  esac
}

deny() {
  jq -nc --arg reason "$1" '{
    hookSpecificOutput: {
      hookEventName: "PreToolUse",
      permissionDecision: "deny",
      permissionDecisionReason: $reason
    }
  }'
  exit 0
}

# --- bd close --force : never automatic --------------------------------------
if printf '%s' "$COMMAND" | grep -Eq '(^|[[:space:]])bd[[:space:]]+close([[:space:]]|$)' \
   && printf '%s' "$COMMAND" | grep -Eq '(^|[[:space:]])--force([[:space:]]|$)'; then
  deny "BLOCKED: 'bd close --force' bypasses an unsatisfied gate. That is Aaron's call, not yours. Report the card as ready and stop."
fi

# --- the ids that the command resolves or closes ------------------------------
# Whether the command holds a real invocation is decided on COMMAND (quoted text removed),
# as before. WHICH ids it names is read from the arguments of each `bd gate resolve` and
# `bd close` invocation itself, in the raw command: its words up to the next separator
# (; & | or a line end), with their quotes removed. Options are skipped, and so is the value
# of an option that takes one; redirections are skipped. A word of another command is never
# taken for an id. (2026-12-28: every plain word after the command was a candidate, so a
# quoted id was not seen at all, and the words of a pipe were looked up as ids.)
# A command that does not hold the letters "bd" has nothing to read.
case "$RAW_COMMAND" in *bd*) ;; *) exit 0 ;; esac

# One line for each finding: "resolve<TAB>id", "close<TAB>id", "unreadable<TAB>word" (an
# argument that is no plain id: a variable, a substitution), "elsewhere<TAB>option" (an option
# that points bd at another folder or board), "noid<TAB>resolve" (a resolve with no id),
# "optionfirst<TAB>option" (an option between bd and the words close or resolve).
#
# Backslashes (2026-12-28). A line that ends in a backslash is joined with the next one. The
# reader knows no other use of a backslash outside quotes, and it is not taught any: when the
# command holds a backslash, the number of invocations the reader found is checked against a
# plain reading of the text as it came (quote characters and backslashes removed, nothing
# joined). When the plain reading shows more, the reader lost one (a quote character behind a
# backslash is no quote for the shell; two backslashes at a line end join nothing), and the
# hook denies.
# An option directly after bd (bd --actor x close ID): the reader does not know which options
# take a value, so it cannot tell where the command words are. When `close` or `resolve`
# follows in that invocation, the hook denies and asks for the command words first. A command name hidden on purpose (a variable, a
# wrapper script) is not read at all: that is for the audit ledger and the review, not for
# this guard.
TARGETS="$(printf '%s' "$RAW_COMMAND" | perl -0777 -ne '
  my $plain = $_;
  s/\\\n//g;
  s/\n/ ; /g;
  s/[0-9]*[<>]&[0-9-]+//g;        # 2>&1 and the like: a redirection, not an argument
  s/&>>?/ > /g; s/>\|/ > /g;       # &> file, &>> file and >| file: redirections too
  my @w;
  while (/\G\s*((?:"(?:[^"\\]|\\.)*"|\x27[^\x27]*\x27|[^\s"\x27;&|]+)+|[;&|]+)/gc) { push @w, $1 }
  # Not every character was read (an unclosed quote): the words cannot be told apart, so
  # the hook denies. Status 3 reaches the "could not read" denial below.
  /\G\s*/gc; exit 3 if (pos($_) // 0) < length($_);
  my %takes_value = map { $_ => 1 } qw(-r --reason --reason-file --session --if-revision
    --actor --dolt-auto-commit --mem-profile -C --directory --db --database);
  my %elsewhere = map { $_ => 1 } qw(-C --directory --db --database --global);
  my $unquote = sub { my $t = shift; $t =~ s/"((?:[^"\\]|\\.)*)"|\x27([^\x27]*)\x27/defined $1 ? $1 : $2/ge; $t };
  my $found = 0;
  for (my $i = 0; $i < @w; $i++) {
    # Compared without their quotes: "bd" close is the same command as bd close. A quoted
    # sentence is one word, so the words inside it are never taken for a command.
    next unless $unquote->($w[$i]) eq "bd";
    my ($mode, $j);
    my ($next, $after) = map { $unquote->($w[$_] // "") } ($i + 1, $i + 2);
    if ($next =~ /^-/) {
      for (my $k = $i + 1; $k < @w && $w[$k] !~ /^[;&|]+$/; $k++) {
        my $t = $unquote->($w[$k]);
        if ($t eq "close" || $t eq "resolve") { print "optionfirst\t$next\n"; $found++; last }
      }
      next;
    }
    if ($next eq "gate" && $after eq "resolve") { ($mode, $j) = ("resolve", $i + 3) }
    elsif ($next eq "close") { ($mode, $j) = ("close", $i + 2) }
    else { next }
    $found++;
    my ($ids, $help) = (0, 0);
    for (; $j < @w; $j++) {
      my $raw = $w[$j];
      last if $raw =~ /^[;&|]+$/;
      if ($raw =~ /^[0-9]*(?:>>?|<)(.*)$/) { $j++ if $1 eq ""; next }      # a redirection
      my $word = $unquote->($raw);
      if ($raw =~ /^-/) {
        (my $name = $word) =~ s/=.*//s;
        $help = 1 if $name eq "--help" || $name eq "-h";             # asks for the help text only
        print "elsewhere\t$name\n" if $elsewhere{$name};
        $j++ if $takes_value{$word};                                       # its value follows
        next;
      }
      if ($word =~ /^[A-Za-z0-9][A-Za-z0-9._-]*$/) { print "$mode\t$word\n"; $ids++ }
      else { $word =~ s/\s+/ /g; print "unreadable\t$word\n"; $ids++ }
    }
    print "noid\t$mode\n" if $mode eq "resolve" && !$ids && !$help;
  }
  if ($plain =~ /\\/) {
    $plain =~ s/["\x27\\]//g;
    my $shown = () = $plain =~ /\bbd\b[^;&|\n]*?\s(?:close|gate\s[^;&|\n]*?\bresolve)\b/g;
    exit 4 if $shown > $found;
  }
')"
case $? in
  0) ;;
  4) deny "BLOCKED: this command holds a backslash, and a plain reading of it shows a 'bd close' or 'bd gate resolve' that the gate could not read as a command, so it cannot check it. Write the bd command plainly, without a backslash. If the words are only text (a note, a message), put that text in a file and pass the file." ;;
  *) deny "BLOCKED: the gate could not read this command with certainty (an unclosed quote, or a form it does not know), so it cannot check the bd command in it. Write the command plainly, or ask Aaron to resolve or close it." ;;
esac
[ -z "$TARGETS" ] && exit 0   # no resolve and no close of anything: not this hook's business

WORD="$(printf '%s\n' "$TARGETS" | awk -F'\t' '$1 == "optionfirst" {print $2; exit}')"
if [ -n "$WORD" ]; then
  deny "DENIED: this bd command has an option (${WORD}) between 'bd' and its command words, so the gate cannot tell with certainty what it resolves or closes. Write the command words first ('bd close ID ...', 'bd gate resolve ID ...') and the options after them."
fi
WORD="$(printf '%s\n' "$TARGETS" | awk -F'\t' '$1 == "unreadable" {print $2; exit}')"
if [ -n "$WORD" ]; then
  deny "DENIED: the gate cannot read an id of this bd command (${WORD}): an id given through a variable or a substitution cannot be looked up before the command runs. Write the id itself."
fi
WORD="$(printf '%s\n' "$TARGETS" | awk -F'\t' '$1 == "elsewhere" {print $2; exit}')"
if [ -n "$WORD" ]; then
  deny "DENIED: this bd command names another folder or board (${WORD}), and the gate looks ids up from the session's folder only. Run it from the folder of the board, without ${WORD}."
fi
if printf '%s\n' "$TARGETS" | grep -q '^noid'; then
  deny "BLOCKED: could not determine which gate 'bd gate resolve' targets, so it cannot be checked against the AC-verify guard. Name the gate's id right after the command."
fi

# Every id must be known to the board of the session's folder. "Nothing found" is never read
# as "not a review gate", and one known id does not cover an unknown one.
UNKNOWN=""
while IFS="$(printf '\t')" read -r MODE ID; do
  [ -z "$ID" ] && continue
  DETAIL="$(bd show "$ID" 2>/dev/null)"
  if [ -z "$DETAIL" ]; then UNKNOWN="${UNKNOWN:+$UNKNOWN }$ID"; fi
done <<EOF_TARGETS
$TARGETS
EOF_TARGETS
if [ -n "$UNKNOWN" ]; then
  deny "DENIED: the ids in this bd command (${UNKNOWN}) could not be looked up on a board from the session's folder ($(pwd)), so the gate cannot check it. This hook does not follow a change of folder inside the command: make the folder of the board the session's working folder (a 'cd' on its own, before the command) and run it again."
fi

while IFS="$(printf '\t')" read -r MODE ID; do
  [ -z "$ID" ] && continue
  DETAIL="$(bd show "$ID" 2>/dev/null)"
  [ -z "$DETAIL" ] && continue

  printf '%s' "$DETAIL" | grep -Eq 'Type:[[:space:]]*gate' || continue
  printf '%s' "$DETAIL" | grep -Eqi 'AC verification required|project-ac-verify' || continue

  # Closing a gate directly skips every check below — resolution is the ONE path.
  if [ "$MODE" = "close" ]; then
    deny "BLOCKED: ${ID} is an AC-verify gate. Gates are resolved ('bd gate resolve ${ID}'), not closed — the resolve path is where the evidence checks run."
  fi

  BLOCKED_CARD="$(printf '%s' "$DETAIL" | grep -Eo 'blocking[[:space:]]+[A-Za-z0-9._-]+' | awk '{print $2}' | head -1)"
  if [ -z "$BLOCKED_CARD" ]; then
    deny "BLOCKED: ${ID} is an AC-verify gate but the card it blocks could not be determined. Failing closed — ask Aaron to resolve it."
  fi

  SAFE="$(printf '%s' "$BLOCKED_CARD" | tr -c 'A-Za-z0-9._-' '_')"
  SAME_FILE="$STATE_DIR/$SAFE.verdict.json"           # the harness's own reviewer
  SAME_LOG="$STATE_DIR/$SAFE.verdicts.log"
  OTHER_FILE="$STATE_DIR/$SAFE.xfamily.verdict.json"  # the runner: another family, or "none"
  OTHER_LOG="$STATE_DIR/$SAFE.xfamily.verdicts.log"
  RUNNER="ac_review_run.py ${BLOCKED_CARD}"

  # ---- the gate's own settings, and the reviewer that counts ----------------
  case "$POLICY" in
    prefer-other|require-other|same-family) ;;
    *) deny "DENIED: the gate's setting AC_REVIEW_POLICY is '${POLICY}'. It must be prefer-other, require-other or same-family. The owner sets it in the settings file; Aaron can resolve ${ID} himself." ;;
  esac
  case "$MAKER" in
    anthropic|openai|google) ;;
    *) deny "DENIED: the gate cannot tell the maker's model family: its setting AC_MAKER_FAMILY is '${MAKER}'. It must be anthropic, openai or google. The owner sets it in the settings file; Aaron can resolve ${ID} himself." ;;
  esac
  SAME_JSON=""; OTHER_JSON=""
  [ -f "$SAME_FILE" ] && SAME_JSON="$(cat "$SAME_FILE" 2>/dev/null)"
  [ -f "$OTHER_FILE" ] && OTHER_JSON="$(cat "$OTHER_FILE" 2>/dev/null)"
  OTHER_VERDICT=""
  [ -n "$OTHER_JSON" ] && OTHER_VERDICT="$(field "$OTHER_JSON" overall_verdict)"
  case "$POLICY" in
    same-family) COUNTS="same" ;;
    require-other) COUNTS="other" ;;
    prefer-other)
      # A review by another family counts whenever one ran. The harness's own reviewer
      # counts only beside the runner's record that none was usable (checked below).
      if [ -n "$OTHER_JSON" ] && [ "$OTHER_VERDICT" != "NONE" ]; then COUNTS="other"; else COUNTS="same"; fi ;;
  esac
  if [ "$COUNTS" = "other" ]; then VERDICT_JSON="$OTHER_JSON"; VERDICT_LOG="$OTHER_LOG"
  else VERDICT_JSON="$SAME_JSON"; VERDICT_LOG="$SAME_LOG"; fi
  KEY="$([ -x "$LEDGERER" ] && "$LEDGERER" key 2>/dev/null || echo "unknown@unknown")"

  # ---- TIER 1: Aaron's key required ----------------------------------------
  if bd label list "$BLOCKED_CARD" 2>/dev/null | grep -q 'human-gate'; then
    deny "TIER 1: ${BLOCKED_CARD} carries the human-gate label (security-sensitive, outward-facing, or release work). Aaron resolves this one himself: bd gate resolve ${ID} --reason \"...\". Report the card as ready with its evidence."
  fi

  if [ -f "$VERDICT_LOG" ]; then
    FAILS="$(grep -c '^FAIL' "$VERDICT_LOG" 2>/dev/null || true)"
    if [ "${FAILS:-0}" -ge "$FLAP_LIMIT" ]; then
      deny "TIER 1 (flap): ${BLOCKED_CARD} has ${FAILS} recorded FAIL verdicts — repeated fix-until-green needs human eyes. Aaron resolves: bd gate resolve ${ID} --reason \"...\"."
    fi
  fi

  # Credit, not a clock. USED is self-resolutions OUTSTANDING — emitted minus
  # audited — so Aaron's audit is what returns capacity. Keyed on <repo>@<branch>,
  # the durable thing the audit is about, NOT on session_id (whose lifetime is
  # undocumented and in practice spans compaction and days: on 2026-08-11 a spent
  # day-old budget blocked work Aaron had already audited). Rationale, precedent
  # and the rejected time-window designs: ac-audit-ledger.sh header.
  USED=0
  if [ -x "$LEDGERER" ]; then
    USED="$("$LEDGERER" count "$KEY" 2>/dev/null || echo 0)"
  else
    deny "TIER 1: the audit ledger helper is missing at ${LEDGERER}, so outstanding-credit cannot be counted. Failing closed — ask Aaron to resolve ${ID} and restore the helper."
  fi
  if [ "${USED:-0}" -ge "$UNAUDITED_BUDGET" ]; then
    OUTSTANDING="$("$LEDGERER" list "$KEY" 2>/dev/null | sed 's/^/    /')"
    deny "TIER 1 (credit): ${USED}/${UNAUDITED_BUDGET} self-resolutions on ${KEY} are awaiting your audit, so the model has no credit left. Time does not restore it — your audit does.
Outstanding:
${OUTSTANDING}
When you have reviewed them:  ${LEDGERER} ack '${KEY}'
Then this resolves normally. To sign this one yourself instead: bd gate resolve ${ID} --reason \"...\"."
  fi

  # ---- TIER 2: evidence verification ---------------------------------------
  # The runner's file is read under every policy but same-family: as the verdict that
  # counts, or (prefer-other) as the record that no reviewer of another family was usable.
  NONE_CRIT=""; NONE_DIFF=""
  if [ "$COUNTS" = "other" ] || [ "$POLICY" = "prefer-other" ]; then
    if [ -z "$OTHER_JSON" ]; then
      if [ "$COUNTS" = "other" ]; then
        deny "DENIED (no evidence): no verdict of a reviewer of another model family exists for ${BLOCKED_CARD}, and the policy is ${POLICY}. Run ${RUNNER} from the folder of the work."
      fi
      deny "DENIED: the policy is prefer-other. A same-family review counts only beside the runner's record that no reviewer of another model family was usable, and ${BLOCKED_CARD} has no such record. Run ${RUNNER} from the folder of the work."
    fi
    O_CARD="$(field "$OTHER_JSON" card_id)"
    if [ "$O_CARD" != "$BLOCKED_CARD" ]; then
      deny "DENIED: the runner's verdict artifact names '${O_CARD}', not ${BLOCKED_CARD}. Re-run ${RUNNER}."
    fi
    O_POLICY="$(field "$OTHER_JSON" policy)"
    O_MAKER="$(field "$OTHER_JSON" maker_family)"
    if [ "$O_POLICY" != "$POLICY" ] || [ "$O_MAKER" != "$MAKER" ]; then
      deny "DENIED: the runner's record for ${BLOCKED_CARD} was made under policy '${O_POLICY}' for a maker of family '${O_MAKER}'; the gate's own settings are policy '${POLICY}' and maker family '${MAKER}'. Re-run ${RUNNER} with the owner's settings."
    fi
    if [ "$OTHER_VERDICT" = "NONE" ]; then
      if [ "$POLICY" = "require-other" ]; then
        deny "DENIED: the runner recorded that no reviewer of another family was usable for ${BLOCKED_CARD}, and the policy is require-other, so nothing else opens this gate. Make a reviewer usable and re-run ${RUNNER}, or Aaron resolves ${ID} himself."
      fi
      # Exactly an empty list. A list that prints as nothing ([null], [""]) is not empty.
      LEFT_OUT="$(jq -r 'if (.usable_left_out | type) == "array" and (.usable_left_out | length) == 0 then "" else "recorded as " + (.usable_left_out | tojson) end' <<<"$OTHER_JSON" 2>/dev/null)" || LEFT_OUT="not readable"
      if [ -n "$LEFT_OUT" ]; then
        deny "DENIED: the runner's record for ${BLOCKED_CARD} says a usable reviewer of another family was left out of the order (${LEFT_OUT}), so a same-family review does not count under prefer-other. Re-run ${RUNNER} with that reviewer in AC_REVIEWERS."
      fi
      # The record must say "none" wherever it says who reviewed, and its own list of
      # checks must name no usable reviewer: a record that contradicts itself proves nothing.
      CONTRADICTION="$(jq -r '[
          (if .reviewer != "none" then "reviewer" else empty end),
          (if .reviewer_family != "none" then "reviewer_family" else empty end),
          (if .cross_family != "none" then "cross_family" else empty end),
          (if has("reviewers_checked") and ((.reviewers_checked | type) != "object"
              or ([.reviewers_checked[] | select(. == "usable")] | length) > 0)
           then "reviewers_checked" else empty end)
        ] | join(", ")' <<<"$OTHER_JSON" 2>/dev/null)" || CONTRADICTION="not readable"
      if [ -n "$CONTRADICTION" ]; then
        deny "DENIED: the runner's record for ${BLOCKED_CARD} says that no reviewer ran, but it contradicts itself (${CONTRADICTION}). Re-run ${RUNNER}."
      fi
      NONE_CRIT="$(field "$OTHER_JSON" criteria_sha256)"
      NONE_DIFF="$(field "$OTHER_JSON" diff_sha256)"
    fi
  fi

  if [ "$COUNTS" = "other" ]; then
    REVIEWER="$(field "$VERDICT_JSON" reviewer)"
    FAMILY="$(field "$VERDICT_JSON" reviewer_family)"
    SAME_FAMILY="no"
    WHO="the reviewer of another family (${REVIEWER})"
    AGAIN="re-run ${RUNNER}"
    case "$REVIEWER" in
      *[!A-Za-z0-9._-]*) deny "DENIED: the runner's verdict for ${BLOCKED_CARD} names a reviewer that is not a plain name. Re-run ${RUNNER}." ;;
    esac
    case "$FAMILY" in
      anthropic|openai|google) ;;
      *) deny "DENIED: the runner's verdict for ${BLOCKED_CARD} names the reviewer family '${FAMILY}', which is not a known family. Re-run ${RUNNER}." ;;
    esac
    if [ "$FAMILY" != "$(family_of "$REVIEWER")" ]; then
      deny "DENIED: the runner's verdict for ${BLOCKED_CARD} names the reviewer '${REVIEWER}' with the family '${FAMILY}'; the runner's table has no such reviewer of that family. Re-run ${RUNNER}."
    fi
    if [ "$FAMILY" = "$MAKER" ] || [ -z "$REVIEWER" ] || [ "$REVIEWER" = "none" ]; then
      deny "DENIED: the reviewer '${REVIEWER}' in the runner's verdict for ${BLOCKED_CARD} is of the family '${FAMILY}', the maker's own (${MAKER}). Under ${POLICY} the reviewer that counts is of another family. Re-run ${RUNNER}."
    fi
  else
    REVIEWER="harness"
    FAMILY="$MAKER"
    SAME_FAMILY="yes"
    WHO="the same-family reviewer"
    AGAIN="re-run /project-ac-verify ${BLOCKED_CARD}"
    if [ -z "$VERDICT_JSON" ]; then
      deny "DENIED (no evidence): no verdict of the same-family reviewer exists for ${BLOCKED_CARD} (policy ${POLICY}). Run /project-ac-verify ${BLOCKED_CARD} — the canonical reviewer writes the verdict artifact this gate checks."
    fi
    # The harness's reviewer writes no settings into its verdict (2026-12-27). One that does
    # (the runner, for a harness with no reviewer of its own) is held to the gate's settings.
    H_POLICY="$(field "$VERDICT_JSON" policy)"
    H_MAKER="$(field "$VERDICT_JSON" maker_family)"
    H_FAMILY="$(field "$VERDICT_JSON" reviewer_family)"
    if [ -n "$H_FAMILY" ] && [ "$H_FAMILY" != "$MAKER" ]; then
      deny "DENIED: the same-family verdict for ${BLOCKED_CARD} names a reviewer of the family '${H_FAMILY}', but the maker's family is '${MAKER}'. A review by another family is recorded by ${RUNNER}, in its own file."
    fi
    if { [ -n "$H_POLICY" ] && [ "$H_POLICY" != "$POLICY" ]; } || { [ -n "$H_MAKER" ] && [ "$H_MAKER" != "$MAKER" ]; }; then
      deny "DENIED: the same-family verdict for ${BLOCKED_CARD} was made under policy '${H_POLICY}' for a maker of family '${H_MAKER}'; the gate's own settings are policy '${POLICY}' and maker family '${MAKER}'. Under the owner's settings, ${AGAIN}."
    fi
  fi

  V_CARD="$(field "$VERDICT_JSON" card_id)"
  V_VERDICT="$(field "$VERDICT_JSON" overall_verdict)"
  V_CRIT="$(field "$VERDICT_JSON" criteria_sha256)"
  V_DIFF="$(field "$VERDICT_JSON" diff_sha256)"

  if [ "$V_CARD" != "$BLOCKED_CARD" ]; then
    deny "DENIED: the verdict artifact of ${WHO} names '${V_CARD}', not ${BLOCKED_CARD}. To get a current one, ${AGAIN}."
  fi
  if [ "$V_VERDICT" != "PASS" ]; then
    deny "DENIED: the verdict of ${WHO} for ${BLOCKED_CARD} is '${V_VERDICT}', not PASS (policy ${POLICY}). Fix the findings and ${AGAIN}."
  fi
  if [ -z "$V_CRIT" ] || [ -z "$V_DIFF" ]; then
    deny "DENIED: the verdict artifact of ${WHO} for ${BLOCKED_CARD} carries no artifact hashes, so freshness cannot be verified. With the current generator, ${AGAIN}."
  fi

  # Freshness: re-derive the hashes from the CURRENT tree via the canonical
  # generator. Any code or card change since the review changes a hash and the
  # PASS no longer applies. This is the check that makes self-resolution safe
  # to allow at all.
  # The two artifacts of an earlier state are removed first: if the generator then writes
  # nothing here (it failed quietly, or it writes in another folder than this gate reads),
  # the old pair cannot be hashed as the current state.
  if ! rm -f "$STATE_DIR/$SAFE.criteria.md" "$STATE_DIR/$SAFE.diff" 2>/dev/null; then
    deny "DENIED: the review artifacts of an earlier state of ${BLOCKED_CARD} could not be removed from ${STATE_DIR}, so they cannot be told from current ones. Ask Aaron if this persists."
  fi
  if ! "$GEN" "$BLOCKED_CARD" >/dev/null 2>"$STATE_DIR/.gen_err_$SAFE"; then
    GERR="$(head -3 "$STATE_DIR/.gen_err_$SAFE" 2>/dev/null | tr '\n' ' ')"
    rm -f "$STATE_DIR/.gen_err_$SAFE"
    deny "DENIED: could not re-derive the review artifact for ${BLOCKED_CARD} (${GERR}). Without regeneration, freshness cannot be checked. Ask Aaron if this persists."
  fi
  rm -f "$STATE_DIR/.gen_err_$SAFE"

  NOW_CRIT="$(shasum -a 256 < "$STATE_DIR/$SAFE.criteria.md" 2>/dev/null | cut -d' ' -f1)"
  NOW_DIFF="$(shasum -a 256 < "$STATE_DIR/$SAFE.diff" 2>/dev/null | cut -d' ' -f1)"

  if [ ! -f "$STATE_DIR/$SAFE.criteria.md" ] || [ ! -f "$STATE_DIR/$SAFE.diff" ] || [ -z "$NOW_CRIT" ] || [ -z "$NOW_DIFF" ]; then
    deny "DENIED: the generator ran, but the review artifacts of ${BLOCKED_CARD} were not written in ${STATE_DIR}, so freshness cannot be checked. Ask Aaron if this persists."
  fi
  if [ "$NOW_CRIT" != "$V_CRIT" ] || [ "$NOW_DIFF" != "$V_DIFF" ]; then
    deny "DENIED (stale): the tree or the card changed since the PASS of ${WHO} for ${BLOCKED_CARD} (criteria $([ "$NOW_CRIT" = "$V_CRIT" ] && echo ok || echo CHANGED), diff $([ "$NOW_DIFF" = "$V_DIFF" ] && echo ok || echo CHANGED)). Against the current state, ${AGAIN}."
  fi
  # prefer-other, same-family fallback: the record of "none usable" must be of this state too,
  # or one made while a reviewer was logged out would let same-family reviews through for good.
  if [ "$POLICY" = "prefer-other" ] && [ "$COUNTS" = "same" ]; then
    if [ "$NOW_CRIT" != "$NONE_CRIT" ] || [ "$NOW_DIFF" != "$NONE_DIFF" ]; then
      deny "DENIED (stale): the runner's record that no reviewer of another family was usable was made for an older state of ${BLOCKED_CARD}. Re-run ${RUNNER}; when one is usable now, it reviews."
    fi
  fi

  # ---- TIER 2 satisfied: allow, and take one credit until Aaron audits -----
  # session= is recorded for forensics but is deliberately NOT the key.
  #
  # skill_marker= records whether gate22-mark-skill.sh saw the project-ac-verify SKILL
  # run for this card. It is NEVER a condition of allowing — the marker is written in
  # response to the model's own action, so proof-of-invocation is not proof-of-review.
  # It is recorded because an allowed self-resolution with NO recorded invocation is an
  # anomaly the auditor should see, and putting it in the ledger line means reading one
  # file instead of hand-joining session-keyed markers to a repo-keyed ledger.
  MARKER="$("$LEDGERER" marker "$BLOCKED_CARD" 2>/dev/null || echo unknown)"
  "$LEDGERER" record "$KEY" \
    "gate=$ID card=$BLOCKED_CARD diff_sha=$V_DIFF crit_sha=$V_CRIT policy=$POLICY reviewer=$REVIEWER reviewer_family=$FAMILY same_family=$SAME_FAMILY skill_marker=$MARKER session=$SESSION" \
    || deny "DENIED: the audit ledger line for ${BLOCKED_CARD} could not be written, and no self-resolution goes unrecorded. Ask Aaron to resolve ${ID} and to look at ${LEDGERER}."
done <<EOF_TARGETS
$TARGETS
EOF_TARGETS

exit 0
