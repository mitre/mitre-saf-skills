#!/usr/bin/env python3
"""Which base the review artifact is compared with: ac-review-prompt.sh and pull requests.

WHY THIS FILE EXISTS (2026-12-26). The generator tried a fixed list of bases
(origin/<branch>, main, master). A stacked branch sits on another branch, so on the third
layer of a stack the generator compared the layer with master: the artifact held the two
layers below it as well (36,957 added lines where the layer had 4,275). The spawn hook and
the gate call the generator with no base, so a prompt made with the right base was refused
as "not the generated one". A card on a stacked branch could not be reviewed.

THE RULE (Aaron, 2026-12-26): every pull request has a base, and GitHub defines it. Read
it; do not guess it, and do not treat a stack as a special case. The generator asks GitHub
(gh) for the open pull request of the branch and compares with the base branch AT THE
COMMIT GitHub names. That is one rule for a stacked pull request and for one against main.
Only when the branch has no pull request yet does it use the git setting
branch.<name>.gh-merge-base (the base `gh pr create` will use), and then the fixed list.
What it cannot read, it refuses: several pull requests with different bases, a base commit
this repository does not have, or a setting in use while GitHub cannot be asked.

Each case builds a small repository with a stack (main <- layer1 <- layer2) in a temporary
folder, with stand-in `bd` and `gh` programs on PATH and HOME in that folder: no real
board, card, state folder, hook or network is touched.
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile

HOOKS_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
GEN = os.path.join(HOOKS_DIR, "ac-review-prompt.sh")
HOOK = os.path.join(HOOKS_DIR, "ac-review-agent-block.sh")
CARD = "STACK-1"
SETTING = "branch.layer2.gh-merge-base"

CARD_JSON = [{
    "id": CARD,
    "title": "Add the line of layer two",
    "description": "\n".join([
        "Title: Add the line of layer two",
        "",
        "Files:",
        "- Modify: shared.txt",
        "",
        "First failing test:",
        "none",
        "",
        "Acceptance criteria:",
        "- [ ] shared.txt has the line of layer two",
        "",
        "Verification:",
        "true",
        "",
        "Anti-patterns:",
        "- Do NOT change the line of layer one",
        "",
        "NOT in scope:",
        "- none",
    ]),
    "notes": "",
}]

BD_STUB = """#!/usr/bin/env bash
# Stand-in board: `bd show STACK-1 --json` prints the card; everything else is quiet.
if [ "$1" = "show" ] && [ "$2" = "STACK-1" ] && [ "$3" = "--json" ]; then
  cat "$BD_STUB_CARD"
fi
exit 0
"""

GH_STUB = """#!/usr/bin/env bash
# Stand-in gh. Records how it was called. Answers `gh pr list` with the pull requests
# the case wrote to $GH_STUB_ANSWER, or fails in the way $GH_STUB_MODE names.
printf '%s\\n' "$*" >> "$GH_STUB_LOG"
case "${GH_STUB_MODE:-answer}" in
  fails) echo "error connecting to api.github.com" >&2; exit 1 ;;
  garbage) echo 'this is not a list' ;;
  slow) sleep 20 ;;
  *) if [ -f "$GH_STUB_ANSWER" ]; then cat "$GH_STUB_ANSWER"; else echo '[]'; fi ;;
esac
exit 0
"""


class Stack:
    """A repository with main <- layer1 <- layer2, checked out on layer2."""

    def __init__(self, root):
        self.root = root
        self.home = os.path.join(root, "home")
        self.repo = os.path.join(root, "repo")
        self.bindir = os.path.join(root, "bin")
        for folder in (self.home, self.repo, self.bindir):
            os.makedirs(folder)
        for name, text in (("bd", BD_STUB), ("gh", GH_STUB)):
            stub = os.path.join(self.bindir, name)
            with open(stub, "w") as fh:
                fh.write(text)
            os.chmod(stub, 0o755)
        self.gh_log = os.path.join(root, "gh-calls.txt")
        self.gh_answer = os.path.join(root, "gh-answer.json")
        card = os.path.join(root, "card.json")
        with open(card, "w") as fh:
            json.dump(CARD_JSON, fh)
        # The spawn hook runs the generator from $HOME/.claude/hooks.
        installed = os.path.join(self.home, ".claude", "hooks")
        os.makedirs(installed)
        shutil.copy(GEN, os.path.join(installed, "ac-review-prompt.sh"))
        os.chmod(os.path.join(installed, "ac-review-prompt.sh"), 0o755)

        self.env = dict(os.environ)
        self.env["PATH"] = self.bindir + os.pathsep + self.env["PATH"]
        self.env["HOME"] = self.home
        self.env["BD_STUB_CARD"] = card
        self.env["GH_STUB_LOG"] = self.gh_log
        self.env["GH_STUB_ANSWER"] = self.gh_answer
        self.env.pop("GH_STUB_MODE", None)
        self.env.pop("AC_REVIEW_GH_SECONDS", None)
        self.env["GIT_CONFIG_NOSYSTEM"] = "1"
        self.env.pop("GIT_DIR", None)
        self.env.pop("GIT_WORK_TREE", None)

        self.git("init", "-q", "-b", "main")
        self.git("config", "user.name", "t")
        self.git("config", "user.email", "t@example.invalid")
        self.commit("base", "base")
        self.git("checkout", "-q", "-b", "layer1")
        self.commit("from layer one", "layer one")
        self.git("checkout", "-q", "-b", "layer2")
        self.commit("from layer two", "layer two")

    def git(self, *args):
        proc = subprocess.run(["git", "-C", self.repo] + list(args), env=self.env,
                              capture_output=True, text=True, timeout=30)
        assert proc.returncode == 0, f"git {' '.join(args)}: {proc.stderr}"
        return proc.stdout

    def sha(self, ref):
        return self.git("rev-parse", ref).strip()

    def append(self, line):
        with open(os.path.join(self.repo, "shared.txt"), "a") as fh:
            fh.write(line + "\n")

    def commit(self, line, message):
        self.append(line)
        self.git("add", "shared.txt")
        self.git("commit", "-q", "-m", message)

    def add_remote(self):
        """Give the repository a remote, so the branch can have a pull request."""
        self.git("remote", "add", "origin", "https://example.invalid/stack.git")

    def pull_requests(self, *entries):
        """What GitHub answers: (number, base branch, base commit, from a fork) for each."""
        answer = [{"number": number, "baseRefName": name, "baseRefOid": oid, "isCrossRepository": fork}
                  for number, name, oid, fork in entries]
        with open(self.gh_answer, "w") as fh:
            json.dump(answer, fh)

    def generate(self, *args, gh=None, env_extra=None):
        """Run the generator; return (exit code, prompt, error text)."""
        env = dict(self.env)
        if gh:
            env["GH_STUB_MODE"] = gh
        env.update(env_extra or {})
        proc = subprocess.run(["bash", GEN, CARD] + list(args), cwd=self.repo, env=env,
                              capture_output=True, text=True, timeout=60)
        return proc.returncode, proc.stdout, proc.stderr

    def artifact(self):
        """The diff the reviewer is given."""
        path = os.path.join(self.home, ".claude", "state", "ac-review", f"{CARD}.diff")
        with open(path) as fh:
            return fh.read()

    def gh_calls(self):
        """The command lines the stand-in gh was called with."""
        if not os.path.exists(self.gh_log):
            return []
        with open(self.gh_log) as fh:
            return fh.read().splitlines()

    def path_without_gh(self):
        """A PATH with the stand-in bd and the tools the generator needs, and no gh."""
        folder = os.path.join(self.root, "bin-no-gh")
        os.makedirs(folder)
        shutil.copy(os.path.join(self.bindir, "bd"), os.path.join(folder, "bd"))
        for tool in ("git", "jq", "perl", "shasum"):
            found = shutil.which(tool)
            assert found, f"{tool} is required to run these tests"
            os.symlink(found, os.path.join(folder, tool))
        return folder + os.pathsep + "/usr/bin:/bin"

    def spawn_hook(self, prompt):
        """Give the spawn hook a reviewer with this prompt; return (decision, reason)."""
        payload = {"tool_name": "Agent",
                   "tool_input": {"prompt": prompt, "subagent_type": "ac-reviewer", "model": "opus"}}
        proc = subprocess.run(["bash", HOOK], input=json.dumps(payload), cwd=self.repo,
                              env=self.env, capture_output=True, text=True, timeout=120)
        out = proc.stdout.strip()
        if not out:
            return "ALLOW", ""
        answer = json.loads(out).get("hookSpecificOutput", {})
        return answer.get("permissionDecision", "ALLOW").upper(), answer.get("permissionDecisionReason", "")


CASES = []


def case(name):
    def wrap(fn):
        CASES.append((name, fn))
        return fn
    return wrap


# ---- No remote: no pull request can exist. The setting, then the fixed list. ----------

@case("1. no remote, no setting: the base is main from the fixed list, as before")
def _(stack):
    code, prompt, err = stack.generate()
    assert code == 0, err
    assert "(base: main)" in prompt, prompt[:600]
    assert "Base chosen by: the fixed list" in prompt, prompt[:800]
    assert "Commits since the base: 2" in prompt, prompt[:800]
    assert "Pull request: not read (this repository has no remote)" in prompt, prompt[:900]
    assert stack.gh_calls() == [], "with no remote there is no pull request to ask for"
    diff = stack.artifact()
    assert "+from layer one" in diff and "+from layer two" in diff, diff


@case("2. no remote, the setting names the layer below: only this layer is in the artifact")
def _(stack):
    stack.git("config", SETTING, "layer1")
    code, prompt, err = stack.generate()
    assert code == 0, err
    assert "(base: layer1)" in prompt, prompt[:600]
    assert f"Base chosen by: the git setting {SETTING}" in prompt, prompt[:800]
    assert "Commits since the base: 1" in prompt, prompt[:800]
    diff = stack.artifact()
    assert "+from layer two" in diff, diff
    assert "+from layer one" not in diff, "the layer below must not be in the artifact:\n" + diff


@case("3. the setting names a branch that does not exist: refused, with no fall back to main")
def _(stack):
    stack.git("config", SETTING, "no-such-branch")
    code, prompt, err = stack.generate()
    assert code != 0, "a base that does not exist must be refused"
    assert prompt == "", "no prompt may be printed for a base that does not exist"
    assert SETTING in err and "no-such-branch" in err, err


@case("4. the setting names a branch that exists only as origin/<name>: that is the base")
def _(stack):
    stack.git("update-ref", "refs/remotes/origin/lower", "layer1")
    stack.git("config", SETTING, "lower")
    code, prompt, err = stack.generate()
    assert code == 0, err
    assert "(base: origin/lower)" in prompt, prompt[:600]
    assert "+from layer one" not in stack.artifact()


@case("5. a base given on the command line wins, and GitHub is not asked")
def _(stack):
    stack.add_remote()
    stack.pull_requests((7, "layer1", stack.sha("layer1"), False))
    stack.git("config", SETTING, "layer1")
    code, prompt, err = stack.generate("main")
    assert code == 0, err
    assert "(base: main)" in prompt, prompt[:600]
    assert "Base chosen by: the base given on the command line" in prompt, prompt[:800]
    assert "Pull request: not read (the base was given on the command line)" in prompt, prompt[:900]
    assert stack.gh_calls() == [], stack.gh_calls()
    assert "+from layer one" in stack.artifact()


@case("6. a base on the command line that does not exist is refused, also with uncommitted work")
def _(stack):
    stack.append("uncommitted line")
    code, prompt, err = stack.generate("no-such-branch")
    assert code != 0, "a requested base is honoured or refused, never swapped for HEAD"
    assert prompt == "", prompt[:300]
    assert "no-such-branch" in err, err


@case("7. new branch on its base with uncommitted work: the artifact is the uncommitted change")
def _(stack):
    stack.git("checkout", "-q", "-b", "layer3")
    stack.git("config", "branch.layer3.gh-merge-base", "layer2")
    stack.append("uncommitted line")
    code, prompt, err = stack.generate()
    assert code == 0, err
    diff = stack.artifact()
    assert "+uncommitted line" in diff, diff
    assert "+from layer two" not in diff and "+from layer one" not in diff, diff
    assert "Commits since the base: 0" in prompt, prompt[:800]


@case("8. new branch on its base with a clean tree: nothing to review, and no fall back to main")
def _(stack):
    stack.git("checkout", "-q", "-b", "layer3")
    stack.git("config", "branch.layer3.gh-merge-base", "layer2")
    code, prompt, err = stack.generate()
    assert code != 0, "there is no artifact: the generator must refuse, not compare with main"
    assert prompt == "", prompt[:300]


# ---- A remote: the open pull request of the branch defines the base. -----------------

@case("9. STACKED pull request, no setting: the base is read from GitHub (the 2026-12-26 fault)")
def _(stack):
    stack.add_remote()
    stack.pull_requests((7, "layer1", stack.sha("layer1"), False))
    code, prompt, err = stack.generate()
    assert code == 0, err
    short = stack.sha("layer1")[:9]
    assert f"(base: layer1 at {short})" in prompt, prompt[:600]
    assert "Base chosen by: the open pull request #7 on GitHub" in prompt, prompt[:800]
    assert f"Pull request: #7 on GitHub, base layer1 at {short}" in prompt, prompt[:900]
    assert "Commits since the base: 1" in prompt, prompt[:800]
    calls = stack.gh_calls()
    assert len(calls) == 1 and "pr list" in calls[0], calls
    assert "--head layer2" in calls[0] and "--state open" in calls[0], calls
    diff = stack.artifact()
    assert "+from layer two" in diff and "+from layer one" not in diff, diff


@case("10. pull request against MAIN: the same rule, the base is read from GitHub")
def _(stack):
    stack.add_remote()
    stack.pull_requests((7, "main", stack.sha("main"), False))
    code, prompt, err = stack.generate()
    assert code == 0, err
    assert f"(base: main at {stack.sha('main')[:9]})" in prompt, prompt[:600]
    assert "Base chosen by: the open pull request #7 on GitHub" in prompt, prompt[:800]
    diff = stack.artifact()
    assert "+from layer one" in diff and "+from layer two" in diff, diff


@case("11. the base is the COMMIT GitHub names, not what a local branch of that name points at")
def _(stack):
    stack.add_remote()
    stack.pull_requests((7, "layer1", stack.sha("layer1"), False))
    # A local branch label moved up to HEAD would hide this layer if the name were trusted.
    stack.git("branch", "-f", "layer1", "layer2")
    code, prompt, err = stack.generate()
    assert code == 0, err
    assert "+from layer two" in stack.artifact(), "a moved local branch must not hide the layer"
    assert "Commits since the base: 1" in prompt, prompt[:800]


@case("12. the pull request's base commit is not in this repository: refused, with the fetch to run")
def _(stack):
    stack.add_remote()
    stack.pull_requests((7, "layer1", "0123456789abcdef0123456789abcdef01234567", False))
    code, prompt, err = stack.generate()
    assert code != 0, "a base commit this repository does not have cannot be compared with"
    assert prompt == "", prompt[:300]
    assert "git fetch" in err and "layer1" in err, err


@case("13. a remote and no open pull request, no setting: the fixed list, and the prompt says so")
def _(stack):
    stack.add_remote()
    code, prompt, err = stack.generate()
    assert code == 0, err
    assert "(base: main)" in prompt, prompt[:600]
    assert "Pull request: no open pull request for the branch layer2 on GitHub" in prompt, prompt[:900]
    assert len(stack.gh_calls()) == 1, stack.gh_calls()


@case("14. a remote and no open pull request yet, with the setting: the setting is the base")
def _(stack):
    stack.add_remote()
    stack.git("config", SETTING, "layer1")
    code, prompt, err = stack.generate()
    assert code == 0, err
    assert "(base: layer1)" in prompt, prompt[:600]
    assert f"Base chosen by: the git setting {SETTING}" in prompt, prompt[:800]
    assert "+from layer one" not in stack.artifact()


@case("15. the setting and the pull request disagree: the pull request decides, and the prompt says so")
def _(stack):
    stack.add_remote()
    stack.pull_requests((7, "main", stack.sha("main"), False))
    stack.git("config", SETTING, "layer1")
    code, prompt, err = stack.generate()
    assert code == 0, err
    assert f"(base: main at {stack.sha('main')[:9]})" in prompt, prompt[:600]
    assert "the git setting names layer1; the pull request decides" in prompt, prompt[:900]
    assert "+from layer one" in stack.artifact(), "the setting must not narrow what GitHub defines"


@case("16. a pull request from a fork with the same branch name is not this branch's")
def _(stack):
    stack.add_remote()
    stack.pull_requests((9, "layer1", stack.sha("layer1"), True))
    code, prompt, err = stack.generate()
    assert code == 0, err
    assert "Pull request: no open pull request for the branch layer2 on GitHub" in prompt, prompt[:900]
    assert "(base: main)" in prompt, prompt[:600]


@case("17. two open pull requests with different bases, the setting names one: that one decides")
def _(stack):
    stack.add_remote()
    stack.pull_requests((7, "main", stack.sha("main"), False), (8, "layer1", stack.sha("layer1"), False))
    stack.git("config", SETTING, "layer1")
    code, prompt, err = stack.generate()
    assert code == 0, err
    assert "Base chosen by: the open pull request #8 on GitHub" in prompt, prompt[:800]
    assert "+from layer one" not in stack.artifact()


@case("18. two open pull requests with different bases and no setting: refused, both are named")
def _(stack):
    stack.add_remote()
    stack.pull_requests((7, "main", stack.sha("main"), False), (8, "layer1", stack.sha("layer1"), False))
    code, prompt, err = stack.generate()
    assert code != 0, "the generator must not pick one of two bases"
    assert prompt == "", prompt[:300]
    assert "#7" in err and "#8" in err, err


# ---- GitHub cannot be asked. ----------------------------------------------------------

@case("19. gh fails and the setting is in use: refused, with gh's own message")
def _(stack):
    stack.add_remote()
    stack.git("config", SETTING, "layer1")
    code, prompt, err = stack.generate(gh="fails")
    assert code != 0, "a setting that cannot be compared with GitHub must not be used"
    assert prompt == "", prompt[:300]
    assert "error connecting to api.github.com" in err, err


@case("20. gh fails and there is no setting: the fixed list, and the prompt says GitHub was not read")
def _(stack):
    stack.add_remote()
    code, prompt, err = stack.generate(gh="fails")
    assert code == 0, err
    assert "(base: main)" in prompt, prompt[:600]
    assert "Pull request: GitHub could not be asked, so the fixed list was used" in prompt, prompt[:900]
    assert "error connecting to api.github.com" in err, "the reason goes to the error output"


@case("21. gh answers with something that is not a list of pull requests, the setting in use: refused")
def _(stack):
    stack.add_remote()
    stack.git("config", SETTING, "layer1")
    code, prompt, err = stack.generate(gh="garbage")
    assert code != 0 and prompt == "", (code, prompt[:300])


@case("22. gh does not answer in time, the setting in use: refused")
def _(stack):
    stack.add_remote()
    stack.git("config", SETTING, "layer1")
    code, prompt, err = stack.generate(gh="slow", env_extra={"AC_REVIEW_GH_SECONDS": "1"})
    assert code != 0 and prompt == "", (code, prompt[:300])
    assert "did not answer" in err, err


@case("23. gh is not installed, the setting in use: refused, and the message says gh was not found")
def _(stack):
    stack.add_remote()
    stack.git("config", SETTING, "layer1")
    code, prompt, err = stack.generate(env_extra={"PATH": stack.path_without_gh()})
    assert code != 0 and prompt == "", (code, prompt[:300], err)
    assert "gh" in err and "not found" in err, err


@case("24. gh is not installed and there is no setting: the fixed list, as on a machine without gh")
def _(stack):
    stack.add_remote()
    code, prompt, err = stack.generate(env_extra={"PATH": stack.path_without_gh()})
    assert code == 0, err
    assert "(base: main)" in prompt, prompt[:600]
    assert "Pull request: GitHub could not be asked, so the fixed list was used" in prompt, prompt[:900]


# ---- The spawn hook regenerates the prompt with no base and must reach the same one. --

@case("25. two runs give the same prompt, byte for byte (the hook and the gate depend on it)")
def _(stack):
    stack.add_remote()
    stack.pull_requests((7, "layer1", stack.sha("layer1"), False))
    first = stack.generate()
    second = stack.generate()
    assert first[0] == 0 and first[1] == second[1], "the prompt must not change between runs"


@case("26. the spawn hook allows the prompt of a stacked pull request")
def _(stack):
    stack.add_remote()
    stack.pull_requests((7, "layer1", stack.sha("layer1"), False))
    code, prompt, err = stack.generate()
    assert code == 0, err
    decision, reason = stack.spawn_hook(prompt)
    assert decision == "ALLOW", reason[:300]


@case("27. the spawn hook refuses a prompt made against another base than the pull request's")
def _(stack):
    stack.add_remote()
    stack.pull_requests((7, "layer1", stack.sha("layer1"), False))
    code, prompt, err = stack.generate("main")
    assert code == 0, err
    decision, reason = stack.spawn_hook(prompt)
    assert decision == "DENY", "a prompt compared with main is not the canonical one here"


@case("28. the pull request gets another base after the prompt was made: the spawn hook refuses")
def _(stack):
    stack.add_remote()
    stack.pull_requests((7, "layer1", stack.sha("layer1"), False))
    code, prompt, err = stack.generate()
    assert code == 0, err
    stack.pull_requests((7, "main", stack.sha("main"), False))
    decision, reason = stack.spawn_hook(prompt)
    assert decision == "DENY", "the hook must not accept a prompt that GitHub no longer defines"


fails = 0
for name, fn in CASES:
    with tempfile.TemporaryDirectory() as tmp:
        try:
            fn(Stack(tmp))
            print(f"ok   {name}")
        except AssertionError as exc:
            fails += 1
            print(f"FAIL {name}\n        {str(exc)[:400]}")
        except Exception as exc:
            fails += 1
            print(f"FAIL {name}\n        {type(exc).__name__}: {str(exc)[:400]}")

print()
print(f"{len(CASES) - fails}/{len(CASES)} cases pass")
sys.exit(1 if fails else 0)
