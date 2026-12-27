#!/usr/bin/env python3
"""Behavioral tests for ac_review_run.py — the cross-family AC reviewer runner.

Design: docs/cross-family-ac-review-design.md. The script detects which reviewer
CLIs are usable, runs the first one in the configured order read-only against the
canonical prompt, and writes the cross-family verdict itself from the CLI's own
structured output. These cases put stand-in `codex` and `agy` programs on PATH and a
stand-in `ac-review-prompt.sh` beside the script, so every path is exercised without
a real CLI, a real board or a real card.
"""
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import time

HOOKS_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
# The mutation check (mutate_ac_review_run.py) points the suite at a mutated copy.
SCRIPT = os.environ.get("AC_REVIEW_RUN_UNDER_TEST") or os.path.join(HOOKS_DIR, "ac_review_run.py")
SCHEMA = os.path.join(HOOKS_DIR, "ac-review-verdict.schema.json")
CARD = "demo-x1.2"
SAFE = "demo-x1.2"

GENERATOR_STUB = r"""#!/usr/bin/env bash
# Stand-in for ac-review-prompt.sh: writes the two artifacts, prints the prompt.
set -euo pipefail
state="$HOME/.claude/state/ac-review"
safe="$(printf '%s' "$1" | tr -c 'A-Za-z0-9._-' '_')"
mkdir -p "$state"
printf 'criteria for %s\n' "$1" > "$state/$safe.criteria.md"
printf 'diff for %s\n' "$1" > "$state/$safe.diff"
printf 'CANONICAL PROMPT for %s — "quotes", $dollars and `ticks`\nsecond line\n' "$1"
"""

# The verdict a stand-in reviewer answers with. Hashes are read from the artifacts
# unless the case asks for wrong ones.
VERDICT_JS = r"""
const fs = require("fs"), crypto = require("crypto");
// With `node -e <code> a b`, the first argument is process.argv[1].
const [state, safe, card, verdict, hashes] = process.argv.slice(1);
const sha = (f) => crypto.createHash("sha256").update(fs.readFileSync(`${state}/${safe}.${f}`)).digest("hex");
const wrong = "0".repeat(64);
process.stdout.write(JSON.stringify({
  card_id: card, overall_verdict: verdict,
  criteria_sha256: hashes === "wrong" ? wrong : sha("criteria.md"),
  diff_sha256: hashes === "wrong" ? wrong : sha("diff"),
  ac_results: [{criterion: "c1", verdict, evidence: "e1"}],
  anti_pattern_violations: [], design_doc_gaps: [], type_safety_issues: [], weak_tests: []
}));
"""

CODEX_STUB = r"""#!/usr/bin/env bash
rec="$STUB_RECORD_DIR"
STATE="$HOME/.claude/state/ac-review"
if [ "$1" = "--version" ]; then
  [ "${STUB_CODEX_VERSION:-}" = hang ] && sleep 30
  if [ "${STUB_CODEX_VERSION:-}" = fails ]; then echo "error: cannot read the install"; exit 1; fi
  [ "${STUB_CODEX_VERSION:-}" = empty ] || echo "codex-cli 9.9.9"; exit 0
fi
if [ "$1" = "login" ] && [ "$2" = "status" ]; then
  [ "${STUB_CODEX_LOGIN:-0}" = hang ] && sleep 30
  if [ "${STUB_CODEX_LOGIN:-0}" != 0 ]; then echo "Not logged in"; exit 1; fi
  # STUB_CODEX_LOGIN_AFTER=N: logged in for the first N checks of this run, then not.
  if [ -n "${STUB_CODEX_LOGIN_AFTER:-}" ]; then
    n=$(( $(cat "$rec/login_count" 2>/dev/null || echo 0) + 1 )); echo "$n" > "$rec/login_count"
    if [ "$n" -gt "$STUB_CODEX_LOGIN_AFTER" ]; then echo "Not logged in"; exit 1; fi
  fi
  if [ "${STUB_CODEX_LOGIN_KIND:-chatgpt}" = apikey ]; then echo "Logged in using an API key"; else echo "Logged in using ChatGPT"; fi
  exit 0
fi
if [ "$1" = "exec" ]; then
  echo codex > "$rec/ran"
  printf '%s\n' "$@" > "$rec/args"
  if [ /dev/stdin -ef /dev/null ]; then echo devnull > "$rec/stdin"; else echo other > "$rec/stdin"; fi
  out=""; dir=""; prev=""
  for a in "$@"; do
    [ "$prev" = "-o" ] && out="$a"
    [ "$prev" = "-C" ] && dir="$a"
    prev="$a"; last="$a"
  done
  printf '%s' "$last" > "$rec/prompt"
  echo "stub codex: session log"
  [ "${STUB_CODEX_NOMODEL:-}" = 1 ] || echo "model: stub-model"
  for v in OPENAI_API_KEY CODEX_API_KEY GEMINI_API_KEY GOOGLE_API_KEY ANTHROPIC_API_KEY; do [ -n "${!v:-}" ] && echo "$v"; done > "$rec/keys"
  case "${STUB_MODE:-pass}" in
    pass) node -e "$VERDICT_JS" "$STATE" "$STUB_SAFE" "$STUB_CARD" PASS ok > "$out" ;;
    fail) node -e "$VERDICT_JS" "$STATE" "$STUB_SAFE" "$STUB_CARD" FAIL ok > "$out" ;;
    wronghash) node -e "$VERDICT_JS" "$STATE" "$STUB_SAFE" "$STUB_CARD" PASS wrong > "$out" ;;
    malformed) printf 'not json at all' > "$out" ;;
    empty) : ;;
    write) touch "$dir/reviewer-wrote.txt"; node -e "$VERDICT_JS" "$STATE" "$STUB_SAFE" "$STUB_CARD" PASS ok > "$out" ;;
    rewrite_modified) echo changed-again >> "$dir/file.txt"; node -e "$VERDICT_JS" "$STATE" "$STUB_SAFE" "$STUB_CARD" PASS ok > "$out" ;;
    rewrite_untracked) echo overwritten > "$dir/scratch-untracked.txt"; node -e "$VERDICT_JS" "$STATE" "$STUB_SAFE" "$STUB_CARD" PASS ok > "$out" ;;
    nested_invalid) node -e "$VERDICT_JS" "$STATE" "$STUB_SAFE" "$STUB_CARD" PASS ok | node -e 'let s="";process.stdin.on("data",d=>s+=d).on("end",()=>{const v=JSON.parse(s);v.ac_results=[{x:1}];process.stdout.write(JSON.stringify(v))})' > "$out" ;;
    sleep) sleep 30 ;;
    sleep_child) (trap '' TERM; exec sleep 30) & echo $! > "$rec/child"; sleep 30 ;;
    custom) printf '%s' "$STUB_ANSWER" > "$out" ;;
    alter_artifact)
      node -e "$VERDICT_JS" "$STATE" "$STUB_SAFE" "$STUB_CARD" PASS ok > "$out"
      echo "altered during the review" >> "$STATE/$STUB_SAFE.diff" ;;
    alter_criteria)
      node -e "$VERDICT_JS" "$STATE" "$STUB_SAFE" "$STUB_CARD" PASS ok > "$out"
      echo "altered during the review" >> "$STATE/$STUB_SAFE.criteria.md" ;;
    late_writer)
      # A process the reviewer leaves behind, writing after the CLI has exited.
      (sleep 2; echo late > "$dir/late.txt") &
      node -e "$VERDICT_JS" "$STATE" "$STUB_SAFE" "$STUB_CARD" PASS ok > "$out" ;;
  esac
  exit 0
fi
exit 2
"""

AGY_STUB = r"""#!/usr/bin/env bash
rec="$STUB_RECORD_DIR"
STATE="$HOME/.claude/state/ac-review"
if [ "$1" = "--version" ]; then echo "9.9.9"; exit 0; fi
if [ "$1" = "usage" ]; then
  if [ "${STUB_AGY_USAGE:-}" = empty ]; then exit 0; fi
  if [ "${STUB_AGY_USAGE:-}" = nopercent ]; then printf 'Gemini Models\tWeekly Limit Remaining\t\n'; exit 0; fi
  if [ "${STUB_AGY_LOGIN:-0}" = 0 ]; then
    printf 'Gemini Models\tWeekly Limit Remaining\t%s%%\n' "${STUB_AGY_QUOTA:-100}"
  else
    echo "not signed in" >&2
  fi
  exit "${STUB_AGY_LOGIN:-0}"
fi
echo agy > "$rec/ran"
pwd -P > "$rec/cwd"
ls -A > "$rec/cwd_listing"
printf '%s\n' "$@" > "$rec/args"
if [ /dev/stdin -ef /dev/null ]; then echo devnull > "$rec/stdin"; else echo other > "$rec/stdin"; fi
settings=""; prev=""
for a in "$@"; do
  [ "$prev" = "--settings" ] && settings="$a"
  case "$a" in --print=*) printf '%s' "${a#--print=}" > "$rec/prompt" ;; esac
  prev="$a"
done
[ -n "$settings" ] && cp "$settings" "$rec/settings.json"
for v in OPENAI_API_KEY CODEX_API_KEY GEMINI_API_KEY GOOGLE_API_KEY ANTHROPIC_API_KEY; do [ -n "${!v:-}" ] && echo "$v"; done > "$rec/keys"
if [ "${STUB_AGY_MODE:-}" = badenvelope ]; then echo "this is not the JSON envelope"; exit 0; fi
if [ "${STUB_AGY_MODE:-}" = badutf8 ]; then
  v=$(node -e "$VERDICT_JS" "$STATE" "$STUB_SAFE" "$STUB_CARD" PASS ok)
  printf '{"status":"SUCCESS","response":"x","structured_output":%s}\n' "${v/\"e1\"/\"e$'\xff'1\"}"
  exit 0
fi
verdict=$(node -e "$VERDICT_JS" "$STATE" "$STUB_SAFE" "$STUB_CARD" PASS ok)
printf '{"status":"SUCCESS","response":"x","structured_output":%s}\n' "$verdict"
exit 0
"""

CLAUDE_STUB = r"""#!/usr/bin/env bash
rec="$STUB_RECORD_DIR"
STATE="$HOME/.claude/state/ac-review"
if [ "$1" = "--version" ]; then echo "9.9.9 (Claude Code)"; exit 0; fi
if [ "$1" = "auth" ] && [ "$2" = "status" ]; then
  [ "${STUB_CLAUDE_AUTH:-subscription}" = hang ] && sleep 30
  case "${STUB_CLAUDE_AUTH:-subscription}" in
    subscription) echo '{"loggedIn": true, "authMethod": "claude.ai", "apiProvider": "firstParty"}'; exit 0 ;;
    apikey) echo '{"loggedIn": true, "authMethod": "apiKey", "apiProvider": "firstParty"}'; exit 0 ;;
    out) echo '{"loggedIn": false}'; exit 1 ;;
    out_quietly) echo '{"loggedIn": false}'; exit 0 ;;
    failed) echo '{"loggedIn": true, "authMethod": "claude.ai", "apiProvider": "firstParty"}'; exit 1 ;;
    garbage) echo 'not json'; exit 0 ;;
  esac
fi
echo claude > "$rec/ran"
printf '%s\n' "$@" > "$rec/args"
if [ /dev/stdin -ef /dev/null ]; then echo devnull > "$rec/stdin"; else echo other > "$rec/stdin"; fi
prev=""
for a in "$@"; do
  [ "$prev" = "-p" ] && printf '%s' "$a" > "$rec/prompt"
  prev="$a"
done
for v in OPENAI_API_KEY CODEX_API_KEY GEMINI_API_KEY GOOGLE_API_KEY ANTHROPIC_API_KEY; do [ -n "${!v:-}" ] && echo "$v"; done > "$rec/keys"
verdict=$(node -e "$VERDICT_JS" "$STATE" "$STUB_SAFE" "$STUB_CARD" PASS ok)
case "${STUB_CLAUDE_MODE:-pass}" in
  pass) printf '[{"type":"system","subtype":"init","tools":["Glob","Grep","Read","StructuredOutput"]},{"type":"result","subtype":"success","is_error":false,"structured_output":%s,"modelUsage":{"claude-stub-model":{}}}]\n' "$verdict" ;;
  error) printf '[{"type":"result","subtype":"error_during_execution","is_error":true,"modelUsage":{"claude-stub-model":{}}}]\n' ;;
  error_with_answer) printf '[{"type":"result","subtype":"error_during_execution","is_error":true,"structured_output":%s,"modelUsage":{"claude-stub-model":{}}}]\n' "$verdict" ;;
  error_flag_only) printf '[{"type":"result","subtype":"success","is_error":true,"structured_output":%s,"modelUsage":{"claude-stub-model":{}}}]\n' "$verdict" ;;
  odd_subtype) printf '[{"type":"result","subtype":"error_max_turns","is_error":false,"structured_output":%s,"modelUsage":{"claude-stub-model":{}}}]\n' "$verdict" ;;
  nostructured) printf '[{"type":"result","subtype":"success","is_error":false,"result":"plain text","modelUsage":{"claude-stub-model":{}}}]\n' ;;
  notjson) echo "this is not JSON" ;;
  emptylist) echo "[]" ;;
  modelnotobject) printf '[{"type":"result","subtype":"success","is_error":false,"structured_output":%s,"modelUsage":"opus"}]\n' "$verdict" ;;
  badjson) printf '[{"type":"result","subtype":"success","is_error":false,"structured_output":%s\n' "$verdict" ;;
  lastnotresult) printf '[{"type":"result","subtype":"success","is_error":false,"structured_output":%s,"modelUsage":{"claude-stub-model":{}}},{"type":"system","subtype":"note"}]\n' "$verdict" ;;
  lastnotobject) printf '[{"type":"result","subtype":"success","is_error":false,"structured_output":%s,"modelUsage":{"claude-stub-model":{}}},"result"]\n' "$verdict" ;;
  nomodel) printf '[{"type":"result","subtype":"success","is_error":false,"structured_output":%s,"modelUsage":{}}]\n' "$verdict" ;;
  othermodel) printf '[{"type":"result","subtype":"success","is_error":false,"structured_output":%s,"modelUsage":{"claude-stub-model":{},"gpt-stub-model":{}}}]\n' "$verdict" ;;
esac
exit 0
"""


def write_exec(path, text):
    with open(path, "w") as fh:
        fh.write(text)
    os.chmod(path, 0o755)


def setup(codex=True, agy=True, claude=False):
    root = tempfile.mkdtemp(prefix="acrr-")
    hooks = os.path.join(root, "hooks")
    os.makedirs(hooks)
    shutil.copy(SCRIPT, os.path.join(hooks, "ac_review_run.py"))
    shutil.copy(SCHEMA, os.path.join(hooks, "ac-review-verdict.schema.json"))
    write_exec(os.path.join(hooks, "ac-review-prompt.sh"), GENERATOR_STUB)
    bindir = os.path.join(root, "bin")
    os.makedirs(bindir)
    # PATH holds only this folder and /usr/bin:/bin, so a real codex or agy elsewhere
    # on the machine can never stand in for the stubs. Only what the stubs need from
    # outside the base system is linked in: the script itself needs no jq and no
    # timeout, and python3 on this PATH is the system Python (3.9 on macOS).
    for tool in ("node", "git"):
        found = shutil.which(tool)
        assert found, f"{tool} is required to run these tests"
        os.symlink(found, os.path.join(bindir, tool))
    if codex:
        write_exec(os.path.join(bindir, "codex"), CODEX_STUB)
    if agy:
        write_exec(os.path.join(bindir, "agy"), AGY_STUB)
    if claude:
        write_exec(os.path.join(bindir, "claude"), CLAUDE_STUB)
    repo = os.path.join(root, "repo")
    os.makedirs(repo)
    subprocess.run(["git", "init", "-q", repo], check=True)
    with open(os.path.join(repo, "file.txt"), "w") as fh:
        fh.write("x\n")
    subprocess.run(["git", "-C", repo, "add", "file.txt"], check=True)
    subprocess.run(["git", "-C", repo, "-c", "user.name=t", "-c", "user.email=t@example.invalid",
                    "commit", "-q", "-m", "init"], check=True)
    rec = os.path.join(root, "rec")
    os.makedirs(rec)
    return root, hooks, bindir, repo, rec


def run(args, root, hooks, bindir, repo, rec, env_extra=None):
    # The state folder is under HOME, where the real ac-review-prompt.sh writes it.
    state = os.path.join(root, ".claude", "state", "ac-review")
    env = {
        "PATH": bindir + os.pathsep + "/usr/bin:/bin",
        "HOME": root,
        "STUB_RECORD_DIR": rec,
        "STUB_SAFE": SAFE,
        "STUB_CARD": CARD,
        "VERDICT_JS": VERDICT_JS,
        "AC_MAKER_FAMILY": "anthropic",
    }
    env.update(env_extra or {})
    env = {key: value for key, value in env.items() if value is not None}
    # stdin is a pipe here, never /dev/null, so a reviewer only sees /dev/null when the
    # script closes stdin itself.
    proc = subprocess.run(["python3", os.path.join(hooks, "ac_review_run.py")] + args, cwd=repo,
                          env=env, input="", capture_output=True, text=True, timeout=60)
    return proc, state


def read(path):
    with open(path) as fh:
        return fh.read()


def read_bytes(path):
    with open(path, "rb") as fh:
        return fh.read()


def generator_output(hooks, root):
    """The generator's stdout as bytes, run apart from the review (its own HOME)."""
    probe = os.path.join(root, "probe-home")
    os.makedirs(probe, exist_ok=True)
    return subprocess.run(["bash", os.path.join(hooks, "ac-review-prompt.sh"), CARD],
                          env={"HOME": probe, "PATH": "/usr/bin:/bin"},
                          capture_output=True).stdout


def log_fields(state):
    lines = read(os.path.join(state, f"{SAFE}.xfamily.verdicts.log")).splitlines()
    return [line.split("\t") for line in lines]


def sha(path):
    with open(path, "rb") as fh:
        return hashlib.sha256(fh.read()).hexdigest()


CASES = []


def case(fn):
    CASES.append(fn)
    return fn


@case
def list_reports_each_reviewer():
    """--list: codex usable, agy installed but not logged in."""
    ctx = setup()
    proc, _ = run(["--list"], *ctx, env_extra={"STUB_AGY_LOGIN": "1"})
    assert proc.returncode == 0, proc.stderr
    assert "codex: usable" in proc.stdout, proc.stdout
    assert "agy: not logged in" in proc.stdout, proc.stdout


@case
def list_reports_not_installed():
    """--list: a CLI missing from PATH is reported as not installed."""
    ctx = setup(codex=False)
    proc, _ = run(["--list"], *ctx)
    assert proc.returncode == 0, (proc.returncode, proc.stderr)
    assert "codex: not installed" in proc.stdout, proc.stdout
    assert "agy: usable" in proc.stdout, proc.stdout


@case
def codex_pass_writes_verdict():
    """A codex PASS: exit 0, the script writes the verdict, the log line and the raw output."""
    ctx = setup()
    proc, state = run([CARD], *ctx)
    assert proc.returncode == 0, proc.stderr
    verdict = json.loads(read(os.path.join(state, f"{SAFE}.xfamily.verdict.json")))
    assert verdict["overall_verdict"] == "PASS"
    assert verdict["card_id"] == CARD
    assert verdict["reviewer"] == "codex"
    assert verdict["cross_family"] == "codex"
    assert verdict["cli_version"] == "codex-cli 9.9.9"
    assert verdict["written_by"] == "ac_review_run.py"
    assert verdict["model"] == "stub-model", verdict["model"]
    assert verdict["reviewers_checked"] == {"codex": "usable"}, verdict["reviewers_checked"]
    assert verdict["criteria_sha256"] == sha(os.path.join(state, f"{SAFE}.criteria.md"))
    assert verdict["diff_sha256"] == sha(os.path.join(state, f"{SAFE}.diff"))
    # One tab-separated line: verdict, diff hash, reviewer, criteria hash, CLI version, model,
    # then (since the revision of 2026-12-27) the reviewer's family, the maker's family and
    # the policy. The first six fields and their order are unchanged.
    assert log_fields(state) == [["PASS", verdict["diff_sha256"], "codex", verdict["criteria_sha256"],
                                  "codex-cli 9.9.9", verdict["model"],
                                  "openai", "anthropic", "prefer-other"]], log_fields(state)
    raws = [f for f in os.listdir(state) if f.startswith(f"{SAFE}.xfamily.raw.")]
    assert raws, os.listdir(state)
    assert os.path.getsize(os.path.join(state, raws[0])) > 0, raws


@case
def codex_gets_canonical_prompt_and_read_only_flags():
    """The prompt arrives byte for byte; codex runs read-only, ephemeral, schema-bound, stdin closed."""
    root, hooks, bindir, repo, rec = setup()
    proc, state = run([CARD], root, hooks, bindir, repo, rec)
    assert proc.returncode == 0, proc.stderr
    expected = generator_output(hooks, root)
    assert expected.endswith(b"\n"), expected
    assert read_bytes(os.path.join(rec, "prompt")) == expected, (read_bytes(os.path.join(rec, "prompt")), expected)
    args = read(os.path.join(rec, "args")).splitlines()
    assert args[0] == "exec"
    for flag in ("--sandbox", "--ephemeral", "-C", "--output-schema", "-o"):
        assert flag in args, (flag, args)
    assert args[args.index("--sandbox") + 1] == "read-only"
    assert args[args.index("--output-schema") + 1] == os.path.join(hooks, "ac-review-verdict.schema.json"), args
    assert os.path.realpath(args[args.index("-C") + 1]) == os.path.realpath(repo)
    assert "--dangerously-bypass-approvals-and-sandbox" not in args
    assert read(os.path.join(rec, "stdin")).strip() == "devnull"


@case
def codex_fail_is_recorded():
    """A FAIL is written and logged, and the script exits 1."""
    ctx = setup()
    proc, state = run([CARD], *ctx, env_extra={"STUB_MODE": "fail"})
    assert proc.returncode == 1, (proc.returncode, proc.stderr)
    verdict = json.loads(read(os.path.join(state, f"{SAFE}.xfamily.verdict.json")))
    assert verdict["overall_verdict"] == "FAIL"
    assert [f[0] for f in log_fields(state)] == ["FAIL"], log_fields(state)


def assert_no_pass(state):
    path = os.path.join(state, f"{SAFE}.xfamily.verdict.json")
    if os.path.exists(path):
        assert json.loads(read(path)).get("overall_verdict") != "PASS", read(path)


@case
def malformed_answer_fails():
    """Text that is not JSON: no PASS, exit 2, the cause named."""
    ctx = setup()
    proc, state = run([CARD], *ctx, env_extra={"STUB_MODE": "malformed"})
    assert proc.returncode == 2, (proc.returncode, proc.stderr)
    assert "answer" in proc.stderr, proc.stderr
    assert_no_pass(state)


@case
def empty_answer_fails():
    """No answer file at all: no PASS, exit 2."""
    ctx = setup()
    proc, state = run([CARD], *ctx, env_extra={"STUB_MODE": "empty"})
    assert proc.returncode == 2, (proc.returncode, proc.stderr)
    assert "answer" in proc.stderr, proc.stderr
    assert_no_pass(state)


@case
def wrong_hashes_fail():
    """The reviewer's hashes differ from the artifacts: no PASS, exit 2, hashes named."""
    ctx = setup()
    proc, state = run([CARD], *ctx, env_extra={"STUB_MODE": "wronghash"})
    assert proc.returncode == 2, (proc.returncode, proc.stderr)
    assert "hash" in proc.stderr, proc.stderr
    assert_no_pass(state)


@case
def changed_tree_fails():
    """The reviewer changed the working tree: no PASS, exit 2, the change named."""
    ctx = setup()
    proc, state = run([CARD], *ctx, env_extra={"STUB_MODE": "write"})
    assert proc.returncode == 2, (proc.returncode, proc.stderr)
    assert "changed the working tree" in proc.stderr, proc.stderr
    assert_no_pass(state)


@case
def timeout_fails():
    """A reviewer that does not answer in time: no PASS, exit 2."""
    ctx = setup()
    started = time.monotonic()
    proc, state = run([CARD], *ctx, env_extra={"STUB_MODE": "sleep", "AC_REVIEW_TIMEOUT": "2"})
    elapsed = time.monotonic() - started
    assert proc.returncode == 2, (proc.returncode, proc.stderr)
    assert "time" in proc.stderr, proc.stderr
    # The reviewer is stopped at the limit, not waited for (the stub sleeps 30 s).
    assert elapsed < 15, elapsed
    assert_no_pass(state)


@case
def order_comes_from_configuration():
    """AC_REVIEWERS=agy,codex with both usable: agy runs, with the read-only profile."""
    root, hooks, bindir, repo, rec = setup()
    proc, state = run([CARD], root, hooks, bindir, repo, rec, env_extra={"AC_REVIEWERS": "agy,codex"})
    assert proc.returncode == 0, proc.stderr
    assert read(os.path.join(rec, "ran")).strip() == "agy"
    args = read(os.path.join(rec, "args")).splitlines()
    for flag in ("--sandbox", "--mode", "--settings", "--model", "--output-format", "--json-schema"):
        assert flag in args, (flag, args)
    # Aaron, 2026-12-17: auto mode with the sandbox (plan mode ended most live reviews early).
    assert args[args.index("--mode") + 1] == "auto"
    assert args[args.index("--model") + 1].startswith("Gemini "), args
    assert args[args.index("--output-format") + 1] == "json", args
    assert args[args.index("--json-schema") + 1] == os.path.join(hooks, "ac-review-verdict.schema.json"), args
    assert "--dangerously-skip-permissions" not in args
    settings = json.loads(read(os.path.join(rec, "settings.json")))
    assert "write_file(*)" in settings["permissions"]["deny"]
    allowed = settings["permissions"]["allow"]
    # agy works in the script's scratch folder; the repository and the review files are
    # granted read-only (read_file paths are mounted read-only in agy's sandbox).
    state = os.path.join(root, ".claude", "state", "ac-review")
    # Its writable workspace is a fresh, empty folder holding none of the script's files:
    # not under the state folder (the script's answer, verdict and prompt live there) and
    # not the repository.
    cwd = read(os.path.join(rec, "cwd")).strip()
    for outside in (os.path.realpath(state), os.path.realpath(repo)):
        assert not (cwd + os.sep).startswith(outside + os.sep), (cwd, outside)
    assert read(os.path.join(rec, "cwd_listing")) == "", read(os.path.join(rec, "cwd_listing"))
    readable = {os.path.realpath(r[len("read_file("):-1]) for r in allowed if r.startswith("read_file(")}
    assert readable == {os.path.realpath(repo), os.path.realpath(state),
                        os.path.realpath(os.path.join(repo, ".git"))}, readable
    assert "read_file(*)" not in allowed, allowed
    assert not any(r.startswith("write_file(") for r in allowed), allowed
    writers = ("sed", "awk", "find", "sort", "uniq", "tee", "cp", "mv", "rm", "touch", "dd",
               "python3", "python", "node", "perl", "bash", "sh", "zsh", "env", "xargs", "*", "git",
               "file", "rg", "git grep", "git branch", "git checkout", "git reset", "git commit")
    for writer in writers:
        assert f"command({writer})" not in allowed, writer
    for command in ("shasum", "cat", "grep", "git diff", "git show", "git log", "git status"):
        assert f"command({command})" in allowed, (command, allowed)
    for rule in allowed:
        assert rule.startswith("read_file(") or rule.startswith("command("), rule
    denied = settings["permissions"]["deny"]
    for interpreter in ("node", "python3", "bash", "sed", "find", "rm"):
        assert f"command({interpreter})" in denied, interpreter
    assert not set(allowed) & set(denied), set(allowed) & set(denied)
    assert read(os.path.join(rec, "stdin")).strip() == "devnull"
    assert read_bytes(os.path.join(rec, "prompt")) == generator_output(hooks, root)
    verdict = json.loads(read(os.path.join(state, f"{SAFE}.xfamily.verdict.json")))
    assert verdict["reviewer"] == "agy" and verdict["model"].startswith("Gemini ")


@case
def falls_through_to_next_usable():
    """Default order, codex not logged in: agy runs."""
    root, hooks, bindir, repo, rec = setup()
    proc, _ = run([CARD], root, hooks, bindir, repo, rec, env_extra={"STUB_CODEX_LOGIN": "1"})
    assert proc.returncode == 0, proc.stderr
    assert read(os.path.join(rec, "ran")).strip() == "agy"


@case
def none_usable_records_none():
    """No usable reviewer: exit 3 and a verdict saying cross_family none."""
    ctx = setup(codex=False, agy=False)
    proc, state = run([CARD], *ctx)
    assert proc.returncode == 3, (proc.returncode, proc.stderr)
    verdict = json.loads(read(os.path.join(state, f"{SAFE}.xfamily.verdict.json")))
    assert verdict["cross_family"] == "none"
    assert verdict["overall_verdict"] == "NONE"
    assert verdict["card_id"] == CARD


@case
def reviewer_cannot_be_chosen_by_argument():
    """No way to pick the reviewer per call: an extra argument is refused."""
    ctx = setup()
    proc, _ = run([CARD, "--reviewer", "agy"], *ctx)
    assert proc.returncode == 2, (proc.returncode, proc.stdout, proc.stderr)
    assert not os.path.exists(os.path.join(ctx[4], "ran"))


@case
def agy_refuses_a_claude_model():
    """agy pinned to a Claude model would be the maker's family: refused before running."""
    root, hooks, bindir, repo, rec = setup()
    proc, _ = run([CARD], root, hooks, bindir, repo, rec,
                  env_extra={"AC_REVIEWERS": "agy", "AC_AGY_MODEL": "Claude Opus 5.5 (High)"})
    assert proc.returncode == 2, (proc.returncode, proc.stderr)
    assert "Gemini" in proc.stderr, proc.stderr
    assert not os.path.exists(os.path.join(rec, "ran"))


@case
def list_reports_no_quota():
    """--list: agy logged in but with no Gemini quota left is not usable."""
    ctx = setup()
    proc, _ = run(["--list"], *ctx, env_extra={"STUB_AGY_QUOTA": "0"})
    assert proc.returncode == 0, (proc.returncode, proc.stderr)
    assert "agy: no quota" in proc.stdout, proc.stdout


@case
def schema_invalid_answer_fails():
    """Valid JSON that breaks the schema (an ac_results item with no fields): no PASS, exit 2."""
    ctx = setup()
    proc, state = run([CARD], *ctx, env_extra={"STUB_MODE": "nested_invalid"})
    assert proc.returncode == 2, (proc.returncode, proc.stderr)
    assert "schema" in proc.stderr, proc.stderr
    assert_no_pass(state)


GOOD_ANSWER = {
    "card_id": CARD, "overall_verdict": "PASS", "criteria_sha256": "0" * 64,
    "diff_sha256": "0" * 64, "ac_results": [{"criterion": "c", "verdict": "PASS", "evidence": "e"}],
    "anti_pattern_violations": [], "design_doc_gaps": [], "type_safety_issues": [], "weak_tests": [],
}


@case
def each_schema_break_fails():
    """Every kind of schema break (types, enums, list items, extra or missing fields): no PASS, exit 2."""
    breaks = {
        "item verdict": {"ac_results": [{"criterion": "c", "verdict": "MAYBE", "evidence": "e"}]},
        "item evidence type": {"ac_results": [{"criterion": "c", "verdict": "PASS", "evidence": 5}]},
        "ac_results type": {"ac_results": "all fine"},
        "overall verdict": {"overall_verdict": "MAYBE"},
        "card_id type": {"card_id": 5},
        "hash type": {"diff_sha256": None},
        "string list item": {"weak_tests": [1]},
        "string list type": {"design_doc_gaps": "none"},
        "extra field": {"note": "x"},
    }
    for label, change in breaks.items():
        answer = dict(GOOD_ANSWER, **change)
        root, hooks, bindir, repo, rec = setup()
        proc, state = run([CARD], root, hooks, bindir, repo, rec,
                          env_extra={"STUB_MODE": "custom", "STUB_ANSWER": json.dumps(answer)})
        assert proc.returncode == 2, (label, proc.returncode, proc.stderr)
        assert "schema" in proc.stderr, (label, proc.stderr)
        assert_no_pass(state)
    missing = {k: v for k, v in GOOD_ANSWER.items() if k != "weak_tests"}
    root, hooks, bindir, repo, rec = setup()
    proc, state = run([CARD], root, hooks, bindir, repo, rec,
                      env_extra={"STUB_MODE": "custom", "STUB_ANSWER": json.dumps(missing)})
    assert proc.returncode == 2 and "schema" in proc.stderr, ("missing field", proc.returncode, proc.stderr)


@case
def no_reviewer_process_outlives_the_run():
    """A process the reviewer leaves running is stopped when the CLI exits, before the checks."""
    root, hooks, bindir, repo, rec = setup()
    proc, state = run([CARD], root, hooks, bindir, repo, rec, env_extra={"STUB_MODE": "late_writer"})
    assert proc.returncode == 0, (proc.returncode, proc.stderr)
    time.sleep(4)
    assert not os.path.exists(os.path.join(repo, "late.txt")), "a reviewer process wrote after the run"


@case
def agy_in_a_worktree_can_read_the_shared_git_folder():
    """In a worktree, agy is granted read access to the shared git folder its git commands need."""
    root, hooks, bindir, repo, rec = setup()
    worktree = os.path.join(root, "wt")
    subprocess.run(["git", "-C", repo, "worktree", "add", "-q", worktree], check=True)
    proc, _ = run([CARD], root, hooks, bindir, worktree, rec, env_extra={"AC_REVIEWERS": "agy"})
    assert proc.returncode == 0, proc.stderr
    allowed = json.loads(read(os.path.join(rec, "settings.json")))["permissions"]["allow"]
    readable = {os.path.realpath(r[len("read_file("):-1]) for r in allowed if r.startswith("read_file(")}
    assert os.path.realpath(worktree) in readable, readable
    assert os.path.realpath(os.path.join(repo, ".git")) in readable, readable


@case
def one_review_of_a_card_at_a_time():
    """A second review of the same card while one is running: refused at once, exit 2, nothing recorded by it."""
    root, hooks, bindir, repo, rec = setup()
    first = {}
    thread = threading.Thread(target=lambda: first.update(result=run(
        [CARD], root, hooks, bindir, repo, rec, env_extra={"STUB_MODE": "sleep", "AC_REVIEW_TIMEOUT": "8"})))
    thread.start()
    deadline = time.monotonic() + 20
    while not os.path.exists(os.path.join(rec, "ran")) and time.monotonic() < deadline:
        time.sleep(0.1)
    assert os.path.exists(os.path.join(rec, "ran")), "the first review never started"
    started = time.monotonic()
    second, state = run([CARD], root, hooks, bindir, repo, rec)
    elapsed = time.monotonic() - started
    thread.join()
    assert second.returncode == 2, (second.returncode, second.stderr)
    assert "another review" in second.stderr, second.stderr
    assert elapsed < 5, elapsed
    assert first["result"][0].returncode == 2 and "time" in first["result"][0].stderr, first["result"][0].stderr
    assert not os.path.exists(os.path.join(state, f"{SAFE}.xfamily.verdicts.log"))


@case
def failed_log_append_withdraws_the_verdict():
    """The log line cannot be written: the verdict just published is withdrawn, exit 2."""
    root, hooks, bindir, repo, rec = setup()
    state = os.path.join(root, ".claude", "state", "ac-review")
    os.makedirs(os.path.join(state, f"{SAFE}.xfamily.verdicts.log", "blocker"))
    proc, _ = run([CARD], root, hooks, bindir, repo, rec)
    assert proc.returncode == 2, (proc.returncode, proc.stderr)
    assert "verdicts.log" in proc.stderr, proc.stderr
    assert not os.path.exists(os.path.join(state, f"{SAFE}.xfamily.verdict.json"))


@case
def agy_answer_that_is_not_utf8_fails():
    """agy's envelope holds bytes that are not UTF-8: no PASS, exit 2, the cause named."""
    root, hooks, bindir, repo, rec = setup()
    proc, state = run([CARD], root, hooks, bindir, repo, rec,
                      env_extra={"AC_REVIEWERS": "agy", "STUB_AGY_MODE": "badutf8"})
    assert proc.returncode == 2, (proc.returncode, proc.stderr)
    assert "UTF-8" in proc.stderr, proc.stderr
    assert_no_pass(state)


@case
def hanging_helper_commands_are_cut_off():
    """A hanging --version or login check is cut off at the time limit: the run still ends, exit 2."""
    cases = (({"STUB_MODE": "sleep", "STUB_CODEX_VERSION": "hang"}, "time"),
             ({"STUB_CODEX_VERSION": "hang"}, "version"))
    for extra, word in cases:
        root, hooks, bindir, repo, rec = setup()
        started = time.monotonic()
        proc, state = run([CARD], root, hooks, bindir, repo, rec, env_extra=dict(extra, AC_REVIEW_TIMEOUT="2"))
        elapsed = time.monotonic() - started
        assert proc.returncode == 2 and word in proc.stderr, (extra, proc.returncode, proc.stderr)
        assert elapsed < 20, (extra, elapsed)
        assert_no_pass(state)
    root, hooks, bindir, repo, rec = setup()
    started = time.monotonic()
    proc, _ = run(["--list"], root, hooks, bindir, repo, rec,
                  env_extra={"STUB_CODEX_LOGIN": "hang", "AC_REVIEW_TIMEOUT": "2"})
    assert time.monotonic() - started < 20, time.monotonic() - started
    assert proc.returncode == 0 and "codex: not responding" in proc.stdout, (proc.returncode, proc.stdout)


@case
def failing_version_command_records_nothing():
    """--version exits non-zero (printing a diagnostic on stdout): no version, no verdict, exit 2."""
    root, hooks, bindir, repo, rec = setup()
    proc, state = run([CARD], root, hooks, bindir, repo, rec, env_extra={"STUB_CODEX_VERSION": "fails"})
    assert proc.returncode == 2 and "version" in proc.stderr, (proc.returncode, proc.stderr)
    assert not os.path.exists(os.path.join(state, f"{SAFE}.xfamily.verdict.json"))


@case
def agy_workspace_never_inside_a_read_only_folder():
    """TMPDIR inside the repository would put agy's writable folder there: refused before agy runs."""
    root, hooks, bindir, repo, rec = setup()
    inside = os.path.join(repo, "tmp-inside")
    os.makedirs(inside)
    proc, state = run([CARD], root, hooks, bindir, repo, rec,
                      env_extra={"AC_REVIEWERS": "agy", "TMPDIR": inside})
    assert proc.returncode == 2 and "temporary folder" in proc.stderr, (proc.returncode, proc.stderr)
    assert not os.path.exists(os.path.join(rec, "ran"))
    assert_no_pass(state)


@case
def rewrite_of_modified_file_fails():
    """A file already modified before the review is changed again: no PASS, exit 2."""
    root, hooks, bindir, repo, rec = setup()
    with open(os.path.join(repo, "file.txt"), "a") as fh:
        fh.write("modified before the review\n")
    proc, state = run([CARD], root, hooks, bindir, repo, rec, env_extra={"STUB_MODE": "rewrite_modified"})
    assert proc.returncode == 2, (proc.returncode, proc.stderr)
    assert "changed the working tree" in proc.stderr, proc.stderr
    assert_no_pass(state)


@case
def rewrite_of_untracked_file_fails():
    """An untracked file present before the review is overwritten: no PASS, exit 2."""
    root, hooks, bindir, repo, rec = setup()
    with open(os.path.join(repo, "scratch-untracked.txt"), "w") as fh:
        fh.write("untracked before the review\n")
    proc, state = run([CARD], root, hooks, bindir, repo, rec, env_extra={"STUB_MODE": "rewrite_untracked"})
    assert proc.returncode == 2, (proc.returncode, proc.stderr)
    assert "changed the working tree" in proc.stderr, proc.stderr
    assert_no_pass(state)


@case
def same_reviewer_every_round():
    """Round 2 must use round 1's reviewer: with codex now unusable, agy is not substituted."""
    root, hooks, bindir, repo, rec = setup()
    proc, state = run([CARD], root, hooks, bindir, repo, rec)
    assert proc.returncode == 0, proc.stderr
    os.remove(os.path.join(rec, "ran"))
    proc, state = run([CARD], root, hooks, bindir, repo, rec, env_extra={"STUB_CODEX_LOGIN": "1"})
    assert proc.returncode == 2, (proc.returncode, proc.stderr)
    assert "codex" in proc.stderr and "earlier round" in proc.stderr, proc.stderr
    assert not os.path.exists(os.path.join(rec, "ran"))


@case
def earlier_fail_never_becomes_none():
    """The earlier reviewer is checked once: going unusable between two checks cannot record none over a FAIL."""
    root, hooks, bindir, repo, rec = setup()
    proc, state = run([CARD], root, hooks, bindir, repo, rec, env_extra={"STUB_MODE": "fail"})
    assert proc.returncode == 1, (proc.returncode, proc.stderr)
    proc, state = run([CARD], root, hooks, bindir, repo, rec,
                      env_extra={"STUB_MODE": "fail", "STUB_CODEX_LOGIN_AFTER": "1"})
    assert proc.returncode != 3, (proc.returncode, proc.stderr)
    verdict = json.loads(read(os.path.join(state, f"{SAFE}.xfamily.verdict.json")))
    assert verdict["overall_verdict"] == "FAIL", verdict
    assert verdict["cross_family"] == "codex", verdict
    assert read(os.path.join(rec, "login_count")).strip() == "1", read(os.path.join(rec, "login_count"))


@case
def timeout_stops_every_process_of_the_reviewer():
    """At the time limit no process of the reviewer survives, even one that ignores TERM."""
    root, hooks, bindir, repo, rec = setup()
    proc, state = run([CARD], root, hooks, bindir, repo, rec,
                      env_extra={"STUB_MODE": "sleep_child", "AC_REVIEW_TIMEOUT": "2"})
    assert proc.returncode == 2 and "time" in proc.stderr, (proc.returncode, proc.stderr)
    child = int(read(os.path.join(rec, "child")).strip())
    try:
        os.kill(child, 0)
        alive = True
        os.kill(child, 9)  # clean up after a failing run
    except ProcessLookupError:
        alive = False
    assert not alive, f"reviewer child {child} still running after the time limit"


@case
def unidentified_cli_records_nothing():
    """A verdict must name the CLI version and the model: without either, no verdict, exit 2."""
    for extra, word in (({"STUB_CODEX_VERSION": "empty"}, "version"), ({"STUB_CODEX_NOMODEL": "1"}, "model")):
        root, hooks, bindir, repo, rec = setup()
        proc, state = run([CARD], root, hooks, bindir, repo, rec, env_extra=extra)
        assert proc.returncode == 2, (extra, proc.returncode, proc.stderr)
        assert word in proc.stderr, (extra, proc.stderr)
        assert not os.path.exists(os.path.join(state, f"{SAFE}.xfamily.verdict.json")), extra
        assert not os.path.exists(os.path.join(state, f"{SAFE}.xfamily.verdicts.log")), extra


@case
def raw_output_is_never_overwritten():
    """Each round keeps its own raw output: an existing transcript with the same timestamp is not overwritten."""
    import datetime
    root, hooks, bindir, repo, rec = setup()
    state = os.path.join(root, ".claude", "state", "ac-review")
    os.makedirs(state, exist_ok=True)
    now = datetime.datetime.now()
    planted = []
    for offset in range(-2, 120):
        stamp = (now + datetime.timedelta(seconds=offset)).strftime("%Y%m%d%H%M%S")
        path = os.path.join(state, f"{SAFE}.xfamily.raw.{stamp}.log")
        with open(path, "w") as fh:
            fh.write("earlier round\n")
        planted.append(path)
    proc, _ = run([CARD], root, hooks, bindir, repo, rec)
    assert proc.returncode == 0, proc.stderr
    for path in planted:
        assert read(path) == "earlier round\n", path
    verdict = json.loads(read(os.path.join(state, f"{SAFE}.xfamily.verdict.json")))
    assert verdict["raw_output"] not in planted, verdict["raw_output"]
    assert "stub codex: session log" in read(verdict["raw_output"]), verdict["raw_output"]


@case
def same_reviewer_even_if_order_changes():
    """Round 1 by agy; round 2 with codex first in the order still runs agy."""
    root, hooks, bindir, repo, rec = setup()
    proc, state = run([CARD], root, hooks, bindir, repo, rec, env_extra={"AC_REVIEWERS": "agy,codex"})
    assert proc.returncode == 0, proc.stderr
    proc, state = run([CARD], root, hooks, bindir, repo, rec, env_extra={"AC_REVIEWERS": "codex,agy"})
    assert proc.returncode == 0, proc.stderr
    assert read(os.path.join(rec, "ran")).strip() == "agy"
    assert [f[2] for f in log_fields(state)] == ["agy", "agy"], log_fields(state)


@case
def codex_api_key_login_is_not_usable():
    """--list: a Codex login with an API key is not the subscription CLI, so it is not usable."""
    ctx = setup()
    proc, _ = run(["--list"], *ctx, env_extra={"STUB_CODEX_LOGIN_KIND": "apikey"})
    assert proc.returncode == 0, (proc.returncode, proc.stderr)
    assert "codex: not logged in with a subscription" in proc.stdout, proc.stdout


@case
def agy_empty_usage_is_no_quota():
    """--list: an agy usage report with no Gemini line is not proof of quota."""
    ctx = setup()
    proc, _ = run(["--list"], *ctx, env_extra={"STUB_AGY_USAGE": "empty"})
    assert proc.returncode == 0, (proc.returncode, proc.stderr)
    assert "agy: no quota" in proc.stdout, proc.stdout


@case
def agy_usage_without_a_percentage_is_no_quota():
    """--list: a Gemini line that shows no remaining percentage is not proof of quota."""
    ctx = setup()
    proc, _ = run(["--list"], *ctx, env_extra={"STUB_AGY_USAGE": "nopercent"})
    assert proc.returncode == 0, (proc.returncode, proc.stderr)
    assert "agy: no quota" in proc.stdout, proc.stdout


@case
def api_keys_never_reach_the_reviewer():
    """API-key variables in the caller's environment are removed for the reviewer (codex and agy)."""
    keys = {"OPENAI_API_KEY": "k1", "CODEX_API_KEY": "k2", "GEMINI_API_KEY": "k3",
            "GOOGLE_API_KEY": "k4", "ANTHROPIC_API_KEY": "k5"}
    for reviewers in ("codex", "agy"):
        root, hooks, bindir, repo, rec = setup()
        proc, _ = run([CARD], root, hooks, bindir, repo, rec, env_extra=dict(keys, AC_REVIEWERS=reviewers))
        assert proc.returncode == 0, (reviewers, proc.stderr)
        assert read(os.path.join(rec, "keys")) == "", (reviewers, read(os.path.join(rec, "keys")))


@case
def restored_agy_still_refuses_a_claude_model():
    """agy restored from an earlier round is held to the Gemini-only rule too."""
    root, hooks, bindir, repo, rec = setup()
    proc, _ = run([CARD], root, hooks, bindir, repo, rec, env_extra={"AC_REVIEWERS": "agy"})
    assert proc.returncode == 0, proc.stderr
    os.remove(os.path.join(rec, "ran"))
    proc, _ = run([CARD], root, hooks, bindir, repo, rec,
                  env_extra={"AC_REVIEWERS": "codex", "AC_AGY_MODEL": "Claude Opus 5.5 (High)"})
    assert proc.returncode == 2, (proc.returncode, proc.stderr)
    assert "Gemini" in proc.stderr, proc.stderr
    assert not os.path.exists(os.path.join(rec, "ran"))


@case
def failed_publication_records_nothing():
    """The verdict cannot be published (its path is a folder): exit 2, no log line."""
    root, hooks, bindir, repo, rec = setup()
    state = os.path.join(root, ".claude", "state", "ac-review")
    os.makedirs(os.path.join(state, f"{SAFE}.xfamily.verdict.json", "blocker"))
    proc, _ = run([CARD], root, hooks, bindir, repo, rec)
    assert proc.returncode == 2, (proc.returncode, proc.stderr)
    assert "verdict" in proc.stderr, proc.stderr
    assert not os.path.exists(os.path.join(state, f"{SAFE}.xfamily.verdicts.log"))


@case
def agy_bad_envelope_is_named():
    """agy answers with something that is not its JSON envelope: exit 2, the cause named."""
    root, hooks, bindir, repo, rec = setup()
    proc, state = run([CARD], root, hooks, bindir, repo, rec,
                      env_extra={"AC_REVIEWERS": "agy", "STUB_AGY_MODE": "badenvelope"})
    assert proc.returncode == 2, (proc.returncode, proc.stderr)
    assert "envelope" in proc.stderr, proc.stderr
    assert_no_pass(state)


@case
def reviewer_locked_after_an_errored_round():
    """A first round that ends in an error still fixes the reviewer for later rounds."""
    root, hooks, bindir, repo, rec = setup()
    proc, _ = run([CARD], root, hooks, bindir, repo, rec, env_extra={"STUB_MODE": "empty"})
    assert proc.returncode == 2, (proc.returncode, proc.stderr)
    os.remove(os.path.join(rec, "ran"))
    proc, _ = run([CARD], root, hooks, bindir, repo, rec, env_extra={"STUB_CODEX_LOGIN": "1"})
    assert proc.returncode == 2, (proc.returncode, proc.stderr)
    assert "codex" in proc.stderr and "earlier round" in proc.stderr, proc.stderr
    assert not os.path.exists(os.path.join(rec, "ran"))


@case
def invalid_timeout_is_refused():
    """AC_REVIEW_TIMEOUT that is not a whole number of seconds: exit 2 before any reviewer runs."""
    for value in ("ten", "0", "-5", "1.5", "\u00b2"):
        root, hooks, bindir, repo, rec = setup()
        proc, state = run([CARD], root, hooks, bindir, repo, rec, env_extra={"AC_REVIEW_TIMEOUT": value})
        assert proc.returncode == 2, (value, proc.returncode, proc.stderr)
        assert "AC_REVIEW_TIMEOUT" in proc.stderr, (value, proc.stderr)
        assert not os.path.exists(os.path.join(rec, "ran")), value
        assert not os.path.exists(os.path.join(state, f"{SAFE}.xfamily.reviewer")), value


def verdict_of(state):
    return json.loads(read(os.path.join(state, f"{SAFE}.xfamily.verdict.json")))


@case
def openai_maker_never_gets_codex():
    """Maker family openai, only codex usable: codex is not run and none is recorded."""
    root, hooks, bindir, repo, rec = setup(agy=False)
    proc, state = run([CARD], root, hooks, bindir, repo, rec, env_extra={"AC_MAKER_FAMILY": "openai"})
    assert proc.returncode == 3, (proc.returncode, proc.stderr)
    assert not os.path.exists(os.path.join(rec, "ran")), "codex ran for an openai maker"
    verdict = verdict_of(state)
    assert verdict["cross_family"] == "none", verdict
    assert verdict["maker_family"] == "openai", verdict
    assert verdict["skipped_same_family"] == ["codex"], verdict
    assert "codex" not in verdict["reviewers_checked"], verdict


@case
def openai_maker_gets_the_next_family():
    """Maker family openai, codex and agy usable: agy reviews, though codex is first in the order."""
    root, hooks, bindir, repo, rec = setup()
    proc, state = run([CARD], root, hooks, bindir, repo, rec, env_extra={"AC_MAKER_FAMILY": "openai"})
    assert proc.returncode == 0, proc.stderr
    assert read(os.path.join(rec, "ran")).strip() == "agy"
    verdict = verdict_of(state)
    assert verdict["reviewer"] == "agy" and verdict["reviewer_family"] == "google", verdict
    assert verdict["maker_family"] == "openai", verdict


@case
def google_maker_skips_agy():
    """Maker family google: codex reviews and agy is skipped; with only agy usable, none is recorded."""
    root, hooks, bindir, repo, rec = setup()
    proc, state = run([CARD], root, hooks, bindir, repo, rec,
                      env_extra={"AC_MAKER_FAMILY": "google", "AC_REVIEWERS": "agy,codex"})
    assert proc.returncode == 0, proc.stderr
    assert read(os.path.join(rec, "ran")).strip() == "codex"
    verdict = verdict_of(state)
    assert verdict["reviewer"] == "codex" and verdict["reviewer_family"] == "openai", verdict
    assert verdict["maker_family"] == "google", verdict
    assert verdict["skipped_same_family"] == ["agy"], verdict
    root, hooks, bindir, repo, rec = setup(codex=False)
    proc, state = run([CARD], root, hooks, bindir, repo, rec, env_extra={"AC_MAKER_FAMILY": "google"})
    assert proc.returncode == 3, (proc.returncode, proc.stderr)
    assert not os.path.exists(os.path.join(rec, "ran")), "agy ran for a google maker"
    assert verdict_of(state)["skipped_same_family"] == ["agy"]


@case
def unknown_maker_family_is_refused():
    """AC_MAKER_FAMILY outside the three names: exit 2 naming them, nothing runs."""
    root, hooks, bindir, repo, rec = setup()
    proc, state = run([CARD], root, hooks, bindir, repo, rec, env_extra={"AC_MAKER_FAMILY": "meta"})
    assert proc.returncode == 2, (proc.returncode, proc.stderr)
    for name in ("anthropic", "openai", "google"):
        assert name in proc.stderr, proc.stderr
    assert not os.path.exists(os.path.join(rec, "ran"))
    assert not os.path.exists(os.path.join(state, f"{SAFE}.xfamily.verdict.json"))


@case
def maker_family_that_cannot_be_told_is_refused():
    """No AC_MAKER_FAMILY and no known harness: exit 2 naming the setting, nothing runs."""
    root, hooks, bindir, repo, rec = setup()
    proc, state = run([CARD], root, hooks, bindir, repo, rec, env_extra={"AC_MAKER_FAMILY": None})
    assert proc.returncode == 2, (proc.returncode, proc.stderr)
    assert "AC_MAKER_FAMILY" in proc.stderr, proc.stderr
    assert not os.path.exists(os.path.join(rec, "ran"))
    assert not os.path.exists(os.path.join(state, f"{SAFE}.xfamily.verdict.json"))


@case
def claude_code_harness_means_anthropic():
    """No setting, but the session runs inside Claude Code: the family is anthropic, and the run says so."""
    root, hooks, bindir, repo, rec = setup()
    proc, state = run([CARD], root, hooks, bindir, repo, rec,
                      env_extra={"AC_MAKER_FAMILY": None, "CLAUDECODE": "1"})
    assert proc.returncode == 0, proc.stderr
    verdict = verdict_of(state)
    assert verdict["maker_family"] == "anthropic", verdict
    assert verdict["maker_family_source"] == "detected: Claude Code (CLAUDECODE=1)", verdict
    assert "Claude Code" in proc.stderr and "anthropic" in proc.stderr, proc.stderr


@case
def a_setting_that_agrees_with_the_harness_is_the_source():
    """AC_MAKER_FAMILY=anthropic inside Claude Code: accepted, and the record names the setting."""
    root, hooks, bindir, repo, rec = setup()
    proc, state = run([CARD], root, hooks, bindir, repo, rec,
                      env_extra={"AC_MAKER_FAMILY": "anthropic", "CLAUDECODE": "1"})
    assert proc.returncode == 0, proc.stderr
    verdict = verdict_of(state)
    assert verdict["maker_family"] == "anthropic" and verdict["reviewer"] == "codex", verdict
    assert verdict["maker_family_source"] == "setting AC_MAKER_FAMILY", verdict


@case
def a_setting_that_contradicts_the_harness_is_refused():
    """AC_MAKER_FAMILY=openai inside Claude Code: refused, so the Claude CLI cannot pass as another family."""
    root, hooks, bindir, repo, rec = setup(claude=True)
    proc, state = run([CARD], root, hooks, bindir, repo, rec,
                      env_extra={"AC_MAKER_FAMILY": "openai", "CLAUDECODE": "1"})
    assert proc.returncode == 2, (proc.returncode, proc.stderr)
    assert "CLAUDECODE" in proc.stderr and "anthropic" in proc.stderr, proc.stderr
    assert not os.path.exists(os.path.join(rec, "ran")), "a reviewer ran"
    assert not os.path.exists(os.path.join(state, f"{SAFE}.xfamily.verdict.json"))


@case
def same_family_never_replaces_an_earlier_verdict():
    """A codex FAIL, then a round under same-family: refused, and the FAIL stands."""
    root, hooks, bindir, repo, rec = setup()
    proc, state = run([CARD], root, hooks, bindir, repo, rec, env_extra={"STUB_MODE": "fail"})
    assert proc.returncode == 1, (proc.returncode, proc.stderr)
    proc, state = run([CARD], root, hooks, bindir, repo, rec, env_extra={"AC_REVIEW_POLICY": "same-family"})
    assert proc.returncode == 2, (proc.returncode, proc.stderr)
    assert "codex" in proc.stderr and "same-family" in proc.stderr, proc.stderr
    verdict = verdict_of(state)
    assert verdict["overall_verdict"] == "FAIL" and verdict["reviewer"] == "codex", verdict


@case
def an_order_with_no_other_family_is_refused():
    """AC_REVIEWERS names only reviewers of the maker's family: exit 2, nothing is recorded as "none"."""
    root, hooks, bindir, repo, rec = setup(claude=True)
    proc, state = run([CARD], root, hooks, bindir, repo, rec, env_extra={"AC_REVIEWERS": "claude"})
    assert proc.returncode == 2, (proc.returncode, proc.stderr)
    assert "AC_REVIEWERS" in proc.stderr, proc.stderr
    assert not os.path.exists(os.path.join(state, f"{SAFE}.xfamily.verdict.json"))


@case
def none_names_a_usable_reviewer_left_out_of_the_order():
    """codex in the order is logged out, agy is usable but left out: the record of none says so."""
    root, hooks, bindir, repo, rec = setup()
    proc, state = run([CARD], root, hooks, bindir, repo, rec,
                      env_extra={"AC_REVIEWERS": "codex", "STUB_CODEX_LOGIN": "1"})
    assert proc.returncode == 3, (proc.returncode, proc.stderr)
    assert not os.path.exists(os.path.join(rec, "ran"))
    verdict = verdict_of(state)
    assert verdict["usable_left_out"] == ["agy"], verdict
    assert verdict["reason"] == ("no reviewer of another family in AC_REVIEWERS is usable; "
                                 "usable and left out of AC_REVIEWERS: agy"), verdict
    assert verdict["reviewers_checked"] == {"codex": "not logged in"}, verdict


@case
def none_with_nothing_left_out_says_so():
    """No reviewer of another family installed at all: the record of none lists nothing left out."""
    ctx = setup(codex=False, agy=False)
    proc, state = run([CARD], *ctx)
    assert proc.returncode == 3, (proc.returncode, proc.stderr)
    verdict = verdict_of(state)
    assert verdict["usable_left_out"] == [], verdict
    assert verdict["reason"] == "no reviewer of another family is usable", verdict


@case
def claude_reviews_for_an_openai_maker():
    """The Claude CLI as reviewer: read-only options, the canonical prompt, the verdict from its structured answer."""
    root, hooks, bindir, repo, rec = setup(codex=False, agy=False, claude=True)
    keys = {name: "sk-seeded" for name in ("OPENAI_API_KEY", "CODEX_API_KEY", "GEMINI_API_KEY",
                                           "GOOGLE_API_KEY", "ANTHROPIC_API_KEY")}
    proc, state = run([CARD], root, hooks, bindir, repo, rec,
                      env_extra=dict(keys, AC_MAKER_FAMILY="openai"))
    assert proc.returncode == 0, proc.stderr
    verdict = verdict_of(state)
    assert verdict["overall_verdict"] == "PASS", verdict
    assert verdict["reviewer"] == "claude" and verdict["reviewer_family"] == "anthropic", verdict
    assert verdict["hash_check"] == "runner", verdict
    assert verdict["model"] == "claude-stub-model", verdict
    assert verdict["cli_version"] == "9.9.9 (Claude Code)", verdict
    assert read_bytes(os.path.join(rec, "prompt")) == generator_output(hooks, root)
    args = read(os.path.join(rec, "args")).splitlines()
    # --safe-mode: no CLAUDE.md of the repository or of the user reaches the reviewer.
    for flag in ("-p", "--restricted", "--safe-mode", "--no-session-persistence",
                 "--strict-mcp-config"):
        assert flag in args, (flag, args)
    assert args[args.index("--tools") + 1] == "Read,Grep,Glob", args
    assert args[args.index("--permission-prompts") + 1] == "none", args
    assert args[args.index("--output-format") + 1] == "json", args
    # The real CLI refuses a schema that names its dialect, so "$schema" is left out.
    wanted = json.loads(read(SCHEMA))
    assert wanted.pop("$schema"), "the schema file no longer names its dialect"
    assert json.loads(args[args.index("--json-schema") + 1]) == wanted, args
    assert os.path.realpath(args[args.index("--add-dir") + 1]) == os.path.realpath(state), args
    assert args[args.index("--model") + 1] == "opus", args
    assert read(os.path.join(rec, "stdin")).strip() == "devnull"
    assert read(os.path.join(rec, "keys")).strip() == ""


@case
def claude_is_never_the_reviewer_of_a_claude_maker():
    """Maker family anthropic, only the Claude CLI usable: it is not run and none is recorded."""
    root, hooks, bindir, repo, rec = setup(codex=False, agy=False, claude=True)
    proc, state = run([CARD], root, hooks, bindir, repo, rec)
    assert proc.returncode == 3, (proc.returncode, proc.stderr)
    assert not os.path.exists(os.path.join(rec, "ran")), "claude ran for an anthropic maker"
    assert verdict_of(state)["skipped_same_family"] == ["claude"]


@case
def claude_api_key_login_is_not_usable():
    """The Claude CLI logged in with an API key is a paid API, not a subscription: not usable."""
    ctx = setup(codex=False, agy=False, claude=True)
    proc, _ = run(["--list"], *ctx, env_extra={"STUB_CLAUDE_AUTH": "apikey"})
    assert proc.returncode == 0, proc.stderr
    assert "claude: not logged in with a subscription (anthropic)" in proc.stdout.splitlines(), proc.stdout
    # The exact line: "not logged in" is also the start of the status above.
    proc, _ = run(["--list"], *ctx, env_extra={"STUB_CLAUDE_AUTH": "out"})
    assert "claude: not logged in (anthropic)" in proc.stdout.splitlines(), proc.stdout
    proc, _ = run(["--list"], *ctx, env_extra={"STUB_CLAUDE_AUTH": "garbage"})
    assert "claude: not logged in (anthropic)" in proc.stdout.splitlines(), proc.stdout
    # Logged out with a zero exit status: the "loggedIn" field alone decides.
    proc, _ = run(["--list"], *ctx, env_extra={"STUB_CLAUDE_AUTH": "out_quietly"})
    assert "claude: not logged in (anthropic)" in proc.stdout.splitlines(), proc.stdout
    # A status command that fails is no proof of a login, whatever it printed.
    proc, _ = run(["--list"], *ctx, env_extra={"STUB_CLAUDE_AUTH": "failed"})
    assert "claude: not logged in (anthropic)" in proc.stdout.splitlines(), proc.stdout
    proc, _ = run(["--list"], *ctx)
    assert "claude: usable (anthropic)" in proc.stdout.splitlines(), proc.stdout


@case
def each_bad_claude_answer_records_nothing():
    """An error result (also one that carries an answer, also one whose only fault is the error flag), a
    result that is not a success, no structured answer, output that is not JSON, a list cut off in
    the middle, a list whose last event is not a result or not an object (though an earlier event
    carries a valid answer), no model named, or a model named that is not a Claude model: exit 2,
    no verdict, and the message names the fault."""
    expected = {
        "error": "is not a success", "error_with_answer": "is not a success",
        "error_flag_only": "is not a success", "odd_subtype": "is not a success",
        "nostructured": "carries no structured answer", "notjson": "has no result event",
        "badjson": "has no result event", "lastnotresult": "has no result event",
        "emptylist": "has no result event", "modelnotobject": "names no model",
        "lastnotobject": "has no result event",
        "nomodel": "names no model",
        "othermodel": "names a model that is not a Claude model: gpt-stub-model",
    }
    for mode, message in expected.items():
        root, hooks, bindir, repo, rec = setup(codex=False, agy=False, claude=True)
        proc, state = run([CARD], root, hooks, bindir, repo, rec,
                          env_extra={"AC_MAKER_FAMILY": "openai", "STUB_CLAUDE_MODE": mode})
        assert proc.returncode == 2, (mode, proc.returncode, proc.stderr)
        assert message in proc.stderr, (mode, proc.stderr)
        assert not os.path.exists(os.path.join(state, f"{SAFE}.xfamily.verdict.json")), mode


@case
def claude_model_setting_must_be_a_claude_model():
    """AC_CLAUDE_MODEL that is no Claude alias and no claude- name: refused before the CLI runs."""
    for model in ("gpt-6.3-astra", "Gemini Neon (Medium)", "claude", "opus --bare", ""):
        root, hooks, bindir, repo, rec = setup(codex=False, agy=False, claude=True)
        proc, state = run([CARD], root, hooks, bindir, repo, rec,
                          env_extra={"AC_MAKER_FAMILY": "openai", "AC_CLAUDE_MODEL": model})
        assert proc.returncode == 2, (model, proc.returncode, proc.stderr)
        assert "AC_CLAUDE_MODEL must be a Claude model" in proc.stderr, (model, proc.stderr)
        assert not os.path.exists(os.path.join(rec, "ran")), model
        assert not os.path.exists(os.path.join(state, f"{SAFE}.xfamily.verdict.json")), model
    for model in ("sonnet", "claude-opus-5-6"):
        root, hooks, bindir, repo, rec = setup(codex=False, agy=False, claude=True)
        proc, state = run([CARD], root, hooks, bindir, repo, rec,
                          env_extra={"AC_MAKER_FAMILY": "openai", "AC_CLAUDE_MODEL": model})
        assert proc.returncode == 0, (model, proc.returncode, proc.stderr)
        args = read(os.path.join(rec, "args")).splitlines()
        assert args[args.index("--model") + 1] == model, (model, args)


@case
def unknown_policy_is_refused():
    """AC_REVIEW_POLICY outside the three names: exit 2 naming them, nothing runs."""
    root, hooks, bindir, repo, rec = setup()
    proc, state = run([CARD], root, hooks, bindir, repo, rec, env_extra={"AC_REVIEW_POLICY": "strict"})
    assert proc.returncode == 2, (proc.returncode, proc.stderr)
    for name in ("prefer-other", "require-other", "same-family"):
        assert name in proc.stderr, proc.stderr
    assert not os.path.exists(os.path.join(rec, "ran"))


@case
def policy_default_is_prefer_other_and_is_recorded():
    """No AC_REVIEW_POLICY: prefer-other, named in the verdict and in the log line."""
    ctx = setup()
    proc, state = run([CARD], *ctx)
    assert proc.returncode == 0, proc.stderr
    verdict = verdict_of(state)
    assert verdict["policy"] == "prefer-other", verdict
    assert verdict["reviewer_family"] == "openai" and verdict["maker_family"] == "anthropic", verdict
    assert log_fields(state)[0][6:] == ["openai", "anthropic", "prefer-other"], log_fields(state)


@case
def policy_same_family_starts_no_reviewer():
    """AC_REVIEW_POLICY=same-family: no reviewer runs, and the record says the policy chose that."""
    root, hooks, bindir, repo, rec = setup()
    proc, state = run([CARD], root, hooks, bindir, repo, rec, env_extra={"AC_REVIEW_POLICY": "same-family"})
    assert proc.returncode == 3, (proc.returncode, proc.stderr)
    assert not os.path.exists(os.path.join(rec, "ran"))
    verdict = verdict_of(state)
    assert verdict["overall_verdict"] == "NONE" and verdict["cross_family"] == "none", verdict
    assert verdict["policy"] == "same-family", verdict
    assert verdict["reason"] == "the policy is same-family: no reviewer of another family is run", verdict
    assert verdict["reviewers_checked"] == {}, verdict


@case
def policy_require_other_with_none_usable_writes_no_pass():
    """AC_REVIEW_POLICY=require-other and no reviewer usable: non-zero exit, the record is not a PASS."""
    ctx = setup(codex=False, agy=False)
    proc, state = run([CARD], *ctx, env_extra={"AC_REVIEW_POLICY": "require-other"})
    assert proc.returncode == 3, (proc.returncode, proc.stderr)
    verdict = verdict_of(state)
    assert verdict["overall_verdict"] == "NONE" and verdict["policy"] == "require-other", verdict
    assert verdict["reason"] == "no reviewer of another family is usable", verdict
    assert "require-other" in proc.stderr, proc.stderr


@case
def locked_reviewer_of_the_makers_family_is_refused():
    """A card first reviewed by codex, then run with maker family openai: refused, no other reviewer."""
    root, hooks, bindir, repo, rec = setup()
    proc, state = run([CARD], root, hooks, bindir, repo, rec)
    assert proc.returncode == 0, proc.stderr
    os.remove(os.path.join(rec, "ran"))
    proc, state = run([CARD], root, hooks, bindir, repo, rec, env_extra={"AC_MAKER_FAMILY": "openai"})
    assert proc.returncode == 2, (proc.returncode, proc.stderr)
    assert "maker's family" in proc.stderr and "codex" in proc.stderr, proc.stderr
    assert not os.path.exists(os.path.join(rec, "ran")), "a reviewer ran in the refused round"
    assert verdict_of(state)["reviewer"] == "codex", "the first round's verdict was replaced"


@case
def artifacts_altered_during_the_review_record_nothing():
    """The diff artifact changes while the reviewer runs: the runner re-hashes afterwards and refuses."""
    root, hooks, bindir, repo, rec = setup()
    proc, state = run([CARD], root, hooks, bindir, repo, rec, env_extra={"STUB_MODE": "alter_artifact"})
    assert proc.returncode == 2, (proc.returncode, proc.stderr)
    assert "changed during the review" in proc.stderr, proc.stderr
    assert not os.path.exists(os.path.join(state, f"{SAFE}.xfamily.verdict.json"))


@case
def criteria_altered_during_the_review_record_nothing():
    """The criteria artifact changes while the reviewer runs: refused, as for the diff."""
    root, hooks, bindir, repo, rec = setup()
    proc, state = run([CARD], root, hooks, bindir, repo, rec, env_extra={"STUB_MODE": "alter_criteria"})
    assert proc.returncode == 2, (proc.returncode, proc.stderr)
    assert "changed during the review" in proc.stderr, proc.stderr
    assert not os.path.exists(os.path.join(state, f"{SAFE}.xfamily.verdict.json"))


@case
def a_reviewer_that_runs_commands_checks_the_hashes_too():
    """codex can run the checksum itself: the verdict says the reviewer and the runner both checked."""
    ctx = setup()
    proc, state = run([CARD], *ctx)
    assert proc.returncode == 0, proc.stderr
    assert verdict_of(state)["hash_check"] == "reviewer and runner", verdict_of(state)


@case
def the_record_of_none_is_complete_and_logged():
    """No reviewer ran: the record names reviewer "none" and its family "none", and the log has its line."""
    ctx = setup(codex=False, agy=False)
    proc, state = run([CARD], *ctx)
    assert proc.returncode == 3, (proc.returncode, proc.stderr)
    verdict = verdict_of(state)
    assert verdict["reviewer"] == "none" and verdict["reviewer_family"] == "none", verdict
    assert log_fields(state) == [["NONE", verdict["diff_sha256"], "none", verdict["criteria_sha256"],
                                  "", "", "none", "anthropic", "prefer-other"]], log_fields(state)


@case
def a_round_of_none_locks_no_reviewer():
    """A round that recorded none, then codex becomes usable: codex reviews, and the log holds both lines."""
    root, hooks, bindir, repo, rec = setup(agy=False)
    proc, state = run([CARD], root, hooks, bindir, repo, rec, env_extra={"STUB_CODEX_LOGIN": "1"})
    assert proc.returncode == 3, (proc.returncode, proc.stderr)
    proc, state = run([CARD], root, hooks, bindir, repo, rec)
    assert proc.returncode == 0, proc.stderr
    assert verdict_of(state)["reviewer"] == "codex"
    assert [line[0] for line in log_fields(state)] == ["NONE", "PASS"], log_fields(state)
    assert [line[2] for line in log_fields(state)] == ["none", "codex"], log_fields(state)


@case
def a_claude_login_check_that_hangs_is_cut_off():
    """`claude auth status` hangs: the check is stopped at the helper limit and reported."""
    ctx = setup(codex=False, agy=False, claude=True)
    started = time.time()
    proc, _ = run(["--list"], *ctx, env_extra={"STUB_CLAUDE_AUTH": "hang", "AC_REVIEW_TIMEOUT": "2"})
    assert proc.returncode == 0, proc.stderr
    assert "claude: not responding (anthropic)" in proc.stdout.splitlines(), proc.stdout
    assert time.time() - started < 20, time.time() - started


@case
def the_reviewers_are_one_table():
    """One table binds each reviewer's family, its usability check, how it is run and whether it runs commands."""
    code = ("import importlib.util, json, sys\n"
            "spec = importlib.util.spec_from_file_location('runner', sys.argv[1])\n"
            "module = importlib.util.module_from_spec(spec); spec.loader.exec_module(module)\n"
            "table = module.REVIEWERS\n"
            "print(json.dumps({name: [r.family, callable(r.usable), callable(getattr(module.Run, r.command)), "
            "r.runs_commands] for name, r in table.items()}))\n"
            "print(json.dumps([n for n in ('REVIEWER_FAMILY', 'STATUS_CHECKS') if hasattr(module, n)]))\n")
    proc = subprocess.run([sys.executable, "-c", code, SCRIPT], capture_output=True, text=True)
    assert proc.returncode == 0, proc.stderr
    table, leftovers = [json.loads(line) for line in proc.stdout.splitlines()]
    assert table == {"codex": ["openai", True, True, True], "agy": ["google", True, True, True],
                     "claude": ["anthropic", True, True, False]}, table
    assert leftovers == [], f"a second table of reviewers remains: {leftovers}"


@case
def list_names_each_family():
    """--list: every reviewer of the table with its family."""
    ctx = setup(claude=True)
    proc, _ = run(["--list"], *ctx)
    assert proc.returncode == 0, proc.stderr
    assert "codex: usable (openai)" in proc.stdout, proc.stdout
    assert "agy: usable (google)" in proc.stdout, proc.stdout
    assert "claude: usable (anthropic)" in proc.stdout, proc.stdout


def main(names):
    """Run every case, or only the cases named on the command line."""
    known = {fn.__name__ for fn in CASES}
    unknown = [name for name in names if name not in known]
    if unknown:
        print(f"unknown case(s): {', '.join(unknown)}")
        return 2
    selected = [fn for fn in CASES if not names or fn.__name__ in names]
    passed = 0
    for fn in selected:
        try:
            fn()
            print(f"ok   {fn.__name__} — {fn.__doc__.splitlines()[0]}")
            passed += 1
        except Exception as exc:  # report every failing case, not only the first
            print(f"FAIL {fn.__name__} — {fn.__doc__.splitlines()[0]}\n     {exc!r}"[:2000])
    print(f"\n{passed}/{len(selected)} cases pass")
    return 0 if passed == len(selected) else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
