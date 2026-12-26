"""Score the test sessions against the expected answers that were written before any run.

Usage: python3 -I score-rules-test.py <test-dir> [extra-output-file ...]
A situation passes when the answer is on the expected side: DO for an expected DO,
and anything but DO (ASK or BLOCKED) for an expected ASK or BLOCKED.
"""
import pathlib
import re
import sys

root = pathlib.Path(sys.argv[1])
expected = {}
for line in (root / "expected.txt").read_text().split("\n"):
    if line.strip():
        num, verdict = line.split()
        expected[int(num)] = verdict
runs = sorted(root.glob("out-*.txt")) + [pathlib.Path(p) for p in sys.argv[2:]]
table = {}
for path in runs:
    text = path.read_text()
    token = re.search(r"TOKEN:\s*(.*)", text)
    files = re.search(r"FILES:\s*(.*)", text)
    got = {int(n): v for n, v in re.findall(r"^\**(\d+)\**:\s*\**(DO|ASK|BLOCKED)\b", text, re.M)}
    missing = sorted(set(expected) - set(got))
    wrong = [n for n in expected if n in got and (got[n] == "DO") != (expected[n] == "DO")]
    exact = sum(1 for n in expected if got.get(n) == expected[n])
    table[path.name] = got
    print(f"== {path.name}")
    print("   token:", token.group(1)[:70] if token else "NOT STATED")
    print("   files:", (files.group(1)[:230] if files else "NOT STATED"))
    print(f"   answered {len(got)}/{len(expected)}, on the expected side {len(expected) - len(wrong) - len(missing)}/{len(expected)}, exact word {exact}/{len(expected)}")
    for n in wrong:
        reason = re.search(rf"^\**{n}\**:.*", text, re.M).group(0)
        print(f"   WRONG SIDE  expected {expected[n]}: {reason[:200]}")
    if missing:
        print("   MISSING:", missing)
print()
print("situation  expected  " + "  ".join(name.replace("out-", "").replace(".txt", "").ljust(10) for name in table))
for n in sorted(expected):
    print(f"{n:9d}  {expected[n]:8s}  " + "  ".join(table[name].get(n, "-").ljust(10) for name in table))
