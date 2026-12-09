#!/usr/bin/env python3
"""Self-test for the mutation harness — run it after porting to a new project.

A tool whose job is detecting false confidence is worthless if its own guards
are silently broken. Each control is a mutation the harness MUST classify as a
problem. If any comes back CAUGHT, its verdicts cannot be trusted.

Porting: point the four controls at real files and real guards in the new
project. Keep the shapes — one ambiguous anchor, one build breaker, one correct
guard attributed to an unrelated test, one stale anchor.


A tool whose job is detecting false confidence is worthless if its own guards
are silently broken. Each control below is a mutation the harness MUST classify
as a problem rather than as CAUGHT. If any control comes back CAUGHT, the
harness is lying and its results cannot be trusted.
"""
import importlib.util
import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("mutate", HERE / "mutate.py")
mutate = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mutate)

# Controls are project-specific: each must reference a real file and a real
# guard in THIS project. Replace them when porting — the point is that every
# control must come back flagged, never CAUGHT.
CONTROLS = [
    # An anchor that genuinely appears more than once in the file.
    ("control: ambiguous anchor", "internal/certfetch/anchors.go",
     "\tif err != nil {", "\tif false {", "TestVerifyInstalled_MismatchIsAHardFailure",
     "ANCHOR-AMBIGUOUS"),
    # Syntactically invalid Go — the tests can never run.
    ("control: build breaker", "internal/certfetch/httpsonly.go",
     '\tif u.Scheme != "https" {', "\tthis is not go syntax {",
     "TestFetcher_RejectsPlainHTTPURL", "INVALID"),
    # A real guard, but attributed to a test that has nothing to do with it.
    ("control: wrong expected test", "internal/certfetch/httpsonly.go",
     '\tif u.Scheme != "https" {', '\tif false && u.Scheme != "https" {',
     "TestParse_RejectsUnsafeFamily", "CAUGHT-BY-WRONG-TEST"),
    # An anchor that no longer exists in the source.
    ("control: stale anchor", "internal/certfetch/run.go",
     "\tif somethingThatWasDeletedLongAgo {", "\tif false {",
     "TestRun_WritesAnchorsAndFingerprints", "ANCHOR-MISSING"),
]

mutate.MUTATIONS = [(n, f, o, m, e) for n, f, o, m, e, _ in CONTROLS]
expected = [want for *_, want in CONTROLS]

print("Running harness self-test — every control must be flagged, none may be CAUGHT.\n")
results = []
import io, contextlib

buf = io.StringIO()
with contextlib.redirect_stdout(buf):
    mutate.main()
out = buf.getvalue()

ok = True
for (name, *_), want in zip(CONTROLS, expected):
    line = next((l for l in out.splitlines() if name in l), "")
    got = line.split()[0] if line else "NO-RESULT"
    verdict = "ok" if got == want else "HARNESS BROKEN"
    if got != want:
        ok = False
    print(f"  {verdict:15s} {name:32s} want {want:22s} got {got}")

print("\nharness self-test: " + ("PASS — all guards fire" if ok else "FAIL — do not trust its verdicts"))
sys.exit(0 if ok else 1)
