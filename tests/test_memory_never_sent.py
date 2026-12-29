"""Claude Code's agent memory never goes to the second opinion: not as a file of the pull request, not as a file of
the repository a tool reads on GitHub, and not as a file of this computer that Codex could read.
Nothing here talks to GitHub or Codex. Run: python3 -I -m unittest discover -s tests"""
import io, json, os, pathlib, sys, tarfile, tempfile, unittest
from unittest import mock

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from layout import CORE, EXTRAS, ROOT as REPO  # noqa: E402
from test_scripts import cr, real_host_sandbox_problem, real_tracked_memory  # noqa: E402
from test_second_opinion import CLEAN, Harness, profile  # noqa: E402

TRACKED = (".claude/agent-memory/reviewer/MEMORY.md", "apps/web/.claude/agent-memory-local/ux/notes.md",
           ".Claude/Agent-Memory/pm/MEMORY.md")
MEMORY_DIFF = CLEAN + f"diff --git a/{TRACKED[0]} b/{TRACKED[0]}\n@@ -1 +1 @@\n-x\n+the owner prefers short replies\n"
NO_FINDINGS = json.dumps({"findings": []})


class TrackedMemory(Harness):
    """A repo can keep agent memory in git (Claude Code's project and local scopes). It is a sensitive path."""

    def test_the_folders_are_sensitive_and_nothing_near_them_is(self):
        for path in TRACKED:
            self.assertTrue(cr.MEMORY.search(path), path)
            self.assertTrue(cr.SENSITIVE.search(path), path)
            self.assertTrue(cr.LEFT_OUT.search(path), path)
        # The folder's own entry too: a link or a submodule can stand in for it.
        for path in (".claude/agent-memory", "apps/web/.claude/agent-memory-local"):
            self.assertTrue(cr.MEMORY.search(path), path)
        for path in ("docs/agent-memory.md", ".claude/notes/agent-memory.md", "src/agent-memory/store.ts", ".claude/settings.json"):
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
                                    ("container", profile("codex", container=True), NO_FINDINGS),
                                    ("codex on this computer", profile("codex"), NO_FINDINGS)):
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


class MemoryInTheRepository(Harness):
    """The Codex App and Copilot read the repository on GitHub, so memory the head tracks is theirs to read even when
    the pull request does not touch it."""

    def listing(self, answer):
        with mock.patch.object(cr, "github_get", lambda path, accept="": self.asked.append(path) or answer):
            return real_tracked_memory("o/r", "a" * 40)

    def setUp(self):
        self.asked = []

    def test_the_head_s_whole_tree_is_listed_and_only_memory_is_named(self):
        tree = [{"path": p, "type": "blob"} for p in ("src/a.ts", TRACKED[1], TRACKED[0], "docs/agent-memory.md")]
        tree += [{"type": "blob"}, "junk"]
        self.assertEqual(self.listing(("ok", json.dumps({"tree": tree, "truncated": False}))), sorted(TRACKED[:2]))
        # A link (a blob) or a submodule (a commit) named as the folder is memory too, whatever it points at.
        for kind in ("blob", "commit", "tree"):
            entry = {"path": "apps/web/.claude/agent-memory", "type": kind, "mode": "120000"}
            self.assertEqual(self.listing(("ok", json.dumps({"tree": [entry]}))), ["apps/web/.claude/agent-memory"], kind)
        self.assertEqual(set(self.asked), {"repos/o/r/git/trees/" + "a" * 40 + "?recursive=1"})
        self.assertEqual(self.listing(("ok", json.dumps({"tree": [{"path": "src/a.ts"}]}))), [])

    def test_a_list_that_is_not_whole_is_not_trusted(self):
        for answer in (("error", ""), ("ok", "not json"), ("ok", "[]"), ("ok", json.dumps({"tree": [], "truncated": True})),
                       ("ok", json.dumps({"truncated": False})), ("missing", "")):
            self.assertIsNone(self.listing(answer), answer)

    def test_a_clean_pull_request_is_refused_when_the_repo_tracks_memory(self):
        for label, prof in (("copilot", profile("copilot")), ("codex app", profile("codex"))):
            asked = []
            with mock.patch.object(cr, "tracked_memory", lambda repo, head: asked.append((repo, head)) or [TRACKED[0]]):
                code, out = self.go(prof, CLEAN, ["--scan"])
            self.assertEqual(asked, [("o/r", "a" * 40)], label)  # the pull request's head, not its base
            self.assertEqual(code, 3, label)
            self.assertIn("the repository keeps agent memory in git", out, label)
            self.assertIn("AGENT MEMORY: " + TRACKED[0], out, label)
            with mock.patch.object(cr, "tracked_memory", lambda repo, head: None):
                code, out = self.go(prof, CLEAN, ["--scan"])
            self.assertEqual(code, 3, label)
            self.assertIn("could not be listed", out, label)
            with mock.patch.object(cr, "tracked_memory", lambda repo, head: []):
                code, out = self.go(prof, CLEAN, ["--scan"])
            self.assertNotIn("agent memory", out.lower(), label)  # not refused for that (the App's budget may still say no)

    def test_the_tools_that_get_an_export_do_not_need_the_list(self):
        for prof, output in ((profile("command", command=["reviewer"]), "[]"), (profile("codex", container=True), NO_FINDINGS)):
            with mock.patch.object(cr, "tracked_memory", self.fail):
                code, out = self.go(prof, CLEAN, output=output)
            self.assertEqual(code, 0, out)


class MemoryOnThisComputer(Harness):
    """Run on this computer, a command Codex runs could read every file of the account. Its sandbox now lets one read
    the pull request's files and the system's programs only, and a probe checks that before anything is sent."""

    def test_the_sandbox_grants_the_tree_and_nothing_else_of_the_account(self):
        with tempfile.TemporaryDirectory() as tmp:
            tree = os.path.join(os.path.realpath(tmp), 'it"s', "caf\u00e9")
            os.makedirs(tree)
            args = cr.host_sandbox(tree)
            table = args[args.index('default_permissions="review"') + 2]
            quoted = json.dumps(tree, ensure_ascii=False)
            self.assertTrue(table.startswith('permissions.review.filesystem={":minimal"="read",' + quoted + '="read"'), table)
            self.assertIn("caf\u00e9", table)
            self.assertIn('it\\"s', table)
        self.assertNotIn("--sandbox", args)  # it would override the profile
        self.assertNotIn(":root", table)
        self.assertNotIn("write", table)
        self.assertNotIn("network", " ".join(args))
        self.assertIn('approval_policy="never"', args)
        # The shared temporary folders, which `:minimal` leaves readable, are denied by name, each once.
        roots = cr.temp_roots()
        self.assertIn(os.path.realpath(tempfile.gettempdir()), roots)
        self.assertEqual(len(roots), len(set(roots)))
        for root in roots:
            self.assertIn(json.dumps(root) + '="none"', table)
        self.assertEqual(table.count('="read"'), 2)

    def test_what_the_probe_must_be_refused(self):
        with tempfile.TemporaryDirectory() as tmp:
            home, config = os.path.join(tmp, "home"), os.path.join(tmp, "elsewhere")
            note = os.path.join(config, "agent-memory", "reviewer", "MEMORY.md")
            for folder in (os.path.join(home, ".claude"), os.path.dirname(note)):
                os.makedirs(folder)
            with open(note, "w") as f:
                f.write("x")
            env = {"HOME": home, "CLAUDE_CONFIG_DIR": config}
            with mock.patch.dict(os.environ, env), mock.patch.object(cr, "repo_root", lambda: "/work/repo"):
                fenced = cr.fenced_paths("/t/canary")
            # Both Claude folders, whichever the environment names; a file to open, since a folder is only listed.
            proc = [p for p in fenced if p.startswith("/proc/")]  # Linux only: this process's environment
            self.assertEqual(fenced, ["/t/canary", home, os.path.join(home, ".claude"), config, note, "/work/repo"] + proc)
            self.assertEqual(proc, [f"/proc/{os.getpid()}/environ"] if os.path.exists("/proc/self/environ") else [])
            with mock.patch.dict(os.environ, {"HOME": os.path.join(tmp, "nobody")}), mock.patch.object(cr, "repo_root", lambda: None):
                os.environ.pop("CLAUDE_CONFIG_DIR", None)
                self.assertEqual(cr.fenced_paths("/t/canary")[:2], ["/t/canary", os.path.join(tmp, "nobody")])

    def probe(self, answer, fenced=("/t/canary", "/home/u", "/home/u/.claude")):
        calls = []

        def run_(cmd, **kw):
            calls.append((cmd, kw))
            if isinstance(answer, Exception):
                raise answer
            return cr.subprocess.CompletedProcess(cmd, 0, answer, "")
        with mock.patch.object(cr, "fenced_paths", lambda canary: list(fenced)):
            return real_host_sandbox_problem("/nowhere/codex", "/t/export/tree", "/t/canary", run_=run_), calls

    def test_the_probe_runs_as_the_review_does_and_asks_no_model(self):
        problem, calls = self.probe("read denied denied denied env:clean")
        self.assertIsNone(problem)
        cmd, kw = calls[0]
        self.assertEqual(cmd[:2], ["/nowhere/codex", "sandbox"])  # `codex sandbox` runs a command: no prompt, no model
        self.assertNotIn("exec", cmd)
        split = cmd.index("--")
        self.assertEqual(cmd[2:split], cr.host_sandbox("/t/export/tree"))
        self.assertEqual(cmd[split + 1:], ["/bin/sh", "-c", cr.HOST_PROBE, "sh", "/t/export/tree", "/t/canary", "/home/u", "/home/u/.claude"])
        self.assertEqual(kw["cwd"], "/t/export/tree")  # the review's own folder, so no project config of the checkout loads
        self.assertNotEqual(kw["env"]["CODEX_HOME"], os.environ.get("CODEX_HOME"))  # and not the user's Codex config
        self.assertFalse(os.path.exists(kw["env"]["CODEX_HOME"]))  # an empty folder, removed after

    def test_anything_but_the_expected_line_sends_nothing(self):
        for answer in ("read read read read env:clean", "read denied read denied env:clean", "denied denied denied denied env:clean",
                       "", "read denied denied denied env:clean extra", "read denied denied env:clean", "read denied denied denied",
                       "read denied denied denied env:other", "read read denied denied env:leaked", OSError("no such program")):
            problem, _ = self.probe(answer)
            self.assertIn("Nothing was sent", problem or "", answer)
            self.assertIn("`secondOpinion.container`", problem)

    def test_the_probe_s_own_program_lists_a_folder_and_opens_a_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            note = os.path.join(tmp, "note.md")
            with open(note, "w") as f:
                f.write("x")
            out = cr.subprocess.run(["/bin/sh", "-c", cr.HOST_PROBE, "sh", tmp, note, os.path.join(tmp, "missing"), os.path.join(tmp, "a b")],
                                    capture_output=True, text=True).stdout
        self.assertEqual(out.split(), ["read", "read", "denied", "denied", "env:clean"])

    def test_a_review_on_this_computer_is_probed_first_and_run_fenced(self):
        asked = []

        def passed(binary, tree, canary, run_=None):
            asked.append((binary, os.path.basename(tree), os.path.isfile(canary), cr.inside(canary, tree)))
        with mock.patch.object(cr, "host_sandbox_problem", passed):
            code, out = self.go(profile("codex"), output=NO_FINDINGS)
        self.assertEqual(asked, [("/nowhere/codex", "tree", True, False)])  # the canary exists, outside the tree
        cmd = self.ran[0][0]
        self.assertEqual(cmd[:2], ["/nowhere/codex", "exec"])
        self.assertNotIn("--sandbox", cmd)
        self.assertEqual(cmd[cmd.index("-C") + 1], self.ran[0][2] or cmd[cmd.index("-C") + 1])
        tree = os.path.realpath(cmd[cmd.index("-C") + 1])
        self.assertIn(json.dumps(tree) + '="read"', " ".join(cmd))

    def test_a_failed_probe_ends_the_review_before_codex_is_started(self):
        with mock.patch.object(cr, "host_sandbox_problem", real_host_sandbox_problem):  # the harness's `run` answers with nothing
            code, out = self.go(profile("codex"), output=NO_FINDINGS)
        self.assertEqual(code, 3, out)
        self.assertIn("CODEX: skipped: Codex's sandbox does not hold on this computer", out)
        self.assertEqual(self.ran, [])

    def test_the_container_mounts_the_export_and_the_sign_in_file_only(self):
        with mock.patch.object(cr, "host_sandbox_problem", self.fail):
            code, out = self.go(profile("codex", container=True), output=NO_FINDINGS)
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
            self.assertNotIn("can read any file", text, name)  # the old host run
        self.assertIn("Agent memory never goes to Codex", guide)
        self.assertIn("A named command is your own program", guide)  # the one path the script cannot fence
        # The Copilot guard that names agent memory moved with the second-opinion text, to a file of the review-cases skill.
        self.assertIn("agent memory", (CORE / "skills" / "review-cases" / "second-opinion.md").read_text())
        self.assertIn("Agent memory never goes to Codex", (REPO / "CHANGELOG.md").read_text())


if __name__ == "__main__":
    unittest.main()
