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
import time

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
        "- Create: a.txt",
        "- Create: b.txt",
        "- Create: sub/notes.txt",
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
printf 'GH_REPO=%s GH_HOST=%s\\n' "${GH_REPO:-}" "${GH_HOST:-}" >> "$GH_STUB_LOG.given"
case "${GH_STUB_MODE:-answer}" in
  # The text the real gh prints for a repository with no remote on GitHub
  # (read from gh 2.107.0 on 2026-12-26).
  notgithub) echo "none of the git remotes configured for this repository point to a known GitHub host. To tell gh about a new GitHub host, please use \`gh auth login\`" >&2; exit 1 ;;
  # A helper process of gh that keeps the output open after gh itself is ended.
  slowchild) trap '' ALRM; sleep 30 & wait ;;
  # A helper that does not end on TERM either: only KILL ends it.
  stubbornchild) trap '' ALRM; (trap '' TERM; exec sleep 30) & wait ;;
  # Answers by the branch name asked for: the file $GH_STUB_ANSWER.<name>, or [].
  byname) name=""; prev=""; for a in "$@"; do [ "$prev" = "--head" ] && name="$a"; prev="$a"; done
          if [ -f "$GH_STUB_ANSWER.$name" ]; then cat "$GH_STUB_ANSWER.$name"; else echo '[]'; fi ;;
  # A notice on the error output while the answer itself is good.
  warns) echo "warning: a newer release of gh is available" >&2
         if [ -f "$GH_STUB_ANSWER" ]; then cat "$GH_STUB_ANSWER"; else echo '[]'; fi ;;
  fails) echo "error connecting to api.github.com" >&2; exit 1 ;;
  garbage) echo 'this is not a list' ;;
  # Like the real gh (a Go program), the slow stand-in ignores SIGALRM: a bare
  # `alarm` before exec does not stop it. Measured 2026-12-26 on `docker events`.
  slow) trap '' ALRM; exec sleep 20 ;;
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

    def commit_file(self, name, text, message):
        """Commit one new file with this text."""
        path = os.path.join(self.repo, name)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w") as fh:
            fh.write(text + "\n")
        self.git("add", name)
        self.git("commit", "-q", "-m", message)

    def add_remote(self, url="https://github.com/example/stack.git"):
        """Give the repository a remote on GitHub, so the branch can have a pull request.

        Nothing connects to it: the stand-in gh answers.
        """
        self.git("remote", "add", "origin", url)

    def pull_requests_named(self, branch, *entries, head=None):
        """What GitHub answers when asked for this branch name (stand-in mode byname)."""
        saved = self.gh_answer
        self.gh_answer = saved + "." + branch
        try:
            self.pull_requests(*entries, head=head)
        finally:
            self.gh_answer = saved

    def pull_requests(self, *entries, head=None):
        """What GitHub answers: (number, base branch, base commit, from a fork) for each.

        The head of every pull request is the commit of layer2 as it is now, unless
        the case names another.
        """
        head = head or self.sha("HEAD")
        answer = []
        for entry in entries:
            number, name, oid, fork = entry[:4]
            # The repository the pull request's branch is in: this one, or a fork.
            head_repository = entry[4] if len(entry) > 4 else ("stranger/stack" if fork else "example/stack")
            answer.append({"number": number, "baseRefName": name, "baseRefOid": oid, "isCrossRepository": fork,
                           "headRefOid": head,
                           "headRepository": {"name": head_repository.split("/")[1], "nameWithOwner": head_repository},
                           "headRepositoryOwner": {"login": head_repository.split("/")[0]}})
        with open(self.gh_answer, "w") as fh:
            json.dump(answer, fh)

    def generate(self, *args, gh=None, env_extra=None, folder=None):
        """Run the generator; return (exit code, prompt, error text)."""
        env = dict(self.env)
        if gh:
            env["GH_STUB_MODE"] = gh
        env.update(env_extra or {})
        proc = subprocess.run(["bash", GEN, CARD] + list(args), cwd=folder or self.repo, env=env,
                              capture_output=True, text=True, timeout=60)
        return proc.returncode, proc.stdout, proc.stderr

    def artifact(self):
        """The diff the reviewer is given."""
        path = os.path.join(self.home, ".claude", "state", "ac-review", f"{CARD}.diff")
        with open(path) as fh:
            return fh.read()

    def gh_was_given(self):
        """The GH_REPO and GH_HOST values the stand-in gh saw, one line for each call."""
        if not os.path.exists(self.gh_log + ".given"):
            return []
        with open(self.gh_log + ".given") as fh:
            return fh.read().splitlines()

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


@case("20. gh fails and there is no setting: refused too, with no fall back to main (found 2026-12-26)")
def _(stack):
    # With gh logged out, a stacked pull request got the artifact against master again:
    # the fault this file exists for, behind one line in the prompt.
    stack.add_remote()
    code, prompt, err = stack.generate(gh="fails")
    assert code != 0, "a base that cannot be read must not be replaced by a guess"
    assert prompt == "", prompt[:300]
    assert "error connecting to api.github.com" in err, err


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
    started = time.time()
    code, prompt, err = stack.generate(gh="slow", env_extra={"AC_REVIEW_GH_SECONDS": "1"})
    waited = time.time() - started
    assert code != 0 and prompt == "", (code, prompt[:300])
    assert "did not answer" in err, err
    assert waited < 10, f"the limit of 1 second did not stop gh: the generator took {waited:.0f} seconds"


@case("23. gh is not installed, the setting in use: refused, and the message says gh was not found")
def _(stack):
    stack.add_remote()
    stack.git("config", SETTING, "layer1")
    code, prompt, err = stack.generate(env_extra={"PATH": stack.path_without_gh()})
    assert code != 0 and prompt == "", (code, prompt[:300], err)
    assert "gh" in err and "not found" in err, err


@case("24. gh is not installed and there is no setting, on a GitHub repository: refused")
def _(stack):
    stack.add_remote()
    code, prompt, err = stack.generate(env_extra={"PATH": stack.path_without_gh()})
    assert code != 0 and prompt == "", (code, prompt[:300], err)
    assert "gh" in err and "not found" in err, err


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


# ---- The setting is a branch name and nothing else (security review, 2026-12-26). -----

@case("29. no branch checked out: a setting written for the name HEAD is not read")
def _(stack):
    stack.git("checkout", "-q", "--detach")
    stack.git("config", "branch.HEAD.gh-merge-base", "layer1")
    code, prompt, err = stack.generate()
    assert code == 0, err
    assert "(base: main)" in prompt, prompt[:600]
    assert "Pull request: not read (no branch is checked out)" in prompt, prompt[:900]
    assert "+from layer one" in stack.artifact(), "the setting must not narrow a detached checkout"


@case("30. the setting holds a revision expression, not a branch name: refused")
def _(stack):
    stack.git("config", SETTING, "HEAD~1")
    stack.append("uncommitted line")
    code, prompt, err = stack.generate()
    assert code != 0, "HEAD~1 is not a branch: it must not become the base"
    assert prompt == "", prompt[:300]
    assert SETTING in err, err


@case("31. a tag with the name of the base branch does not take the place of the branch")
def _(stack):
    stack.git("tag", "layer1", "layer2")
    stack.git("config", SETTING, "layer1")
    code, prompt, err = stack.generate()
    assert code == 0, err
    assert "(base: layer1)" in prompt, prompt[:600]
    assert "+from layer two" in stack.artifact(), "a tag at HEAD must not hide the layer"
    assert "Commits since the base: 1" in prompt, prompt[:800]


@case("32. gh says no remote is on GitHub: the fixed list is used as before, on gh's word, not on the address")
def _(stack):
    # The address is not inspected: a host alias for GitHub has no "github" in it, and gh
    # itself knows which hosts are GitHub.
    stack.add_remote("git@some-alias:group/stack.git")
    code, prompt, err = stack.generate(gh="notgithub")
    assert code == 0, err
    assert len(stack.gh_calls()) == 1, "gh decides whether the repository is on GitHub"
    assert "(base: main)" in prompt, prompt[:600]
    assert "Pull request: not read (gh reports that no remote of this repository is on GitHub)" in prompt, prompt[:900]


@case("33. gh says no remote is on GitHub and the setting is set: refused (the setting is gh's, for a pull request)")
def _(stack):
    stack.add_remote("git@some-alias:group/stack.git")
    stack.git("config", SETTING, "layer1")
    code, prompt, err = stack.generate(gh="notgithub")
    assert code != 0 and prompt == "", (code, prompt[:300])
    assert SETTING in err, err


# ---- The local checkout must BE the pull request (Codex review, 2026-12-26). ----------

@case("34. the local branch is behind the pull request's head on GitHub: refused, with the pull to run")
def _(stack):
    stack.add_remote()
    stack.pull_requests((7, "main", stack.sha("main"), False))   # head: layer2 as pushed
    stack.git("checkout", "-q", "-B", "layer2", "layer1")        # the local branch lost a commit
    code, prompt, err = stack.generate()
    assert code != 0, "a checkout that lacks commits of the pull request must not be reviewed as the pull request"
    assert prompt == "", prompt[:300]
    assert "git pull" in err, err


@case("35. the local branch is ahead of the pull request's head: allowed, the new commit is in the artifact")
def _(stack):
    stack.add_remote()
    stack.pull_requests((7, "layer1", stack.sha("layer1"), False))
    stack.commit("not pushed yet", "one more commit")
    code, prompt, err = stack.generate()
    assert code == 0, err
    diff = stack.artifact()
    assert "+from layer two" in diff and "+not pushed yet" in diff, diff
    assert "Commits since the base: 2" in prompt, prompt[:800]


@case("36. a replacement object for the base commit is not honoured")
def _(stack):
    stack.add_remote()
    stack.pull_requests((7, "main", stack.sha("main"), False))
    # With the replacement honoured, main would look like layer1 and hide layer one.
    stack.git("replace", stack.sha("main"), stack.sha("layer1"))
    code, prompt, err = stack.generate()
    assert code == 0, err
    assert "+from layer one" in stack.artifact(), "a replacement object must not move the base"


@case("37. git finds no common ancestor of the base and HEAD: refused, not replaced by HEAD")
def _(stack):
    stack.add_remote()
    stack.git("checkout", "-q", "--orphan", "island")
    stack.commit("an unrelated history", "island")
    island = stack.sha("island")
    stack.git("checkout", "-q", "layer2")
    stack.pull_requests((7, "island", island, False))
    stack.append("uncommitted line")
    code, prompt, err = stack.generate()
    assert code != 0, "a base with no common ancestor must not become 'uncommitted work only'"
    assert prompt == "", prompt[:300]
    assert "common ancestor" in err, err


@case("38. a tag with the name of the CURRENT branch: GitHub is still asked for the branch name")
def _(stack):
    stack.add_remote()
    stack.pull_requests((7, "layer1", stack.sha("layer1"), False))
    stack.git("tag", "layer2", "layer1")
    code, prompt, err = stack.generate()
    assert code == 0, err
    calls = stack.gh_calls()
    assert len(calls) == 1 and "--head layer2 " in calls[0] + " ", calls
    assert "Base chosen by: the open pull request #7 on GitHub" in prompt, prompt[:800]


@case("39. no branch checked out in a repository with a remote: refused, the pull request cannot be found")
def _(stack):
    stack.add_remote()
    stack.pull_requests((7, "layer1", stack.sha("layer1"), False))
    stack.git("checkout", "-q", "--detach")
    stack.git("update-ref", "refs/remotes/origin/HEAD", "layer1")
    code, prompt, err = stack.generate()
    assert code != 0 and prompt == "", (code, prompt[:300])
    assert "check out" in err, err


# ---- gh is asked for THIS repository, completely, and within the time limit. ---------

@case("40. GH_REPO and GH_HOST of the caller do not reach gh")
def _(stack):
    stack.add_remote()
    stack.pull_requests((7, "layer1", stack.sha("layer1"), False))
    code, prompt, err = stack.generate(env_extra={"GH_REPO": "example/other", "GH_HOST": "other.example.invalid"})
    assert code == 0, err
    assert stack.gh_was_given() == ["GH_REPO= GH_HOST="], stack.gh_was_given()


@case("41. gh is asked for more than its default of 30 pull requests")
def _(stack):
    stack.add_remote()
    code, prompt, err = stack.generate()
    assert code == 0, err
    assert "--limit 1000" in stack.gh_calls()[0], stack.gh_calls()


@case("42. a time limit of 0, of text or below zero is refused at once: it would switch the limit off")
def _(stack):
    stack.add_remote()
    for value in ("0", "never", "-5", "601"):
        started = time.time()
        code, prompt, err = stack.generate(gh="slow", env_extra={"AC_REVIEW_GH_SECONDS": value})
        waited = time.time() - started
        assert code != 0 and prompt == "", (value, code, prompt[:200])
        assert "AC_REVIEW_GH_SECONDS" in err, (value, err)
        assert waited < 10, f"limit '{value}' was taken: the script waited {waited:.0f} seconds"


@case("43. a helper process of gh that keeps the output open does not make the script wait")
def _(stack):
    stack.add_remote()
    started = time.time()
    code, prompt, err = stack.generate(gh="slowchild", env_extra={"AC_REVIEW_GH_SECONDS": "1"})
    waited = time.time() - started
    assert code != 0 and "did not answer" in err, (code, err)
    assert waited < 10, f"the script waited {waited:.0f} seconds for a process gh left behind"


# ---- Agreed by three reviewers (Codex, agy, Grok), 2026-12-26. ------------------------

@case("44. the comparison starts where the two commits GitHub names part, also after a local merge of the base")
def _(stack):
    stack.add_remote()
    stack.commit_file("a.txt", "change A", "A")
    change_a = stack.sha("HEAD")
    stack.commit_file("b.txt", "change B", "B")
    pushed_head = stack.sha("HEAD")
    # The base branch gets A by a cherry-pick, and the developer merges it; the merge is not pushed.
    stack.git("checkout", "-q", "main")
    stack.git("cherry-pick", change_a)
    new_main = stack.sha("main")
    stack.git("checkout", "-q", "layer2")
    stack.git("merge", "-q", "--no-edit", "main")
    stack.pull_requests((7, "main", new_main, False), head=pushed_head)
    code, prompt, err = stack.generate()
    assert code == 0, err
    diff = stack.artifact()
    assert "+++ b/b.txt" in diff, diff
    assert "+++ b/a.txt" in diff, "A is in the pull request on GitHub; the local merge must not remove it:\n" + diff


@case("45. run from a folder inside the repository: the same artifact as from its top folder")
def _(stack):
    stack.add_remote()
    stack.commit_file("sub/notes.txt", "notes of layer two", "notes")
    stack.pull_requests((7, "layer1", stack.sha("layer1"), False))
    code, prompt, err = stack.generate()
    assert code == 0, err
    from_top = stack.artifact()
    code, prompt, err = stack.generate(folder=os.path.join(stack.repo, "sub"))
    assert code == 0, err
    assert stack.artifact() == from_top, "listed files were left out when the script ran in a subfolder"
    assert "+++ b/shared.txt" in from_top and "+++ b/sub/notes.txt" in from_top, from_top


@case("46. the branch has another name on GitHub: the pull request is asked for by that name")
def _(stack):
    stack.add_remote()
    stack.git("branch", "-m", "layer2", "review")
    stack.git("update-ref", "refs/remotes/origin/layer2", "HEAD")
    stack.git("config", "push.default", "upstream")
    stack.git("config", "branch.review.remote", "origin")
    stack.git("config", "branch.review.merge", "refs/heads/layer2")
    stack.pull_requests((7, "layer1", stack.sha("layer1"), False))
    code, prompt, err = stack.generate()
    assert code == 0, err
    calls = stack.gh_calls()
    assert len(calls) == 1 and "--head layer2 " in calls[0] + " ", calls
    assert "Base chosen by: the open pull request #7 on GitHub" in prompt, prompt[:800]


@case("47. a pull request from the developer's own fork (origin is the fork) is this branch's")
def _(stack):
    stack.add_remote("https://github.com/me/stack.git")
    stack.pull_requests((7, "layer1", stack.sha("layer1"), True, "me/stack"))
    code, prompt, err = stack.generate()
    assert code == 0, err
    assert "Base chosen by: the open pull request #7 on GitHub" in prompt, prompt[:800]
    assert "+from layer one" not in stack.artifact()


@case("48. a notice from gh on its error output does not spoil a good answer")
def _(stack):
    stack.add_remote()
    stack.pull_requests((7, "layer1", stack.sha("layer1"), False))
    code, prompt, err = stack.generate(gh="warns")
    assert code == 0, err
    assert "Base chosen by: the open pull request #7 on GitHub" in prompt, prompt[:800]


@case("49. a base on the command line with no common ancestor with HEAD: refused, not 'uncommitted work only'")
def _(stack):
    stack.git("checkout", "-q", "--orphan", "island")
    stack.commit("an unrelated history", "island")
    stack.git("checkout", "-q", "layer2")
    stack.append("uncommitted line")
    code, prompt, err = stack.generate("island")
    assert code != 0 and prompt == "", (code, prompt[:300])
    assert "common ancestor" in err, err


# ---- Which pull request is this branch's (Codex, 2026-12-26, after the fixes above). --

@case("50. the branch pushes to its own name but tracks another: the tracked branch's pull request is found")
def _(stack):
    stack.add_remote()
    stack.git("branch", "-m", "layer2", "review")
    stack.git("update-ref", "refs/remotes/origin/feature", "HEAD")
    stack.git("config", "push.default", "current")
    stack.git("config", "branch.review.remote", "origin")
    stack.git("config", "branch.review.merge", "refs/heads/feature")
    stack.pull_requests_named("feature", (7, "layer1", stack.sha("layer1"), False))
    code, prompt, err = stack.generate(gh="byname")
    assert code == 0, err
    asked = [call.split("--head ", 1)[1].split(" ", 1)[0] for call in stack.gh_calls()]
    assert sorted(asked) == ["feature", "review"], asked
    assert "Base chosen by: the open pull request #7 on GitHub" in prompt, prompt[:800]
    assert "+from layer one" not in stack.artifact()


@case("51. a pull request under the branch's own name decides: the tracked branch is not asked for")
def _(stack):
    stack.add_remote()
    stack.git("branch", "-m", "layer2", "review")
    stack.git("update-ref", "refs/remotes/origin/feature", "HEAD")
    stack.git("config", "push.default", "current")
    stack.git("config", "branch.review.remote", "origin")
    stack.git("config", "branch.review.merge", "refs/heads/feature")
    stack.pull_requests_named("feature", (7, "main", stack.sha("main"), False))
    stack.pull_requests_named("review", (8, "layer1", stack.sha("layer1"), False))
    code, prompt, err = stack.generate(gh="byname")
    assert code == 0, err
    asked = [call.split("--head ", 1)[1].split(" ", 1)[0] for call in stack.gh_calls()]
    assert asked == ["review"], asked
    assert "Base chosen by: the open pull request #8 on GitHub" in prompt, prompt[:800]


@case("52. the remote fetches from upstream and pushes to the fork: the fork is the branch's repository")
def _(stack):
    stack.add_remote("https://github.com/example/stack.git")
    stack.git("remote", "set-url", "--push", "origin", "https://github.com/me/stack.git")
    # Upstream has a pull request from a branch of the same name in upstream itself: not this branch's.
    stack.pull_requests((5, "main", stack.sha("main"), False, "example/stack"),
                        (7, "layer1", stack.sha("layer1"), True, "me/stack"))
    code, prompt, err = stack.generate()
    assert code == 0, err
    assert "Base chosen by: the open pull request #7 on GitHub" in prompt, prompt[:800]
    assert "+from layer one" not in stack.artifact()


@case("53. a helper of gh that ends only on KILL does not make the script wait")
def _(stack):
    stack.add_remote()
    started = time.time()
    code, prompt, err = stack.generate(gh="stubbornchild", env_extra={"AC_REVIEW_GH_SECONDS": "1"})
    waited = time.time() - started
    assert code != 0 and "did not answer" in err, (code, err)
    assert waited < 10, f"the script waited {waited:.0f} seconds for a helper that ignores TERM"


@case("54. the setting holds HEAD: refused, although origin/HEAD exists (it is not a branch name)")
def _(stack):
    stack.git("update-ref", "refs/remotes/origin/HEAD", "layer1")
    stack.git("config", SETTING, "HEAD")
    code, prompt, err = stack.generate()
    assert code != 0 and prompt == "", (code, prompt[:300])
    assert SETTING in err, err


@case("55. gh gives as many pull requests as were asked for: the list may be cut short, so refused")
def _(stack):
    stack.add_remote()
    stack.pull_requests(*[(number, "main", stack.sha("main"), True) for number in range(1, 1001)])
    code, prompt, err = stack.generate()
    assert code != 0 and prompt == "", (code, prompt[:300])
    assert "cut short" in err, err


@case("56. a file the pull request changes and the working tree undoes: the prompt names it")
def _(stack):
    stack.add_remote()
    stack.commit_file("a.txt", "change A", "A")
    stack.commit_file("b.txt", "change B", "B")
    stack.pull_requests((7, "layer1", stack.sha("layer1"), False))
    os.remove(os.path.join(stack.repo, "a.txt"))        # undone locally, not committed
    code, prompt, err = stack.generate()
    assert code == 0, err
    assert "+++ b/a.txt" not in stack.artifact(), "the working tree is what is reviewed"
    section = prompt.split("## In the pull request on GitHub, and not in this artifact", 1)
    assert len(section) == 2, "the prompt has no section for work the working tree undoes"
    listed = section[1].split("##", 1)[0]
    assert "\na.txt\n" in listed, listed
    assert "b.txt" not in listed and "shared.txt" not in listed, listed


@case("57. nothing undone: that section is there and names no file")
def _(stack):
    stack.add_remote()
    stack.commit_file("a.txt", "change A", "A")
    stack.pull_requests((7, "layer1", stack.sha("layer1"), False))
    code, prompt, err = stack.generate()
    assert code == 0, err
    section = prompt.split("## In the pull request on GitHub, and not in this artifact", 1)
    assert len(section) == 2, prompt[:900]
    listed = section[1].split("##", 1)[0]
    assert "a.txt" not in listed and "shared.txt" not in listed, listed


# ---- Last round (agy and Codex, 2026-12-26). ------------------------------------------

@case("58. a layer made from the layer below tracks it: the layer's own pull request is used, not the lower one")
def _(stack):
    stack.add_remote()
    stack.git("update-ref", "refs/remotes/origin/layer1", "layer1")
    stack.git("config", "branch.layer2.remote", "origin")
    stack.git("config", "branch.layer2.merge", "refs/heads/layer1")
    # Both pull requests have the base main; the lower layer's has the lower number.
    stack.pull_requests_named("layer1", (6, "main", stack.sha("main"), False), head=stack.sha("layer1"))
    stack.pull_requests_named("layer2", (7, "main", stack.sha("main"), False))
    code, prompt, err = stack.generate(gh="byname")
    assert code == 0, err
    assert "Base chosen by: the open pull request #7 on GitHub" in prompt, prompt[:800]
    asked = [call.split("--head ", 1)[1].split(" ", 1)[0] for call in stack.gh_calls()]
    assert asked == ["layer2"], asked


@case("59. two open pull requests of the branch with the SAME base: refused, the lower number is not taken")
def _(stack):
    stack.add_remote()
    stack.pull_requests((4, "main", stack.sha("main"), False), (9, "main", stack.sha("main"), False))
    code, prompt, err = stack.generate()
    assert code != 0 and prompt == "", (code, prompt[:300])
    assert "#4" in err and "#9" in err, err


@case("60. the pull request renames a file and the working tree puts the old name back: the prompt names it")
def _(stack):
    stack.add_remote()
    stack.commit_file("a.txt", "\n".join(f"line {n} of a file long enough to be seen as renamed" for n in range(30)), "add a.txt")
    base = stack.sha("HEAD")
    stack.git("mv", "a.txt", "b.txt")
    stack.git("commit", "-q", "-m", "rename a.txt to b.txt")
    stack.pull_requests((7, "layer1", base, False))
    stack.git("restore", "--source=" + base, "--staged", "--worktree", "--", "a.txt")
    code, prompt, err = stack.generate()
    assert code == 0, err
    listed = prompt.split("## In the pull request on GitHub, and not in this artifact", 1)[1].split("##", 1)[0]
    assert "\na.txt\n" in listed, "the restored old name is not named:" + listed


@case("61. the reviewer judges ordinary use; deliberate misuse is a note, not a FAIL (the owner, 2026-12-28)")
def _(stack):
    code, prompt, err = stack.generate()
    assert code == 0, err
    task = prompt.split("## Your task", 1)[1].split("## Your verdict artifact", 1)[0]
    for needed in ("Judge each criterion in ordinary use",
                   "does not make a criterion FAIL",
                   "unless the criterion itself says",
                   "NOTE, deliberate misuse:",
                   "do not change a verdict"):
        assert needed in task, f"the task section lacks: {needed!r}"
    # The rule stands before the list of what to report, so it governs every verdict.
    assert task.index("Judge each criterion in ordinary use") < task.index("Then report:"), task[:900]
    # It does not soften the rest: ambiguity still fails.
    assert "Default to FAIL when evidence is ambiguous" in prompt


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
