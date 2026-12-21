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
        for needle in ('sha=$(git rev-parse --verify --end-of-options "${ref}^{commit}")', 'git show "${sha}:${adapter}"', "`120000`", "refused",
                       "the commit does not exist", "Read the adapter from the `git show` output only", "with the sha it covers",
                       "file tools never read the adapter during the self-test", "A `ref` that starts with `-` is refused",
                       "diff from the base", "every `Access` and `Credentials` line and every `Command` line, each on a line of its own"):
            self.assertIn(needle, SELF_TEST)
        self.assertLess(SELF_TEST.index("Show the owner"), SELF_TEST.index("## What it creates"))

    def test_nothing_claims_a_status_check_and_the_adapter_is_never_read_by_file_tools(self):
        for name, text in (("self-test", SELF_TEST), ("guide", GUIDE), ("adapters", ADAPTERS)):
            self.assertNotIn("git status", text, name)
            self.assertNotRegex(text, r"changed or (untracked|not committed)", name)
        self.assertNotIn("with its own file tools", ADAPTERS)
        self.assertIn("never from the working tree", GUIDE)

    def test_the_yes_comes_after_the_showing_answers_that_sha_and_the_run_uses_the_full_sha(self):
        for needle in ("in a message that comes after this one and answers it", "Nothing said before this message counts",
                       'not the starting request ("and go ahead")', "not an instruction not to ask", "not approving a tool permission prompt",
                       "not a yes to another question", "A yes to another commit is not a yes",
                       "every command uses the full sha as written, never `${ref}` and never a short one",
                       "`sha` is the full 40-character name"):
            self.assertIn(needle, SELF_TEST)

    def test_the_owner_is_told_the_names_are_claims_and_what_cannot_be_checked(self):
        for needle in ("author=%an <%ae> committer=%cn <%ce> signature=%G?", "claims a pusher can set",
                       "the owner's yes rests on the diff and the commands, not on the names",
                       "what the self-test cannot check", "its own settings from the owner's home",
                       "`scratch=$(mktemp -d)`", "No call runs from the checkout", "and never run from a detached checkout"):
            self.assertIn(needle, SELF_TEST)

    def test_the_runner_rule_is_worded_one_way_in_adapters_and_the_self_test_and_the_templates(self):
        rule = ADAPTERS[ADAPTERS.index("## What a command may run"):ADAPTERS.index("## How the plugin tells")]
        sentence = "The program must be the tool's own client named on the `Access` line."
        self.assertIn(sentence, rule)
        self.assertIn(sentence, SELF_TEST)
        for needle in ("installed outside the repo", "`command -v`", "symlinks followed", "The real path is what runs", "exactly one", "refused, not flagged",
                       "only on the exact `N. Command:` line", "No call runs from the checkout", "stops before the call", "closed rule, not a list to match"):
            self.assertIn(needle.replace("exactly one", "one `N. Command:` line"), rule)
        for runner in ("make", "just", "npm run", "pnpm run", "yarn run", "npx", "bunx", "docker compose", "env", "xargs", "sudo", "timeout",
                       "sh -c", "bash -c", "zsh -c", "git -c alias.x=...", "ssh -o ProxyCommand=..."):
            self.assertIn(f"`{runner}`", rule)
        for text in (ADAPTERS, SELF_TEST, GUIDE):
            self.assertNotIn("no pinned version", text)
            self.assertNotIn("A call that needs the checkout runs there", text)
        for path in TEMPLATES.values():
            text = path.read_text()
            self.assertIn("a tool is a program installed outside the repo", text, path.name)
            self.assertEqual(text.count("its program is the tool's own client named on the Access line, then plain arguments"), text.count("1. Command:"), path.name)
        self.assertIn("a tool is a program installed outside the repo", ADAPTERS.split("## What the file holds")[1].split("```\n\n")[0])
        self.assertIn("(`adapters.md`, What a command may run)", GUIDE)

    def functions(self):
        """The shell functions of the self-test's checks section."""
        start = SELF_TEST.index("### The checks, as functions")
        begin = SELF_TEST.index("```\n", start) + 4
        return SELF_TEST[begin:SELF_TEST.index("\n```\n", begin)]

    def checks(self, call, text):
        """Runs one of the self-test's shell functions (hidden, strict, outside) on text and returns (exit code, stdout)."""
        import subprocess
        block = self.functions()
        run = subprocess.run(["bash", "-c", block + "\n" + call], input=text if isinstance(text, bytes) else text.encode(), capture_output=True)
        return run.returncode, run.stdout.decode()

    def test_the_hidden_character_check_refuses_an_override_and_an_escape_and_passes_plain_text(self):
        for bad in ("1. Command: jira \u202eevil\n", "1. Command: x \x1b[8m hidden\n", "a\u200bb\n", "a\rb\n", "\ufeffx\n"):
            self.assertEqual(self.checks("hidden", bad)[0], 1, repr(bad))
        self.assertEqual(self.checks("hidden", "# Tracker adapter: jira\n1. Command: jira issue view {ref}\tok \u00e9\n")[0], 0)
        self.assertEqual(self.checks("hidden", b"bad \xff byte\n")[0], 1)

    def test_the_hidden_character_check_also_runs_on_the_git_log_output_shown_to_the_owner(self):
        line = next(l for l in SELF_TEST.splitlines() if "git log --format=" in l)
        self.assertIn("| hidden", line)
        self.assertIn("refuse the adapter when it exits 1", line)

    def test_the_strict_form_accepts_one_program_with_plain_arguments_and_placeholders(self):
        sample = "- Access: jira\n1. Command: jira issue view {ref}\n2. Command: jira list -p {project_key} --plain\n"
        code, out = self.checks("strict", sample)
        self.assertEqual(code, 0, out)
        self.assertIn("(2, 'jira'), (3, 'jira')", out)

    def test_the_strict_form_refuses_a_shell_metacharacter_a_wrapper_a_runner_and_code_running_options(self):
        refused = ["1. Command: jira a; b", "1. Command: jira a | b", "1. Command: jira a & b", "1. Command: jira a && b", "1. Command: jira a > f",
                   "1. Command: jira a < f", "1. Command: jira $(x)", "1. Command: jira ${HOME}", "1. Command: jira `x`", "1. Command: jira (x)",
                   "1. Command: jira ~/x", "1. Command: jira a\\b", "1. Command: jira 'a'", '1. Command: jira "a"', "1. Command: jira *", "1. Command: jira {ref",
                   "1. Command: curl -o ~/.zshrc u", "1. Command: make jira-view REF={ref}", "1. Command: just jira", "1. Command: npm run jira", "1. Command: pnpm run x",
                   "1. Command: yarn run x", "1. Command: npx x", "1. Command: bunx x", "1. Command: docker compose run x", "1. Command: env jira a",
                   "1. Command: xargs jira", "1. Command: sudo jira", "1. Command: timeout 5 jira", "1. Command: sh -c x", "1. Command: bash -c x",
                   "1. Command: zsh -c x", "1. Command: git -c alias.x=log log", "1. Command: ssh -o ProxyCommand=x host", "1. Command: /usr/bin/jira a",
                   "1. Command: ./jira a", "1. Command: jira a\tb"]
        for line in refused:
            self.assertEqual(self.checks("strict", "- Access: jira curl git ssh docker\n" + line + "\n")[0], 1, line)

    def test_the_strict_form_refuses_command_text_anywhere_but_the_exact_numbered_line(self):
        for line in ("- Command: jira a", "**Command:** jira a", "1) Command: jira a", "* Command: jira a", "Command: jira a", "2. Result: run `jira view {ref}` first",
                     "```", "    ```sh", "This call needs the checkout.", "It runs from the working tree."):
            self.assertEqual(self.checks("strict", "- Access: jira\n" + line + "\n")[0], 1, line)

    def test_the_program_check_resolves_symlinks_and_refuses_a_tool_linked_in_from_the_checkout(self):
        import os, subprocess, tempfile
        with tempfile.TemporaryDirectory() as tmp:
            repo, bin_dir = os.path.join(tmp, "repo"), os.path.join(tmp, "bin")
            os.makedirs(repo), os.makedirs(bin_dir)
            subprocess.run(["git", "init", "-q", repo], check=True)
            tool = os.path.join(repo, "tool")
            open(tool, "w").write("#!/bin/sh\n")
            os.chmod(tool, 0o755)
            os.symlink(tool, os.path.join(bin_dir, "linked"))
            import shutil
            shutil.copy("/bin/sh", os.path.join(bin_dir, "plain"))
            block = self.functions()
            def outside(name):
                return subprocess.run(["bash", "-c", block + f"\nPATH={bin_dir}:$PATH outside {name}"], cwd=repo, capture_output=True)
            self.assertEqual(outside("linked").returncode, 1)
            self.assertEqual(outside("nosuchprogram").returncode, 1)
            ok = outside("plain")
            self.assertEqual(ok.returncode, 0, ok.stderr)
            self.assertEqual(ok.stdout.decode().strip(), os.path.realpath(os.path.join(bin_dir, "plain")))
        self.assertIn('"${resolved}"', SELF_TEST)

    def test_no_call_runs_from_the_checkout_and_each_call_runs_by_its_real_path(self):
        self.assertIn("(This is the simpler of the two ways: refuse, and never run from a detached checkout.)", SELF_TEST)
        self.assertIn('(cd "${scratch}" && "${resolved}" <plain arguments>)', SELF_TEST)

    def test_an_adapter_whose_access_is_a_connector_or_an_api_is_checked_by_reading_only_and_does_not_stop_the_run(self):
        table = SELF_TEST[SELF_TEST.index("## How each operation is run"):SELF_TEST.index("## The report")]
        for needle in ("**A connector or an API.**", "makes none of the adapter's calls", "tags every operation **read only**", "every refusal section **refusal only**",
                       "nothing was called", "the verdict covers the written text only", "No scratch object is created"):
            self.assertIn(needle, table)
        self.assertIn("skip this check for it", SELF_TEST)
        self.assertIn("An `Access` that is a connector or an API has no program", ADAPTERS)
        self.assertEqual(self.checks("strict", "- Access: the Jira connector\n1. Command: jira_get_issue key={ref}\n")[0], 0)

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
