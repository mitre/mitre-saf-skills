#!/usr/bin/env python3
"""Mutation check for the review-policy branches of ac-gate-tiered.sh.

Each mutation breaks one branch of the hook in a copy, runs the one case that claims to
cover it, and passes only when that named case fails (CAUGHT). The hook in the repository
is never changed: the suite is pointed at the mutated copy through AC_GATE_UNDER_TEST.

  python3 hooks/tests/mutate_ac_gate_tiered.py        # exit 0 only when every mutation is caught
"""
import os
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
HOOK = os.path.join(os.path.dirname(HERE), "ac-gate-tiered.sh")
SUITE = os.path.join(HERE, "test_ac_gate_tiered.py")

# (what the mutation breaks, exact text to replace, replacement, the number of the case that must fail)
MUTATIONS = [
    ("the default policy is prefer-other",
     'POLICY="${AC_REVIEW_POLICY:-prefer-other}"',
     'POLICY="${AC_REVIEW_POLICY:-same-family}"',
     "24"),
    ("a policy outside the three names is refused",
     "    prefer-other|require-other|same-family) ;;\n    *) deny",
     "    *) ;;\n    never-this) deny",
     "25"),
    ("an unknown maker family is refused",
     "    anthropic|openai|google) ;;\n    *) deny \"DENIED: the gate cannot tell",
     "    *) ;;\n    never-this) deny \"DENIED: the gate cannot tell",
     "28"),
    ("inside Claude Code the maker is anthropic",
     'if [ -z "$MAKER" ] && [ "${CLAUDECODE:-}" = "1" ]; then MAKER="anthropic"; fi',
     ":",
     "28"),
    ("same-family: the harness's own reviewer counts",
     '    same-family) COUNTS="same" ;;',
     '    same-family) COUNTS="other" ;;',
     "16"),
    ("require-other: the other family counts",
     '    require-other) COUNTS="other" ;;',
     '    require-other) COUNTS="same" ;;',
     "12"),
    ("prefer-other: a review by another family counts when one ran",
     'if [ -n "$OTHER_JSON" ] && [ "$OTHER_VERDICT" != "NONE" ]; then COUNTS="other"; else COUNTS="same"; fi ;;',
     'COUNTS="same" ;;',
     "22"),
    ("prefer-other: a record of none does not count as a review",
     'if [ -n "$OTHER_JSON" ] && [ "$OTHER_VERDICT" != "NONE" ]; then COUNTS="other"; else COUNTS="same"; fi ;;',
     'COUNTS="other" ;;',
     "19"),
    ("the flap count reads the log of the reviewer that counts",
     'if [ "$COUNTS" = "other" ]; then VERDICT_JSON="$OTHER_JSON"; VERDICT_LOG="$OTHER_LOG"',
     'if [ "$COUNTS" = "other" ]; then VERDICT_JSON="$OTHER_JSON"; VERDICT_LOG="$SAME_LOG"',
     "29"),
    ("require-other: no verdict of another family is no evidence",
     '      if [ "$COUNTS" = "other" ]; then\n        deny "DENIED (no evidence)',
     '      if false; then\n        deny "DENIED (no evidence)',
     "12"),
    ("prefer-other: a same-family PASS needs the runner's record",
     "    if [ -z \"$OTHER_JSON\" ]; then\n      if [ \"$COUNTS\" = \"other\" ]; then",
     "    if false; then\n      if [ \"$COUNTS\" = \"other\" ]; then",
     "20"),
    ("the runner's record must name this card",
     '    if [ "$O_CARD" != "$BLOCKED_CARD" ]; then',
     "    if false; then",
     "31"),
    ("the recorded policy must be the gate's own",
     '    if [ "$O_POLICY" != "$POLICY" ] || [ "$O_MAKER" != "$MAKER" ]; then',
     '    if [ "$O_MAKER" != "$MAKER" ]; then',
     "27"),
    ("the recorded maker family must be the gate's own",
     '    if [ "$O_POLICY" != "$POLICY" ] || [ "$O_MAKER" != "$MAKER" ]; then',
     '    if [ "$O_POLICY" != "$POLICY" ]; then',
     "27"),
    ("require-other: a record of none opens nothing",
     '      if [ "$POLICY" = "require-other" ]; then\n        deny "DENIED: the runner recorded',
     '      if false; then\n        deny "DENIED: the runner recorded',
     "13"),
    ("prefer-other: a reviewer left out of the order blocks the fallback",
     '      if [ -n "$LEFT_OUT" ]; then',
     "      if false; then",
     "21"),
    ("a reviewer of the maker's own family does not count as another family",
     '    if [ "$FAMILY" = "$MAKER" ] || [ -z "$REVIEWER" ] || [ "$REVIEWER" = "none" ]; then',
     '    if [ -z "$REVIEWER" ] || [ "$REVIEWER" = "none" ]; then',
     "14"),
    ("same-family: no verdict of the same-family reviewer is no evidence",
     '    if [ -z "$VERDICT_JSON" ]; then\n      deny "DENIED (no evidence): no verdict of the same-family reviewer',
     '    if false; then\n      deny "DENIED (no evidence): no verdict of the same-family reviewer',
     "17"),
    ("a verdict that is not PASS denies",
     '  if [ "$V_VERDICT" != "PASS" ]; then',
     "  if false; then",
     "15"),
    ("a changed diff makes the verdict stale",
     '  if [ "$NOW_CRIT" != "$V_CRIT" ] || [ "$NOW_DIFF" != "$V_DIFF" ]; then',
     '  if [ "$NOW_CRIT" != "$V_CRIT" ]; then',
     "15"),
    ("changed criteria make the verdict stale",
     '  if [ "$NOW_CRIT" != "$V_CRIT" ] || [ "$NOW_DIFF" != "$V_DIFF" ]; then',
     '  if [ "$NOW_DIFF" != "$V_DIFF" ]; then',
     "15"),
    ("prefer-other: the record of none must be of the current state",
     '    if [ "$NOW_CRIT" != "$NONE_CRIT" ] || [ "$NOW_DIFF" != "$NONE_DIFF" ]; then',
     "    if false; then",
     "23"),
    ("the record of none: its criteria hash must be current",
     '    if [ "$NOW_CRIT" != "$NONE_CRIT" ] || [ "$NOW_DIFF" != "$NONE_DIFF" ]; then',
     '    if [ "$NOW_DIFF" != "$NONE_DIFF" ]; then',
     "23"),
    ("the record of none: its diff hash must be current",
     '    if [ "$NOW_CRIT" != "$NONE_CRIT" ] || [ "$NOW_DIFF" != "$NONE_DIFF" ]; then',
     '    if [ "$NOW_CRIT" != "$NONE_CRIT" ]; then',
     "23"),
    ("artifacts of an earlier state are removed before the generator runs",
     '  if ! rm -f "$STATE_DIR/$SAFE.criteria.md" "$STATE_DIR/$SAFE.diff" 2>/dev/null; then',
     "  if false; then",
     "31"),
    ("the harness's own verdict is held to the gate's settings",
     '    if { [ -n "$H_POLICY" ] && [ "$H_POLICY" != "$POLICY" ]; } || { [ -n "$H_MAKER" ] && [ "$H_MAKER" != "$MAKER" ]; }; then',
     "    if false; then",
     "27"),
    ("the list of reviewers left out must be an empty list",
     'if (.usable_left_out | type) == "array" and (.usable_left_out | length) == 0 then "" else',
     'if (.usable_left_out | type) == "array" and (.usable_left_out | map(select(. != null and . != "")) | length) == 0 then "" else',
     "21"),
    ("same-family: the flap count reads the same-family log",
     '  else VERDICT_JSON="$SAME_JSON"; VERDICT_LOG="$SAME_LOG"; fi',
     '  else VERDICT_JSON="$SAME_JSON"; VERDICT_LOG="$OTHER_LOG"; fi',
     "29"),
    ("a field of the wrong kind is not read as absent",
     '| not) then .[$k] else "!invalid" end\' <<<"$1"',
     '| not) then .[$k] else "" end\' <<<"$1"',
     "33"),
    ("the harness verdict's reviewer family must be the maker's",
     '    if [ -n "$H_FAMILY" ] && [ "$H_FAMILY" != "$MAKER" ]; then',
     "    if false; then",
     "33"),
    ("old artifacts that cannot be removed deny",
     '  if ! rm -f "$STATE_DIR/$SAFE.criteria.md" "$STATE_DIR/$SAFE.diff" 2>/dev/null; then',
     '  if ! rm -f "$STATE_DIR/$SAFE.criteria.md" "$STATE_DIR/$SAFE.diff" 2>/dev/null && false; then',
     "34"),
    ("every field of a verdict comes from one reading of its file",
     '  [ -n "$OTHER_JSON" ] && OTHER_VERDICT="$(field "$OTHER_JSON" overall_verdict)"',
     '  [ -n "$OTHER_JSON" ] && OTHER_VERDICT="$(field "$OTHER_JSON" overall_verdict)"' + "\n" + '  field() { jq -r --arg k "$2" ".[\\$k] // empty" "$OTHER_FILE" 2>/dev/null; }',
     "32"),
    ("a reviewer's name and its family must belong together",
     '    if [ "$FAMILY" != "$(family_of "$REVIEWER")" ]; then',
     "    if false; then",
     "14"),
    ("a record of none that names a reviewer is no record of none",
     '      if [ -n "$CONTRADICTION" ]; then',
     "      if false; then",
     "19"),
    ("text with a line end is not the plain value",
     'and (.[$k] | test("[^A-Za-z0-9._-]") | not) then .[$k] else "!invalid" end',
     'then .[$k] else "!invalid" end',
     "33"),
    ("a ledger line that cannot be written denies",
     '    || deny "DENIED: the audit ledger line',
     '    || : "DENIED: the audit ledger line',
     "35"),
    ("an id the board does not know denies",
     '  if [ -z "$DETAIL" ]; then UNKNOWN="${UNKNOWN:+$UNKNOWN }$ID"; fi',
     "  :",
     "36"),
    ("a quoted id is read like a plain one",
     "      my $word = $unquote->($raw);",
     "      my $word = $raw;",
     "38"),
    ("the words of another command are not ids",
     "      last if $raw =~ /^[;&|]+$/;",
     "      next if $raw =~ /^[;&|]+$/;",
     "40"),
    ("the value of an option is not an id",
     "        $j++ if $takes_value{$word};                                       # its value follows",
     "",
     "40"),
    ("a redirection is not an id",
     '      if ($raw =~ /^[0-9]*(?:>>?|<)(.*)$/) { $j++ if $1 eq ""; next }      # a redirection',
     "",
     "40"),
    ("the help option is a harmless form",
     '    print "noid\\t$mode\\n" if $mode eq "resolve" && !$ids && !$help;',
     '    print "noid\\t$mode\\n" if $mode eq "resolve" && !$ids;',
     "40"),
    ("an id given through a variable denies",
     """if [ -n "$WORD" ]; then
  deny "DENIED: the gate cannot read an id of this bd command""",
     """if false; then
  deny "DENIED: the gate cannot read an id of this bd command""",
     "41"),
    ("an option that names another board denies",
     """if [ -n "$WORD" ]; then
  deny "DENIED: this bd command names another folder or board""",
     """if false; then
  deny "DENIED: this bd command names another folder or board""",
     "41"),
    ("a resolve that names no gate denies",
     """if printf '%s\\n' "$TARGETS" | grep -q '^noid'; then""",
     "if false; then",
     "41"),
    ("every invocation in the command is read",
     "    else { next }\n    $found++;\n    my ($ids, $help) = (0, 0);",
     "    else { next }\n    last if $seen++;\n    $found++;\n    my ($ids, $help) = (0, 0);",
     "39"),
    ("a continued line is joined before the words are read",
     "  my $plain = $_;\n  s/\\\\\\n//g;\n",
     "  my $plain = $_;\n",
     "43"),
    ("the plain reading is of the text before lines are joined",
     "  my $plain = $_;\n  s/\\\\\\n//g;\n",
     "  s/\\\\\\n//g;\n  my $plain = $_;\n",
     "44"),
    ("the plain reading sees a command with an option between its words",
     "/\\bbd\\b[^;&|\\n]*?\\s(?:close|gate\\s[^;&|\\n]*?\\bresolve)\\b/g;",
     "/\\bbd\\s+(?:close|gate\\s+resolve)\\b/g;",
     "44"),
    ("the plain reading stops at a pipe",
     "/\\bbd\\b[^;&|\\n]*?\\s(?:close",
     "/\\bbd\\b[^;&\\n]*?\\s(?:close",
     "44"),
    ("an option between bd and its command words denies",
     """if [ -n "$WORD" ]; then
  deny "DENIED: this bd command has an option""",
     """if false; then
  deny "DENIED: this bd command has an option""",
     "44"),
    ("an option first is no finding without close or resolve after it",
     '        if ($t eq "close" || $t eq "resolve") { print',
     '        if (1) { print',
     "44"),
    ("the --force check reads a continued line as one line",
     "s/\\\\\\\\\\\\n//g; s/'[^'\\\\n]*'//g;",
     "s/'[^'\\\\n]*'//g;",
     "43"),
    ("a bd command the reader lost behind a backslash denies",
     "    exit 4 if $shown > $found;",
     "",
     "43"),
    ("the reader's count is compared, not only whether it found one",
     "    exit 4 if $shown > $found;",
     "    exit 4 if $shown && !$found;",
     "43"),
    ("the backslash denial gives its own reason",
     '  4) deny "BLOCKED: this command holds a backslash',
     '  5) deny "BLOCKED: this command holds a backslash',
     "43"),
    ("without a backslash the plain reading is not consulted",
     "  if ($plain =~ /\\\\/) {",
     "  if (1) {",
     "9"),
    ("a command that is not fully read denies",
     "  /\\G\\s*/gc; exit 3 if (pos($_) // 0) < length($_);",
     "",
     "42"),
    ("a quoted command name is still the command",
     '    next unless $unquote->($w[$i]) eq "bd";',
     '    next unless $w[$i] eq "bd";',
     "42"),
    ("redirections that begin with & are not ids",
     "  s/&>>?/ > /g; s/>\\|/ > /g;       # &> file, &>> file and >| file: redirections too\n",
     "",
     "42"),
    ("a generator that fails denies",
     '  if ! "$GEN" "$BLOCKED_CARD" >/dev/null 2>"$STATE_DIR/.gen_err_$SAFE"; then',
     '  if ! "$GEN" "$BLOCKED_CARD" >/dev/null 2>"$STATE_DIR/.gen_err_$SAFE" && false; then',
     "31"),
    ("the ledger line records the policy and the reviewer",
     "policy=$POLICY reviewer=$REVIEWER reviewer_family=$FAMILY same_family=$SAME_FAMILY ",
     "",
     "11"),
    ("the ledger line says when the review was same-family",
     '    SAME_FAMILY="yes"',
     '    SAME_FAMILY="no"',
     "16"),
]


def run_case(hook_path, case):
    env = dict(os.environ, AC_GATE_UNDER_TEST=hook_path)
    proc = subprocess.run([sys.executable, SUITE, case], env=env, capture_output=True, text=True)
    return proc.returncode, proc.stdout


def main():
    original = open(HOOK, encoding="utf-8").read()
    whole = subprocess.run([sys.executable, SUITE], capture_output=True, text=True)
    if whole.returncode != 0:
        print("the suite does not pass on the unchanged hook; no mutation was run\n"
              + whole.stdout[-3000:])
        return 2
    caught = 0
    with tempfile.TemporaryDirectory(prefix="acgate-mut-") as work:
        for what, old, new, case in MUTATIONS:
            if original.count(old) != 1:
                print(f"BROKEN   {what}: the text to replace is found {original.count(old)} times")
                continue
            path = os.path.join(work, "ac-gate-tiered.sh")
            with open(path, "w", encoding="utf-8") as handle:
                handle.write(original.replace(old, new))
            syntax = subprocess.run(["bash", "-n", path], capture_output=True, text=True)
            if syntax.returncode != 0:
                print(f"BROKEN   {what}: the mutation is not valid shell ({syntax.stderr.strip()[:120]})")
                continue
            code, out = run_case(path, case)
            # "FAIL <case>." is a failed assertion; a case that raised prints "ERROR".
            if code == 1 and f"FAIL {case}." in out:
                print(f"CAUGHT   {what}  <- case {case}")
                caught += 1
            else:
                print(f"SURVIVED {what}  <- case {case} (exit {code})")
    print(f"\n{caught}/{len(MUTATIONS)} mutations caught")
    return 0 if caught == len(MUTATIONS) else 1


if __name__ == "__main__":
    sys.exit(main())
