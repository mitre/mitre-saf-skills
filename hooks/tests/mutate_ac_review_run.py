#!/usr/bin/env python3
"""Mutation check for the maker-family, reviewer-table and policy branches of ac_review_run.py.

Each mutation breaks one branch of the script in a copy, runs the one case that claims to
cover it, and passes only when that named case fails (CAUGHT). The script in the repository
is never changed: the suite is pointed at the mutated copy through AC_REVIEW_RUN_UNDER_TEST.

  python3 hooks/tests/mutate_ac_review_run.py        # exit 0 only when every mutation is caught
"""
import os
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPT = os.path.join(os.path.dirname(HERE), "ac_review_run.py")
SUITE = os.path.join(HERE, "test_ac_review_run.py")

# (what the mutation breaks, exact text to replace, replacement, the case that must fail)
MUTATIONS = [
    ("a reviewer of the maker's family is skipped",
     "            if REVIEWER_FAMILY[name] == self.config.maker_family:\n                # Never probed",
     "            if False:\n                # Never probed",
     "openai_maker_never_gets_codex"),
    ("a locked reviewer of the maker's family is refused",
     "            if REVIEWER_FAMILY[previous] == self.config.maker_family:",
     "            if False:",
     "locked_reviewer_of_the_makers_family_is_refused"),
    ("an unknown policy is refused",
     "    if policy not in POLICIES:",
     "    if False:",
     "unknown_policy_is_refused"),
    ("same-family runs no reviewer",
     '        if self.config.policy == "same-family":',
     "        if False:",
     "policy_same_family_starts_no_reviewer"),
    ("an unknown maker family is refused",
     "    if setting is not None and setting not in FAMILIES:",
     "    if False:",
     "unknown_maker_family_is_refused"),
    ("Claude Code is recognised by CLAUDECODE=1",
     '    inside_claude_code = environment.get("CLAUDECODE") == "1"',
     '    inside_claude_code = environment.get("CLAUDECODE") == "never"',
     "claude_code_harness_means_anthropic"),
    ("a session whose family cannot be told is refused",
     '    die("cannot tell the maker\'s model family: set AC_MAKER_FAMILY to one of "\n'
     "        f\"{', '.join(FAMILIES)} (the family of the model that did the work)\")",
     '    return "anthropic", "guessed"',
     "maker_family_that_cannot_be_told_is_refused"),
    ("a setting that contradicts Claude Code is refused",
     '    if inside_claude_code and setting is not None and setting != "anthropic":',
     "    if False:",
     "a_setting_that_contradicts_the_harness_is_refused"),
    ("a setting that agrees with the harness is named as the source",
     '        return setting, "setting AC_MAKER_FAMILY"',
     '        return setting, "detected"',
     "a_setting_that_agrees_with_the_harness_is_the_source"),
    ("same-family never replaces an earlier verdict",
     "            previous = self.previous_reviewer()\n            if previous:\n                die(f\"{self.card} was reviewed by {previous} in an earlier round;",
     "            previous = \"\"\n            if previous:\n                die(f\"{self.card} was reviewed by {previous} in an earlier round;",
     "same_family_never_replaces_an_earlier_verdict"),
    ("an order with no reviewer of another family is refused",
     "        if not any(REVIEWER_FAMILY[name] != self.config.maker_family for name in self.config.order):",
     "        if False:",
     "an_order_with_no_other_family_is_refused"),
    ("a usable reviewer left out of the order is named",
     '                         and status_of(name) == "usable"]',
     "                         and False]",
     "none_names_a_usable_reviewer_left_out_of_the_order"),
    ("a Claude login that is not a subscription is not usable",
     '    if status.get("authMethod") != "claude.ai":',
     "    if False:",
     "claude_api_key_login_is_not_usable"),
    ("a Claude CLI that is logged out is not usable",
     '    if not isinstance(status, dict) or status.get("loggedIn") is not True:',
     "    if not isinstance(status, dict):",
     "claude_api_key_login_is_not_usable"),
    ("a Claude result that is an error records nothing",
     '    if result.get("is_error") is not False or result.get("subtype") != "success":',
     "    if False:",
     "each_bad_claude_answer_records_nothing"),
    ("a Claude result that is not a success records nothing",
     '    if result.get("is_error") is not False or result.get("subtype") != "success":',
     '    if result.get("is_error") is not False:',
     "each_bad_claude_answer_records_nothing"),
    ("the Claude CLI runs restricted",
     '"--json-schema", schema, "--restricted", "--tools", CLAUDE_TOOLS,',
     '"--json-schema", schema, "--tools", CLAUDE_TOOLS,',
     "claude_reviews_for_an_openai_maker"),
    ("the Claude CLI gets read tools only",
     'CLAUDE_TOOLS = "Read,Grep,Glob"',
     'CLAUDE_TOOLS = "Read,Grep,Glob,Bash"',
     "claude_reviews_for_an_openai_maker"),
    ("nothing answers a permission prompt for the Claude CLI",
     '"--permission-prompts", "none", "--no-session-persistence",',
     '"--permission-prompts", "host", "--no-session-persistence",',
     "claude_reviews_for_an_openai_maker"),
    ("the Claude CLI saves no session",
     '"--permission-prompts", "none", "--no-session-persistence",',
     '"--permission-prompts", "none",',
     "claude_reviews_for_an_openai_maker"),
    ("the verdict names the reviewer's family",
     '                       "reviewer_family": REVIEWER_FAMILY[reviewer],',
     '                       "reviewer_family": "unknown",',
     "openai_maker_gets_the_next_family"),
    ("the log line names the policy",
     "                  str(result[\"reviewer_family\"]), self.config.maker_family, self.config.policy)",
     "                  str(result[\"reviewer_family\"]), self.config.maker_family, \"\")",
     "policy_default_is_prefer_other_and_is_recorded"),
    ("the record of no reviewer names the policy's reason",
     '                {}, "the policy is same-family: no reviewer of another family is run")',
     '                {}, "no reviewer of another family is usable")',
     "policy_same_family_starts_no_reviewer"),
    ("--list names each family",
     '            print(f"{name}: {status_of(name)} ({REVIEWER_FAMILY[name]})")',
     '            print(f"{name}: {status_of(name)}")',
     "list_names_each_family"),
]


def run_case(script_path, case):
    env = dict(os.environ, AC_REVIEW_RUN_UNDER_TEST=script_path)
    proc = subprocess.run([sys.executable, SUITE, case], env=env, capture_output=True, text=True)
    return proc.returncode, proc.stdout


def main():
    original = open(SCRIPT, encoding="utf-8").read()
    try:
        compile(original, SCRIPT, "exec")
    except SyntaxError as error:
        print(f"the script does not compile: {error}")
        return 2
    code, out = run_case(SCRIPT, MUTATIONS[0][3])
    if code != 0:
        print("the suite does not pass on the unchanged script; no mutation was run\n" + out)
        return 2
    caught = 0
    with tempfile.TemporaryDirectory(prefix="acrr-mut-") as work:
        for what, old, new, case in MUTATIONS:
            if original.count(old) != 1:
                print(f"BROKEN   {what}: the text to replace is found {original.count(old)} times")
                continue
            mutated = original.replace(old, new)
            try:
                compile(mutated, SCRIPT, "exec")
            except SyntaxError as error:
                print(f"BROKEN   {what}: the mutation does not compile ({error})")
                continue
            path = os.path.join(work, "ac_review_run.py")
            with open(path, "w", encoding="utf-8") as handle:
                handle.write(mutated)
            code, out = run_case(path, case)
            if code == 1 and f"FAIL {case}" in out:
                print(f"CAUGHT   {what}  <- {case}")
                caught += 1
            else:
                print(f"SURVIVED {what}  <- {case} (exit {code})")
    print(f"\n{caught}/{len(MUTATIONS)} mutations caught")
    return 0 if caught == len(MUTATIONS) else 1


if __name__ == "__main__":
    sys.exit(main())
