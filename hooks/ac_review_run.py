#!/usr/bin/env python3
"""ac_review_run.py — run the cross-family AC reviewer read-only and write its verdict.

Design: docs/cross-family-ac-review-design.md, "Revision of 2026-12-27". One independent
reviewer decides a card. This script runs a reviewer from another model family than the
maker's. The script, not the maker and not the reviewer, writes the verdict: it generates
the canonical prompt itself, runs the reviewer CLI read-only with the verdict schema
enforced, and records what the CLI returned.

  ac_review_run.py --list       print whether each known reviewer is usable
  ac_review_run.py <card-id>    review the card with the first usable reviewer

The reviewer is chosen by configuration only, never per call (no reviewer shopping):
  AC_MAKER_FAMILY     the model family of the maker: anthropic, openai or google. With
                      the setting absent, a session inside Claude Code (CLAUDECODE=1) is
                      anthropic; any other session is refused until the setting is given.
                      A setting that names another family inside Claude Code is refused.
                      A reviewer of the maker's own family is never run here.
  AC_REVIEW_POLICY    prefer-other (default), require-other or same-family. Under
                      same-family this script runs no reviewer and records that. The gate
                      reads the policy to decide which review counts.
  AC_REVIEWERS        order, comma-separated; default "codex,agy,claude"
                      (codex: openai; agy: google; claude: anthropic)
  AC_AGY_MODEL        the Gemini model agy runs; default "Gemini Neon (Medium)".
                      agy also offers Claude models: anything not starting with
                      "Gemini " is refused.
  AC_CLAUDE_MODEL     the model the Claude CLI runs: opus, sonnet, haiku or a claude- name;
                      default "opus"
  AC_REVIEW_TIMEOUT   seconds the reviewer may take; default 1800

Writes <card>.xfamily.verdict.json, appends one tab-separated line (verdict, diff
hash, reviewer, criteria hash, CLI version, model) to <card>.xfamily.verdicts.log,
and keeps the CLI's raw output as <card>.xfamily.raw.<timestamp>.log, all in
~/.claude/state/ac-review, where ac-review-prompt.sh writes the artifacts.

Every round of a card uses the reviewer of its first round: if that reviewer is not
usable now, the script refuses rather than switch to another.

Exit status: 0 PASS · 1 FAIL · 2 error (nothing written as PASS) · 3 no usable
reviewer (a verdict with cross_family "none" is written).

Subscription CLIs only. No API-key model is a reviewer. The reviewer is never run
through PAL clink: clink caps a response at 20,000 characters and its answer would
reach the gate only through the maker.

Python standard library only; runs under the macOS system Python (3.9).
"""
import contextlib
import datetime
import fcntl
import hashlib
import json
import os
import re
import shutil
import signal
import subprocess
import sys
import tempfile
from typing import Callable, Dict, Iterator, List, NamedTuple, NoReturn, Optional, Tuple

NAME = "ac_review_run.py"
HOOK_DIR = os.path.dirname(os.path.abspath(__file__))
GENERATOR = os.path.join(HOOK_DIR, "ac-review-prompt.sh")
SCHEMA = os.path.join(HOOK_DIR, "ac-review-verdict.schema.json")
# The same folder ac-review-prompt.sh writes its artifacts to.
STATE_DIR = os.path.join(os.path.expanduser("~"), ".claude", "state", "ac-review")
FAMILIES = ("anthropic", "openai", "google")
POLICIES = ("prefer-other", "require-other", "same-family")
# The only tools the Claude CLI gets as a reviewer: it can read, and nothing else. With
# --restricted and this list the CLI has no tool that runs a command or writes a file
# (probed 2026-12-27 on Claude Code 2.1.358: told to create one file and change another,
# it had Glob, Grep, Read and StructuredOutput only, and both files were as before).
CLAUDE_TOOLS = "Read,Grep,Glob"
# AC_CLAUDE_MODEL: an alias of the Claude CLI or a full Claude model name.
CLAUDE_MODEL_NAME = re.compile(r"opus|sonnet|haiku|claude-[a-z0-9.-]+")
# API-key variables never reach a reviewer: the reviewers run on the subscription.
API_KEY_VARIABLES = ("OPENAI_API_KEY", "CODEX_API_KEY", "GEMINI_API_KEY", "GOOGLE_API_KEY",
                     "ANTHROPIC_API_KEY")

# The commands agy may run during a review: read-only inspection only. agy runs in
# auto mode, from a fresh empty temporary folder, with the repository and the review files
# granted only as read_file paths, which its sandbox mounts read-only (probed 2026-12-21:
# touch, redirects, git config and git add in the repository all failed, and every file
# was byte-identical afterwards). A command outside these lists runs inside that sandbox
# (no network). In plan mode headless agy ended the whole run at such a command, which is
# why auto mode is used (Aaron, 2026-12-17). The lists are a second line of defence: the
# agy documentation says auto mode may run a command it judges safe outside the sandbox,
# and none did in the probes. agy matches a rule by token prefix, so nothing here may be a
# prefix of a command that can write: sed and awk (-i, redirects), find (-delete, -exec),
# sort (-o), uniq (an output argument), tee, cp, mv, rm, interpreters and shells are
# deliberately absent, and so are commands that write or run another program through a
# flag: file (-C), rg (--pre), git grep (-O), git branch (-D). git diff, git log and
# git show accept --output=<file>; inside the sandbox that write is refused.
AGY_ALLOWED_COMMANDS = (
    "shasum", "sha256sum", "cat", "head", "tail", "wc", "ls", "stat", "diff", "cmp", "grep",
    "jq", "nl", "true", "test", "readlink", "realpath", "basename", "dirname", "shellcheck",
    "git diff", "git show", "git log", "git status", "git ls-files", "git rev-parse",
    "git cat-file", "git blame",
)
# Commands a reviewer tends to reach for that must not run. A command matching a deny
# rule is refused with an error the reviewer sees and the run continues (the second
# live review on 2026-12-17 reached for a `node -e` one-liner).
AGY_DENIED_COMMANDS = (
    "node", "npm", "npx", "python", "python3", "perl", "ruby", "bash", "sh", "zsh", "env",
    "xargs", "awk", "sed", "find", "sort", "uniq", "tee", "cp", "mv", "rm", "touch", "mkdir",
    "chmod", "ln", "dd", "curl", "wget", "make", "go", "cargo",
    "git branch", "git checkout", "git switch", "git reset", "git commit", "git add",
    "git stash", "git restore", "git clean", "git grep", "rg", "file",
)

# The verdict fields the reviewer must return, exactly (ac-review-verdict.schema.json).
ANSWER_FIELDS = ("ac_results", "anti_pattern_violations", "card_id", "criteria_sha256",
                 "design_doc_gaps", "diff_sha256", "overall_verdict", "type_safety_issues",
                 "weak_tests")
STRING_FIELDS = ("card_id", "criteria_sha256", "diff_sha256")
STRING_LIST_FIELDS = ("anti_pattern_violations", "design_doc_gaps", "type_safety_issues",
                      "weak_tests")
AC_RESULT_FIELDS = ("criterion", "evidence", "verdict")
VERDICTS = ("PASS", "FAIL")

# Every git command the script runs: no fsmonitor command and no hooks, whatever the
# repository's configuration says.
GIT = ("git", "-c", "core.fsmonitor=false", "-c", "core.hooksPath=/dev/null")


class ReviewError(Exception):
    """A condition that ends the run with exit status 2 and records no verdict."""


class Config(NamedTuple):
    """The configuration a run reads from the environment."""
    order: List[str]
    timeout: int
    agy_model: str
    maker_family: str
    maker_source: str
    policy: str
    claude_model: str


class Outcome(NamedTuple):
    """What a reviewer CLI run produced."""
    code: Optional[int]  # None: the reviewer ran past the time limit
    version: str
    model: str
    problem: Optional[str]  # why there is no answer, when the output shows it


def die(message: str) -> NoReturn:
    """Raise the error that ends the run with exit 2, naming the cause."""
    raise ReviewError(message)


def sha256_file(path: str) -> str:
    """The hex sha256 of a file's content."""
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        for block in iter(lambda: handle.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def helper_timeout() -> int:
    """Seconds a helper command (login, usage, --version, rev-parse) may take.

    The review's own limit, capped at 60: a helper that hangs must not hold the run.
    """
    text = os.environ.get("AC_REVIEW_TIMEOUT", "1800")
    return min(60, int(text)) if re.fullmatch(r"[0-9]+", text) and int(text) > 0 else 60


def output_of(command: List[str], merge_stderr: bool) -> Tuple[Optional[int], str]:
    """Run a helper command with stdin closed; return its exit status and its output.

    With merge_stderr the output holds stdout and stderr together; otherwise stderr is
    discarded. A command still running at helper_timeout() is stopped with its whole
    process group, and the status is None.
    """
    with subprocess.Popen(command, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                          stderr=subprocess.STDOUT if merge_stderr else subprocess.DEVNULL,
                          start_new_session=True) as proc:
        try:
            out, _ = proc.communicate(timeout=helper_timeout())
        except subprocess.TimeoutExpired:
            kill_group(proc.pid)
            proc.communicate()
            return None, ""
        kill_group(proc.pid)
        return proc.returncode, out.decode("utf-8", "replace")


def codex_status() -> str:
    """Usable only when Codex is logged in with ChatGPT; an API-key login is a paid API."""
    code, report = output_of(["codex", "login", "status"], merge_stderr=True)
    if code is None:
        return "not responding"
    if code != 0:
        return "not logged in"
    if "Logged in using ChatGPT" in report:
        return "usable"
    return "not logged in with a subscription"


def agy_status() -> str:
    """Usable only when agy reports Gemini quota left.

    Each Gemini line of `agy usage` names a limit and its remaining percentage
    ("Gemini Models<TAB>Weekly Limit Remaining<TAB>99%<TAB><reset time>"). Usable means at
    least one Gemini line, every Gemini line showing a percentage, and none at 0%; a line
    with no percentage is no proof of quota.
    """
    code, report = output_of(["agy", "usage"], merge_stderr=False)
    if code is None:
        return "not responding"
    if code != 0:
        return "not logged in"
    gemini = [line for line in report.splitlines() if line.startswith("Gemini")]
    remaining = [re.search(r"\t(\d+)%(?:\t|$)", line) for line in gemini]
    if not gemini or not all(remaining) or any(m.group(1) == "0" for m in remaining if m):
        return "no quota"
    return "usable"


def claude_status() -> str:
    """Usable only when the Claude CLI is logged in with a claude.ai subscription.

    `claude auth status` prints one JSON object with "loggedIn" and "authMethod" (read
    2026-12-27 on Claude Code 2.1.358). Any other login method is a paid API; output that
    is not that object is no proof of a login, and neither is a status command that fails.
    """
    code, report = output_of(["claude", "auth", "status"], merge_stderr=False)
    if code is None:
        return "not responding"
    if code != 0:
        return "not logged in"
    try:
        status = json.loads(report)
    except ValueError:
        return "not logged in"
    if not isinstance(status, dict) or status.get("loggedIn") is not True:
        return "not logged in"
    if status.get("authMethod") != "claude.ai":
        return "not logged in with a subscription"
    return "usable"


class Reviewer(NamedTuple):
    """Everything the script knows about one reviewer CLI, in one place."""
    family: str                  # the model family it reviews as
    usable: Callable[[], str]    # "usable", or why it is not
    command: str                 # the method of Run that runs it read-only
    runs_commands: bool          # whether it can run the checksum command itself


# The reviewers, in the default order. A new reviewer is one entry here and one method.
REVIEWERS: Dict[str, Reviewer] = {
    "codex": Reviewer("openai", codex_status, "run_codex", True),
    "agy": Reviewer("google", agy_status, "run_agy", True),
    "claude": Reviewer("anthropic", claude_status, "run_claude", False),
}
KNOWN_REVIEWERS = tuple(REVIEWERS)


def status_of(name: str) -> str:
    """usable | not installed | not logged in | not logged in with a subscription | no quota
    | not responding (the check itself ran past the helper time limit)."""
    if name not in KNOWN_REVIEWERS:
        raise ValueError(f"unknown reviewer: {name}")
    if shutil.which(name) is None:
        return "not installed"
    return REVIEWERS[name].usable()


def reviewer_environment() -> Dict[str, str]:
    """The caller's environment without any API-key variable."""
    return {key: value for key, value in os.environ.items() if key not in API_KEY_VARIABLES}


def git_bytes(root: str, *args: str) -> bytes:
    """A git command's stdout as bytes; a failing git command is an error."""
    proc = subprocess.run([*GIT, "-C", root, *args], stdin=subprocess.DEVNULL,
                          stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=False)
    if proc.returncode != 0:
        die(f"git {' '.join(args)} failed: {proc.stderr.decode('utf-8', 'replace').strip()}")
    return proc.stdout


def tree_snapshot(root: str) -> bytes:
    """What the reviewer must leave as it was.

    git status, the content of every tracked change, and the content of every untracked
    file. git status alone misses a second edit to a file that was already modified or
    untracked.
    """
    parts = [git_bytes(root, "status", "--porcelain", "--untracked-files=all"),
             hashlib.sha256(git_bytes(root, "diff", "--no-ext-diff", "--no-textconv", "HEAD",
                                      "--binary")).hexdigest().encode()]
    untracked = git_bytes(root, "ls-files", "--others", "--exclude-standard", "-z")
    for name in untracked.split(b"\0"):
        if name:
            path = os.fsdecode(os.path.join(os.fsencode(root), name))
            parts.append(sha256_file(path).encode() + b" " + name)
    return b"\n".join(parts)


def git_dirs(root: str) -> List[str]:
    """The repository's git folder and, for a worktree, the shared one (absolute paths)."""
    lines = git_bytes(root, "rev-parse", "--git-dir", "--git-common-dir").decode().splitlines()
    found: List[str] = []
    for line in lines:
        path = os.path.realpath(os.path.join(root, line))
        if path not in found:
            found.append(path)
    return found


def readable_paths(root: str) -> List[str]:
    """The folders agy may read, all mounted read-only by its sandbox.

    The repository, the state folder and the repository's git folders (probed 2026-12-21:
    touch, redirects, git config and git add in the repository all failed).
    """
    readable: List[str] = []
    for path in [root, STATE_DIR, *git_dirs(root)]:
        real = os.path.realpath(path)
        if real not in readable:
            readable.append(real)
    return readable


def kill_group(pgid: int) -> None:
    """KILL every process left in a process group; an empty group is not an error."""
    try:
        os.killpg(pgid, signal.SIGKILL)
    except (ProcessLookupError, PermissionError):
        pass


def stop_group(proc: "subprocess.Popen[bytes]") -> None:
    """Stop the reviewer's whole process group.

    TERM first, a grace period of up to five seconds for the CLI to exit, then KILL to
    the group whatever the CLI did, so no child that ignores TERM outlives the run.
    """
    try:
        os.killpg(proc.pid, signal.SIGTERM)
    except ProcessLookupError:
        return
    try:
        proc.wait(timeout=5)
    except subprocess.TimeoutExpired:
        pass
    kill_group(proc.pid)
    proc.wait()


def run_reviewer(command: List[str], cwd: str, raw_path: str, timeout: int) -> Optional[int]:
    """Run the reviewer CLI with stdin closed and its output in raw_path.

    Returns the exit status, or None when it ran past the time limit. The CLI runs in its
    own process group, and on time-out the whole group is stopped, as timeout(1) does.
    """
    with open(raw_path, "wb") as raw, \
            subprocess.Popen(command, cwd=cwd, stdin=subprocess.DEVNULL, stdout=raw,
                             stderr=subprocess.STDOUT, env=reviewer_environment(),
                             start_new_session=True) as proc:
        try:
            code: Optional[int] = proc.wait(timeout=timeout)
        except subprocess.TimeoutExpired:
            stop_group(proc)
            return None
        # Whatever the CLI left running in its group must not write after the checks.
        kill_group(proc.pid)
        return code


def first_line(command: List[str]) -> str:
    """The first line a command prints on stdout when it succeeds, or an empty string.

    A command that fails or hangs gives nothing, so its diagnostic is never recorded as
    a value.
    """
    code, out = output_of(command, merge_stderr=False)
    lines = out.splitlines()
    return lines[0] if code == 0 and lines else ""


def schema_problems(answer: object) -> Iterator[str]:
    """Every way the answer breaks the verdict schema; nothing when it matches.

    Every field, its type, the items of ac_results, and no field the schema does not name.
    The CLIs enforce the schema too; this is the script's own check of what it records.
    """
    if not isinstance(answer, dict):
        yield "the answer is not a JSON object"
        return
    if sorted(answer) != sorted(ANSWER_FIELDS):
        yield f"fields {sorted(answer)} are not {sorted(ANSWER_FIELDS)}"
        return
    for field in STRING_FIELDS:
        if not isinstance(answer[field], str):
            yield f"{field} is not a string"
    if answer["overall_verdict"] not in VERDICTS:
        yield "overall_verdict is not PASS or FAIL"
    for field in STRING_LIST_FIELDS:
        value = answer[field]
        if not isinstance(value, list) or not all(isinstance(entry, str) for entry in value):
            yield f"{field} is not a list of strings"
    results = answer["ac_results"]
    if not isinstance(results, list):
        yield "ac_results is not a list"
        return
    for index, item in enumerate(results):
        if not isinstance(item, dict) or sorted(item) != sorted(AC_RESULT_FIELDS):
            yield f"ac_results[{index}] does not have exactly {list(AC_RESULT_FIELDS)}"
        elif not all(isinstance(item[key], str) for key in ("criterion", "evidence")):
            yield f"ac_results[{index}] criterion or evidence is not a string"
        elif item["verdict"] not in VERDICTS:
            yield f"ac_results[{index}] verdict is not PASS or FAIL"


def codex_model(raw_path: str) -> str:
    """The model codex names in its session log ("model: <name>"), or an empty string."""
    with open(raw_path, encoding="utf-8", errors="replace") as handle:
        for line in handle:
            match = re.match(r"model:\s*(.*)", line)
            if match:
                return match.group(1).strip()
    return ""


def agy_answer(raw_path: str, answer: str) -> Optional[str]:
    """Take agy's structured answer out of its JSON envelope into the answer file.

    agy prints its envelope as the last line beginning with "{", sometimes after a
    diagnostic line. The envelope is decoded strictly: bytes that are not UTF-8 are a
    malformed answer, never replaced. Returns why there is no answer, or None when the
    answer was written.
    """
    with open(raw_path, "rb") as handle:
        candidates = [line for line in handle.read().splitlines() if line.startswith(b"{")]
    if not candidates:
        return "agy's output has no JSON envelope"
    try:
        text = candidates[-1].decode("utf-8")
    except UnicodeDecodeError:
        return "agy's JSON envelope is not valid UTF-8"
    try:
        envelope = json.loads(text)
    except ValueError:
        envelope = None
    if not isinstance(envelope, dict):
        return "agy's output has no JSON envelope"
    structured = envelope.get("structured_output")
    if envelope.get("status") != "SUCCESS" or not isinstance(structured, dict):
        return (f"agy's JSON envelope carries no structured answer (status "
                f"{envelope.get('status', 'none')})")
    with open(answer, "w", encoding="utf-8") as handle:
        json.dump(structured, handle)
    return None


def claude_result(raw_path: str) -> Optional[Dict[str, object]]:
    """The result event of the Claude CLI's output, or None when the output has none.

    With --output-format json the CLI prints one JSON list of events on a line of its
    own, and the last event has type "result" (read 2026-12-27 on Claude Code 2.1.358).
    The raw file holds stderr too, so the last line that is such a list is taken.
    """
    with open(raw_path, "rb") as handle:
        lines = handle.read().decode("utf-8", "replace").splitlines()
    for line in reversed(lines):
        if not line.startswith("["):
            continue
        try:
            events = json.loads(line)
        except ValueError:
            continue
        if isinstance(events, list) and events and isinstance(events[-1], dict) \
                and events[-1].get("type") == "result":
            return events[-1]
    return None


def claude_answer(raw_path: str, answer: str) -> Optional[str]:
    """Take the Claude CLI's structured answer into the answer file; return a problem or None."""
    result = claude_result(raw_path)
    if result is None:
        return "the Claude CLI's output has no result event"
    if result.get("is_error") is not False or result.get("subtype") != "success":
        return (f"the Claude CLI's result is not a success (subtype "
                f"'{result.get('subtype')}', is_error {result.get('is_error')})")
    structured = result.get("structured_output")
    if not isinstance(structured, dict):
        return "the Claude CLI's result carries no structured answer"
    with open(answer, "w", encoding="utf-8") as handle:
        json.dump(structured, handle)
    return None


def claude_model(raw_path: str) -> str:
    """The model or models the Claude CLI names under modelUsage, or an empty string."""
    result = claude_result(raw_path)
    usage = result.get("modelUsage") if result else None
    return ",".join(sorted(usage)) if isinstance(usage, dict) else ""


def claude_foreign_models(raw_path: str) -> Optional[str]:
    """The problem when the Claude CLI names a model that is not a Claude model, else None."""
    foreign = [name for name in claude_model(raw_path).split(",")
               if name and not name.startswith("claude-")]
    if foreign:
        return ("the Claude CLI's output names a model that is not a Claude model: "
                + ", ".join(foreign))
    return None


def verdict_text(verdict: Dict[str, object]) -> str:
    """The verdict file's text: sorted keys, two-space indent."""
    return json.dumps(verdict, indent=2, sort_keys=True, ensure_ascii=False) + "\n"


class Run:
    """One review of one card: its paths, its artifacts and the reviewer chosen."""

    def __init__(self, card: str, config: Config) -> None:
        self.card = card
        self.config = config
        self.safe = re.sub(r"[^A-Za-z0-9._-]", "_", card)
        self.root = ""
        self.prompt = b""
        self.crit_sha = ""
        self.diff_sha = ""
        self.skipped: List[str] = []
        self.left_out: List[str] = []

    def state_path(self, suffix: str) -> str:
        """A path for this card in the state folder."""
        return os.path.join(STATE_DIR, f"{self.safe}.{suffix}")

    @property
    def work(self) -> str:
        """The last run's working files (prompt, agy settings, answer).

        They stay beside the verdict as evidence; each run overwrites them.
        """
        return self.state_path("xfamily.work")

    @property
    def verdict_file(self) -> str:
        """The published cross-family verdict."""
        return self.state_path("xfamily.verdict.json")

    @property
    def verdict_log(self) -> str:
        """One tab-separated line per recorded verdict."""
        return self.state_path("xfamily.verdicts.log")

    @property
    def lock_file(self) -> str:
        """The reviewer of this card's first round."""
        return self.state_path("xfamily.reviewer")

    def prepare(self) -> None:
        """Find the repository, generate the canonical prompt and hash its artifacts."""
        code, out = output_of([*GIT, "rev-parse", "--show-toplevel"], merge_stderr=False)
        if code != 0:
            die("run this from inside the card's git repository")
        self.root = out.strip()
        for path, what in ((GENERATOR, "prompt generator"), (SCHEMA, "verdict schema")):
            if not os.path.isfile(path):
                die(f"the {what} is missing: {path}")
        try:
            os.makedirs(self.work, exist_ok=True)
            with open(os.path.join(self.work, "answer.json"), "wb"):
                pass
        except OSError as error:
            die(f"cannot prepare {self.work}: {error}")
        # The canonical prompt, exactly as the generator prints it, every byte kept.
        proc = subprocess.run(["bash", GENERATOR, self.card], stdin=subprocess.DEVNULL,
                              stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=False)
        if proc.returncode != 0:
            die(f"the prompt generator failed for {self.card}: "
                f"{proc.stderr.decode('utf-8', 'replace')}")
        self.prompt = proc.stdout
        with open(os.path.join(self.work, "prompt"), "wb") as handle:
            handle.write(self.prompt)
        artifacts = (self.state_path("criteria.md"), self.state_path("diff"))
        if not all(os.path.isfile(p) and os.path.getsize(p) > 0 for p in artifacts):
            die(f"the generator wrote no artifacts for {self.card} in {STATE_DIR}")
        self.crit_sha, self.diff_sha = (sha256_file(p) for p in artifacts)

    def previous_reviewer(self) -> str:
        """The reviewer of this card's earlier rounds, or an empty string."""
        if os.path.isfile(self.lock_file) and os.path.getsize(self.lock_file) > 0:
            with open(self.lock_file, encoding="utf-8") as handle:
                return handle.readline().strip()
        if os.path.isfile(self.verdict_log) and os.path.getsize(self.verdict_log) > 0:
            with open(self.verdict_log, encoding="utf-8") as handle:
                reviewed = [line for line in handle.read().splitlines()
                            if line and not line.startswith("NONE\t")]
            if not reviewed:
                return ""
            last = reviewed[-1]
            # The third field; the first rounds wrote space-separated lines.
            fields = last.split("\t") if "\t" in last else last.split(" ")
            return fields[2] if len(fields) > 2 else ""
        return ""

    def choose(self) -> Tuple[str, Dict[str, str]]:
        """The first usable reviewer in the order (or the earlier rounds' reviewer)."""
        previous = self.previous_reviewer()
        if previous:
            if previous not in KNOWN_REVIEWERS:
                die(f"{self.lock_file} names an unknown reviewer: '{previous}'")
            if REVIEWERS[previous].family == self.config.maker_family:
                die(f"{self.card} was reviewed by {previous} in an earlier round, and "
                    f"{previous} is of the maker's family ({self.config.maker_family}) now; "
                    "every round uses the same reviewer, so no other reviewer is run")
            # Checked once: a second check that failed would fall through to "none" and
            # could replace an earlier FAIL.
            state = status_of(previous)
            if state != "usable":
                die(f"{self.card} was reviewed by {previous} in an earlier round and {previous} "
                    f"is {state} now; every round uses the same reviewer, so no other reviewer "
                    "is run")
            return previous, {previous: state}
        if not any(REVIEWERS[name].family != self.config.maker_family for name in self.config.order):
            die(f"AC_REVIEWERS ({','.join(self.config.order)}) names no reviewer outside the "
                f"maker's family ({self.config.maker_family}); nothing is recorded")
        checked: Dict[str, str] = {}
        for name in self.config.order:
            if REVIEWERS[name].family == self.config.maker_family:
                # Never probed and never run: it is not a reviewer of another family.
                self.skipped.append(name)
                continue
            checked[name] = status_of(name)
            if checked[name] == "usable":
                return name, checked
        # "None usable" must not hide a reviewer that the order left out: name each one.
        self.left_out = [name for name in KNOWN_REVIEWERS
                         if name not in self.config.order
                         and REVIEWERS[name].family != self.config.maker_family
                         and status_of(name) == "usable"]
        return "", checked

    def lock(self, reviewer: str) -> None:
        """Fix this card's reviewer from the first attempt on, verdict or not."""
        if os.path.isfile(self.lock_file) and os.path.getsize(self.lock_file) > 0:
            return
        try:
            with open(self.lock_file, "w", encoding="utf-8") as handle:
                handle.write(reviewer + "\n")
        except OSError as error:
            die(f"cannot record the reviewer in {self.lock_file}: {error}")

    def write_verdict(self, verdict: Dict[str, object]) -> None:
        """Publish a verdict atomically: written beside it, then renamed over it.

        os.replace either replaces the file or raises (a folder in its place raises), so a
        failed publication never leaves an older verdict to be read back as this one.
        """
        staged = os.path.join(self.work, "verdict.json")
        try:
            with open(staged, "w", encoding="utf-8") as handle:
                handle.write(verdict_text(verdict))
            os.replace(staged, self.verdict_file)
        except OSError as error:
            die(f"cannot publish the verdict to {self.verdict_file}: {error}")

    def settings_record(self) -> Dict[str, object]:
        """The settings every record names: whose family the maker is, and the policy."""
        return {"maker_family": self.config.maker_family,
                "maker_family_source": self.config.maker_source,
                "policy": self.config.policy, "skipped_same_family": self.skipped}

    def record_none(self, checked: Dict[str, str], reason: str) -> int:
        """No reviewer of another family ran: record cross_family none, with the reason,
        and return exit status 3."""
        record: Dict[str, object] = {
            "card_id": self.card, "overall_verdict": "NONE", "cross_family": "none",
            "criteria_sha256": self.crit_sha, "diff_sha256": self.diff_sha,
            "reviewers_checked": checked, "written_by": NAME, "reason": reason,
            "usable_left_out": self.left_out, "reviewer": "none", "reviewer_family": "none",
        }
        record.update(self.settings_record())
        self.write_verdict(record)
        self.append_log(("NONE", self.diff_sha, "none", self.crit_sha, "", "", "none",
                         self.config.maker_family, self.config.policy))
        print(f"ac-review-run: {reason} "
              f"({json.dumps(checked, separators=(',', ':'))}; policy {self.config.policy}); "
              "recorded cross_family none", file=sys.stderr)
        return 3

    def codex_command(self, answer: str) -> List[str]:
        """codex exec: read-only sandbox, ephemeral, schema-bound, answer in a file."""
        return ["codex", "exec", "--sandbox", "read-only", "--ephemeral", "-C", self.root,
                "--output-schema", SCHEMA, "-o", answer, os.fsdecode(self.prompt)]

    def agy_command(self, readable: List[str]) -> List[str]:
        """agy headless: sandbox, auto mode, the review profile, a pinned Gemini model."""
        settings = os.path.join(self.work, "agy-settings.json")
        profile = {"permissions": {
            "allow": [f"read_file({path})" for path in readable]
                     + [f"command({c})" for c in AGY_ALLOWED_COMMANDS],
            "deny": ["write_file(*)"] + [f"command({c})" for c in AGY_DENIED_COMMANDS],
        }}
        with open(settings, "w", encoding="utf-8") as handle:
            json.dump(profile, handle, indent=2)
        return ["agy", "--sandbox", "--mode", "auto", "--settings", settings,
                "--model", self.config.agy_model, "--output-format", "json",
                "--json-schema", SCHEMA, "--print-timeout", f"{self.config.timeout}s",
                "--print=" + os.fsdecode(self.prompt)]

    def claude_command(self) -> List[str]:
        """The Claude CLI headless: read tools only, nothing that prompts, no saved session,
        no settings files of the user or the project, schema-bound.

        From `claude --help` of Claude Code 2.1.358: --restricted removes the tools that run
        commands and ignores user, project and local settings; --tools names the built-in
        tools made available; --permission-prompts none denies anything that would prompt;
        --add-dir lets the file tools read the state folder, where the artifacts are;
        --safe-mode starts with CLAUDE.md, skills, plugins and hooks disabled, so no
        instruction file of the repository under review or of the user reaches the reviewer.
        Probed on 2026-12-27 with a CLAUDE.md in the working folder: with --restricted the
        file did not reach the model, with or without --safe-mode; without --restricted it
        did. --safe-mode is the documented switch, so the command does not rest on what
        --restricted happens to do.
        """
        with open(SCHEMA, encoding="utf-8") as handle:
            document = json.load(handle)
        # The CLI refuses a schema that names its dialect ("no schema with key or ref
        # https://json-schema.org/draft/2020-12/schema", seen 2026-12-27 on 2.1.358).
        document.pop("$schema", None)
        schema = json.dumps(document, separators=(",", ":"))
        return ["claude", "-p", os.fsdecode(self.prompt), "--output-format", "json",
                "--json-schema", schema, "--restricted", "--safe-mode",
                "--tools", CLAUDE_TOOLS,
                "--permission-prompts", "none", "--no-session-persistence",
                "--strict-mcp-config", "--add-dir", STATE_DIR,
                "--model", self.config.claude_model]

    def run_codex(self, answer: str, raw_path: str) -> Outcome:
        """Run codex; its answer lands in the answer file."""
        code = run_reviewer(self.codex_command(answer), self.root, raw_path, self.config.timeout)
        return Outcome(code, first_line(["codex", "--version"]), codex_model(raw_path), None)

    def run_claude(self, answer: str, raw_path: str) -> Outcome:
        """Run the Claude CLI; its structured answer is taken into the answer file."""
        code = run_reviewer(self.claude_command(), self.root, raw_path, self.config.timeout)
        return Outcome(code, first_line(["claude", "--version"]),
                       claude_model(raw_path) if code == 0 else "",
                       (claude_answer(raw_path, answer) or claude_foreign_models(raw_path))
                       if code == 0 else None)

    def run_agy(self, answer: str, raw_path: str) -> Outcome:
        """Run agy; its structured answer is taken into the answer file."""
        # agy's workspace is the only folder it may write to, so it is a fresh, empty folder
        # outside both the repository and the state folder, where the script's own files
        # (prompt, settings, answer, verdict) live. It is left for the system to clear with
        # its other temporary folders.
        scratch = os.path.realpath(tempfile.mkdtemp(prefix="ac-review-agy-"))
        readable = readable_paths(self.root)
        for path in readable:
            if (scratch + os.sep).startswith(path + os.sep):
                die(f"agy's temporary folder {scratch} is inside {path}, which must stay "
                    "read-only; set TMPDIR to a folder outside it")
        code = run_reviewer(self.agy_command(readable), scratch, raw_path, self.config.timeout)
        return Outcome(code, first_line(["agy", "--version"]), self.config.agy_model,
                       agy_answer(raw_path, answer) if code == 0 else None)

    def invoke(self, reviewer: str, answer: str, raw_path: str) -> Outcome:
        """Run the chosen reviewer CLI through its entry in the table."""
        run_it: Callable[[str, str], Outcome] = getattr(self, REVIEWERS[reviewer].command)
        return run_it(answer, raw_path)

    @contextlib.contextmanager
    def one_at_a_time(self) -> Iterator[None]:
        """Hold this card's run lock: a second review of the same card meanwhile exits 2.

        Two overlapping reviews of one card would share the working files and could both
        decide the reviewer before either records it.
        """
        try:
            os.makedirs(STATE_DIR, exist_ok=True)
            running = open(self.state_path("xfamily.running"), "a", encoding="utf-8")
        except OSError as error:
            die(f"cannot take the run lock for {self.card}: {error}")
        with running:
            try:
                fcntl.flock(running, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError:
                die(f"another review of {self.card} is running; nothing recorded by this one")
            yield

    def review(self) -> int:
        """Run the review, one per card at a time, and record its verdict."""
        with self.one_at_a_time():
            return self.reviewed()

    def reviewed(self) -> int:
        """Run the review and record its verdict; return the exit status."""
        self.prepare()
        if self.config.policy == "same-family":
            previous = self.previous_reviewer()
            if previous:
                die(f"{self.card} was reviewed by {previous} in an earlier round; the policy "
                    "same-family cannot replace that review, so nothing is recorded")
            return self.record_none(
                {}, "the policy is same-family: no reviewer of another family is run")
        reviewer, checked = self.choose()
        if not reviewer:
            reason = "no reviewer of another family is usable"
            if self.left_out:
                reason = ("no reviewer of another family in AC_REVIEWERS is usable; usable and "
                          "left out of AC_REVIEWERS: " + ", ".join(self.left_out))
            return self.record_none(checked, reason)
        if reviewer == "agy" and not self.config.agy_model.startswith("Gemini "):
            die(f"AC_AGY_MODEL must be a Gemini model, not '{self.config.agy_model}': the "
                "cross-family reviewer must not share the maker's family")
        if reviewer == "claude" and not CLAUDE_MODEL_NAME.fullmatch(self.config.claude_model):
            die(f"AC_CLAUDE_MODEL must be a Claude model (opus, sonnet, haiku or a claude- "
                f"name), not '{self.config.claude_model}'")
        self.lock(reviewer)

        answer = os.path.join(self.work, "answer.json")
        raw_path = os.path.join(self.work, "raw.log")
        before = tree_snapshot(self.root)
        outcome = self.invoke(reviewer, answer, raw_path)
        kept = self.keep_raw(raw_path)

        if tree_snapshot(self.root) != before:
            die(f"the reviewer ({reviewer}) changed the working tree; no verdict recorded. "
                "The tree snapshot before and after differs.")
        # The reviewer is told to check the two artifacts' hashes first, and one without a
        # command tool cannot. So the script checks, whoever reviewed: the artifacts it
        # hashed before the review are the same bytes after it.
        artifacts = (self.state_path("criteria.md"), self.state_path("diff"))
        if tuple(sha256_file(path) for path in artifacts) != (self.crit_sha, self.diff_sha):
            die(f"the review artifacts changed during the review ({reviewer}); "
                "no verdict recorded")
        if outcome.code is None:
            die(f"the reviewer ({reviewer}) timed out after {self.config.timeout}s; "
                "no verdict recorded")
        if outcome.code != 0:
            die(f"the reviewer ({reviewer}) exited {outcome.code}; raw output in {kept}")
        if outcome.problem:
            die(f"{outcome.problem}; raw output in {kept}")
        # A verdict names the CLI version and the model, or it is not recorded.
        if not outcome.version:
            die(f"cannot identify the reviewer's ({reviewer}) CLI version: "
                f"'{reviewer} --version' printed nothing; no verdict recorded")
        if not outcome.model:
            die(f"the reviewer's ({reviewer}) output names no model; no verdict recorded; "
                f"raw output in {kept}")
        result = self.read_answer(reviewer, answer, kept)
        result.update({"reviewer": reviewer, "cross_family": reviewer,
                       "reviewer_family": REVIEWERS[reviewer].family,
                       "hash_check": ("reviewer and runner" if REVIEWERS[reviewer].runs_commands
                                      else "runner"),
                       "cli_version": outcome.version, "model": outcome.model,
                       "reviewers_checked": checked, "written_by": NAME, "raw_output": kept})
        result.update(self.settings_record())
        return self.publish(result)

    def keep_raw(self, raw_path: str) -> str:
        """Copy this round's raw output to its own file beside the verdict; return its path.

        The name carries the time to the second; the file is created exclusively, and a
        name already taken (another round in the same second) gets a numbered suffix, so
        no round's transcript is ever overwritten.
        """
        stamp = f"{datetime.datetime.now():%Y%m%d%H%M%S}"
        for attempt in range(1000):
            suffix = f"-{attempt}" if attempt else ""
            kept = self.state_path(f"xfamily.raw.{stamp}{suffix}.log")
            try:
                with open(raw_path, "rb") as source, open(kept, "xb") as target:
                    shutil.copyfileobj(source, target)
                return kept
            except FileExistsError:
                continue
            except OSError as error:
                die(f"cannot keep the raw output in {STATE_DIR}: {error}")
        die(f"cannot keep the raw output in {STATE_DIR}: 1000 transcripts share {stamp}")

    def read_answer(self, reviewer: str, answer: str, kept: str) -> Dict[str, object]:
        """The reviewer's answer, checked against the schema, the card and the hashes."""
        if not os.path.isfile(answer) or os.path.getsize(answer) == 0:
            die(f"the reviewer ({reviewer}) gave no answer; raw output in {kept}")
        try:
            with open(answer, encoding="utf-8") as handle:
                parsed = json.load(handle)
        except (OSError, ValueError):
            die(f"the reviewer's ({reviewer}) answer is not JSON")
        problems = list(schema_problems(parsed))
        if problems:
            die(f"the reviewer's ({reviewer}) answer does not match the verdict schema: "
                + "; ".join(problems))
        if parsed["card_id"] != self.card:
            die(f"the reviewer's answer names card '{parsed['card_id']}', not {self.card}")
        if parsed["criteria_sha256"] != self.crit_sha or parsed["diff_sha256"] != self.diff_sha:
            die("the reviewer's artifact hashes do not match the artifacts it was given; "
                "no verdict recorded")
        return parsed

    def append_log(self, fields: Tuple[str, ...]) -> None:
        """Append one tab-separated line to the log; a verdict never stands without it."""
        try:
            with open(self.verdict_log, "a", encoding="utf-8") as handle:
                handle.write("\t".join(fields) + "\n")
        except OSError as error:
            try:
                os.remove(self.verdict_file)
                withdrawn = "the verdict just published was withdrawn"
            except OSError as removal:
                withdrawn = f"the verdict just published could not be withdrawn ({removal})"
            die(f"cannot append to {self.verdict_log}: {error}; {withdrawn}")

    def publish(self, result: Dict[str, object]) -> int:
        """Write the verdict and its log line; return 0 for PASS, 1 for FAIL."""
        verdict = str(result["overall_verdict"])
        self.write_verdict(result)
        self.append_log((verdict, self.diff_sha, str(result["reviewer"]), self.crit_sha,
                         str(result["cli_version"]), str(result["model"]),
                         str(result["reviewer_family"]), self.config.maker_family,
                         self.config.policy))
        print(f"ac-review-run: {result['reviewer']} ({result['model']}) recorded {verdict} "
              f"for {self.card} in {self.verdict_file}")
        return 0 if verdict == "PASS" else 1


def maker_family_of(environment: "os._Environ[str]") -> Tuple[str, str]:
    """The maker's model family and where it came from.

    The setting decides. Without it, only a harness that names itself is believed: Claude
    Code sets CLAUDECODE=1 in the commands it runs. Any other session is refused, so a
    reviewer of the maker's own family is never taken for one of another family.
    """
    setting = environment.get("AC_MAKER_FAMILY")
    inside_claude_code = environment.get("CLAUDECODE") == "1"
    if setting is not None and setting not in FAMILIES:
        die(f"AC_MAKER_FAMILY must be one of {', '.join(FAMILIES)}, not '{setting}'")
    if inside_claude_code and setting is not None and setting != "anthropic":
        # Otherwise a Claude maker could name another family and be reviewed by the Claude CLI.
        die(f"AC_MAKER_FAMILY is '{setting}', but this session runs inside Claude Code "
            "(CLAUDECODE=1), whose maker is of the anthropic family; nothing is run")
    if setting is not None:
        return setting, "setting AC_MAKER_FAMILY"
    if inside_claude_code:
        print(f"{NAME.rsplit('.', 1)[0].replace('_', '-')}: AC_MAKER_FAMILY is not set; this "
              "session runs inside Claude Code (CLAUDECODE=1), so the maker's family is "
              "anthropic", file=sys.stderr)
        return "anthropic", "detected: Claude Code (CLAUDECODE=1)"
    die("cannot tell the maker's model family: set AC_MAKER_FAMILY to one of "
        f"{', '.join(FAMILIES)} (the family of the model that did the work)")


def usage() -> NoReturn:
    """Refuse a call that is not one card id or --list."""
    die(f"usage: {NAME} --list | {NAME} <card-id>")


def main(argv: List[str]) -> int:
    """Entry point: --list, or review one card."""
    if shutil.which("git") is None:
        die("git is required")
    if len(argv) != 1:
        usage()
    if argv[0] == "--list":
        for name in KNOWN_REVIEWERS:
            print(f"{name}: {status_of(name)} ({REVIEWERS[name].family})")
        return 0
    if argv[0].startswith("-"):
        usage()
    order = os.environ.get("AC_REVIEWERS", ",".join(KNOWN_REVIEWERS)).split(",")
    for name in order:
        if name not in KNOWN_REVIEWERS:
            die(f"AC_REVIEWERS names an unknown reviewer: '{name}' "
                f"(known: {' '.join(KNOWN_REVIEWERS)})")
    timeout_text = os.environ.get("AC_REVIEW_TIMEOUT", "1800")
    if not re.fullmatch(r"[0-9]+", timeout_text) or int(timeout_text) == 0:
        die(f"AC_REVIEW_TIMEOUT must be a whole number of seconds, not '{timeout_text}'")
    policy = os.environ.get("AC_REVIEW_POLICY", "prefer-other")
    if policy not in POLICIES:
        die(f"AC_REVIEW_POLICY must be one of {', '.join(POLICIES)}, not '{policy}'")
    maker_family, maker_source = maker_family_of(os.environ)
    config = Config(order, int(timeout_text),
                    os.environ.get("AC_AGY_MODEL", "Gemini Neon (Medium)"),
                    maker_family, maker_source, policy,
                    os.environ.get("AC_CLAUDE_MODEL", "opus"))
    return Run(argv[0], config).review()


if __name__ == "__main__":
    try:
        sys.exit(main(sys.argv[1:]))
    except ReviewError as failure:
        print(f"ac-review-run: {failure}", file=sys.stderr)
        sys.exit(2)
