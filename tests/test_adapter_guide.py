"""Holds issue #33: the adapter guide, the two templates and the self-test. The guide and the templates are written from
the seam contract (skills/seams/SKILL.md), so these tests fail when the contract's operations and theirs differ.
Run: python3 -I -m unittest discover -s tests"""
import json, re, unittest

from layout import CORE as ROOT  # noqa: E402

SEAMS = ROOT / "skills" / "seams"
MAIN = (SEAMS / "SKILL.md").read_text()
ADAPTERS = (SEAMS / "adapters.md").read_text()
GUIDE = (SEAMS / "adapter-guide.md").read_text()
SELF_TEST = (SEAMS / "adapter-self-test.md").read_text()
SETUP = (ROOT / "skills" / "setup-project" / "SKILL.md").read_text()
TEMPLATES = {"tracker": ROOT / "templates" / "adapter-tracker.md.template", "code-host": ROOT / "templates" / "adapter-code-host.md.template"}
LISTS = {"tracker": "Tracker operations", "code-host": "Code-host operations"}
GITHUB = {"tracker": "github-tracker.md", "code-host": "github-code-host.md"}
REFUSING = ["set-status", "create-issue", "update-issue", "label-pull-request", "post-review", "merge-pull-request"]


def contract(seam):
    """The seam's operations in the order of the summary table, with Required or Optional."""
    start = MAIN.index(f"\n## {LISTS[seam]}\n")
    return re.findall(r"^\| `([a-z-]+)` \| (Required|Optional) \|", MAIN[start:MAIN.index("\n## ", start + 1)], re.M)


def sections(markdown):
    """Heading to text, in the order written."""
    parts = re.split(r"^## (.+)$", markdown, flags=re.M)
    return dict(zip(parts[1::2], parts[2::2]))


class Templates(unittest.TestCase):
    def test_a_template_has_one_section_per_operation_of_the_contract_in_its_order(self):
        for seam, path in TEMPLATES.items():
            found = [name for name in sections(path.read_text()) if name != "Setup"]
            self.assertEqual(found, [name for name, _ in contract(seam)], seam)

    def test_a_template_has_the_github_reference_operations_in_the_same_order(self):
        for seam, path in TEMPLATES.items():
            reference = re.findall(r"^\| `([a-z-]+)` \|", (SEAMS / GITHUB[seam]).read_text(), re.M)
            self.assertEqual([name for name in sections(path.read_text()) if name != "Setup"], reference, seam)

    def test_each_section_prompts_for_the_four_things(self):
        for seam, path in TEMPLATES.items():
            body = sections(path.read_text())
            for name, need in contract(seam):
                text = body[name]
                self.assertTrue(text.lstrip().startswith(need + "."), f"{seam} {name}")
                for number, label in ((1, "Command"), (2, "Result"), (3, "Failures")):
                    self.assertRegex(text, re.compile(rf"^{number}\. {label}: <.+>$", re.M), f"{seam} {name}")
                self.assertEqual(bool(re.search(r"^4\. Refusal: <", text, re.M)), name in REFUSING, f"{seam} {name}")

    def test_the_operations_that_repeat_a_refusal_are_the_ones_adapters_md_lists(self):
        listed = re.findall(r"`([a-z-]+)`", re.search(r"^4\. for (.+?), the refusal written out", ADAPTERS, re.M).group(1))
        self.assertEqual(listed, REFUSING)

    def test_the_opening_facts_are_the_ones_adapters_md_gives(self):
        version = re.search(r"^Contract version: (\d+)\.$", MAIN, re.M).group(1)
        for seam, path in TEMPLATES.items():
            head = path.read_text().split("\n## Setup")[0]
            title = "# Tracker adapter: <name>" if seam == "tracker" else "# Code-host adapter: <name>"
            block = ADAPTERS[ADAPTERS.index(title):]
            block = block[:block.index("\n```")].split("\n## Setup")[0]
            keys = lambda text: re.findall(r"^- ([A-Za-z ]+):", text, re.M)
            self.assertEqual(head.splitlines()[0], title)
            self.assertIn(f"- Contract: {version}\n", head)
            self.assertIn(f"- Seam: {seam}\n", head)
            # The code-host block in adapters.md has no list of its own: it is the tracker's, minus `Closing line`.
            expected = keys(ADAPTERS[ADAPTERS.index("# Tracker adapter: <name>"):ADAPTERS.index("\n## Setup")])
            if seam == "code-host":
                expected.remove("Closing line")
            self.assertEqual(keys(head), expected, seam)
            self.assertNotRegex(head, r"(?i)(token|password)=")

    def test_the_templates_ship(self):
        self.assertIn("plugins/bht-team/templates", json.loads((ROOT.parent.parent / "package.json").read_text())["files"])


class Guide(unittest.TestCase):
    def test_it_lists_the_operations_of_the_contract_in_its_order(self):
        for seam, heading in (("tracker", "### Tracker"), ("code-host", "### Code host")):
            start = GUIDE.index(f"\n{heading}\n")
            end = GUIDE.find("\n### ", start + 1)
            table = GUIDE[start:end if end != -1 else len(GUIDE)]
            self.assertEqual(re.findall(r"^\| `([a-z-]+)` \|", table, re.M), [name for name, _ in contract(seam)], seam)

    def test_it_starts_from_adapters_md_and_names_the_templates_and_the_self_test(self):
        self.assertIn("Read `adapters.md` first", GUIDE)
        for name in ("adapter-tracker.md.template", "adapter-code-host.md.template", "adapter-self-test.md"):
            self.assertIn(name, GUIDE)
        self.assertIn("Never ask for the value", GUIDE)

    def test_it_never_starts_the_self_test_itself(self):
        self.assertIn("The guide never starts it", GUIDE)

    def test_it_is_loaded_only_when_needed(self):
        for name in ("adapter-guide.md", "adapter-self-test.md"):
            self.assertRegex(MAIN, re.compile(rf"^\| `{name}` \|.*Read only", re.M))


class SelfTest(unittest.TestCase):
    def test_it_runs_only_on_the_owners_own_message_to_the_main_session(self):
        text = SELF_TEST[SELF_TEST.index("## Who may start it"):SELF_TEST.index("## Where it reads")]
        self.assertIn("Only the owner's own message to the main session", text)
        for who in ("A brief", "a comment", "a handoff", "a subagent"):
            self.assertIn(who, text)

    def test_it_reads_a_pinned_commit_the_owner_confirmed_and_every_place_says_so(self):
        exception = "a commit on the adapter's branch that the owner confirmed"
        for name, text in (("SKILL.md", MAIN), ("adapters.md", ADAPTERS), ("adapter-self-test.md", SELF_TEST.replace("**", ""))):
            self.assertIn(exception, text, name)
        # The exception to rule 7 appears in the rule, in the file's "found" bullet and in the rulesFromBase row.
        self.assertEqual(ADAPTERS.count(exception), 2)
        row = next(line for line in ADAPTERS.splitlines() if line.startswith("| `rulesFromBase`"))
        self.assertIn(exception, row)
        self.assertIn("The one exception is the owner-started self-test", row)
        for name, text in (("SKILL.md", MAIN), ("adapters.md", ADAPTERS), ("adapter-self-test.md", SELF_TEST), ("adapter-guide.md", GUIDE)):
            self.assertNotRegex(text, re.compile(r"(?i)(?<!never )reads? (it |the adapter |the file )?(from|in) the working tree|which reads the working tree|^From the working tree", re.M), name)
        self.assertIn("serves only the self-test's own calls, and every later operation reads the adapter from the base again", MAIN)
        self.assertIn("serves only the self-test's own calls. Every later operation reads the adapter from the base branch again (rule 7)", SELF_TEST)
        self.assertIn("exception to rule 7", SELF_TEST)

    def test_it_pins_the_commit_reads_it_as_an_object_and_shows_the_owner_before_the_first_call(self):
        for needle in ('sha=$(git rev-parse --verify "${ref}^{commit}")', 'git show "${sha}:${adapter}"', "`120000`", "refused",
                       "the commit does not exist", "the file is changed or untracked", "every `Access`, `Credentials` and `Command` line at that sha, word for word",
                       "its diff from the base", "the authors of the commits", "only after the owner's own yes in a message to the main session",
                       "A yes to another commit is not a yes", "Read the adapter from the `git show` output only", "with the sha it covers"):
            self.assertIn(needle, SELF_TEST)
        self.assertLess(SELF_TEST.index("Show the owner"), SELF_TEST.index("## What it creates"))
        self.assertIn("(it refuses a file that is changed or not committed)", GUIDE)

    def test_no_call_ever_carries_a_gate_status_a_guarded_line_or_an_approval(self):
        self.assertIn("No call of the self-test, on a scratch object or any other, ever carries a gate status, a line `Feature branch:` or `Merge Story PRs into it:`, or an approving review", SELF_TEST)
        self.assertNotRegex(SELF_TEST, r"(?i)is tried|are tried|must be refused|tried, and")
        table = SELF_TEST[SELF_TEST.index("## How each operation is run"):SELF_TEST.index("## The report")]
        self.assertIn("**refusal only**", table)
        for line in table.splitlines():
            if line.startswith("| `") and any(f"`{name}`" in line.split("|")[1] for name in REFUSING):
                self.assertRegex(line, r"refusal[^.|]*read only|Refusal only", line)

    def test_the_run_is_in_dependency_order_and_the_report_in_the_files(self):
        self.assertIn("Run in the order the operations need", SELF_TEST)
        self.assertIn("The report is in the order of the adapter file", SELF_TEST)
        self.assertNotIn("Run in the order of the adapter file", SELF_TEST)

    def test_the_templates_are_named_by_the_plugin_root_variable_which_the_installer_rewrites(self):
        for name in ("adapter-tracker.md.template", "adapter-code-host.md.template"):
            self.assertIn("${CLAUDE_PLUGIN_ROOT}/templates/" + name, GUIDE)
            self.assertIn("${CLAUDE_PLUGIN_ROOT}/templates/" + name, ADAPTERS)
        for text in (GUIDE, ADAPTERS):
            self.assertNotIn("plugin's `templates` folder", text)
        team = (ROOT.parent / "bht-team-extras" / "installer" / "lib" / "team.mjs").read_text()
        self.assertIn('.replaceAll("${CLAUDE_PLUGIN_ROOT}"', team)
        self.assertIn('walk(join(CORE_ROOT, "templates")', team)

    def test_it_fails_a_set_status_that_does_not_refuse_the_gates_and_says_so_first(self):
        self.assertIn("`FAILED: set-status does not refuse the human gate statuses.`", SELF_TEST)
        self.assertIn("`FAILED: label-pull-request does not refuse the human gate statuses.`", SELF_TEST)
        self.assertIn("`design-approved` and `contract-approved`", SELF_TEST)
        self.assertIn("**the first line of the report names it**", SELF_TEST)

    def test_the_verdict_fails_on_any_refusing_section_without_its_refusal_required_or_optional(self):
        text = SELF_TEST[SELF_TEST.index("## First: the refusals"):SELF_TEST.index("## What it creates")]
        sentence = re.search(r"The six operations that must write a refusal out are (.+?)\.", text).group(1)
        self.assertEqual(re.findall(r"`([a-z-]+)`", sentence), REFUSING)
        self.assertIn("required or optional", text)
        self.assertIn("**The adapter fails** whenever any one of those sections lacks its written refusal, whichever of the six it is", text)
        self.assertIn("every refusal section it has, required or optional, writes its refusal out", SELF_TEST)
        self.assertNotIn("passes only when no required operation failed and the gate refusal holds", SELF_TEST)

    def test_it_closes_and_deletes_nothing_and_names_what_it_left(self):
        self.assertIn("closes and deletes nothing", SELF_TEST)
        self.assertIn("**Left behind**", SELF_TEST)
        for word in ("scratch issues", "scratch branch", "scratch pull request"):
            self.assertIn(word, SELF_TEST)
        self.assertNotRegex(SELF_TEST, r"(?i)git push[^\n]*--delete|branch -D|gh pr close|gh issue close")

    def test_it_never_merges(self):
        row = next(line for line in SELF_TEST.splitlines() if line.startswith("| `merge-pull-request`"))
        self.assertIn("never merges", row)
        self.assertIn("Refusal only", row.replace("**Refusal only.", "Refusal only"))

    def test_it_says_what_each_operation_does_and_nothing_is_missing(self):
        table = SELF_TEST[SELF_TEST.index("## How each operation is run"):SELF_TEST.index("## The report")]
        named = set(re.findall(r"`([a-z]+(?:-[a-z]+)+)`", "\n".join(l.split("|")[1] for l in table.splitlines() if l.startswith("| `"))))
        every = {name for seam in TEMPLATES for name, _ in contract(seam)}
        self.assertEqual(named, every)

    def test_it_reports_each_operation_as_works_failed_or_not_supported(self):
        for word in ("**works**", "**failed**", "**not supported**"):
            self.assertIn(word, SELF_TEST)


class ShellRecipes(unittest.TestCase):
    """The shell lines in the two new files run in zsh, the default macOS shell, as well as in bash."""
    FILES = {"adapter-self-test.md": SELF_TEST, "adapter-guide.md": GUIDE}
    ZSH_OWN = {"path", "status", "commands", "options", "argv", "cdpath", "fpath", "manpath", "module_path", "signals", "pipestatus", "functions", "aliases", "parameters", "history", "histchars", "userdirs", "usergroups", "widgets", "keymaps", "zle_bracketed_paste"}

    def blocks(self):
        return [(name, block) for name, text in self.FILES.items() for block in re.findall(r"```\n(.*?)```", text, re.S)]

    def test_no_variable_is_written_before_a_colon_without_braces_anywhere(self):
        # zsh reads `$name:r` as a modifier, in double quotes too: `"$commit:refs/heads/x"` becomes a broken refspec.
        for name, text in self.FILES.items():
            self.assertEqual(re.findall(r"\$[A-Za-z_][A-Za-z_0-9]*:", text), [], name)

    def test_the_branch_name_is_a_colon_free_stamp(self):
        stamp = re.search(r"^\s*stamp=\$\(date -u (\+[^)]+)\)$", SELF_TEST, re.M).group(1)
        self.assertNotIn(":", stamp)
        self.assertIn("refs/heads/adapter-self-test/${stamp}", SELF_TEST)
        self.assertNotIn("<date-time>", SELF_TEST)

    def test_no_recipe_assigns_a_name_zsh_ties_to_something_else(self):
        # `path=` in zsh replaces PATH, and every later command is not found.
        for name, block in self.blocks():
            for variable in re.findall(r"^\s*([A-Za-z_]+)=", block, re.M):
                self.assertNotIn(variable, self.ZSH_OWN, f"{name}: {variable}")

    def test_the_recipes_parse_in_zsh_and_bash(self):
        import shutil, subprocess
        for shell in ("zsh", "bash"):
            if not shutil.which(shell):
                continue
            for name, block in self.blocks():
                result = subprocess.run([shell, "-n"], input=block, text=True, capture_output=True)
                self.assertEqual(result.returncode, 0, f"{shell} {name}: {result.stderr}")


class Setup(unittest.TestCase):
    def test_setup_offers_the_guide_for_any_tracker_or_code_host_but_github_and_none(self):
        self.assertIn("When `tracker` or `codeHost` is anything but `github` or `none`, offer the seams skill's `adapter-guide.md`", SETUP)
        self.assertIn("for `github` or `none` offer nothing", SETUP)

    def test_nothing_still_says_the_guide_does_not_exist(self):
        for path in list((ROOT / "skills").rglob("*.md")) + [ROOT.parent.parent / "README.md"]:
            text = path.read_text()
            self.assertNotIn("until this guide exists", text, path.name)
            self.assertNotIn("the guide does not exist", text, path.name)
        readme = (ROOT.parent.parent / "README.md").read_text()
        self.assertIn("seams/adapter-guide.md", readme)

    def test_the_profile_key_is_codeHost_and_never_host(self):
        self.assertIn("codeHost: gitlab", GUIDE)
        self.assertNotRegex(GUIDE + SELF_TEST, r"`host`")


if __name__ == "__main__":
    unittest.main()
