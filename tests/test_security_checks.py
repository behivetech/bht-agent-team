"""Issue #103: the free scanners, one tool for each check. Pins the zizmor workflow's safety rules and the doc's table."""
import pathlib, re, unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
ZIZMOR = (ROOT / ".github" / "workflows" / "zizmor.yml").read_text()
RELEASE = (ROOT / ".github" / "workflows" / "release-installer.yml").read_text()
DOC = (ROOT / "docs" / "security-checks.md").read_text()


class TheZizmorWorkflow(unittest.TestCase):
    def test_it_runs_only_on_a_pull_request_that_changes_a_workflow_and_never_on_a_draft(self):
        on = ZIZMOR[ZIZMOR.index("\non:\n"):ZIZMOR.index("\npermissions:\n")]
        self.assertIn("pull_request:", on)
        self.assertIn('".github/workflows/**"', on)
        for event in ("push:", "schedule:", "pull_request_target", "workflow_dispatch"):
            self.assertNotIn(event, ZIZMOR)
        self.assertIn("github.event.pull_request.draft == false", ZIZMOR)
        self.assertIn("ready_for_review", on)

    def test_it_has_the_least_permissions_and_the_usage_budget(self):
        self.assertEqual(re.findall(r"^\s*(\w[\w-]*): (read|write)$", ZIZMOR, flags=re.M), [("contents", "read"), ("contents", "read")])
        self.assertNotIn("write", ZIZMOR.replace("# It reads the files and uploads nothing", ""))
        self.assertIn("timeout-minutes: 5", ZIZMOR)
        self.assertIn("cancel-in-progress: true", ZIZMOR)
        self.assertIn("persist-credentials: false", ZIZMOR)

    def test_every_action_is_pinned_to_a_full_commit_id_and_the_tool_to_an_exact_version(self):
        uses = re.findall(r"uses: (\S+)", ZIZMOR)
        self.assertEqual(len(uses), 2)
        for use in uses:
            self.assertRegex(use, r"@[0-9a-f]{40}$", use)
        self.assertRegex(ZIZMOR, r"version: \d+\.\d+\.\d+\n")
        self.assertIn("advanced-security: false", ZIZMOR)

    def test_the_release_workflow_has_no_dependency_cache_and_keeps_its_environment_gate(self):
        self.assertEqual(RELEASE.count("package-manager-cache: false"), RELEASE.count("actions/setup-node@"))
        self.assertEqual(RELEASE.count("environment: npm-release"), 1)


class TheDoc(unittest.TestCase):
    def test_one_table_names_each_kind_of_check_its_owner_when_it_runs_and_what_was_left_out(self):
        table = DOC[DOC.index("## Who owns which check"):DOC.index("## CodeQL")]
        self.assertIn("| Kind of check | Tool that owns it | When it runs | Left out as redundant |", table)
        for tool in ("Dependabot", "CodeQL", "zizmor", "gitleaks", "OpenSSF Scorecard", "pq-handshake.sh", "@quantakrypto/qscan"):
            self.assertIn(tool, table, tool)
        for left_out in ("osv-scanner", "Semgrep", "testssl.sh"):
            self.assertIn(left_out, table, left_out)

    def test_each_tool_run_is_recorded(self):
        for phrase in ("zizmor 1.33.1", "gitleaks 8.30.1", "All six are false positives", "Scorecard 5.7.0", "**Score: 4.9 of 10.**",
                       "Version 0.12.0, pinned exactly", "One stays open: `esbuild`", "It does not become a per-release step"):
            self.assertIn(phrase, DOC, phrase)

    def test_the_updating_doc_and_the_readme_point_to_it(self):
        self.assertIn("docs/security-checks.md", (ROOT / "docs" / "updating.md").read_text())
        self.assertIn("`docs/security-checks.md`", (ROOT / "README.md").read_text())


if __name__ == "__main__":
    unittest.main()
