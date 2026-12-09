#!/usr/bin/env python3
"""Mutation harness — the mechanical answer to Gate 4.

Gate 4 asks "would this test still pass if the code were broken?" This answers
it by breaking the code, one guard at a time, and checking that the test which
claims to cover that guard actually fails.

PORTING: change the three CONFIG constants and the MUTATIONS table. Everything
below CONFIG is language-agnostic.

Copy to <project>/test/mutate.py (or wherever the project keeps test tooling) —
NOT to a scratch directory. This produces acceptance evidence; if it does not
live in the repo, nobody can re-run your claim.

WHY EACH GUARD EXISTS. Every non-CAUGHT verdict below was a real incident where
an earlier version of this harness made a confident claim about code it had
never touched:

  ANCHOR-AMBIGUOUS  str.replace patches the FIRST match. An anchor that appeared
                    twice mutated one function while the verdict named another.
  INVALID           If the mutation breaks the build the tests never ran, so a
                    red suite proves nothing about coverage.
  CAUGHT-BY-WRONG-TEST
                    "Some test failed" is not evidence THIS behavior is covered;
                    an unrelated test may react to the same edit.
  NO-OP             A replacement identical to the original silently "survives".
  SURVIVED          Genuinely ambiguous: a missing test, OR a mutation that
                    changes no behavior. The report says both out loud.

Only CAUGHT is a pass, and it means the NAMED test failed.
"""
import hashlib
import pathlib
import re
import subprocess
import sys

# ---------------------------------------------------------------- CONFIG ----

REPO = pathlib.Path(__file__).resolve().parent.parent

# Go
BUILD_CMD = ("go", "build", "./...")
TEST_CMD = ("go", "test", "./...", "-count=1")
FAIL_PATTERN = re.compile(r"^\s*--- FAIL:\s+(\S+)")

# Ruby / RSpec
#   BUILD_CMD = ("true",)
#   TEST_CMD = ("bundle", "exec", "rspec", "--format", "progress")
#   FAIL_PATTERN = re.compile(r"^rspec .*# (.+)$")
#
# JS / vitest
#   BUILD_CMD = ("pnpm", "typecheck")
#   TEST_CMD = ("pnpm", "vitest", "run")
#   FAIL_PATTERN = re.compile(r"^\s*(?:×|FAIL)\s+(\S+)")
#
# Python / pytest
#   BUILD_CMD = ("python", "-m", "compileall", "-q", ".")
#   TEST_CMD = ("pytest", "-q")
#   FAIL_PATTERN = re.compile(r"^FAILED\s+(\S+)")

# (name, file relative to REPO, anchor, replacement, test that MUST fail)
#
# Rules learned the hard way:
#   - The anchor must appear EXACTLY once in the file.
#   - The mutation must COMPILE; a build break proves nothing.
#   - Name the specific test, not a package — that is what turns "something
#     failed" into "the guard I claim is covered is covered".
#   - Every guard you add to the code gets a mutation here. A guard nobody
#     mutates is a guard nobody has shown to be tested.
MUTATIONS = [
    # ("pin comparison neutered", "internal/certfetch/run.go",
    #  "case !strings.EqualFold(src.Pin, actual):",
    #  "case false && !strings.EqualFold(src.Pin, actual):",
    #  "TestRun_PinMismatchAborts"),
]

# ------------------------------------------------------------- MACHINERY ----


def digest(path: pathlib.Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def run(*args: str) -> tuple[int, str]:
    p = subprocess.run(args, cwd=REPO, capture_output=True, text=True)
    return p.returncode, p.stdout + p.stderr


def main() -> int:
    if not MUTATIONS:
        print("No mutations defined. Add one per guard — see the header.", file=sys.stderr)
        return 2

    results = []
    for name, rel, old, new, expect in MUTATIONS:
        path = REPO / rel
        before = digest(path)
        backup = path.read_bytes()
        src = path.read_text()

        n = src.count(old)
        if n == 0:
            results.append((name, "ANCHOR-MISSING", "code moved under the harness; re-anchor it"))
            continue
        if n > 1:
            results.append((name, "ANCHOR-AMBIGUOUS",
                            f"{n} matches — the first would be patched and the verdict "
                            "would describe a different site"))
            continue

        mutated = src.replace(old, new, 1)
        if mutated == src:
            results.append((name, "NO-OP", "replacement identical to the original"))
            continue

        path.write_text(mutated)
        try:
            rc, out = run(*BUILD_CMD)
            if rc != 0:
                first = next((l.strip() for l in out.splitlines() if ":" in l), "")
                results.append((name, "INVALID", f"build broke, tests never ran: {first[:80]}"))
                continue

            rc, out = run(*TEST_CMD)
            failed = [m.group(1) for m in
                      (FAIL_PATTERN.match(l) for l in out.splitlines()) if m]
            if rc == 0:
                results.append((name, "SURVIVED",
                                f"nothing failed. Either {expect} is missing/weak, OR this "
                                "mutation changes no behavior — triage before believing either"))
            elif any(f.startswith(expect) for f in failed):
                results.append((name, "CAUGHT", expect))
            else:
                results.append((name, "CAUGHT-BY-WRONG-TEST",
                                f"expected {expect}; actually failed {sorted(set(failed))[:3]}"))
        finally:
            path.write_bytes(backup)
            if digest(path) != before:
                print(f"FATAL: {rel} not restored — repo may be dirty", file=sys.stderr)
                return 2

    width = max(len(n) for n, _, _ in results)
    bad = 0
    for name, verdict, detail in results:
        if verdict != "CAUGHT":
            bad += 1
        print(f"{verdict:22s} {name:{width}s}  {detail}")
    print(f"\n{len(results)} mutations · {len(results) - bad} caught by the EXPECTED test · "
          f"{bad} needing attention")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
