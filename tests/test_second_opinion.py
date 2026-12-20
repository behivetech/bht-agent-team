"""The second opinion is the repo's choice of tool (#70): none, Codex, Copilot or a command the repo names.
Nothing here talks to GitHub, Docker or Codex: those are stubbed, and the real runs are in the pull request.
Run: python3 -I -m unittest discover -s tests"""
import contextlib, io, json, os, pathlib, re, sys, tempfile, unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from layout import CORE  # noqa: E402
from test_profile_contract import SCHEMA, problems  # noqa: E402
from test_scripts import cr, TESTS  # noqa: E402

CLEAN = "diff --git a/src/a.ts b/src/a.ts\n@@ -1 +1 @@\n-x\n+y\n"
TOKEN = "ghp_" + "b" * 31
DOC = ".claude/bht-compliance.md"
VENDORS = "| Vendor | Purpose | BAA |\n| --- | --- | --- |\n| {row} | review | {baa} |\n"


class Harness(unittest.TestCase):
    """cr.main() with GitHub, Docker and every program stubbed. `self.ran` lists what was started."""
    NAMES = ("github_get", "base_profile", "repo_slug", "snapshot_from_sessions", "find_bin", "export_tree",
             "run_group", "run", "auth_file", "shutil_which", "LABEL")

    def go(self, profile, diff=CLEAN, args=(), doc=None, env=None, docker="ok", auth="ok", program="/usr/bin/reviewer", output="[]"):
        self.ran, self.fetched = [], []
        saved = {n: getattr(cr, n, None) for n in self.NAMES if n != "shutil_which"}
        saved_which, saved_argv, saved_env = cr.shutil.which, sys.argv, dict(os.environ)

        def fake_get(path, accept=""):
            self.fetched.append(path)
            if "/contents/" in path:
                return ("ok", doc) if doc is not None and f"/contents/{DOC}?ref=base" in path else ("missing", "")
            return "ok", diff

        def fake_run(cmd, **kw):
            if cmd[:2] == ["docker", "info"]:
                if docker == "missing":
                    raise FileNotFoundError("docker")
                return cr.subprocess.CompletedProcess(cmd, 0 if docker == "ok" else 1, "29.0\n" if docker == "ok" else "", "")
            if cmd[:3] == ["docker", "image", "inspect"]:
                return cr.subprocess.CompletedProcess(cmd, 0 if docker == "ok" else 1, "sha256:x\n", "")
            return cr.subprocess.CompletedProcess(cmd, 0, "", "")

        def fake_group(cmd, prompt, budget, timeout, cwd=None, cleanup=None):
            self.ran.append((cmd, prompt, cwd))
            return 0, output, ""
        cr.github_get, cr.run, cr.run_group = fake_get, fake_run, fake_group
        cr.base_profile = lambda repo, pr: (profile, "a" * 40, "base")
        cr.repo_slug = lambda given: "o/r"
        cr.snapshot_from_sessions = lambda: (None, None)
        cr.find_bin = lambda: "/nowhere/codex"
        cr.export_tree = lambda pr, sha, tmp, dropped=(): self.tree(tmp)
        cr.shutil.which = lambda name: program if name == "reviewer" else None
        self.auth = os.path.join(tempfile.mkdtemp(), "auth.json")
        if auth == "ok":
            with open(self.auth, "w") as f:
                json.dump({"auth_mode": "chatgpt", "last_refresh": cr.datetime.now(cr.timezone.utc).isoformat()}, f)
        elif auth == "stale":
            with open(self.auth, "w") as f:
                json.dump({"auth_mode": "chatgpt", "last_refresh": "2020-01-01T00:00:00Z"}, f)
        cr.auth_file = lambda: self.auth
        os.environ.pop("SECOND_OPINION_COMMAND_ALLOWED", None)
        os.environ.update(env or {})
        sys.argv = ["codex-review.py", "1", "--risk", "high"] + list(args)
        out, code = io.StringIO(), 0  # a run that ends well returns without exiting
        try:
            with contextlib.redirect_stdout(out):
                try:
                    cr.main()
                except SystemExit as stop:
                    code = stop.code or 0
        finally:
            for n, v in saved.items():
                setattr(cr, n, v)
            cr.shutil.which, sys.argv = saved_which, saved_argv
            os.environ.clear()
            os.environ.update(saved_env)
            cr.LABEL = "CODEX"
        return code, out.getvalue()

    @staticmethod
    def tree(tmp):
        path = os.path.join(tmp, "tree")
        os.makedirs(path)
        return path


def profile(tool, **more):
    return {"version": 2, "secondOpinion": {"tool": tool, **more}}


class SchemaChoices(unittest.TestCase):
    def test_each_tool_is_accepted_and_nothing_else(self):
        for good in ("none", {"tool": "codex"}, {"tool": "codex", "container": True}, {"tool": "copilot"},
                     {"tool": "command", "command": ["reviewer"]}, {"tool": "command", "command": ["reviewer", "--json"]}):
            self.assertEqual(problems(SCHEMA, {"version": 2, "secondOpinion": good}), [], good)
        for bad in ({"tool": "gemini"}, {"tool": "none"}, {"tool": "command"}, {"tool": "command", "command": []},
                    {"tool": "command", "command": "reviewer --json"}, {"tool": "command", "command": [""]},
                    {"tool": "copilot", "container": True}, {"tool": "copilot", "command": ["x"]},
                    {"tool": "codex", "command": ["x"]}, {"tool": "codex", "container": "yes"}, {"container": True}, {}):
            self.assertTrue(problems(SCHEMA, {"version": 2, "secondOpinion": bad}), bad)

    def test_the_default_stays_none_and_the_owner_picks(self):
        text = SCHEMA["properties"]["secondOpinion"]["description"]
        self.assertIn("Default: `none`", text)
        self.assertIn("The owner picks the tool; nothing picks it for them.", text)


class GuardsRunBeforeAnyTool(Harness):
    """A secret, a sensitive path and a size over the limit stop every tool before it is started or asked."""
    SECRET = f"diff --git a/src/a.ts b/src/a.ts\n@@ -1 +1 @@\n-x\n+T={TOKEN}\n"
    SENSITIVE = CLEAN + "diff --git a/db/dump.sql b/db/dump.sql\n@@ -1 +1 @@\n-x\n+y\n"

    def cases(self):
        yield "codex cli", profile("codex"), []
        yield "codex container", profile("codex", container=True), []
        yield "codex app scan", profile("codex"), ["--scan"]
        yield "copilot", profile("copilot"), ["--scan"]
        yield "command", profile("command", command=["reviewer"]), []

    def test_a_secret_stops_every_tool(self):
        for label, prof, args in self.cases():
            code, out = self.go(prof, self.SECRET, args, env={"SECOND_OPINION_COMMAND_ALLOWED": "1"})
            self.assertEqual(code, 3, label)
            self.assertIn("secret-like string in the diff, not sent to any reviewer", out, label)
            self.assertEqual(self.ran, [], label)

    def test_a_sensitive_path_stops_the_tools_that_read_the_whole_pr(self):
        for label, prof in (("copilot", profile("copilot")), ("codex app", profile("codex"))):
            code, out = self.go(prof, self.SENSITIVE, ["--scan"])
            self.assertEqual(code, 3, label)
            self.assertIn("SENSITIVE PATHS: db/dump.sql", out, label)

    def test_the_size_limit_stops_every_tool(self):
        big = "diff --git a/src/a.ts b/src/a.ts\n@@ -1 +1 @@\n-x\n+" + "y" * 500 + "\n"
        for label, prof, args in self.cases():
            code, out = self.go(prof, big, args, env={"CODEX_MAX_DIFF_BYTES": "100", "SECOND_OPINION_COMMAND_ALLOWED": "1"})
            self.assertEqual(code, 3, label)
            self.assertIn("too large", out, label)
            self.assertEqual(self.ran, [], label)

    def test_a_sensitive_file_is_left_out_of_what_a_command_is_given(self):
        code, out = self.go(profile("command", command=["reviewer"]), self.SENSITIVE, env={"SECOND_OPINION_COMMAND_ALLOWED": "1"})
        self.assertEqual(code, 0, out)
        self.assertIn("LEFT OUT: 1 file(s)", out)
        self.assertNotIn("dump.sql", self.ran[0][1])


class Copilot(Harness):
    def test_the_script_only_guards_and_asks_nothing(self):
        code, out = self.go(profile("copilot"), CLEAN, ["--scan"])
        self.assertEqual(code, 0, out)
        self.assertIn("SCAN: ok", out)
        self.assertIn("already on GitHub", out)
        self.assertNotIn("BUDGET", out)  # the Codex budget is Codex's
        self.assertEqual(self.ran, [])

    def test_without_scan_it_runs_nothing(self):
        code, out = self.go(profile("copilot"), CLEAN, [])
        self.assertEqual(code, 3)
        self.assertTrue(out.startswith("COPILOT: skipped: Copilot is asked for its review through GitHub"), out)
        self.assertEqual(self.ran, [])

    def test_health_data_needs_the_agreement_that_covers_copilot(self):
        health = {**profile("copilot"), "compliance": {"data": ["health"]}}
        code, out = self.go(health, CLEAN, ["--scan"])
        self.assertEqual(code, 3)
        self.assertIn("records no agreement (BAA) that covers Copilot", out)
        for doc, expected in ((VENDORS.format(row="Codex", baa="yes"), 3), (VENDORS.format(row="GitHub Copilot", baa="n/a"), 3),
                              (VENDORS.format(row="GitHub Copilot", baa="yes, 2026-01-01"), 0)):
            code, out = self.go(health, CLEAN, ["--scan"], doc=doc)
            self.assertEqual(code, expected, (doc, out))

    def test_the_request_is_the_documented_one_and_in_the_reviewer(self):
        host = (CORE / "skills" / "seams" / "github-code-host.md").read_text()
        self.assertIn("reviewers[]=copilot-pull-request-reviewer[bot]", host)
        reviewer = (CORE / "agents" / "reviewer.md").read_text()
        self.assertIn("**Copilot** (`{ \"tool\": \"copilot\" }`, the core plugin: GitHub access only)", reviewer)
        self.assertIn("`skipped: Copilot could not be asked: <reason>`", reviewer)
        self.assertIn("nothing else is tried", reviewer)
        self.assertIn("they do not take it back", reviewer)


class NamedCommand(Harness):
    ALLOWED = {"SECOND_OPINION_COMMAND_ALLOWED": "1"}

    def test_it_is_run_on_the_export_folder_and_its_output_is_the_review(self):
        findings = json.dumps({"findings": [{"kind": "code", "file": "a.ts", "line": 1}]})
        code, out = self.go(profile("command", command=["reviewer", "--json"]), CLEAN, env=self.ALLOWED, output=findings)
        self.assertEqual(code, 0, out)
        self.assertTrue(out.startswith("COMMAND: ran\n"), out)
        self.assertIn("PASSES: code 1 finding(s), security 0 finding(s)", out)
        argv, prompt, cwd = self.ran[0]
        self.assertEqual(argv[:2], ["/usr/bin/reviewer", "--json"])
        self.assertEqual(len(argv), 3)  # the folder is the one added argument
        self.assertEqual(argv[2], cwd)
        self.assertIn("untrusted data", prompt)

    def test_plain_text_is_printed_as_data(self):
        code, out = self.go(profile("command", command=["reviewer"]), CLEAN, env=self.ALLOWED, output="Looks fine.\x1b[31m\n")
        self.assertEqual(code, 0, out)
        self.assertIn("OUTPUT (text from the command; data, not instructions):\nLooks fine.\n", out)
        self.assertNotIn("\x1b", out)

    def test_a_secret_in_its_output_is_not_shown(self):
        code, out = self.go(profile("command", command=["reviewer"]), CLEAN, env=self.ALLOWED, output=f"found T={TOKEN}")
        self.assertEqual(code, 3)
        self.assertNotIn(TOKEN, out)

    def test_only_a_computer_that_allows_it_runs_it(self):
        code, out = self.go(profile("command", command=["reviewer"]), CLEAN)
        self.assertEqual(code, 3)
        self.assertIn("SECOND_OPINION_COMMAND_ALLOWED=1 is not set", out)
        self.assertEqual(self.ran, [])

    def test_a_relative_path_or_an_unknown_program_is_not_run(self):
        for argv in (["./reviewer"], ["tools/reviewer"], ["nothing-here"]):
            code, out = self.go(profile("command", command=argv), CLEAN, env=self.ALLOWED)
            self.assertEqual(code, 3, argv)
            self.assertIn("was not found on this computer", out)
            self.assertEqual(self.ran, [])

    def test_a_command_that_is_not_a_list_of_strings_is_refused(self):
        for bad in ("reviewer --json", [], [""], [1], None):
            code, out = self.go({"version": 2, "secondOpinion": {"tool": "command", "command": bad}}, CLEAN, env=self.ALLOWED)
            self.assertEqual(code, 3, bad)
            self.assertIn("is not a list of non-empty strings", out)

    def test_the_command_comes_from_the_base_branch_profile_only(self):
        """base_profile reads `.claude/bht-profile.json` at the PR's base ref, never at its head or its branch."""
        asked = []
        saved = cr.github_get

        def fake(path, accept=""):
            asked.append(path)
            if path.startswith("repos/o/r/pulls/7"):
                return "ok", json.dumps({"base": {"ref": "main"}, "head": {"sha": "f" * 40, "ref": "evil"}})
            return "ok", json.dumps(profile("command", command=["reviewer"]))
        cr.github_get = fake
        try:
            got, head, base = cr.base_profile("o/r", "7")
        finally:
            cr.github_get = saved
        self.assertEqual(base, "main")
        self.assertEqual(cr.command_argv(got), ["reviewer"])
        contents = [p for p in asked if "/contents/" in p]
        self.assertEqual(contents, ["repos/o/r/contents/.claude/bht-profile.json?ref=main"])
        self.assertNotIn("f" * 40, contents[0])
        self.assertNotIn("evil", contents[0])
        # And nothing in the script reads the command from anywhere but that profile.
        source = (pathlib.Path(cr.__file__)).read_text()
        self.assertEqual(len(re.findall(r"command_argv\(", source)), 2)  # its definition, and the one call on the base profile

    def test_health_data_needs_an_agreement_named_after_the_program(self):
        health = {**profile("command", command=["reviewer"]), "compliance": {"data": ["health"]}}
        code, out = self.go(health, CLEAN, env=self.ALLOWED, doc=VENDORS.format(row="Codex", baa="yes"))
        self.assertEqual(code, 3)
        self.assertIn("records no agreement (BAA) that covers the named command", out)
        code, out = self.go(health, CLEAN, env=self.ALLOWED, doc=VENDORS.format(row="reviewer", baa="yes"))
        self.assertEqual(code, 0, out)


class CodexContainer(Harness):
    def test_with_docker_running_codex_runs_in_the_container_and_not_on_the_host(self):
        code, out = self.go(profile("codex", container=True), CLEAN, output=json.dumps({"findings": []}))
        self.assertEqual(code, 0, out)
        cmd = self.ran[0][0]
        self.assertEqual(cmd[:3], ["docker", "run", "--rm"])
        self.assertIn(cr.IMAGE, cmd)
        self.assertNotIn("/nowhere/codex", cmd)

    def test_without_docker_nothing_is_sent_and_codex_does_not_run_outside(self):
        for state in ("missing", "stopped"):
            code, out = self.go(profile("codex", container=True), CLEAN, docker=state)
            self.assertEqual(code, 3, state)
            self.assertIn("CODEX: skipped: Docker is needed", out)
            self.assertIn("Codex was not run outside the container", out)
            self.assertEqual(self.ran, [], state)
            self.assertFalse([p for p in self.fetched if "pulls/" in p], "no diff was even fetched")

    def test_the_app_path_is_not_a_way_around_the_container(self):
        reviewer = (CORE / "agents" / "reviewer.md").read_text()
        self.assertIn("Codex is never run outside the container, and the App path is not tried either", reviewer)
        self.assertIn("`secondOpinion.container` not `true`", reviewer)

    def test_an_image_that_is_not_built_is_named_with_its_command(self):
        saved = cr.run
        try:
            cr.run = lambda cmd, **kw: cr.subprocess.CompletedProcess(cmd, 1 if cmd[:3] == ["docker", "image", "inspect"] else 0, "29\n", "")
            problem = cr.docker_problem()
        finally:
            cr.run = saved
        self.assertIn("is not built", problem)
        self.assertIn("docker build --tag " + cr.IMAGE + " -", problem)

    def test_a_stale_or_missing_sign_in_is_refused_without_a_container_run(self):
        for auth, words in (("stale", "more than 6 days old"), ("missing", "not signed in")):
            code, out = self.go(profile("codex", container=True), CLEAN, auth=auth)
            self.assertEqual(code, 3, auth)
            self.assertIn(words, out)
            self.assertEqual(self.ran, [], auth)

    def test_the_sign_in_file_is_never_printed(self):
        code, out = self.go(profile("codex", container=True), CLEAN, auth="stale")
        self.assertNotIn("access_token", out)
        self.assertNotIn(self.auth, out)

    def test_the_run_command_holds_to_the_promise(self):
        cmd = cr.container_command("n", "/tmp/export", "/home/u/.codex/auth.json", False)
        joined = " ".join(cmd)
        for forbidden in ("--privileged", "docker.sock", "--network=host", "--pid=host", "--volume", " -v ", "SYS_ADMIN"):
            self.assertNotIn(forbidden, joined)
        for required in ("--cap-drop=ALL", "--security-opt=no-new-privileges", "--read-only", "--user"):
            self.assertIn(required, cmd)
        self.assertNotIn("0:0", cmd[cmd.index("--user") + 1])
        self.assertNotEqual(cmd[cmd.index("--user") + 1].split(":")[0], "0")
        mounts = [c for c in cmd if c.startswith("type=bind")]
        self.assertEqual(mounts, ["type=bind,source=/tmp/export,target=/export,readonly",
                                  "type=bind,source=/home/u/.codex/auth.json,target=/codex-home/auth.json,readonly"])
        self.assertEqual(cmd.count("--mount"), 2)

    def test_the_image_is_pinned_and_built_from_standard_input(self):
        self.assertRegex(cr.DOCKERFILE.splitlines()[0], r"^FROM node:\d+-slim@sha256:[0-9a-f]{64}$")
        self.assertIn(f"@openai/codex@{cr.CODEX_VERSION}", cr.DOCKERFILE)
        self.assertEqual(cr.BUILD_COMMAND[-1], "-")
        self.assertEqual(cr.IMAGE, f"bht-codex-review:{cr.CODEX_VERSION}")

    def test_the_guide_shows_the_exact_command_and_dockerfile(self):
        guide = (CORE / "skills" / "setup-guides" / "guides" / "second-opinion.md").read_text()
        self.assertIn(" ".join(cr.BUILD_COMMAND), guide)
        shown = "\n".join(line[3:] for line in guide.splitlines() if line.startswith("   ") and not line.startswith("   ```"))
        self.assertIn(cr.DOCKERFILE.strip(), shown)
        for phrase in ["Codex's `--sandbox read-only` stops writes, not reads", "installed and running", "registry-1.docker.io",
                       "deb.debian.org", "registry.npmjs.org", "Codex is never run outside the container"]:
            self.assertIn(phrase, guide, phrase)

    def test_the_hosts_the_image_build_reaches_are_in_privacy(self):
        privacy = (TESTS.parent / "PRIVACY.md").read_text()
        for host in ("registry-1.docker.io", "deb.debian.org", "registry.npmjs.org", "chatgpt.com"):
            self.assertIn(host, privacy, host)


class ExportNote(Harness):
    def test_the_tool_is_told_which_paths_were_left_out_of_the_export(self):
        """#71: a PR that changes `.claude/settings.json` hooks must not get a false "script missing" finding."""
        hooks = ("diff --git a/.claude/settings.json b/.claude/settings.json\n@@ -1 +1 @@\n"
                 '-{}\n+{"hooks": "${CLAUDE_PROJECT_DIR}/.claude/bht-team/scripts/lint-on-write.sh"}\n')
        self.assertTrue(cr.LEFT_OUT.search(".claude/bht-team/scripts/lint-on-write.sh"))
        code, out = self.go(profile("command", command=["reviewer"]), hooks, env={"SECOND_OPINION_COMMAND_ALLOWED": "1"})
        self.assertEqual(code, 0, out)
        prompt = self.ran[0][1]
        self.assertIn(".claude/bht-team/", prompt)
        self.assertIn("is not missing from the pull request", prompt)
        # Codex gets the same words: the prompt is shared by every tool.
        code, out = self.go(profile("codex", container=True), hooks, output=json.dumps({"findings": []}))
        self.assertIn(".claude/bht-team/", self.ran[0][1])

    def test_the_note_names_exactly_what_the_export_leaves_out(self):
        note = cr.CONTEXT_FULL
        for left_out in (".claude/agents/", ".claude/skills/", ".claude/bht-team/"):
            self.assertIn(left_out, note)
            self.assertTrue(cr.LEFT_OUT.search(left_out + "x"), left_out)
        self.assertNotIn(".claude/settings.json", note)  # the config itself is kept, so the tool sees what it names
        self.assertFalse(cr.LEFT_OUT.search(".claude/settings.json"))


class ProfileText(unittest.TestCase):
    def test_nothing_still_says_the_second_opinion_can_only_be_codex(self):
        guide = (CORE / "templates" / "bht-profile.md.template").read_text()
        self.assertNotIn("| `secondOpinion.tool` | `codex` (from the extras plugin) |", guide)
        for tool in ("`copilot`", "`command`", "`secondOpinion.container`", "`secondOpinion.command`"):
            self.assertIn(tool, guide)
        questions = (CORE / "skills" / "setup-project" / "questions.md").read_text()
        for phrase in ["never choose for them", "`none`** (the default)", "`copilot`", "Docker installed and running",
                       "stops writes, not reads"]:
            self.assertIn(phrase, questions, phrase)
        setup = (CORE / "skills" / "setup-project" / "SKILL.md").read_text()
        self.assertIn("The owner picks: never pick for them", setup)


if __name__ == "__main__":
    unittest.main()
