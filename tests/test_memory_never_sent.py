"""Claude Code's memory never goes to the second opinion: not as a file of the pull request, and not as a folder
of this computer that Codex could read. Nothing here talks to GitHub or Codex.
Run: python3 -I -m unittest discover -s tests"""
import io, json, os, pathlib, sys, tarfile, tempfile, unittest
from unittest import mock

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from layout import CORE, EXTRAS, ROOT as REPO  # noqa: E402
from test_scripts import cr, real_memory_dirs  # noqa: E402
from test_second_opinion import CLEAN, Harness, profile  # noqa: E402

TRACKED = (".claude/agent-memory/reviewer/MEMORY.md", "apps/web/.claude/agent-memory-local/ux/notes.md",
           ".Claude/Agent-Memory/pm/MEMORY.md")
MEMORY_DIFF = CLEAN + f"diff --git a/{TRACKED[0]} b/{TRACKED[0]}\n@@ -1 +1 @@\n-x\n+the owner prefers short replies\n"


class TrackedMemory(Harness):
    """A repo can keep agent memory in git (Claude Code's project and local scopes). It is a sensitive path."""

    def test_the_folders_are_sensitive_and_nothing_near_them_is(self):
        for path in TRACKED:
            self.assertTrue(cr.SENSITIVE.search(path), path)
            self.assertTrue(cr.LEFT_OUT.search(path), path)
        for path in ("docs/agent-memory.md", ".claude/agent-memory.md", "src/agent-memory/store.ts", ".claude/settings.json"):
            self.assertFalse(cr.LEFT_OUT.search(path), path)

    def test_the_diff_and_the_tree_leave_it_out(self):
        chunks = [c for c in cr.split_files(MEMORY_DIFF) if c.strip()]
        self.assertEqual([cr.sendable(c) for c in chunks], [True, False])
        buf = io.BytesIO()
        with tarfile.open(fileobj=buf, mode="w") as tar:
            for name in ("src/a.ts",) + TRACKED:
                info = tarfile.TarInfo(name)
                info.size = 2
                tar.addfile(info, io.BytesIO(b"x\n"))
        with tempfile.TemporaryDirectory() as tree:
            cr.unpack_tree(buf.getvalue(), tree)
            kept = sorted(os.path.relpath(os.path.join(d, f), tree) for d, _, files in os.walk(tree) for f in files)
        self.assertEqual(kept, ["src/a.ts"])

    def test_the_tools_that_run_here_send_the_rest_without_it(self):
        for label, prof, output in (("command", profile("command", command=["reviewer"]), "[]"),
                                    ("container", profile("codex", container=True), json.dumps({"findings": []})),
                                    ("codex on this computer", profile("codex"), json.dumps({"findings": []}))):
            code, out = self.go(prof, MEMORY_DIFF, output=output)
            if label != "codex on this computer":  # there the harness leaves no answer file, so the run ends as an error
                self.assertIn("LEFT OUT: 1 file(s)", out, label)
            self.assertNotIn("prefers short replies", self.ran[0][1], label)
            self.assertNotIn("agent-memory", self.ran[0][1], label)

    def test_the_tools_that_read_the_whole_pull_request_are_not_asked(self):
        for label, prof in (("copilot", profile("copilot")), ("codex app", profile("codex"))):
            code, out = self.go(prof, MEMORY_DIFF, ["--scan"])
            self.assertEqual(code, 3, label)
            self.assertIn("SENSITIVE PATHS: " + TRACKED[0], out, label)


class MemoryOnThisComputer(Harness):
    """Run on this computer, Codex could read every file of the account. Its sandbox is told to deny Claude Code's
    memory folders, and a probe checks that it does before anything is sent."""
    DIRS = ["/home/u/.claude/agent-memory", "/home/u/.claude/projects"]

    def test_the_folders_are_found_in_claude_code_s_folder(self):
        with tempfile.TemporaryDirectory() as tmp:
            home = os.path.realpath(tmp)
            with mock.patch.dict(os.environ, {"CLAUDE_CONFIG_DIR": home}):
                self.assertEqual(real_memory_dirs(), [])
                for name in ("agent-memory", "projects", "plugins"):
                    os.makedirs(os.path.join(home, name))
                self.assertEqual(real_memory_dirs(), [os.path.join(home, "agent-memory"), os.path.join(home, "projects")])
            # Through a link, the real path is denied and the path as written too, each once.
            link = os.path.join(home, "link")
            os.symlink(home, link)
            with mock.patch.dict(os.environ, {"CLAUDE_CONFIG_DIR": link}):
                found = real_memory_dirs()
            self.assertEqual(found, [os.path.join(home, "agent-memory"), os.path.join(link, "agent-memory"),
                                     os.path.join(home, "projects"), os.path.join(link, "projects")])

    def test_without_a_memory_folder_the_sandbox_is_the_one_it_was(self):
        self.assertEqual(cr.host_sandbox([]), ["--sandbox", "read-only"])
        self.assertIsNone(cr.host_sandbox_problem("/nowhere/codex", "/tmp/tree", [], run_=self.fail))

    def test_with_one_the_sandbox_denies_it_and_grants_nothing_new(self):
        args = cr.host_sandbox(self.DIRS + ['/home/u/it"s/caf\u00e9'])
        self.assertNotIn("--sandbox", args)  # it would override the profile
        table = args[args.index('default_permissions="review"') + 2]
        self.assertEqual(table, 'permissions.review.filesystem={":root"="read","/home/u/.claude/agent-memory"="none",'
                                '"/home/u/.claude/projects"="none","/home/u/it\\"s/caf\u00e9"="none"}')
        self.assertNotIn("write", table)
        self.assertNotIn("network", " ".join(args))
        self.assertIn('approval_policy="never"', args)

    def probe(self, answer, tree="/tmp/tree"):
        calls = []

        def run_(cmd):
            calls.append(cmd)
            if isinstance(answer, Exception):
                raise answer
            return cr.subprocess.CompletedProcess(cmd, 0, answer, "")
        return cr.host_sandbox_problem("/nowhere/codex", tree, self.DIRS, run_=run_), calls

    def test_the_probe_runs_under_the_same_settings_and_asks_no_model(self):
        problem, calls = self.probe("read denied denied\n")
        self.assertIsNone(problem)
        cmd = calls[0]
        self.assertEqual(cmd[:2], ["/nowhere/codex", "sandbox"])  # `codex sandbox` runs a command; no prompt, no model
        self.assertNotIn("exec", cmd)
        split = cmd.index("--")
        self.assertEqual(cmd[2:split], cr.host_sandbox(self.DIRS))
        self.assertEqual(cmd[split + 1:], [sys.executable, "-I", "-c", cr.HOST_PROBE, "/tmp/tree"] + self.DIRS)

    def test_anything_but_the_expected_line_sends_nothing(self):
        for answer in ("read read read\n", "read denied read\n", "denied denied denied\n", "", "read denied denied extra\n",
                       "read denied\n", OSError("no such program")):
            problem, _ = self.probe(answer)
            self.assertIn("so nothing was sent", problem or "", answer)
            self.assertIn("`secondOpinion.container`", problem)
        problem, calls = self.probe("read denied denied\n", tree=self.DIRS[1] + "/tmp/tree")
        self.assertIn("set TMPDIR", problem)
        self.assertEqual(calls, [])

    def test_the_probe_s_own_program_says_what_it_can_list(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = cr.subprocess.run([sys.executable, "-I", "-c", cr.HOST_PROBE, tmp, os.path.join(tmp, "missing")],
                                    capture_output=True, text=True).stdout
        self.assertEqual(out.strip(), "read denied")

    def test_a_review_on_this_computer_is_probed_first_and_run_with_the_denial(self):
        asked = []
        with mock.patch.object(cr, "memory_dirs", lambda: self.DIRS), \
                mock.patch.object(cr, "host_sandbox_problem", lambda binary, tree, dirs: asked.append((binary, dirs))):
            code, out = self.go(profile("codex"), output=json.dumps({"findings": []}))
        self.assertEqual(asked, [("/nowhere/codex", self.DIRS)])
        cmd = self.ran[0][0]
        self.assertNotIn("--sandbox", cmd)
        self.assertIn('"/home/u/.claude/agent-memory"="none"', " ".join(cmd))
        self.assertEqual(cmd[:2], ["/nowhere/codex", "exec"])

    def test_a_failed_probe_ends_the_review_before_codex_is_started(self):
        with mock.patch.object(cr, "memory_dirs", lambda: self.DIRS):  # the harness's `run` answers the probe with nothing
            code, out = self.go(profile("codex"), output=json.dumps({"findings": []}))
        self.assertEqual(code, 3, out)
        self.assertIn("CODEX: skipped: Codex's sandbox does not keep Claude Code's memory folders", out)
        self.assertEqual(self.ran, [])

    def test_the_container_never_holds_the_folders(self):
        with mock.patch.object(cr, "memory_dirs", self.fail):  # only the export and the sign-in file are mounted
            code, out = self.go(profile("codex", container=True), output=json.dumps({"findings": []}))
        mounts = [a for a in self.ran[0][0] if a.startswith("type=bind")]
        self.assertEqual(len(mounts), 2, mounts)
        self.assertFalse([m for m in mounts if ".claude" in m])


class TheRuleIsWritten(unittest.TestCase):
    def test_where_people_read_what_codex_is_given(self):
        guide = (CORE / "skills" / "setup-guides" / "guides" / "second-opinion.md").read_text()
        privacy = (REPO / "PRIVACY.md").read_text()
        skill = (EXTRAS / "skills" / "extras-scripts" / "SKILL.md").read_text()
        for name, text in (("guide", guide), ("privacy", privacy), ("extras skill", skill)):
            self.assertIn("agent memory", text.lower(), name)
            self.assertIn(".claude/agent-memory", text, name)
        self.assertIn("Agent memory never goes to the second opinion", guide)
        for name in cr.MEMORY_FOLDERS:
            self.assertIn(f"`{name}/`", guide, name)
        self.assertIn("agent memory", (CORE / "agents" / "reviewer.md").read_text())
        self.assertIn("Agent memory never goes to the second opinion", (REPO / "CHANGELOG.md").read_text())


if __name__ == "__main__":
    unittest.main()
