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
                       "npm view --@behivetech:registry=https://registry.npmjs.org/ @behivetech/agent-team@<version> gitHead", "`source.commit`", "--ignore-scripts"):
            self.assertIn(phrase, section, phrase)

    def test_the_update_runs_the_package_that_was_checked_not_a_fresh_download(self):
        updating = (ROOT / "docs" / "updating.md").read_text()
        section = updating[updating.index("### Run the installer pinned"):]
        section = section[:section.index("A marketplace install is pinned")]
        step4 = section[section.index("4. **Run the one you checked"):]
        for phrase in ("node <scratch folder>/node_modules/@behivetech/agent-team/plugins/bht-team-extras/installer/bin/agent-team.mjs update",
                       "npm config get @behivetech:registry", "--@behivetech:registry=https://registry.npmjs.org/ @behivetech/agent-team@<version> update"):
            self.assertIn(phrase, step4, phrase)
        for command in ("npm install --ignore-scripts --@behivetech:registry=https://registry.npmjs.org/ @behivetech/agent-team@<version>",
                        "npm view --@behivetech:registry=https://registry.npmjs.org/ @behivetech/agent-team@<version> gitHead", "npm config get @behivetech:registry"):
            self.assertIn(command, section[:section.index("4. **Run the one")], command)
        self.assertIn("the plain `--registry` flag does not override it", section)
        self.assertTrue((EXTRAS / "installer" / "bin" / "agent-team.mjs").is_file())

    def test_the_update_notice_names_the_newest_version_in_its_command(self):
        text = find_script("update-notice.py").read_text()
        self.assertIn('UPDATE_COMMAND = "npx @behivetech/agent-team@{version} update"', text)
        self.assertNotIn("REPO_COPY_COMMAND", text)  # a repo's copy does not carry this script, so it has no command of its own
        self.assertNotIn("VENDORED", text)
        self.assertIn("command.format(version=new)", text)


class ReviewerRuleForAnUntaggedVersion(unittest.TestCase):
    """#107: a copy made from an untagged commit gets a provenance rule the reviewer can pass or fail."""

    def setUp(self):
        # The rule for a vendored copy sits in a file of the reviewer's review-cases skill.
        self.text = (CORE / "skills" / "review-cases" / "vendored-copies.md").read_text()

    def test_the_rule_names_the_recorded_commit_and_how_it_passes_or_fails(self):
        for phrase in ("**A version with no tag.**", "no tag `v<version>` exists", "`source.commit`", "full 40-character sha",
                       "git merge-base --is-ancestor <source.commit> refs/remotes/origin/main", "the file byte-matches the source file at that commit, read by object id in the same way (the same path map)",
                       "It fails, and is must-fix, when `source.commit` is missing, `null`, not a full sha, or not an ancestor of main"):
            self.assertIn(phrase, self.text, phrase)

    def test_every_file_is_byte_matched_not_kinds_of_file(self):
        for phrase in ("**Every file, not kinds of file:**", "EVERY file under `.claude/bht/scripts/`", "`_hook-lib.sh`, `_node-path.sh` and `_npm-guard.sh`",
                       "`.claude/bht/scripts/issue-labels.sh`", "`codex-review.sh` and `.py`", "`npm-publish-batches.sh`", "`npm-trust-all.sh`", "`pq-handshake.sh`",
                       "`repo-profile.py`", "`security-scan.py`", "`setup-project.sh`", "EVERY file under `.claude/bht/mcp/`", "`.claude/bht/templates/bht-profile.schema.json`",
                       "whether or not the PR touches them", "has no source at that commit"):
            self.assertIn(phrase, self.text, phrase)

    def test_the_downgrade_rule_has_a_base_when_the_base_recorded_no_commit(self):
        for phrase in ("**No downgrade:**", '`git merge-base --is-ancestor "<base>" "<new>"` succeeds', "records `null`",
                       "the commit of the base manifest's own `v<version>` tag on main", "when neither exists, say so",
                       "treat a `version` older than the base manifest's as must-fix"):
            self.assertIn(phrase, self.text, phrase)

    def test_the_reviewers_rewrite_is_the_installers_rewrite(self):
        """The four substitutions the reviewer documents, applied in its order to each plugin source, give exactly the bytes the
        installer copies, so the rule can pass for a correct copy and cannot drift from rewrite() without this failing."""
        import json
        steps = re.findall(r"\(\d\) `([^`]+)` becomes `([^`]+)`", self.text)
        self.assertEqual([old for old, _ in steps], ["mcp__plugin_bht-team-extras_bht-cli__", "bht-team-extras:", "bht-team:", "${CLAUDE_PLUGIN_ROOT}"])
        script = ('import {teamFiles} from "./plugins/bht-team-extras/installer/lib/team.mjs";'
                  'console.log(JSON.stringify(teamFiles("1.0.0").filter(f => /\\/(scripts|mcp|templates)\\//.test(f.path)).map(f => [f.path, f.content])));')
        out = subprocess.run(["node", "--input-type=module", "-e", script], cwd=ROOT, capture_output=True, text=True, check=True).stdout
        copied = dict(json.loads(out))
        self.assertGreater(len(copied), 30)

        def source(path):
            rel = path[len(".claude/bht/"):]
            if rel == "mcp/bundle/index.js":
                return EXTRAS / "mcp" / "dist" / "index.js"
            if rel.startswith("mcp/bin/"):
                return EXTRAS / rel
            if rel.startswith("templates/"):
                return CORE / rel
            return CORE / rel if (CORE / rel).exists() else EXTRAS / rel

        def rewritten(text):
            for old, new in steps:
                text = text.replace(old, new)
            return text

        for path, content in copied.items():
            text = source(path).read_text()
            as_is = path.endswith("codex-seccomp.json") or "/mcp/" in path
            self.assertEqual(content, text if as_is else rewritten(text), path)
        # The helpers and the scripts a skill names are among what is checked.
        for name in ("_hook-lib.sh", "_node-path.sh", "_npm-guard.sh", "issue-labels.sh", "codex-review.sh", "codex-review.py", "npm-publish-batches.sh",
                     "npm-trust-all.sh", "pq-handshake.sh", "repo-profile.py", "security-scan.py", "setup-project.sh", "welcome-once.sh"):
            self.assertIn(f".claude/bht/scripts/{name}", copied, name)
        self.assertIn(".claude/bht/templates/bht-profile.schema.json", copied)
        # The copy of the repo holds the label script (item: one copy, in core).
        self.assertIn(".claude/bht/scripts/issue-labels.sh", copied)

    def test_the_tagged_rule_is_still_there(self):
        self.assertIn("byte-matches the plugin at the release tag `v<version>`", self.text)


class LintHookTrustsOnlyACommittedProfile(unittest.TestCase):
    """#108: docs/hooks.md states the boundary, and the scripts say the same."""

    def test_the_docs_state_the_new_boundary(self):
        hooks = (ROOT / "docs" / "hooks.md").read_text()
        for phrase in ("The project's own `.claude/bht-profile.json` counts as lint config too",
                       "ties the command's **text** to the profile on the **base branch**, as this repo has it fetched",
                       "`refs/remotes/origin/HEAD`", "git remote set-head origin --auto", "GIT_NO_LAZY_FETCH=1", "`safe.bareRepository=explicit`", "The linter, its configuration", "git refs migrate --ref-format=reftable", "not compared byte for byte", "init.defaultRefFormat reftable", "Xcode's bundled libgit2", "linked worktrees", "names another `branches.base`",
                       "a profile that is a symlink (or a `.claude` folder that is one)", "a profile that differs from the base branch's",
                       "no remote or no recorded default branch", "no profile on the base branch", "no `git` on the computer", "logs one line that says why",
                       "takes effect only after it is merged on the base branch and fetched",
                       "a profile rewritten by a shell command is not the base branch's",
                       "An agent with Bash can run `git update-ref refs/remotes/origin/main <commit>`", "not a wall against an agent with a shell",
                       "ignores replace refs (`--no-replace-objects`)", "line endings aside", "set `BHT_ALLOW_LINT_CONFIG=1` and restart Claude Code, or save the profile setup shows yourself"):
            self.assertIn(phrase, hooks, phrase)
        self.assertNotIn("the hook trusts `HEAD` of the checked-out branch", hooks)

    def test_the_docs_do_not_claim_a_commit_an_agent_makes_is_safe(self):
        hooks = (ROOT / "docs" / "hooks.md").read_text()
        self.assertNotIn("a commit an agent makes itself is the one gap", hooks)

    def test_setup_says_the_guard_blocks_an_existing_profile_and_the_two_ways_through(self):
        blocked = ("the lint-config guard will block the write", "`BHT_ALLOW_LINT_CONFIG=1`", "or they save the profile you showed themselves")
        home = (CORE / "skills/setup-project/write-profile.md").read_text()
        for phrase in blocked + ("must be merged on the base branch and fetched before the lint hook uses it", "`git update-ref refs/remotes/origin/main ...`"):
            self.assertIn(phrase, home, f"write-profile.md: {phrase}")
        upgrade = (CORE / "skills/setup-project/upgrade.md").read_text()
        for phrase in blocked + ("`write-profile.md`, \"A profile that exists: the lint-config guard\"",):
            self.assertIn(phrase, upgrade, f"upgrade.md: {phrase}")
        self.assertNotIn("must be merged on the base branch and fetched before the lint hook uses it", upgrade)
        changelog = (ROOT / "CHANGELOG.md").read_text()
        self.assertIn("Setup's write of an existing profile is now blocked by the guard: set `BHT_ALLOW_LINT_CONFIG=1` and restart Claude Code, or save the profile setup shows yourself, then commit it.", changelog)

    def test_the_scripts_carry_the_checks(self):
        lint = (CORE / "scripts" / "lint-on-write.sh").read_text()
        for phrase in ('-L "$BHT_ROOT/.claude"', "command -v git", "--no-replace-objects", "GIT_REPLACE_REF_BASE", "GIT_CONFIG_COUNT", "rev-parse --verify --quiet", "cat-file blob", "symbolic-ref --quiet", "show-ref --verify --hash", "for-each-ref", "safe.bareRepository=explicit", "GIT_NO_LAZY_FETCH=1", "git remote set-head origin --auto", "tr -d '\\r'", "differs from the base branch"):
            self.assertIn(phrase, lint, phrase)
        self.assertIn(".claude/bht-profile.json) return 0", (CORE / "scripts" / "guard-lint-config.sh").read_text())


class LabelAskRulesAreSuggested(unittest.TestCase):
    """#109: the rules reach the person where they set the repo up, not only the seams skill."""

    RULES = ("Bash(gh api *issues/*/labels*)", "Bash(gh api *labels[]*)", "Bash(gh issue create *label*)", "Bash(gh issue edit *label*)",
             "Bash(gh pr create *label*)", "Bash(gh pr edit *label*)", "Bash(gh * -l *)", "Bash(gh api *graphql*)")

    def test_the_installing_guide_and_the_getting_started_file_list_every_rule(self):
        getting_started = (EXTRAS / "installer" / "lib" / "team.mjs").read_text()
        installing = (ROOT / "docs" / "installing.md").read_text()
        for rule in self.RULES:
            self.assertIn(rule, installing, rule)
            self.assertIn(rule.replace("Bash(", "\"Bash(").replace(")", ")\""), getting_started, rule)
        self.assertIn("`design-approved` and `contract-approved`, which are yours to set", installing)
        for text in (installing, getting_started, (CORE / "skills" / "seams" / "github-tracker.md").read_text()):
            self.assertNotIn("cover a call that", text)
            self.assertNotRegex(text, r"They cover both")
        self.assertIn("second line", installing)
        self.assertIn("a script file that calls the API", getting_started)
        for text in (installing, getting_started, (CORE / "skills" / "seams" / "github-tracker.md").read_text()):
            self.assertIn("-l<label>", text)
            self.assertRegex(text, r"alias")
            self.assertRegex(text, r"absolute path to (`)?gh")


if __name__ == "__main__":
    unittest.main()
