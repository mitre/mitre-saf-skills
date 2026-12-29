#!/usr/bin/env python3
"""Behavioral tests for ac-gate-tiered.sh — the tiers, exercised against a stub board.

WHY THIS FILE EXISTS (2026-08-11). The committed suite (test_ac_gate_hook.py) pointed at
ac-gate-human-only.sh, which this hook REPLACED and which no longer exists. A missing
hook emits nothing, and the harness reads silence as ALLOW — so its five ALLOW cases
passed vacuously while its seven DENY cases failed unnoticed. The tiered gate itself had
no tests at all. That is how the credit defect shipped and survived.

The gate consults the board (`bd show`, `bd label list`), so these cases put a stub `bd`
on PATH: the tiers become testable without touching the real board, and no case depends
on live card state. The cases of the review policy (2026-12-27, from case 11 on) also need
the canonical generator, so they run a copy of the hook and of the ledger helper beside a
stub generator that writes fixed artifacts: the freshness check and the clean
ALLOW-and-record path are then real code of the hook, on known hashes.
"""
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile

HOOKS_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# AC_GATE_UNDER_TEST points the suite at another copy of the hook: the mutation check
# (mutate_ac_gate_tiered.py) runs single cases against a mutated copy.
HOOK = os.environ.get("AC_GATE_UNDER_TEST") or os.path.join(HOOKS_DIR, "ac-gate-tiered.sh")
HOOK_UNDER_TEST = HOOK


def unaudited_budget():
    """Read the budget out of the hook instead of hardcoding it.

    These cases previously seeded a literal 5 entries, so raising
    UNAUDITED_BUDGET turned case 4 red for no reason but the constant moving
    (2026-08-15, 5 -> 10). The BEHAVIOUR under test is "deny at the budget,
    do not deny below it"; the number itself is configuration, so the test
    reads it rather than restating it.
    """
    with open(HOOK) as fh:
        for line in fh:
            if line.startswith("UNAUDITED_BUDGET="):
                return int(line.split("=", 1)[1].split("#", 1)[0].strip())
    raise AssertionError("UNAUDITED_BUDGET not found in the hook")


BUDGET = unaudited_budget()

GATE_DESC = """○ {gid} · Gate: human   [P2 · OPEN]
Type: gate
Reason: AC verification required — run /project-ac-verify {card}
blocking {card}
"""

BD_STUB = """#!/usr/bin/env bash
# Stub board. `bd show GATE-1` describes one AC-verify gate; `bd label list CARD-1`
# returns whatever labels the case asked for; everything else is quiet.
# BD_STUB_NO_BOARD: as in a folder with no board, every lookup fails and prints nothing.
# BD_STUB_LOG: every call is written to that file.
if [ -n "${BD_STUB_LOG:-}" ]; then echo "$*" >> "$BD_STUB_LOG"; fi
if [ -n "${BD_STUB_NO_BOARD:-}" ]; then
  echo "Error: no beads database found" >&2
  exit 1
fi
# BD_STUB_BOARD_DIR: the board is in that folder; a lookup from any other folder fails.
if [ -n "${BD_STUB_BOARD_DIR:-}" ] && [ "$(pwd -P)" != "$(cd "$BD_STUB_BOARD_DIR" && pwd -P)" ]; then
  echo "Error: no beads database found" >&2
  exit 1
fi
# BD_STUB_SECOND_EMPTY: the first lookup answers; every later one prints nothing.
if [ -n "${BD_STUB_SECOND_EMPTY:-}" ] && [ "$1" = "show" ]; then
  if [ -e "$BD_STUB_SECOND_EMPTY" ]; then exit 0; fi
  : > "$BD_STUB_SECOND_EMPTY"
fi
if [ "$1" = "show" ] && [ "$2" = "GATE-1" ]; then
  cat "$BD_STUB_GATE"
elif [ "$1" = "show" ] && [ "$2" = "GATE-2" ]; then
  printf '%s\n' "○ GATE-2 · Gate: human   [P2 · OPEN]" "Type: gate" "Reason: wait for the release window" "blocking CARD-9"
elif [ "$1" = "show" ] && [ "$2" = "CARD-1" ]; then
  printf '%s\n' "○ CARD-1 · An ordinary card   [P2 · OPEN]" "Type: task"
elif [ "$1" = "label" ] && [ "$2" = "list" ]; then
  printf '%s\\n' "$BD_STUB_LABELS"
fi
exit 0
"""


def ledger_key(state):
    """The key the hook will derive when run with cwd=state (a non-git temp dir)."""
    return f"norepo@{os.path.basename(state)}"


JQ_SWAP = """#!/usr/bin/env bash
# The real jq, but once: when the gate asks for the criteria hash, the file named in
# STUB_SWAP_TO is first replaced by the one in STUB_SWAP_FROM, as the runner replaces a
# verdict when a new review ends. A gate that reads a verdict in several steps then mixes
# two revisions of it.
if [ -n "${STUB_SWAP_FROM:-}" ] && [ -f "$STUB_SWAP_FROM" ]; then
  for arg in "$@"; do
    case "$arg" in *criteria_sha256*) mv -f "$STUB_SWAP_FROM" "$STUB_SWAP_TO" ;; esac
  done
fi
exec "$REAL_JQ" "$@"
"""

GEN_STUB = """#!/usr/bin/env bash
# Stub generator: writes the two artifacts of CARD-1 with fixed text, as the canonical
# generator does at resolve time. STUB_GEN_FAIL makes it fail.
[ -n "${STUB_GEN_FAIL:-}" ] && { echo "stub generator failed" >&2; exit 1; }
# STUB_GEN_ELSEWHERE: it succeeds but writes its artifacts in another folder than the gate
# reads (the real generator writes under the home folder whatever the gate's folder is).
[ -n "${STUB_GEN_ELSEWHERE:-}" ] && exit 0
safe="$(printf '%s' "$1" | tr -c 'A-Za-z0-9._-' '_')"
printf '%s' "${STUB_CRITERIA:-criteria text}" > "$AC_REVIEW_STATE_DIR/$safe.criteria.md"
printf '%s' "${STUB_DIFF:-diff text}" > "$AC_REVIEW_STATE_DIR/$safe.diff"
"""
CRIT_SHA = hashlib.sha256(b"criteria text").hexdigest()
DIFF_SHA = hashlib.sha256(b"diff text").hexdigest()


def with_generator(state):
    """A copy of the hook and the ledger helper beside the stub generator; returns the hook."""
    hooks = os.path.join(state, "hooks")
    os.makedirs(hooks, exist_ok=True)
    shutil.copy(HOOK_UNDER_TEST, os.path.join(hooks, "ac-gate-tiered.sh"))
    shutil.copy(os.path.join(HOOKS_DIR, "ac-audit-ledger.sh"), os.path.join(hooks, "ac-audit-ledger.sh"))
    gen = os.path.join(hooks, "ac-review-prompt.sh")
    with open(gen, "w") as fh:
        fh.write(GEN_STUB)
    os.chmod(gen, 0o755)
    return os.path.join(hooks, "ac-gate-tiered.sh")


def same_family_verdict(state, verdict="PASS", crit=CRIT_SHA, diff=DIFF_SHA, **more):
    """The verdict of the harness's own reviewer, as the Claude reviewer writes it."""
    with open(os.path.join(state, "CARD-1.verdict.json"), "w") as fh:
        json.dump(dict({"card_id": "CARD-1", "overall_verdict": verdict,
                        "criteria_sha256": crit, "diff_sha256": diff}, **more), fh)


def other_family_verdict(state, verdict="PASS", reviewer="codex", family="openai",
                         maker="anthropic", policy="require-other", left_out=(),
                         crit=CRIT_SHA, diff=DIFF_SHA):
    """The runner's record: a review by another family, or (verdict NONE) that none ran."""
    record = {"card_id": "CARD-1", "overall_verdict": verdict, "criteria_sha256": crit,
              "diff_sha256": diff, "reviewer": reviewer, "reviewer_family": family,
              "cross_family": reviewer, "maker_family": maker, "policy": policy,
              "written_by": "ac_review_run.py"}
    if verdict == "NONE":
        record.update({"reviewer": "none", "reviewer_family": "none", "cross_family": "none",
                       "usable_left_out": left_out if isinstance(left_out, str) else list(left_out)})
    with open(os.path.join(state, "CARD-1.xfamily.verdict.json"), "w") as fh:
        json.dump(record, fh)


def resolve(state, policy, maker="anthropic", command="bd gate resolve GATE-1", **extra):
    """Run the resolve through the hook copy that has a generator, under one policy."""
    global HOOK
    real, HOOK = HOOK, with_generator(state)
    try:
        return run(bash(command), state, policy=policy, maker=maker, extra_env=extra)
    finally:
        HOOK = real


def ledger_text(state):
    path = os.path.join(state, f"ledger-{ledger_key(state)}.log")
    return open(path).read() if os.path.exists(path) else ""


def run(payload, state, labels="", extra_env=None, policy="same-family", maker="anthropic"):
    """Invoke the hook with a stub bd on PATH; return (decision, reason).

    cwd is the scratch state dir, not the developer's repo, so the ledger key the
    hook derives is deterministic and the real ledger is never touched. The gate's own
    settings are given here: the cases written before the policy existed run under
    same-family, the gate as it worked then. None leaves a setting out.
    """
    bindir = os.path.join(state, "bin")
    os.makedirs(bindir, exist_ok=True)
    stub = os.path.join(bindir, "bd")
    with open(stub, "w") as fh:
        fh.write(BD_STUB)
    os.chmod(stub, 0o755)

    gate_file = os.path.join(state, "gate.txt")
    with open(gate_file, "w") as fh:
        fh.write(GATE_DESC.format(gid="GATE-1", card="CARD-1"))

    env = {k: v for k, v in os.environ.items()
           if k not in ("AC_REVIEW_POLICY", "AC_MAKER_FAMILY", "CLAUDECODE")}
    if policy is not None:
        env["AC_REVIEW_POLICY"] = policy
    if maker is not None:
        env["AC_MAKER_FAMILY"] = maker
    env["PATH"] = bindir + os.pathsep + env["PATH"]
    env["AC_REVIEW_STATE_DIR"] = state
    env["BD_STUB_GATE"] = gate_file
    env["BD_STUB_LABELS"] = labels
    if (extra_env or {}).get("STUB_SWAP_FROM"):
        env["REAL_JQ"] = shutil.which("jq")
        with open(os.path.join(bindir, "jq"), "w") as fh:
            fh.write(JQ_SWAP)
        os.chmod(os.path.join(bindir, "jq"), 0o755)
    env.update(extra_env or {})

    p = subprocess.run(["bash", HOOK], input=json.dumps(payload),
                       capture_output=True, text=True, env=env, cwd=state, timeout=60)
    out = p.stdout.strip()
    if p.returncode != 0:
        return "CRASH", f"exit {p.returncode}: {p.stderr.strip()[:300]}"
    if not out:
        return "ALLOW", ""
    try:
        hso = json.loads(out).get("hookSpecificOutput", {})
        return hso.get("permissionDecision", "ALLOW").upper(), hso.get("permissionDecisionReason", "")
    except json.JSONDecodeError:
        return "PARSE-ERROR", out


def bash(cmd):
    return {"tool_name": "Bash", "tool_input": {"command": cmd}, "session_id": "hooktest"}


CASES = []


def case(name):
    def wrap(fn):
        CASES.append((name, fn))
        return fn
    return wrap


@case("1. the hook under test actually exists (the hole that made the old suite lie)")
def _(state):
    assert os.path.isfile(HOOK), f"{HOOK} missing — a silent-ALLOW suite is worse than none"


@case("2. human-gate label -> Tier 1, denied")
def _(state):
    got, why = run(bash("bd gate resolve GATE-1"), state, labels="human-gate")
    assert got == "DENY", f"got {got}"
    assert "TIER 1" in why


@case("3. flapped card (>= 2 recorded FAILs) -> denied")
def _(state):
    with open(os.path.join(state, "CARD-1.verdicts.log"), "w") as fh:
        fh.write("FAIL abc\nFAIL def\n")
    got, why = run(bash("bd gate resolve GATE-1"), state)
    assert got == "DENY", f"got {got}"
    assert "flap" in why.lower()


@case("4. credit spent -> denied, and the denial is ACTIONABLE (names ack + the entries)")
def _(state):
    key = ledger_key(state)
    with open(os.path.join(state, f"ledger-{key}.log"), "w") as fh:
        for i in range(BUDGET):
            fh.write(f"2026-08-10T{i:02d}:00:00Z gate=g{i} card=OLD-CARD-{i}\n")
    got, why = run(bash("bd gate resolve GATE-1"), state)
    assert got == "DENY", f"got {got}"
    assert "credit" in why.lower(), f"expected the credit tier, got: {why[:160]}"
    assert "ack" in why, "the denial must tell the human how to return credit"
    assert "OLD-CARD-0" in why, "the denial must list what is outstanding"


@case("4b. ONE BELOW the budget is not spent — pins the boundary, not just one point")
def _(state):
    key = ledger_key(state)
    with open(os.path.join(state, f"ledger-{key}.log"), "w") as fh:
        for i in range(BUDGET - 1):
            fh.write(f"2026-08-10T{i:02d}:00:00Z gate=g{i} card=OLD-CARD-{i}\n")
    got, why = run(bash("bd gate resolve GATE-1"), state)
    # Must get PAST the credit tier and stop at the evidence check instead —
    # without this, a budget of 0 or an always-deny bug would still pass case 4.
    assert "credit" not in why.lower(), \
        f"below budget must not block on credit; got: {why[:160]}"
    assert got == "DENY" and "no evidence" in why.lower(), \
        f"expected to reach the evidence check, got {got}: {why[:160]}"


@case("5. audited credit is NOT spent — the day-2 regression, end to end")
def _(state):
    key = ledger_key(state)
    with open(os.path.join(state, f"ledger-{key}.log"), "w") as fh:
        for i in range(BUDGET):
            fh.write(f"2026-08-10T{i:02d}:00:00Z gate=g{i} card=OLD-CARD-{i}\n")
    with open(os.path.join(state, f"watermark-{key}.txt"), "w") as fh:
        fh.write(f"2026-08-10T23:59:59Z count={BUDGET}\n")
    got, why = run(bash("bd gate resolve GATE-1"), state)
    # It must get PAST the credit tier. With no verdict artifact seeded it then
    # stops at the evidence check — which is proof it was not blocked on credit.
    assert "credit" not in why.lower(), \
        f"audited entries must not block; got DENY on credit: {why[:160]}"
    assert got == "DENY" and ("no evidence" in why.lower() or "verdict" in why.lower()), \
        f"expected to reach the evidence check, got {got}: {why[:160]}"


@case("6. no verdict artifact -> denied (fails closed on absent evidence)")
def _(state):
    got, why = run(bash("bd gate resolve GATE-1"), state)
    assert got == "DENY", f"got {got}"
    assert "no evidence" in why.lower() or "verdict" in why.lower()


@case("7. closing an AC gate directly -> denied (resolution is the only path)")
def _(state):
    got, why = run(bash("bd close GATE-1"), state)
    assert got == "DENY", f"got {got}"


@case("8. ALLOW: unrelated command")
def _(state):
    got, _why = run(bash("git status --short"), state)
    assert got == "ALLOW", f"got {got}"


@case("9. ALLOW: the phrase inside a quoted argument (regression, 2026-08-09)")
def _(state):
    got, _why = run(bash('bd remember "the hook denies bd gate resolve without review"'), state)
    assert got == "ALLOW", f"got {got}"


@case("10. missing ledger helper -> fails CLOSED, and denies for THAT reason")
def _(state):
    # Siblings resolve relative to the hook's own directory, so isolate a copy with no
    # siblings. An earlier version of this case faked $HOME; once sibling resolution
    # moved to the script dir that stopped isolating anything, and the case passed on
    # the unrelated "no evidence" denial instead. A test that cannot fail for its
    # stated reason is worse than no test — it is the exact defect this suite exists
    # to catch, reproduced inside the suite.
    global HOOK
    lonely_dir = os.path.join(state, "lonely")
    os.makedirs(lonely_dir, exist_ok=True)
    lonely_hook = os.path.join(lonely_dir, "ac-gate-tiered.sh")
    shutil.copy(HOOK, lonely_hook)

    real, HOOK = HOOK, lonely_hook
    try:
        got, why = run(bash("bd gate resolve GATE-1"), state)
    finally:
        HOOK = real
    assert got == "DENY", f"a gate that cannot count credit must deny; got {got}"
    assert "ledger helper is missing" in why, \
        f"it must deny for the RIGHT reason, not incidentally; got: {why[:160]}"


# ---- the review policy (2026-12-27) ---------------------------------------------------


@case("11. require-other: a current PASS of another family, no same-family verdict -> allowed")
def _(state):
    other_family_verdict(state)
    got, why = resolve(state, "require-other")
    assert got == "ALLOW", f"got {got}: {why[:200]}"
    line = ledger_text(state)
    for field in ("policy=require-other", "reviewer=codex", "reviewer_family=openai",
                  "same_family=no", f"diff_sha={DIFF_SHA}", f"crit_sha={CRIT_SHA}", "card=CARD-1"):
        assert field in line, f"ledger line lacks {field}: {line}"


@case("12. require-other: a same-family PASS alone -> denied, and the message names the policy")
def _(state):
    same_family_verdict(state)
    got, why = resolve(state, "require-other")
    assert got == "DENY", f"got {got}"
    assert "require-other" in why and "another model family" in why, why[:200]
    assert ledger_text(state) == "", "a denied resolve must record nothing"


@case("13. require-other: the record says no other family was usable -> denied, owner resolves")
def _(state):
    same_family_verdict(state)
    other_family_verdict(state, verdict="NONE")
    got, why = resolve(state, "require-other")
    assert got == "DENY", f"got {got}"
    assert "no reviewer of another family" in why and "require-other" in why, why[:200]


@case("14. require-other: a 'PASS' of the maker's own family in the runner's file -> denied")
def _(state):
    other_family_verdict(state, reviewer="claude", family="anthropic")
    got, why = resolve(state, "require-other")
    assert got == "DENY", f"got {got}"
    assert "anthropic" in why and "maker" in why, why[:200]
    # The name of the maker's own reviewer under another family's label, and an unknown name.
    for reviewer, family in (("claude", "openai"), ("codex", "google"), ("grok", "openai")):
        other_family_verdict(state, reviewer=reviewer, family=family)
        got, why = resolve(state, "require-other")
        assert got == "DENY" and reviewer in why, f"{reviewer}/{family}: {got}: {why[:200]}"
    other_family_verdict(state, reviewer="agy", family="google")
    got, why = resolve(state, "require-other")
    assert got == "ALLOW", f"agy of the google family is a reviewer of another family: {why[:200]}"


@case("15. the reviewer that counts: FAIL, stale and missing each deny and name which")
def _(state):
    other_family_verdict(state, verdict="FAIL")
    got, why = resolve(state, "require-other")
    assert got == "DENY" and "'FAIL'" in why and "codex" in why, why[:200]
    other_family_verdict(state, diff="0" * 64)
    got, why = resolve(state, "require-other")
    assert got == "DENY" and "stale" in why and "diff CHANGED" in why and "codex" in why, why[:200]
    other_family_verdict(state, crit="0" * 64)
    got, why = resolve(state, "require-other")
    assert got == "DENY" and "criteria CHANGED" in why and "diff ok" in why, why[:200]
    os.remove(os.path.join(state, "CARD-1.xfamily.verdict.json"))
    got, why = resolve(state, "require-other")
    assert got == "DENY" and "no evidence" in why and "another model family" in why, why[:200]
    same_family_verdict(state, verdict="FAIL")
    got, why = resolve(state, "same-family")
    assert got == "DENY" and "'FAIL'" in why and "same-family" in why, why[:200]
    same_family_verdict(state, diff="0" * 64)
    got, why = resolve(state, "same-family")
    assert got == "DENY" and "stale" in why and "diff CHANGED" in why, why[:200]


@case("16. same-family: a current same-family PASS -> allowed, and recorded as same-family")
def _(state):
    same_family_verdict(state)
    got, why = resolve(state, "same-family")
    assert got == "ALLOW", f"got {got}: {why[:200]}"
    line = ledger_text(state)
    for field in ("policy=same-family", "reviewer=harness", "reviewer_family=anthropic",
                  "same_family=yes"):
        assert field in line, f"ledger line lacks {field}: {line}"


@case("17. same-family: a PASS of another family does not stand in for the same-family review")
def _(state):
    other_family_verdict(state, policy="same-family")
    got, why = resolve(state, "same-family")
    assert got == "DENY" and "no evidence" in why and "same-family" in why, why[:200]


@case("18. prefer-other: a current PASS of another family -> allowed")
def _(state):
    other_family_verdict(state, policy="prefer-other")
    got, why = resolve(state, "prefer-other")
    assert got == "ALLOW", f"got {got}: {why[:200]}"
    assert "policy=prefer-other" in ledger_text(state) and "same_family=no" in ledger_text(state)


@case("19. prefer-other: none usable on record (nothing left out) and a same-family PASS -> allowed")
def _(state):
    same_family_verdict(state)
    other_family_verdict(state, verdict="NONE", policy="prefer-other")
    got, why = resolve(state, "prefer-other")
    assert got == "ALLOW", f"got {got}: {why[:200]}"
    line = ledger_text(state)
    assert "same_family=yes" in line and "reviewer=harness" in line, line
    path = os.path.join(state, "CARD-1.xfamily.verdict.json")
    for key, value in (("reviewer", "codex"), ("reviewer_family", "openai"), ("cross_family", "codex"),
                       ("reviewers_checked", {"codex": "usable", "agy": "not installed"})):
        other_family_verdict(state, verdict="NONE", policy="prefer-other")
        record = json.load(open(path))
        record[key] = value
        json.dump(record, open(path, "w"))
        got, why = resolve(state, "prefer-other")
        assert got == "DENY" and "contradicts" in why, f"{key}: {got}: {why[:200]}"
    other_family_verdict(state, verdict="NONE", policy="prefer-other")
    record = json.load(open(path))
    record["reviewers_checked"] = {"codex": "not logged in", "agy": "not installed"}
    json.dump(record, open(path, "w"))
    got, why = resolve(state, "prefer-other")
    assert got == "ALLOW", f"a record of none whose checks name no usable reviewer counts: {why[:200]}"


@case("20. prefer-other: a same-family PASS without the runner's record -> denied")
def _(state):
    same_family_verdict(state)
    got, why = resolve(state, "prefer-other")
    assert got == "DENY", f"got {got}"
    assert "prefer-other" in why and "record" in why, why[:200]


@case("21. prefer-other: the record names a usable reviewer that was left out -> denied, named")
def _(state):
    same_family_verdict(state)
    other_family_verdict(state, verdict="NONE", policy="prefer-other", left_out=["agy"])
    got, why = resolve(state, "prefer-other")
    assert got == "DENY" and "agy" in why and "left out" in why, why[:200]
    for odd in ([None], [""], "", "agy"):
        other_family_verdict(state, verdict="NONE", policy="prefer-other", left_out=odd)
        got, why = resolve(state, "prefer-other")
        assert got == "DENY" and "left out" in why, f"{odd!r}: {got}: {why[:200]}"
    path = os.path.join(state, "CARD-1.xfamily.verdict.json")
    record = json.load(open(path))
    del record["usable_left_out"]
    json.dump(record, open(path, "w"))
    got, why = resolve(state, "prefer-other")
    assert got == "DENY" and "left out" in why, f"no list at all: {got}: {why[:200]}"


@case("22. prefer-other: a FAIL of another family is not replaced by a same-family PASS")
def _(state):
    same_family_verdict(state)
    other_family_verdict(state, verdict="FAIL", policy="prefer-other")
    got, why = resolve(state, "prefer-other")
    assert got == "DENY" and "'FAIL'" in why and "codex" in why, why[:200]


@case("23. prefer-other: a record of none made for an older state of the card -> denied")
def _(state):
    same_family_verdict(state)
    other_family_verdict(state, verdict="NONE", policy="prefer-other", diff="0" * 64)
    got, why = resolve(state, "prefer-other")
    assert got == "DENY" and "stale" in why and "record" in why, why[:200]
    other_family_verdict(state, verdict="NONE", policy="prefer-other", crit="0" * 64)
    got, why = resolve(state, "prefer-other")
    assert got == "DENY" and "stale" in why and "record" in why, why[:200]


@case("24. no policy setting -> prefer-other, the documented default")
def _(state):
    same_family_verdict(state)
    got, why = resolve(state, None)
    assert got == "DENY" and "prefer-other" in why, f"{got}: {why[:200]}"
    other_family_verdict(state, policy="prefer-other")
    got, why = resolve(state, None)
    assert got == "ALLOW", f"got {got}: {why[:200]}"
    assert "policy=prefer-other" in ledger_text(state)


@case("25. a policy outside the three names -> denied, naming them")
def _(state):
    other_family_verdict(state)
    got, why = resolve(state, "strict")
    assert got == "DENY", f"got {got}"
    for name in ("prefer-other", "require-other", "same-family", "strict"):
        assert name in why, why[:200]


@case("26. a value typed on the command does not change the decision")
def _(state):
    same_family_verdict(state)
    for typed in ("AC_REVIEW_POLICY=same-family bd gate resolve GATE-1",
                  "export AC_REVIEW_POLICY=same-family; bd gate resolve GATE-1",
                  "AC_MAKER_FAMILY=openai AC_REVIEW_POLICY=same-family bd gate resolve GATE-1"):
        # Changed 2026-12-28 (the owner's ruling, the plain-form rule): a command with a value
        # typed in front is not the plain form, so it is refused outright. Before, the hook
        # read past the typed value and denied for the policy.
        got, why = resolve(state, "require-other", command=typed)
        assert got == "DENY" and ON_ITS_OWN in why, f"{typed}: {got}: {why[:200]}"
    assert ledger_text(state) == "", "a denial records nothing"
    # The plain command is decided by the gate's own settings: a same-family PASS alone does
    # not open the gate under require-other.
    got, why = resolve(state, "require-other")
    assert got == "DENY" and "require-other" in why, f"got {got}: {why[:200]}"
    # A codex PASS for an anthropic maker: allowed, and recorded under the gate's own policy.
    other_family_verdict(state)
    got, why = resolve(state, "require-other")
    assert got == "ALLOW", f"got {got}: {why[:200]}"
    line = ledger_text(state)
    assert "policy=require-other" in line and "reviewer=codex" in line and "same_family=no" in line, line


@case("27. the verdict records another policy or another maker than the gate's own -> denied, both named")
def _(state):
    other_family_verdict(state, policy="prefer-other")
    got, why = resolve(state, "require-other")
    assert got == "DENY" and "prefer-other" in why and "require-other" in why, why[:200]
    other_family_verdict(state, maker="google")
    got, why = resolve(state, "require-other")
    assert got == "DENY" and "google" in why and "anthropic" in why, why[:200]
    same_family_verdict(state)
    other_family_verdict(state, verdict="NONE", policy="require-other")
    got, why = resolve(state, "prefer-other")
    assert got == "DENY" and "require-other" in why and "prefer-other" in why, why[:200]
    os.remove(os.path.join(state, "CARD-1.xfamily.verdict.json"))
    same_family_verdict(state, policy="prefer-other")
    got, why = resolve(state, "same-family")
    assert got == "DENY" and "prefer-other" in why and "same-family" in why, f"{got}: {why[:200]}"
    same_family_verdict(state, maker_family="openai")
    got, why = resolve(state, "same-family")
    assert got == "DENY" and "openai" in why and "anthropic" in why, f"{got}: {why[:200]}"
    same_family_verdict(state, policy="same-family", maker_family="anthropic")
    got, why = resolve(state, "same-family")
    assert got == "ALLOW", f"a harness verdict that records the gate's own settings counts: {why[:200]}"


@case("28. the maker's family: absent outside Claude Code -> denied; inside Claude Code -> anthropic")
def _(state):
    other_family_verdict(state)
    got, why = resolve(state, "require-other", maker=None)
    assert got == "DENY" and "AC_MAKER_FAMILY" in why, f"{got}: {why[:200]}"
    got, why = resolve(state, "require-other", maker=None, CLAUDECODE="1")
    assert got == "ALLOW", f"got {got}: {why[:200]}"
    got, why = resolve(state, "require-other", maker="meta")
    assert got == "DENY" and "meta" in why, f"{got}: {why[:200]}"


@case("29. the flap count is of the reviewer that counts")
def _(state):
    other_family_verdict(state)
    with open(os.path.join(state, "CARD-1.verdicts.log"), "w") as fh:
        fh.write("FAIL abc\nFAIL def\n")
    got, why = resolve(state, "require-other")
    assert got == "ALLOW", f"same-family FAILs must not count under require-other: {why[:200]}"
    with open(os.path.join(state, "CARD-1.xfamily.verdicts.log"), "w") as fh:
        fh.write("FAIL\td1\tcodex\nNONE\td2\tnone\nFAIL\td3\tcodex\n")
    got, why = resolve(state, "require-other")
    assert got == "DENY" and "flap" in why.lower() and "2 recorded FAIL" in why, why[:200]
    other_family_verdict(state, verdict="NONE", policy="prefer-other")
    same_family_verdict(state)
    got, why = resolve(state, "prefer-other")
    assert got == "DENY" and "flap" in why.lower(), "the fallback of prefer-other counts the same-family FAILs"
    other_family_verdict(state)
    os.remove(os.path.join(state, "CARD-1.verdicts.log"))
    same_family_verdict(state)
    got, why = resolve(state, "same-family")
    assert got == "ALLOW", f"FAILs of another family must not count under same-family: {why[:200]}"
    os.remove(os.path.join(state, "CARD-1.xfamily.verdicts.log"))
    with open(os.path.join(state, "CARD-1.verdicts.log"), "w") as fh:
        fh.write("FAIL abc\nFAIL def\n")
    got, why = resolve(state, "same-family")
    assert got == "DENY" and "flap" in why.lower(), "the same-family log counts under same-family"


@case("30. Tier 1 is not weakened by the policy: the human-gate label still denies")
def _(state):
    other_family_verdict(state)
    global HOOK
    real, HOOK = HOOK, with_generator(state)
    try:
        got, why = run(bash("bd gate resolve GATE-1"), state, labels="human-gate", policy="require-other")
    finally:
        HOOK = real
    assert got == "DENY" and "TIER 1" in why, why[:200]


@case("31. the verdict names another card, or the generator fails -> denied")
def _(state):
    other_family_verdict(state)
    path = os.path.join(state, "CARD-1.xfamily.verdict.json")
    record = json.load(open(path))
    record["card_id"] = "CARD-2"
    json.dump(record, open(path, "w"))
    got, why = resolve(state, "require-other")
    assert got == "DENY" and "CARD-2" in why, why[:200]
    # The record that no other family was usable, made for another card, proves nothing here.
    same_family_verdict(state)
    other_family_verdict(state, verdict="NONE", policy="prefer-other")
    record = json.load(open(path))
    record["card_id"] = "CARD-2"
    json.dump(record, open(path, "w"))
    got, why = resolve(state, "prefer-other")
    assert got == "DENY" and "CARD-2" in why, f"{got}: {why[:200]}"
    os.remove(os.path.join(state, "CARD-1.verdict.json"))
    other_family_verdict(state)
    got, why = resolve(state, "require-other", STUB_GEN_FAIL="1")
    assert got == "DENY" and "could not re-derive" in why, why[:200]
    # The artifacts of an earlier resolve are in the folder and match the verdict; this time
    # the generator writes elsewhere. The old pair must not pass as the current state.
    got, why = resolve(state, "require-other")
    assert got == "ALLOW", f"got {got}: {why[:200]}"
    got, why = resolve(state, "require-other", STUB_GEN_ELSEWHERE="1")
    assert got == "DENY" and "not written" in why, f"{got}: {why[:200]}"


@case("32. a verdict replaced in the middle of a decision: one revision decides, never a mix")
def _(state):
    # The stale PASS is in place; the runner then publishes a FAIL with the current hashes.
    # Read in steps, the gate would take PASS from the first and the hashes from the second.
    other_family_verdict(state, diff="0" * 64)
    final = os.path.join(state, "CARD-1.xfamily.verdict.json")
    newer = os.path.join(state, "newer.json")
    os.rename(final, newer)
    other_family_verdict(state, diff="0" * 64)
    stale_pass = open(final).read()
    other_family_verdict(state, verdict="FAIL")
    os.rename(final, newer)
    with open(final, "w") as fh:
        fh.write(stale_pass)
    got, why = resolve(state, "require-other", STUB_SWAP_FROM=newer, STUB_SWAP_TO=final)
    assert got == "DENY", f"a stale PASS and a current FAIL must never add up to an allow: {why[:200]}"
    assert not os.path.exists(newer), "the verdict was not replaced during the decision"
    assert json.load(open(final))["overall_verdict"] == "FAIL", "the newer verdict is not in place"
    assert ledger_text(state) == "", "nothing may be recorded"
    # prefer-other: a record of none (nothing left out), then a record that names agy.
    same_family_verdict(state)
    other_family_verdict(state, verdict="NONE", policy="prefer-other", left_out=["agy"])
    os.rename(final, newer)
    other_family_verdict(state, verdict="NONE", policy="prefer-other", crit="0" * 64)
    got, why = resolve(state, "prefer-other", STUB_SWAP_FROM=newer, STUB_SWAP_TO=final)
    assert got == "DENY", f"an old empty list and a newer record's hashes must not add up: {why[:200]}"
    assert not os.path.exists(newer), "the record was not replaced during the decision"


@case("33. fields of the wrong kind are not read as absent, and the harness verdict's family is checked")
def _(state):
    for odd in ("", None, False, 0, ["same-family"]):
        same_family_verdict(state, policy=odd)
        got, why = resolve(state, "same-family")
        assert got == "DENY" and "policy" in why, f"policy={odd!r}: {got}: {why[:200]}"
        same_family_verdict(state, maker_family=odd)
        got, why = resolve(state, "same-family")
        assert got == "DENY" and "maker" in why, f"maker_family={odd!r}: {got}: {why[:200]}"
    for key, value in (("overall_verdict", "PASS\n"), ("policy", "same-family\n"), ("maker_family", "\n"),
                       ("reviewer_family", "anthropic\n"), ("card_id", "CARD-1\n"), ("policy", " ")):
        same_family_verdict(state, **{key: value}) if key != "overall_verdict" else same_family_verdict(state, verdict=value)
        if key == "card_id":
            record = json.load(open(os.path.join(state, "CARD-1.verdict.json")))
            record["card_id"] = value
            json.dump(record, open(os.path.join(state, "CARD-1.verdict.json"), "w"))
        got, why = resolve(state, "same-family")
        assert got == "DENY", f"{key}={value!r}: {got}: {why[:200]}"
    same_family_verdict(state, reviewer_family="openai")
    got, why = resolve(state, "same-family")
    assert got == "DENY" and "openai" in why and "anthropic" in why, f"{got}: {why[:200]}"
    same_family_verdict(state, reviewer_family="anthropic")
    got, why = resolve(state, "same-family")
    assert got == "ALLOW", f"got {got}: {why[:200]}"
    # A verdict file that is not a JSON object is no evidence of anything.
    with open(os.path.join(state, "CARD-1.verdict.json"), "w") as fh:
        fh.write('["PASS"]')
    got, why = resolve(state, "same-family")
    assert got == "DENY", f"got {got}: {why[:200]}"
    other_family_verdict(state)
    path = os.path.join(state, "CARD-1.xfamily.verdict.json")
    record = json.load(open(path))
    record["overall_verdict"] = ["PASS"]
    json.dump(record, open(path, "w"))
    got, why = resolve(state, "require-other")
    assert got == "DENY", f"got {got}: {why[:200]}"


@case("34. old artifacts that cannot be removed -> denied, never hashed as the current state")
def _(state):
    other_family_verdict(state)
    got, why = resolve(state, "require-other")
    assert got == "ALLOW", f"got {got}: {why[:200]}"
    # The diff artifact is now a folder that holds a file: rm -f cannot remove it.
    diff = os.path.join(state, "CARD-1.diff")
    os.remove(diff)
    os.makedirs(diff)
    open(os.path.join(diff, "keep"), "w").close()
    got, why = resolve(state, "require-other", STUB_GEN_ELSEWHERE="1")
    assert got == "DENY" and "could not be removed" in why, f"{got}: {why[:200]}"


@case("35. the ledger line cannot be written -> denied: no self-resolution goes unrecorded")
def _(state):
    other_family_verdict(state)
    os.makedirs(os.path.join(state, f"ledger-{ledger_key(state)}.log"))
    got, why = resolve(state, "require-other")
    assert got == "DENY" and "ledger" in why, f"{got}: {why[:200]}"


NOT_FOUND = "could not be looked up"
WHERE_TO_RUN = "folder of the board"
ON_ITS_OWN = "Run the bd command on its own"
NOT_CERTAIN = "cannot be certain"


@case("36. the gate cannot be looked up from this folder -> denied, never passed unchecked (2026-12-28)")
def _(state):
    other_family_verdict(state)
    for command in ("bd gate resolve GATE-1",
                    "bd gate resolve GATE-1 --reason ok",
                    'bd gate resolve GATE-1 --reason "all 11 criteria pass"',
                    "bd close GATE-1",
                    "bd done GATE-1",
                    "bd close GATE-1 CARD-1 -r done"):
        got, why = resolve(state, "require-other", command=command, BD_STUB_NO_BOARD="1")
        assert got == "DENY", f"{command}: {got}: {why[:200]}"
        assert NOT_FOUND in why and "GATE-1" in why, f"{command}: {why[:300]}"
        assert os.path.basename(state) in why and WHERE_TO_RUN in why, f"{command}: {why[:400]}"
    got, why = resolve(state, "require-other", command="bd close GATE-1 CARD-1 -r done", BD_STUB_NO_BOARD="1")
    assert "(GATE-1 CARD-1)" in why, f"every id of the command is named: {why[:300]}"
    assert ledger_text(state) == "", "a denial records nothing"


@case("37. the board answers for at least one id: gates, cards and the review check behave as before")
def _(state):
    for command in ("bd gate resolve GATE-2 --reason done",
                    "bd close CARD-1 --reason done",
                    'bd close CARD-1 --reason "all done" --suggest-next',
                    "bd close CARD-1 --reason='all done'",
                    "bd done CARD-1",
                    "bd close CARD-1 UNKNOWN-7",
                    "bd close UNKNOWN-7 CARD-1",
                    "bd close CARD-1 --reason=done",
                    "bd close CARD-1 -r done --claim-next"):
        got, why = run(bash(command), state)
        assert got == "ALLOW", f"{command}: {got}: {why[:200]}"
    # An AC gate is still a gate under every name of the command: closing it directly is denied.
    for command in ("bd close GATE-1", "bd done GATE-1", "bd close CARD-1 GATE-1",
                    "bd close GATE-1 CARD-1", "bd close UNKNOWN-7 GATE-1"):
        got, why = run(bash(command), state)
        assert got == "DENY" and "resolved" in why, f"{command}: {got}: {why[:200]}"
    # A gate that is found is checked: with no review on record it is denied for that reason,
    # and with a current PASS it is allowed and recorded.
    got, why = resolve(state, "require-other")
    assert got == "DENY" and "no evidence" in why, f"got {got}: {why[:200]}"
    assert ledger_text(state) == "", "a denial records nothing"
    other_family_verdict(state)
    got, why = resolve(state, "require-other", command='bd gate resolve GATE-1 --reason "PASS 11 of 11"')
    assert got == "ALLOW", f"got {got}: {why[:200]}"
    assert "gate=GATE-1" in ledger_text(state), ledger_text(state)


@case("38. no id: help and a bare close pass as before; a resolve with no id is denied")
def _(state):
    for command in ("bd close --help", "bd close", "bd close --reason done", "bd close -r done",
                    "bd gate resolve --help", "bd done -h", "  bd close --help  "):
        got, why = run(bash(command), state, extra_env={"BD_STUB_NO_BOARD": "1"})
        assert got == "ALLOW", f"{command}: {got}: {why[:200]}"
    got, why = run(bash("bd gate resolve --reason ok"), state)
    assert got == "DENY" and "which gate" in why, f"{got}: {why[:200]}"


@case("39. only the whole command in plain form is checked: every other form is denied and says how to run it")
def _(state):
    other_family_verdict(state)
    for command in ("cd /somewhere/else && bd gate resolve GATE-1 --reason ok",
                    "(cd /somewhere/else && bd gate resolve GATE-1)",
                    "bd close CARD-1 # complete work",
                    "bd close CARD-1 | tail -1",
                    "bd close CARD-1 2>&1",
                    "bd close CARD-1 > /tmp/out.txt",
                    "bd gate resolve --help 2>&1 | grep Usage",
                    "bd close CARD-1 ; bd close GATE-1",
                    "bd close CARD-1 && bd gate resolve GATE-1",
                    "bd close CARD-1\nbd close GATE-1",
                    "bd close \\\n  CARD-1 --reason done",
                    "bd gate \\\nresolve GATE-1",
                    "echo a\\\\\nbd close GATE-1",
                    "# a note\\\nbd close GATE-1",
                    "bd gate resolve $GATE --reason ok",
                    'bd close "$(cat ids.txt)"',
                    'bd close "CARD-1"',
                    "bd close CARD\\-1",
                    "bd cl\\ose GATE-1",
                    'bd close CARD-1 --reason "costs $5"',
                    "bd gate resolve GATE-1 GATE-2",
                    "bd gate resolve GATE-1 -C /other/repo",
                    "bd close CARD-1 --db /other/board.db",
                    "bd close --global CARD-1",
                    "bd close CARD-1 --session abc123",
                    "bd --actor x close GATE-1",
                    "bd gate --json resolve GATE-1",
                    "BEADS_DIR=/other bd close CARD-1",
                    "/usr/local/bin/bd close GATE-1",
                    '"bd" close GATE-1',
                    "'bd' gate resolve GATE-1",
                    'b""d close GATE-1',
                    'bd "close" GATE-1',
                    "bd search done",
                    # The words anywhere outside quoted text, whatever stands between them.
                    "bd 2>&1 close GATE-1",
                    "bd >&2 gate resolve GATE-1",
                    'bd --actor "a;b" close GATE-1',
                    "bd clo\\\nse GATE-1",
                    "b\\\nd gate resolve GATE-1",
                    # The cost of the rule: another command that only uses one of the words.
                    "bd show CARD-1 | grep -c done",
                    "bd update CARD-1 --claim && echo done"):
        got, why = resolve(state, "require-other", command=command)
        assert got == "DENY", f"{command!r}: {got}: {why[:200]}"
        assert ON_ITS_OWN in why and WHERE_TO_RUN in why, f"{command!r}: {why[:300]}"
        assert os.path.basename(state) in why, f"{command!r}: the session's folder is not named: {why[:400]}"
    assert ledger_text(state) == "", "a denial records nothing"


@case("40. force under every name: the long option, the short one, a value, bd done, a continued line")
def _(state):
    for command in ("bd close CARD-1 --force", "bd close CARD-1 -f", "bd done CARD-1 --force",
                    "bd done -f CARD-1", "bd close --force=true CARD-1", "bd close \\\n  --force CARD-1", "bd \\\nclose --force CARD-1",
                    "bd 2>&1 close --force CARD-1", "bd close --fo\\\nrce CARD-1",
                    "cd /repo && bd close CARD-1 -f"):
        got, why = run(bash(command), state)
        assert got == "DENY" and "--force" in why and "Aaron" in why, f"{command!r}: {got}: {why[:200]}"


@case("41. the words inside quoted text are no command; text the gate cannot be certain of is denied")
def _(state):
    for command in ('bd remember "the hook denies bd gate resolve without review"',
                    "bd remember 'the hook checks bd gate resolve GATE-1 and bd close GATE-1'",
                    'git commit -m "fix: bd close is denied without a review"',
                    "printf '%s\\n' 'bd gate resolve GATE-1'",
                    'echo "bd done CARD-1" > /tmp/note.txt',
                    "git commit -m 'Fix #42: document bd close'",
                    'git commit -m "Fix #42: bd gate resolve is checked"'):
        got, why = run(bash(command), state, extra_env={"BD_STUB_NO_BOARD": "1"})
        assert got == "ALLOW", f"{command!r}: {got}: {why[:200]}"
    # A quote character behind a backslash, a comment, a substitution or a here-document can
    # make text that looks quoted run. The gate does not work out which: it denies.
    for command in ("echo \\' ; bd close GATE-1 ; echo \\'",
                    "echo \\' ; bd --actor x gate resolve GATE-1 ; echo \\'",
                    'bd remember "a \\"word\\": the hook checks bd gate resolve"',
                    "# don't\nbd close GATE-1\n# can't",
                    'echo "$(bd close GATE-1)"',
                    'echo "`bd close GATE-1`"',
                    "cat <<'EOF'\nit's\nbd close GATE-1\nit's\nEOF",
                    # Line ends of both kinds in one command: one the shell does not join, and
                    # one inside a word that it does. Neither whole reading shows the words.
                    "#x\\\nbd clo\\\nse GATE-1",
                    "echo x\\\\\nbd clo\\\nse GATE-1"):
        got, why = run(bash(command), state)
        assert got == "DENY" and NOT_CERTAIN in why and "file" in why, f"{command!r}: {got}: {why[:300]}"


@case("42. a gate that was found and then cannot be read again is denied, never skipped")
def _(state):
    other_family_verdict(state)
    got, why = resolve(state, "require-other", BD_STUB_SECOND_EMPTY=os.path.join(state, "asked-once"))
    assert got == "DENY" and "second time" in why and "GATE-1" in why, f"got {got}: {why[:200]}"
    assert ledger_text(state) == "", "a denial records nothing"


@case("43. other bd commands, with options first or in a pipe, are not this hook's business")
def _(state):
    for command in ("bd --version", "bd -q list --status open", "bd list --status closed | head -5",
                    "bd show CARD-1 | grep -c open", "bd ready", "bd gate list",
                    'bd update CARD-1 --append-notes "$(cat /tmp/note.md)"',
                    "bd --json show CARD-1 | jq .status", "git status --short"):
        log = os.path.join(state, "bd-calls.log")
        got, why = run(bash(command), state, extra_env={"BD_STUB_NO_BOARD": "1", "BD_STUB_LOG": log})
        assert got == "ALLOW", f"{command}: {got}: {why[:200]}"
        assert not os.path.exists(log), f"{command}: the board was asked: {open(log).read()}"


@case("44. the reader itself fails -> denied: a command that was not read is never passed")
def _(state):
    bindir = os.path.join(state, "bin")
    os.makedirs(bindir, exist_ok=True)
    with open(os.path.join(bindir, "perl"), "w") as fh:
        fh.write("#!/usr/bin/env bash\nexit 3\n")
    os.chmod(os.path.join(bindir, "perl"), 0o755)
    for command in ("bd gate resolve GATE-1", "git status --short"):
        got, why = run(bash(command), state)
        assert got == "DENY" and "could not read this command" in why, f"{command}: {got}: {why[:200]}"


# Keep this block below the last case: it selects from the cases defined above it.
# With arguments, run only the cases whose number is named: `test_ac_gate_tiered.py 11 27`.
WANTED = {arg.rstrip(".") for arg in sys.argv[1:]}
if WANTED:
    CASES = [(name, fn) for name, fn in CASES if name.split(".", 1)[0] in WANTED]
    assert len(CASES) == len(WANTED), f"not every case named was found: {sorted(WANTED)}"

fails = 0
for name, fn in CASES:
    with tempfile.TemporaryDirectory() as tmp:
        try:
            fn(tmp)
            print(f"ok   {name}")
        except AssertionError as exc:
            fails += 1
            print(f"FAIL {name}\n        {exc}")
        except Exception as exc:
            fails += 1
            print(f"ERROR {name}\n        {type(exc).__name__}: {exc}")

print()
print(f"{len(CASES) - fails}/{len(CASES)} cases pass")
sys.exit(1 if fails else 0)
