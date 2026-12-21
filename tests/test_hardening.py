"""The text of three hardening fixes, pinned: the installer's copy and its pinned commands (#107), the lint hook's
trust in the profile (#108) and the gh form's label writes (#109, the rest of it is in test_seams_contract.py).
Run: python3 -I -m unittest discover -s tests"""
import pathlib, re, subprocess, unittest

from layout import CORE, EXTRAS, ROOT, script as find_script  # noqa: E402


def shipped_text_files():
    """Every tracked text file of the repo: what a reader of the plugin, its docs or its installer can be told."""
    names = subprocess.run(["git", "-C", str(ROOT), "ls-files"], capture_output=True, text=True, check=True).stdout.splitlines()
    for name in names:
        path = ROOT / name
        if path.suffix in {".md", ".mjs", ".py", ".sh", ".json", ".yml", ".template", ".ts"} and path.is_file() and "/test" not in name and not name.startswith("tests/"):
            yield name, path.read_text(errors="replace")


class NoInstallerAtLatest(unittest.TestCase):
    """#107: no doc, agent, skill, script or installer message tells a repo to run the installer at @latest."""

    def test_nothing_shipped_names_the_installer_at_latest(self):
        found = [name for name, text in shipped_text_files() if re.search(r"agent-team@latest", text)]
        self.assertEqual(found, [])

    def test_every_run_of_the_installer_in_the_docs_names_a_version(self):
        for name in ("docs/installing.md", "docs/updating.md", "plugins/bht-team-extras/README.md", "plugins/bht-team-extras/cloud/README.md"):
            text = (ROOT / name).read_text()
            # `npx @behivetech/agent-team` followed by a command word, with no @version between them.
            bare = re.findall(r"npx @behivetech/agent-team (?:init|verify|update)\b", text)
            self.assertEqual(bare, [], name)

    def test_the_update_says_how_to_check_a_version_first(self):
        updating = (ROOT / "docs" / "updating.md").read_text()
        section = updating[updating.index("### Run the installer pinned, after checking where it came from"):]
        section = section[:section.index("A marketplace install is pinned")]
        for phrase in ("`@latest`", "`--dry-run` runs the downloaded code too", "npm audit signatures", "git merge-base --is-ancestor refs/tags/v<version>^{commit} refs/remotes/origin/main",
                       "npm view @behivetech/agent-team@<version> gitHead", "npx @behivetech/agent-team@<version> update", "`source.commit`", "--ignore-scripts"):
            self.assertIn(phrase, section, phrase)

    def test_the_update_notice_names_the_newest_version_in_its_command(self):
        text = find_script("update-notice.py").read_text()
        self.assertIn('UPDATE_COMMAND = "npx @behivetech/agent-team@{version} update"', text)
        self.assertIn('REPO_COPY_COMMAND = "npx @behivetech/agent-team@{version} init --update"', text)
        self.assertIn("command.format(version=new)", text)


class ReviewerRuleForAnUntaggedVersion(unittest.TestCase):
    """#107: a copy made from an untagged commit gets a provenance rule the reviewer can pass or fail."""

    def setUp(self):
        self.text = (CORE / "agents" / "reviewer.md").read_text()

    def test_the_rule_names_the_recorded_commit_and_how_it_passes_or_fails(self):
        for phrase in ("**A version with no tag.**", "no tag `v<version>` exists", "`source.commit`", "full 40-character sha",
                       "git merge-base --is-ancestor <source.commit> refs/remotes/origin/main", "git show <source.commit>:<plugin path>",
                       "It fails, and is must-fix, when `source.commit` is missing, `null`, not a full sha, or not an ancestor of main"):
            self.assertIn(phrase, self.text, phrase)

    def test_the_tagged_rule_is_still_there(self):
        self.assertIn("byte-matches the plugin at the release tag `v<version>`", self.text)


class LintHookTrustsOnlyACommittedProfile(unittest.TestCase):
    """#108: docs/hooks.md states the boundary, and the scripts say the same."""

    def test_the_docs_state_the_new_boundary(self):
        hooks = (ROOT / "docs" / "hooks.md").read_text()
        for phrase in ("The project's own `.claude/bht-profile.json` counts as lint config too",
                       "only from a profile that git tracks and that is unchanged from `HEAD`",
                       "a profile that is a symlink (or a `.claude` folder that is one)", "a profile that is not committed in `HEAD`",
                       "a profile that differs from `HEAD`", "no `git` on the computer", "logs one line that says why",
                       "a profile rewritten by a shell command is not the committed one"):
            self.assertIn(phrase, hooks, phrase)

    def test_the_scripts_carry_the_checks(self):
        lint = (CORE / "scripts" / "lint-on-write.sh").read_text()
        for phrase in ('-L "$BHT_ROOT/.claude"', "command -v git", "rev-parse --verify --quiet", "hash-object --no-filters", "cat-file blob", "differs from HEAD"):
            self.assertIn(phrase, lint, phrase)
        self.assertIn(".claude/bht-profile.json) return 0", (CORE / "scripts" / "guard-lint-config.sh").read_text())


class LabelAskRulesAreSuggested(unittest.TestCase):
    """#109: the rules reach the person where they set the repo up, not only the seams skill."""

    RULES = ("Bash(gh api *issues/*/labels*)", "Bash(gh api *labels[]*)", "Bash(gh issue create *label*)", "Bash(gh issue edit *label*)",
             "Bash(gh pr create *label*)", "Bash(gh pr edit *label*)")

    def test_the_installing_guide_and_the_getting_started_file_list_every_rule(self):
        getting_started = (EXTRAS / "installer" / "lib" / "team.mjs").read_text()
        installing = (ROOT / "docs" / "installing.md").read_text()
        for rule in self.RULES:
            self.assertIn(rule, installing, rule)
            self.assertIn(rule.replace("Bash(", "\"Bash(").replace(")", ")\""), getting_started, rule)
        self.assertIn("`design-approved` and `contract-approved`, which are yours to set", installing)


if __name__ == "__main__":
    unittest.main()
