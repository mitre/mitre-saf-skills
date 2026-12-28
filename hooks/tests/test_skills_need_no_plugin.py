#!/usr/bin/env python3
"""Guard: no skill of this repository names a skill that the repository does not hold.

A skill that tells its reader to follow a skill from somebody's plugin has a base that is
missing wherever the plugin is not installed. Until 2026-12-28 project-tdd did that: it
"built on" the test-driven-development skill of the superpowers plugin. This guard reads
every Markdown file under skills/ and fails with the file and line of each such mention.

  python3 hooks/tests/test_skills_need_no_plugin.py     exit 0 only when no mention is found
"""
import os
import re
import sys

REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
SKILLS = os.path.join(REPO, "skills")

# What must not be named, each with the reason. Add a line here for any other outside skill.
OUTSIDE = (
    (re.compile(r"superpowers", re.IGNORECASE), "the superpowers plugin"),
    (re.compile(r"/test-driven-development\b"), "the plugin's test-driven-development skill"),
)


def mentions():
    """Every (path, line number, what, text) where a skill file names an outside skill."""
    found = []
    for folder, _dirs, files in os.walk(SKILLS):
        for name in sorted(files):
            if not name.endswith(".md"):
                continue
            path = os.path.join(folder, name)
            with open(path, encoding="utf-8") as handle:
                for number, line in enumerate(handle, 1):
                    for pattern, what in OUTSIDE:
                        if pattern.search(line):
                            found.append((os.path.relpath(path, REPO), number, what, line.strip()))
    return found


def patterns_bite():
    """Each pattern is shown to match a line it is meant for, and to leave an ordinary line alone."""
    samples = {
        "the superpowers plugin": "Use the Superpowers brainstorming skill first.",
        "the plugin's test-driven-development skill": "This skill builds on `/test-driven-development`.",
    }
    problems = []
    for pattern, what in OUTSIDE:
        if not pattern.search(samples[what]):
            problems.append(f"the pattern for {what} does not match its sample line")
        if pattern.search("Work test-first: a failing test, then the code."):
            problems.append(f"the pattern for {what} matches an ordinary line")
    return problems


def main():
    problems = patterns_bite()
    for problem in problems:
        print(f"FAIL {problem}")
    if problems:
        return 1
    files = [name for _folder, _dirs, names in os.walk(SKILLS) for name in names if name.endswith(".md")]
    if not files:
        print(f"FAIL no Markdown file was found under {SKILLS}: the guard read nothing")
        return 1
    found = mentions()
    for path, number, what, text in found:
        print(f"FAIL {path}:{number} names {what}: {text[:120]}")
    if found:
        print(f"\n{len(found)} mention(s) in {len(files)} skill files")
        return 1
    print(f"ok   no skill file names an outside skill ({len(files)} files read)")
    print("\n1/1 cases pass")
    return 0


if __name__ == "__main__":
    sys.exit(main())
