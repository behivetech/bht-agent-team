"""Codex run on this computer is started with a short list of environment variables, a command it runs inherits less,
and web search is off there as in the container. Every value here is made up, and only names are compared or printed.
Nothing talks to GitHub or Codex: the program is a fake that writes down which of the names it is asked about are set.
Run: python3 -I -m unittest discover -s tests"""
import os, pathlib, sys, tempfile, unittest
from unittest import mock

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from test_scripts import cr, real_host_sandbox_problem  # noqa: E402
from test_second_opinion import Harness, profile  # noqa: E402

PASSED = ("PATH", "HOME", "LANG", "TMPDIR", "USER", "LOGNAME", "TERM", "LC_ALL", "LC_MESSAGES", "CODEX_HOME",
          "CODEX_API_KEY", "CODEX_ACCESS_TOKEN", "OPENAI_ORGANIZATION", "OPENAI_PROJECT", "HTTP_PROXY", "HTTPS_PROXY",
          "ALL_PROXY", "NO_PROXY", "http_proxy", "https_proxy", "all_proxy", "no_proxy", "CODEX_CA_CERTIFICATE",
          "SSL_CERT_FILE", "SSL_CERT_DIR")
HELD_BACK = ("GH_TOKEN", "GITHUB_TOKEN", "OPENAI_API_KEY", "OPENAI_BASE_URL", "CODEX_REFRESH_TOKEN_URL_OVERRIDE",
             "CODEX_REVOKE_TOKEN_URL_OVERRIDE", "NPM_TOKEN", "AWS_SECRET_ACCESS_KEY", "ANTHROPIC_API_KEY", "SSH_AUTH_SOCK",
             "NODE_OPTIONS", "BHT_PROBE_MARKER", "SECOND_OPINION_CODEX_ENV", "MY_PROVIDER_KEY")


def made_up(*names, **more):
    """An environment in which every name has a made-up value; PATH and HOME stay usable."""
    env = {name: "made-up" for name in names}
    env.update(PATH="/usr/bin:/bin", HOME=tempfile.gettempdir(), **more)
    return env


class WhatCodexIsStartedWith(unittest.TestCase):
    def test_the_list_is_exactly_this(self):
        with mock.patch.dict(os.environ, made_up(*PASSED, *HELD_BACK, SECOND_OPINION_CODEX_ENV=""), clear=True):
            self.assertEqual(sorted(cr.codex_env()), sorted(PASSED))

    def test_a_listed_name_is_added_and_the_github_tokens_never_are(self):
        env = made_up("GH_TOKEN", "GITHUB_TOKEN", "OPENAI_BASE_URL", "MY_PROVIDER_KEY", "NOT_LISTED",
                      SECOND_OPINION_CODEX_ENV="MY_PROVIDER_KEY, GH_TOKEN GITHUB_TOKEN,OPENAI_BASE_URL bad-name")
        with mock.patch.dict(os.environ, env, clear=True):
            self.assertEqual(sorted(cr.codex_env()), ["HOME", "MY_PROVIDER_KEY", "OPENAI_BASE_URL", "PATH"])

    def test_the_command_s_list_is_its_own(self):
        with mock.patch.dict(os.environ, made_up("GH_TOKEN", "A_NAME", "B_NAME", SECOND_OPINION_CODEX_ENV="A_NAME",
                                                 SECOND_OPINION_COMMAND_ENV="B_NAME GH_TOKEN"), clear=True):
            self.assertEqual(sorted(cr.command_env()), ["B_NAME", "GH_TOKEN", "HOME", "PATH"])
            self.assertEqual(sorted(cr.codex_env()), ["A_NAME", "HOME", "PATH"])

    def test_the_program_run_codex_starts_gets_that_list_and_not_this_process_s(self):
        """Through the real run_codex: the fake program is asked about each made-up name, one at a time."""
        with tempfile.TemporaryDirectory() as tmp:
            binary, seen = os.path.join(tmp, "codex"), os.path.join(tmp, "names")
            checks = "".join(f'[ -n "${{{name}+set}}" ] && echo {name} >> "{seen}"\n' for name in PASSED + HELD_BACK)
            with open(binary, "w") as f:
                f.write("#!/bin/sh\ncat > /dev/null\n" + checks + "exit 0\n")
            os.chmod(binary, 0o755)
            with mock.patch.dict(os.environ, made_up(*PASSED, *HELD_BACK), clear=True):
                code, _, _ = cr.run_codex(binary, "full", tmp, "p", os.path.join(tmp, "s"), os.path.join(tmp, "o"), "b")
            self.assertEqual(code, 0)
            with open(seen) as f:
                got = f.read().split()
        self.assertEqual(sorted(got), sorted(PASSED))


class Pins(unittest.TestCase):
    def holds(self, cmd, pins):
        self.assertTrue(any(cmd[i:i + len(pins)] == pins for i in range(len(cmd))), pins)

    def test_the_pins(self):
        self.assertEqual(cr.CODEX_PINS, ["-c", 'approval_policy="never"', "-c", 'web_search="disabled"'])
        self.assertEqual(cr.HOST_ENV_PINS, ["-c", 'shell_environment_policy={inherit="core",ignore_default_excludes=false}',
                                            "-c", "features.shell_snapshot=false", "-c", "features.shell_snapshot_v2=false",
                                            "-c", "allow_login_shell=false"])

    def test_the_host_run_has_both_lists_and_the_container_run_is_unchanged(self):
        host = cr.host_sandbox(tempfile.gettempdir())
        self.holds(host, cr.CODEX_PINS)
        self.holds(host, cr.HOST_ENV_PINS)
        self.assertEqual(host.count('approval_policy="never"'), 1)
        container = cr.container_command("n", "/e", "/a", False)
        self.holds(container, cr.CODEX_PINS)
        for pin in cr.HOST_ENV_PINS[1::2]:
            self.assertNotIn(pin, container)


class TheDocsSayWhatStaysOpen(unittest.TestCase):
    LIMIT = ("On macOS a command can still ask the system for the environment that other programs of your account were "
             "started with, your session's included, and no setting here stops that. If your session holds tokens, use "
             "the container.")

    # The pages that say the limit in other words, each with the words it uses.
    REWORDED = {
        "docs/review-and-compliance.md":
            "on macOS a command can still ask the system for the environment that your other programs were started with, "
            "your session's included, and no setting here stops that (if your session holds tokens, use the container)",
        "plugins/bht-team-extras/skills/extras-scripts/SKILL.md":
            "on macOS a command can still ask the system for the environment that the account's other programs were "
            "started with, the session's included, and no setting here stops that (a session that holds tokens needs "
            "the container)",
        "plugins/bht-team-extras/scripts/codex-review.py":
            "On macOS it can still ask the system for the starting environment of this account's other programs, this "
            "session's included, and no setting here stops that.",
    }

    def test_every_text_about_the_run_without_the_container_names_the_limit(self):
        root = pathlib.Path(__file__).resolve().parent.parent
        exact = ("PRIVACY.md",
                 "plugins/bht-team/skills/setup-guides/guides/second-opinion.md",
                 "plugins/bht-team/skills/setup-project/ask-list.md",
                 "plugins/bht-team/skills/setup-project/questions.md",
                 "plugins/bht-team/templates/bht-profile.md.template",
                 "plugins/bht-team/templates/bht-profile.schema.json",
                 "plugins/bht-team-extras/scripts/codex-review.sh")
        for page, words in {**dict.fromkeys(exact, self.LIMIT), **self.REWORDED}.items():
            # One line, without the indent or the comment mark that a wrapped line starts with.
            text = " ".join(line.lstrip("# ") for line in (root / page).read_text(encoding="utf-8").splitlines())
            self.assertIn(words, text, page)


class TheProbeLooksAtTheEnvironment(unittest.TestCase):
    def probe(self, answer):
        calls = []

        def run_(cmd, **kw):
            calls.append((cmd, kw))
            return cr.subprocess.CompletedProcess(cmd, 0, answer, "")
        with mock.patch.object(cr, "fenced_paths", lambda canary: ["/t/canary"]), \
                mock.patch.dict(os.environ, made_up("GH_TOKEN", "CODEX_API_KEY"), clear=True):
            return real_host_sandbox_problem("/nowhere/codex", "/t/tree", "/t/canary", run_=run_), calls[0]

    def test_the_marker_is_added_after_the_short_list(self):
        problem, (cmd, kw) = self.probe("read denied env:clean")
        self.assertIsNone(problem)
        self.assertEqual(sorted(kw["env"]), ["BHT_PROBE_MARKER", "CODEX_API_KEY", "CODEX_HOME", "HOME", "PATH"])
        self.assertIsNone(cr.re.search("KEY|SECRET|TOKEN", cr.ENV_MARKER))  # Codex's default excludes would hide it
        self.assertIn(cr.HOST_ENV_PINS[1], cmd)

    def test_an_inherited_marker_skips_with_its_own_line(self):
        problem, _ = self.probe("read denied env:leaked")
        self.assertIn("would inherit this session's environment variables", problem)
        self.assertIn("Nothing was sent", problem)
        self.assertIn("`secondOpinion.container`", problem)
        self.assertIn("would still not mean no token can be reached", problem)

    def test_a_fence_that_fails_too_is_reported_as_the_fence(self):
        problem, _ = self.probe("read read env:leaked")
        self.assertIn("sandbox does not hold", problem)

    def test_the_shell_answers_in_one_word_without_the_name_or_the_value(self):
        for env, word in (({}, "env:clean"), ({cr.ENV_MARKER: "made-up-value"}, "env:leaked"), ({cr.ENV_MARKER: ""}, "env:leaked")):
            out = cr.subprocess.run(["/bin/sh", "-c", cr.HOST_PROBE, "sh"], capture_output=True, text=True,
                                    env=dict(env, PATH="/usr/bin:/bin")).stdout
            self.assertEqual(out, word)


class SigningIn(Harness):
    def test_a_failed_sign_in_says_what_to_set_and_names_no_value(self):
        secret = "sk-" + "made0up1" * 5
        env = {"OPENAI_API_KEY": secret, "OPENAI_BASE_URL": "https://made-up.example"}
        with mock.patch.object(cr, "run_codex", lambda *a: (1, "", "401 Unauthorized\n")):
            code, out = self.go(profile("codex"), env=env)
        self.assertEqual(code, 3, out)
        first = out.splitlines()[0]
        self.assertTrue(first.startswith("CODEX: skipped: not signed in (exit 1)."), out)
        for said in ("CODEX_API_KEY", "SECOND_OPINION_CODEX_ENV", "`codex exec` does not sign in with OPENAI_API_KEY",
                     "OPENAI_BASE_URL"):
            self.assertIn(said, first)
        self.assertNotIn(secret, out)
        self.assertNotIn("made-up.example", out)

    def test_another_failure_says_nothing_about_signing_in(self):
        with mock.patch.object(cr, "run_codex", lambda *a: (1, "", "stream error: connection reset\n")):
            code, out = self.go(profile("codex"))
        self.assertIn("skipped: network", out)
        self.assertNotIn("SECOND_OPINION_CODEX_ENV", out)


class TheOutputGateKnowsAKeyFromTheEnvironment(unittest.TestCase):
    def test_a_sign_in_variable_s_value_is_never_shown(self):
        value = "madeup" + "qzxv" * 8  # no known secret shape: only the environment tells the gate
        for name, more in (("CODEX_API_KEY", {}), ("CODEX_ACCESS_TOKEN", {}),
                           ("MY_PROVIDER_KEY", {"SECOND_OPINION_CODEX_ENV": "MY_PROVIDER_KEY"})):
            with mock.patch.dict(os.environ, {name: value, **more}, clear=True):
                problem = cr.output_problem(f"a title with {value[3:30]} in it", "/nowhere/auth.json")
            self.assertIn("sign-in variable", problem or "", name)
            self.assertNotIn(value[3:30], problem)
        with mock.patch.dict(os.environ, {"MY_PROVIDER_KEY": value}, clear=True):  # not passed to Codex
            self.assertIsNone(cr.output_problem(f"a title with {value} in it", "/nowhere/auth.json"))


if __name__ == "__main__":
    unittest.main()
