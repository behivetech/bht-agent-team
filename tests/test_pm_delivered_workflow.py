"""ATEAM-92: pins what the merge workflow (.github/workflows/pm-delivered.yml) is held to, in docs/pm-delivered.md.
It is the one workflow that holds the pm token, so the text is read line by line, as test_security_checks.py does.
Run: python3 -I -m unittest discover -s tests"""
import json, pathlib, re, unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
WORKFLOWS = ROOT / ".github" / "workflows"
TEXT = (WORKFLOWS / "pm-delivered.yml").read_text()
SECRET = "secrets.PM_TOKEN_ATEAM"
CODE = [ROOT / "scripts" / "pm-mark-delivered.mjs", ROOT / "scripts" / "lib" / "pm-delivered.mjs", ROOT / "scripts" / "lib" / "pm-delivered-text.mjs"]


def code_lines(text):
    """The file without comment lines, so a comment may talk about what the file must not do."""
    return "\n".join(line for line in text.splitlines() if not line.lstrip().startswith("#"))


class TheMergeWorkflow(unittest.TestCase):
    def test_it_starts_only_on_a_push_to_main(self):
        on = TEXT[TEXT.index("\non:\n"):TEXT.index("\npermissions:")]
        self.assertEqual(re.sub(r"\s+", " ", on).strip(), "on: push: branches: - main")
        for event in ("pull_request", "workflow_dispatch", "schedule", "workflow_run"):
            self.assertNotIn(event, code_lines(TEXT))

    def test_it_has_no_permissions_at_the_top_and_two_read_scopes_on_its_one_job(self):
        self.assertRegex(TEXT, r"(?m)^permissions: \{\}$")
        self.assertEqual(re.findall(r"(?m)^  (\w[\w-]*):$", TEXT[TEXT.index("\njobs:\n"):]), ["deliver"])
        self.assertEqual(re.findall(r"^\s*([\w-]+): (read|write)\b", TEXT, flags=re.M), [("contents", "read"), ("pull-requests", "read")])

    def test_it_is_off_until_the_variable_is_on_and_binds_the_one_environment(self):
        self.assertIn("    if: vars.PM_DELIVERED == 'on'\n", TEXT)
        self.assertIn("    environment: pm-ateam\n", TEXT)
        self.assertEqual(TEXT.count("environment:"), 1)
        self.assertIn("    runs-on: ubuntu-latest\n", TEXT)
        self.assertIn("    timeout-minutes: 5\n", TEXT)

    def test_it_runs_one_group_for_each_commit_and_never_cancels_one(self):
        self.assertIn("  group: pm-delivered-${{ github.sha }}\n  cancel-in-progress: false\n", TEXT)

    def test_every_action_is_pinned_to_a_full_commit_id_and_the_checkout_keeps_no_credential(self):
        uses = re.findall(r"uses: (\S+)", TEXT)
        self.assertEqual(len(uses), 2)
        for use in uses:
            self.assertRegex(use, r"@[0-9a-f]{40}$", use)
        self.assertIn("persist-credentials: false", TEXT)
        self.assertIn("ref: ${{ github.sha }}", TEXT)

    def test_it_installs_and_caches_nothing(self):
        self.assertIn("package-manager-cache: false", TEXT)
        self.assertNotRegex(code_lines(TEXT), r"npm (ci|install)|pnpm|yarn|actions/cache")

    def test_one_run_line_with_no_expression_and_the_pull_request_text_never_in_it(self):
        runs = re.findall(r"(?m)^\s+run: (.*)$", TEXT)
        self.assertEqual(runs, ["node scripts/pm-mark-delivered.mjs"])
        self.assertNotIn("github.event", code_lines(TEXT))

    def test_the_secret_is_named_once_and_only_by_this_workflow(self):
        self.assertEqual(TEXT.count(SECRET), 1)
        self.assertIn("          PM_TOKEN_ATEAM: ${{ secrets.PM_TOKEN_ATEAM }}\n", TEXT)
        named = [path.name for path in sorted(WORKFLOWS.glob("*.y*ml")) if SECRET in path.read_text()]
        self.assertEqual(named, ["pm-delivered.yml"])
        self.assertNotIn("secrets: inherit", TEXT)

    def test_the_step_that_holds_the_secret_carries_only_four_names(self):
        env = TEXT[TEXT.index("        env:\n"):]
        self.assertEqual(re.findall(r"(?m)^          (\w+):", env), ["PUSHED_SHA", "REPOSITORY", "GH_TOKEN", "PM_TOKEN_ATEAM"])

    def test_the_scripts_spawn_no_process_and_name_no_secret_value(self):
        for path in CODE:
            text = path.read_text()
            self.assertNotRegex(text, r"child_process|execSync|execFile|spawn", path.name)
            self.assertNotRegex(text, r"secrets\.|process\.env\.PM_TOKEN", path.name)

    def test_the_package_does_not_ship_the_workflow_or_its_scripts(self):
        files = json.loads((ROOT / "package.json").read_text())["files"]
        for shipped in files:
            for path in ("scripts/pm-mark-delivered.mjs", "scripts/lib/pm-delivered.mjs", ".github/workflows/pm-delivered.yml"):
                self.assertFalse(path == shipped or path.startswith(shipped.rstrip("/") + "/"), shipped)

    def test_the_node_tests_of_the_scripts_run_with_the_rest(self):
        scripts = json.loads((ROOT / "package.json").read_text())["scripts"]
        self.assertIn("scripts/lib/*.test.mjs", scripts["test"])
        self.assertIn("scripts/lib/*.test.mjs", scripts["test:all"])

    def test_the_doc_names_the_four_owner_steps(self):
        doc = (ROOT / "docs" / "pm-delivered.md").read_text()
        for phrase in ("`pm-ateam`", "`main` only", "`PM_TOKEN_ATEAM`", "`PM_DELIVERED`", "`on`", "`Merged into main: <pull request URL>`"):
            self.assertIn(phrase, doc, phrase)


if __name__ == "__main__":
    unittest.main()
