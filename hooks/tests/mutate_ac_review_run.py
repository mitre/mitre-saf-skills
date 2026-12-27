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
     "            if REVIEWERS[name].family == self.config.maker_family:\n                # Never probed",
     "            if False:\n                # Never probed",
     "openai_maker_never_gets_codex"),
    ("a locked reviewer of the maker's family is refused",
     "            if REVIEWERS[previous].family == self.config.maker_family:",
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
     "        if not any(REVIEWERS[name].family != self.config.maker_family for name in self.config.order):",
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
    ("a Claude result with the error flag records nothing",
     '    if result.get("is_error") is not False or result.get("subtype") != "success":',
     '    if result.get("subtype") != "success":',
     "each_bad_claude_answer_records_nothing"),
    ("a Claude result that is not a success records nothing",
     '    if result.get("is_error") is not False or result.get("subtype") != "success":',
     '    if result.get("is_error") is not False:',
     "each_bad_claude_answer_records_nothing"),
    ("the Claude CLI runs restricted",
     '"--json-schema", schema, "--restricted", "--safe-mode",',
     '"--json-schema", schema, "--safe-mode",',
     "claude_reviews_for_an_openai_maker"),
    ("the Claude CLI loads no instruction file",
     '"--json-schema", schema, "--restricted", "--safe-mode",',
     '"--json-schema", schema, "--restricted",',
     "claude_reviews_for_an_openai_maker"),
    ("AC_CLAUDE_MODEL must be a Claude model",
     'if reviewer == "claude" and not CLAUDE_MODEL_NAME.fullmatch(self.config.claude_model):',
     'if reviewer == "agy" and not CLAUDE_MODEL_NAME.fullmatch(self.config.claude_model):',
     "claude_model_setting_must_be_a_claude_model"),
    ("the whole AC_CLAUDE_MODEL value is checked",
     'if reviewer == "claude" and not CLAUDE_MODEL_NAME.fullmatch(self.config.claude_model):',
     'if reviewer == "claude" and not CLAUDE_MODEL_NAME.match(self.config.claude_model):',
     "claude_model_setting_must_be_a_claude_model"),
    ("a model that is not a Claude model records nothing",
     '(claude_answer(raw_path, answer) or claude_foreign_models(raw_path))',
     '(claude_answer(raw_path, answer))',
     "each_bad_claude_answer_records_nothing"),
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
     '                       "reviewer_family": REVIEWERS[reviewer].family,',
     '                       "reviewer_family": "unknown",',
     "openai_maker_gets_the_next_family"),
    ("the log line names the policy",
     "                         self.config.policy))\n        print(f\"ac-review-run: {result['reviewer']}",
     "                         \"\"))\n        print(f\"ac-review-run: {result['reviewer']}",
     "policy_default_is_prefer_other_and_is_recorded"),
    ("the record of no reviewer names the policy's reason",
     '                {}, "the policy is same-family: no reviewer of another family is run")',
     '                {}, "no reviewer of another family is usable")',
     "policy_same_family_starts_no_reviewer"),
    ("--list names each family",
     '            print(f"{name}: {status_of(name)} ({REVIEWERS[name].family})")',
     '            print(f"{name}: {status_of(name)}")',
     "list_names_each_family"),
    ("a Claude login check that hangs is reported",
     'code, report = output_of(["claude", "auth", "status"], merge_stderr=False)\n    if code is None:\n        return "not responding"',
     'code, report = output_of(["claude", "auth", "status"], merge_stderr=False)\n    if code is None:\n        return "usable"',
     "a_claude_login_check_that_hangs_is_cut_off"),
    ("a Claude login answer that is not JSON is no login",
     '    except ValueError:\n        return "not logged in"\n    if not isinstance(status, dict)',
     '    except ValueError:\n        return "usable"\n    if not isinstance(status, dict)',
     "claude_api_key_login_is_not_usable"),
    ("Claude output with no result event is named",
     '    if result is None:\n        return "the Claude CLI\'s output has no result event"',
     '    if result is None:\n        return "the output is odd"',
     "each_bad_claude_answer_records_nothing"),
    ("a Claude result with no structured answer is named",
     "    if not isinstance(structured, dict):",
     "    if False:",
     "each_bad_claude_answer_records_nothing"),
    ("the Claude CLI gets the schema without its dialect line",
     '        document.pop("$schema", None)\n',
     "",
     "claude_reviews_for_an_openai_maker"),
    ("the artifacts are hashed again after the review",
     "        if tuple(sha256_file(path) for path in artifacts) != (self.crit_sha, self.diff_sha):",
     "        if False:",
     "artifacts_altered_during_the_review_record_nothing"),
    ("the verdict says who checked the hashes",
     'else "runner"),',
     'else "reviewer and runner"),',
     "claude_reviews_for_an_openai_maker"),
    ("the record of none names reviewer none",
     '"usable_left_out": self.left_out, "reviewer": "none", "reviewer_family": "none",',
     '"usable_left_out": self.left_out,',
     "the_record_of_none_is_complete_and_logged"),
    ("the record of none has its log line",
     '        self.append_log(("NONE", self.diff_sha, "none", self.crit_sha, "", "", "none",\n                         self.config.maker_family, self.config.policy))\n',
     "",
     "the_record_of_none_is_complete_and_logged"),
    ("a line of none in the log names no reviewer",
     '                            if line and not line.startswith("NONE\\t")]',
     "                            if line]",
     "a_round_of_none_locks_no_reviewer"),
    ("the table decides how a reviewer is run",
     "        run_it: Callable[[str, str], Outcome] = getattr(self, REVIEWERS[reviewer].command)",
     "        run_it: Callable[[str, str], Outcome] = self.run_codex",
     "openai_maker_gets_the_next_family"),
    ("the table decides whether a reviewer is usable",
     "    return REVIEWERS[name].usable()",
     "    return codex_status()",
     "list_reports_each_reviewer"),
    ("a Claude output line that is cut off is skipped, not a crash",
     "            events = json.loads(line)\n        except ValueError:",
     "            events = json.loads(line)\n        except KeyError:",
     "each_bad_claude_answer_records_nothing"),
    ("the last Claude event must be a result",
     '                and events[-1].get("type") == "result":',
     '                and events[-1].get("type") != "never":',
     "each_bad_claude_answer_records_nothing"),
    ("the last Claude event must be an object",
     "        if isinstance(events, list) and events and isinstance(events[-1], dict) \\",
     "        if isinstance(events, list) and events \\",
     "each_bad_claude_answer_records_nothing"),
    ("the criteria artifact is hashed again after the review",
     "        if tuple(sha256_file(path) for path in artifacts) != (self.crit_sha, self.diff_sha):",
     "        if sha256_file(artifacts[1]) != self.diff_sha:",
     "criteria_altered_during_the_review_record_nothing"),
    ("the diff artifact is hashed again after the review",
     "        if tuple(sha256_file(path) for path in artifacts) != (self.crit_sha, self.diff_sha):",
     "        if sha256_file(artifacts[0]) != self.crit_sha:",
     "artifacts_altered_during_the_review_record_nothing"),
    ("an empty Claude event list is no result, not a crash",
     "        if isinstance(events, list) and events and isinstance(events[-1], dict) \\",
     "        if isinstance(events, list) and isinstance(events[-1], dict) \\",
     "each_bad_claude_answer_records_nothing"),
    ("a Claude model list that is not an object names no model",
     '    return ",".join(sorted(usage)) if isinstance(usage, dict) else ""',
     '    return ",".join(sorted(usage)) if usage else ""',
     "each_bad_claude_answer_records_nothing"),
    ("a failed Claude login check is not a login",
     '    if code != 0:\n        return "not logged in"\n    try:\n        status = json.loads(report)',
     '    try:\n        status = json.loads(report)',
     "claude_api_key_login_is_not_usable"),
    ("agy is of the google family",
     '    "agy": Reviewer("google", agy_status, "run_agy", True),',
     '    "agy": Reviewer("openai", agy_status, "run_agy", True),',
     "google_maker_skips_agy"),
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
    whole = subprocess.run([sys.executable, SUITE], capture_output=True, text=True)
    if whole.returncode != 0:
        print("the suite does not pass on the unchanged script; no mutation was run\n"
              + whole.stdout[-3000:])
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
