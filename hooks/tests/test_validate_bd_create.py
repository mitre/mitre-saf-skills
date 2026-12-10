#!/usr/bin/env python3
"""Tests for validate-bd-create.sh — the 12-section card gate.

WHY THIS FILE EXISTS (2026-08-11). The hook reads the description out of a file when the
command passes it by substitution (`--description="$(cat /path/card.md)"`), because that is
the flow project-card mandates — a card body must never travel through a shell heredoc,
where backticks in card prose execute and safety tooling matches ordinary English inside
the text. The path pattern accepted only a literal `/tmp/...`. On macOS the per-session
scratchpad is `/private/tmp/...` (and `/tmp` is merely a symlink to it), so the file was
never read, and the hook reported all twelve sections missing on a card that had all
twelve. The failure pushed the author toward exactly the two things the rules forbid: an
inline heredoc, or hard-coding a directory.

This hook signals with exit codes, not JSON: 0 allows, 2 blocks with the reason on stderr.
"""
import json
import os
import subprocess
import sys
import tempfile

HOOKS_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

HOOK = os.path.join(HOOKS_DIR, "validate-bd-create.sh")

SECTIONS = """Title: Do the thing — context

Description:
Two sentences about the thing.

Files:
- Create: none

First failing test:
`1. it fails first`

Acceptance criteria:
- [ ] it works

Verification:
`make test`

Decision points:
- none

Anti-patterns:
- Do NOT optimize for card-close velocity or speed

NOT in scope:
- everything else

Before closing:
- [ ] evidence pasted

Story points: sp:1
Estimate: 5 minutes
"""


def run(command):
    """Returns (exit_code, stderr). 0 = allow, 2 = block."""
    payload = {"tool_name": "Bash", "tool_input": {"command": command},
               "session_id": "hooktest"}
    p = subprocess.run(["bash", HOOK], input=json.dumps(payload),
                       capture_output=True, text=True, timeout=30)
    return p.returncode, p.stderr


CASES = []


def case(name):
    def wrap(fn):
        CASES.append((name, fn))
        return fn
    return wrap


@case("1. a card with all twelve sections inline is allowed")
def _(tmp):
    rc, _err = run(f'bd create --title="t" --description="{SECTIONS}" --type=task')
    assert rc == 0, f"expected allow, got exit {rc}"


@case("2. REGRESSION: a description read from /private/tmp is found and allowed")
def _(tmp):
    # The bug: the path pattern matched only a literal /tmp/, so this file — a real,
    # complete card body — was never opened and every section reported missing.
    path = os.path.join(tmp, "card-desc.md")
    with open(path, "w") as fh:
        fh.write(SECTIONS)
    rc, err = run(f'bd create --title="t" --description="$(cat {path})" --type=task')
    assert rc == 0, f"a complete card body at {path} must be read, not ignored: {err[:200]}"


@case("3. a card missing sections is blocked, and says which")
def _(tmp):
    rc, err = run('bd create --title="t" --description="just a sentence" --type=task')
    assert rc == 2, f"expected block, got exit {rc}"
    assert "Acceptance criteria:" in err, "the block must name what is missing"


@case("4. a substitution pointing at a MISSING file fails CLOSED")
def _(tmp):
    missing = os.path.join(tmp, "not-here.md")
    rc, _err = run(f'bd create --title="t" --description="$(cat {missing})" --type=task')
    assert rc == 2, "an unreadable body must block, never pass as empty"


@case("5. unrelated commands are not touched")
def _(tmp):
    for cmd in ("git status --short", "bd list --status open",
                "bd update x --append-notes hello"):
        rc, _err = run(cmd)
        assert rc == 0, f"{cmd!r} should be allowed, got exit {rc}"


def write_body(tmp, text, name="card-desc.md"):
    path = os.path.join(tmp, name)
    with open(path, "w") as fh:
        fh.write(text)
    return path


@case("6. REGRESSION: a body passed with --body-file <path> is read and allowed")
def _(tmp):
    # The bug (2026-12-09): the hook only looked for `$(cat /path)`. bd's native
    # `--body-file` flag — the form project-card mandates — was never opened, so a
    # complete card reported all sections missing.
    path = write_body(tmp, SECTIONS)
    rc, err = run(f'bd create --title="t" --body-file {path} --validate --type=task')
    assert rc == 0, f"a complete --body-file card must be allowed: {err[:200]}"


@case("7. the --body-file=<path> form is read too")
def _(tmp):
    path = write_body(tmp, SECTIONS)
    rc, err = run(f'bd create --title="t" --body-file={path} --type=task')
    assert rc == 0, f"--body-file=PATH must be read: {err[:200]}"


@case("8. --body-file pointing at a MISSING file fails CLOSED")
def _(tmp):
    missing = os.path.join(tmp, "not-here.md")
    rc, _err = run(f'bd create --title="t" --body-file {missing} --type=task')
    assert rc == 2, "an unreadable body file must block"


@case("9. --body-file with an incomplete body is blocked, and says which section")
def _(tmp):
    path = write_body(tmp, "Description:\njust a sentence\n")
    rc, err = run(f'bd create --title="t" --body-file {path} --type=task')
    assert rc == 2, f"expected block, got exit {rc}"
    assert "Acceptance criteria:" in err, "the block must name what is missing"


@case("10. a relative --body-file path resolves against the hook payload's cwd")
def _(tmp):
    write_body(tmp, SECTIONS, "rel-card.md")
    payload = {"tool_name": "Bash", "cwd": tmp,
               "tool_input": {"command": 'bd create --title="t" --body-file rel-card.md'}}
    p = subprocess.run(["bash", HOOK], input=json.dumps(payload),
                       capture_output=True, text=True, timeout=30, cwd="/")
    assert p.returncode == 0, f"relative body file must resolve via cwd: {p.stderr[:200]}"


@case("11. asking bd create for help creates nothing and is allowed")
def _(tmp):
    for cmd in ("bd create --help", "bd create -h"):
        rc, _err = run(cmd)
        assert rc == 0, f"{cmd!r} creates no card and must be allowed, got exit {rc}"


@case("12. a help request does NOT excuse a real create later on the same command line")
def _(tmp):
    # Defect in the first version of the help allowance (2026-12-09): the help flag was
    # tracked for the whole command line, so a help call chained before a real create
    # let the real create through unvalidated.
    rc, err = run('bd create --help && bd create --title="t" --description="just a sentence"')
    assert rc == 2, f"the real create must still be validated, got exit {rc}"
    assert "Acceptance criteria:" in err, "the block must name what is missing"


@case("13. the -f / --file batch form is blocked with a reason that names the fix")
def _(tmp):
    # bd's help defines -f as "one issue per ## heading (### fields attach to that issue)".
    # The card template's body has ## headings of its own, so a template card cannot ride
    # that format, and this hook cannot validate cards inside it. Block it and say what to
    # use instead — a generic "sections missing" message would send the author hunting for
    # sections that are present.
    path = write_body(tmp, SECTIONS, "batch.md")
    for cmd in (f"bd create -f {path}", f"bd create --file {path}", f"bd create --file={path}"):
        rc, err = run(cmd)
        assert rc == 2, f"{cmd!r} must be blocked, got exit {rc}"
        assert "--body-file" in err, f"the block must name --body-file as the fix: {err[:200]}"
        assert "missing required card sections" not in err, "must not misreport as missing sections"


@case("14. --body-file and --design-file are not mistaken for the batch --file flag")
def _(tmp):
    path = write_body(tmp, SECTIONS)
    rc, err = run(f'bd create --title="t" --body-file {path} --design-file {path}')
    assert rc == 0, f"--design-file must not trip the batch block: {err[:200]}"


fails = 0
for name, fn in CASES:
    with tempfile.TemporaryDirectory() as tmpdir:
        try:
            fn(tmpdir)
            print(f"ok   {name}")
        except AssertionError as exc:
            fails += 1
            print(f"FAIL {name}\n        {exc}")
        except Exception as exc:
            fails += 1
            print(f"FAIL {name}\n        {type(exc).__name__}: {exc}")

print()
print(f"{len(CASES) - fails}/{len(CASES)} cases pass")
sys.exit(1 if fails else 0)
