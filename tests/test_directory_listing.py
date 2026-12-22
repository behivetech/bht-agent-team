"""Holds issue #31: what the directory's listing reads, and what a stranger and the owner need at submission.
Run: python3 -I -m unittest discover -s tests

One class per acceptance criterion a text check can hold. The directory builds the listing from the core plugin's
`plugin.json` and the README in the plugin's folder, so the checks on the README hold for the repository's README
(what someone landing on the repo reads) and for the core plugin's README (what the listing shows)."""
import importlib.util, json, re, subprocess, unittest

from layout import CORE, EXTRAS, ROOT, script as find_script

MANIFEST = CORE / ".claude-plugin" / "plugin.json"
REPO_URL = "https://github.com/behivetech/bht-agent-team"
CONTACT = "https://www.behivetech.com/contact"


def manifest():
    return json.loads(MANIFEST.read_text())


def load(name):
    spec = importlib.util.spec_from_file_location(name.replace("-", "_"), find_script(f"{name}.py"))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class TheManifestHasEveryListingField(unittest.TestCase):
    """Criterion 5: plugin.json passes, has every listing field the issue names, and its version is the new major."""

    def test_every_listing_field_is_set(self):
        plugin = manifest()
        for field in ["name", "displayName", "description", "icon", "documentationUrl", "supportUrl", "privacyPolicyUrl",
                      "homepage", "repository", "license", "keywords", "version", "author"]:
            self.assertTrue(plugin.get(field), field)
        self.assertEqual(plugin["name"], "bht-team")  # a published plugin is never renamed
        self.assertEqual(plugin["license"], "MIT")
        self.assertGreaterEqual(len(plugin["keywords"]), 3)

    def test_the_version_is_the_new_major_everywhere(self):
        for version in [manifest()["version"], json.loads((EXTRAS / ".claude-plugin" / "plugin.json").read_text())["version"], json.loads((ROOT / "package.json").read_text())["version"]]:
            self.assertRegex(version, r"^3\.\d+\.\d+$")

    def test_the_links_are_https_and_point_where_they_should(self):
        plugin = manifest()
        for field in ["documentationUrl", "supportUrl", "privacyPolicyUrl", "homepage", "repository"]:
            self.assertTrue(plugin[field].startswith("https://"), field)
        self.assertEqual(plugin["privacyPolicyUrl"], f"{REPO_URL}/blob/main/PRIVACY.md")
        self.assertEqual(plugin["documentationUrl"], f"{REPO_URL}#readme")
        self.assertEqual(plugin["supportUrl"], CONTACT)

    def test_the_icon_is_the_square_png_in_the_plugin(self):
        icon = manifest()["icon"]
        self.assertTrue(icon.startswith("./"), icon)
        data = (CORE / icon).read_bytes()
        self.assertEqual(data[:8], b"\x89PNG\r\n\x1a\n")
        width, height = int.from_bytes(data[16:20], "big"), int.from_bytes(data[20:24], "big")
        self.assertEqual(width, height)
        self.assertTrue(512 <= width <= 2048, width)
        self.assertLess(len(data), 2 * 1024 * 1024)

    def test_the_description_is_for_a_stranger_and_claims_github_only(self):
        description = manifest()["description"]
        for phrase in ["GitHub", "React", "pull request", "approves"]:
            self.assertIn(phrase, description, phrase)
        # The listing claims GitHub only until another tracker or host has been run for real.
        for other in ["GitLab", "Bitbucket", "Jira", "Linear", "Azure"]:
            self.assertNotIn(other, description, other)
        self.assertNotIn("BEhive Tech's", description)

    def test_the_marketplace_entries_carry_no_listing_field(self):
        # The directory reads the listing fields from plugin.json only; in a marketplace entry the validator flags them.
        for entry in json.loads((ROOT / ".claude-plugin" / "marketplace.json").read_text())["plugins"]:
            for field in ["icon", "documentationUrl", "supportUrl", "privacyPolicyUrl", "termsOfServiceUrl"]:
                self.assertNotIn(field, entry, (entry["name"], field))


READMES = [ROOT / "README.md", CORE / "README.md"]
# The README's order, from the issue's decisions.
ORDER = ["## What you get", "## The house style, and why", "## What you need", "## Install", "## The first run",
         "## What loads where", "## Tracker and code host", "## Privacy", "## Support and security", "## Troubleshooting"]
GROUPS = ["styling", "atomicLevels", "codeShape", "backendLayout", "darkFirst", "performance", "ciBudget", "manualDeploys", "toolchainPins"]
FIRM = ["Human gates", "base branch", "data", "Secrets by name", "personal-data floor", "HIPAA", "security checks",
        "accessibility target", "leftovers"]


def section(text, heading):
    start = text.index(heading)
    following = text.find("\n## ", start + len(heading))
    return text[start:following if following != -1 else len(text)]


class TheReadmeTellsAStranger(unittest.TestCase):
    """Criteria 1 to 3: the first screen says what and for whom; one section states the house style, its reasons, the
    firm rules and how to turn a rule off; the README says what loads in chat, in Cowork and in Claude Code."""

    def test_the_root_readme_follows_the_order(self):
        readme = (ROOT / "README.md").read_text()
        self.assertEqual([h for h in ORDER if h in readme], ORDER)
        self.assertEqual(sorted(ORDER, key=readme.index), ORDER)

    def test_the_first_screen_says_what_it_is_and_for_whom(self):
        for path in READMES:
            first = "\n".join(path.read_text().splitlines()[:3])  # the title and the first paragraph
            self.assertLess(len(re.findall(r"\w+", first)), 120, path)
            for phrase in ["agents", "Claude Code", "GitHub issue", "pull request", "It is for", "React"]:
                self.assertIn(phrase, first, (path, phrase))

    def test_one_section_states_the_house_style_its_reasons_the_firm_rules_and_the_way_out(self):
        style = section((ROOT / "README.md").read_text(), "## The house style, and why")
        for group in GROUPS:
            self.assertRegex(style, rf"\| `{group}` \|[^\n]*\|[^\n]*\|", group)  # each group with its reason in the table
        for rule in FIRM:
            self.assertIn(rule, style, rule)
        self.assertEqual(style.count("Reason:"), 8)  # one per firm rule bullet
        self.assertIn("**To turn a group off**", style)
        self.assertIn("`standards.off`", style)
        example = json.loads(re.search(r"```json\n(.*?)```", style, re.S).group(1))
        schema = json.loads((CORE / "templates" / "bht-profile.schema.json").read_text())
        names = {each["const"] for kind in ("styleGroup", "defaultGroup") for each in schema["$defs"][kind]["oneOf"]}
        self.assertEqual(set(GROUPS), names, "the README's table names every group the schema accepts")
        self.assertTrue(set(example["standards"]["off"]) <= names)
        firm = {each["const"] for each in schema["$defs"]["firmRule"]["oneOf"]}
        self.assertEqual(len(firm), 9)  # gates, base branch, data, secrets, floor, HIPAA, security, a11y, leftovers
        core = section((CORE / "README.md").read_text(), "## The house style, and why")
        for group in GROUPS:
            self.assertIn(f"`{group}`", core, group)
        self.assertIn("`standards.off`", core)

    def test_it_says_what_loads_in_chat_in_cowork_and_in_claude_code(self):
        where = section((ROOT / "README.md").read_text(), "## What loads where")
        header = next(line for line in where.splitlines() if line.startswith("| Part"))
        for surface in ["Chat", "Cowork", "Claude Code"]:
            self.assertIn(surface, header)
        rows = {line.split("|")[1].strip().split(" (")[0]: [c.strip() for c in line.split("|")[2:5]]
                for line in where.splitlines() if line.startswith("| ") and not line.startswith("| Part")}
        self.assertEqual(rows["Skills"], ["Loads", "Loads", "Loads"])
        self.assertEqual(rows["Agents"], ["Not loaded", "Loads", "Loads"])
        self.assertEqual(rows["Hooks"], ["Not loaded", "Loads", "Loads"])
        for phrase in ["**In chat alone**", "**In Cowork**", "**In Claude Code**"]:
            self.assertIn(phrase, where, phrase)
        core = section((CORE / "README.md").read_text(), "## What loads where")
        for surface in ["chat", "Cowork", "Claude Code"]:
            self.assertIn(surface, core)

    def test_the_core_needs_no_python_and_github_is_the_only_host_claimed(self):
        need = section((ROOT / "README.md").read_text(), "## What you need")
        self.assertIn("no python3", need)
        self.assertNotIn("Node 18", need)
        host = section((ROOT / "README.md").read_text(), "## Tracker and code host")
        self.assertIn("claims GitHub only", host)
        self.assertNotIn("python3", (CORE / "README.md").read_text().replace("no python3", ""))

    def test_the_own_registry_applies_only_with_the_behivetech_source(self):
        skip = section((ROOT / "docs" / "installing.md").read_text(), "## What you can skip")
        line = next(l for l in skip.splitlines() if "**Your own component registry.**" in l)
        self.assertIn("Only with `components: behivetech`", line)

    def test_support_security_and_one_line_for_help(self):
        support = section((ROOT / "README.md").read_text(), "## Support and security")
        self.assertIn("`SECURITY.md`", support)
        self.assertIn(CONTACT, support)
        self.assertEqual(sum("help setting the team up" in l for l in support.splitlines()), 1)
        self.assertTrue((ROOT / "SECURITY.md").is_file())
        self.assertIn(CONTACT, (CORE / "README.md").read_text())

    def test_the_long_guides_moved_to_docs_and_the_readme_links_them(self):
        readme = (ROOT / "README.md").read_text()
        for doc in ["the-team.md", "review-and-compliance.md", "hooks.md", "installing.md", "updating.md", "repository-layout.md"]:
            self.assertTrue((ROOT / "docs" / doc).is_file(), doc)
            self.assertIn(f"`docs/{doc}`", readme, doc)
        self.assertLess(len(re.findall(r"\w+", re.sub(r"```.*?```", "", readme, flags=re.S))), 3000)


class ThePrivacyStatementListsEveryCall(unittest.TestCase):
    """Criterion 4: PRIVACY.md lists every network call the core makes, and plugin.json links to it."""

    def setUp(self):
        self.privacy = (ROOT / "PRIVACY.md").read_text()
        self.core = section(self.privacy, "## Every network call the core plugin makes")

    def test_the_manifest_links_it(self):
        self.assertEqual(manifest()["privacyPolicyUrl"], f"{REPO_URL}/blob/main/{'PRIVACY.md'}")
        self.assertIn("PRIVACY.md", (ROOT / "README.md").read_text())

    def test_it_says_nothing_is_collected_and_there_is_no_server(self):
        for phrase in ["We collect nothing", "no server of their own", "your own sign-in"]:
            self.assertIn(phrase, self.privacy, phrase)

    def test_every_declared_host_is_listed(self):
        for host in manifest()["network"]["hosts"]:
            self.assertIn(f"`{host}`", self.core, host)

    # Hosts that shipped text mentions without anyone calling them: an identifier inside a file, or a placeholder.
    NOT_A_CALL = {
        "json-schema.org": "the `$schema` identifier of a JSON file",
        "openapi.vercel.sh": "the `$schema` identifier of vercel.json",
        "staging.example.com": "a placeholder in the QA notes template",
        "app-git-": "the start of a preview address pattern in the profile template",
    }
    # A host the statement names by its service, not by its address.
    NAMED_BY_SERVICE = {"www.figma.com": "Figma"}

    def listed_hosts(self):
        # Exact hosts: each backticked name in the core table or address in the statement, not a substring of some longer host or sentence.
        return set(re.findall(r"`([a-z0-9][a-z0-9.-]*\.[a-z]{2,})`", self.core)) | set(re.findall(r"https?://([a-z0-9.-]+)", self.privacy))

    def shipped_text(self):
        # The setup guides are steps a person takes in their own browser or terminal (install gh, install Claude Code);
        # no agent follows those links. PRIVACY.md says so, and the test checks that sentence.
        guides = CORE / "skills" / "setup-guides" / "guides"
        self.assertIn("The setup guides link to sites", self.privacy)
        for path in sorted(CORE.rglob("*")):
            if path.is_file() and guides not in path.parents and path.suffix in {".md", ".template", ".json", ".sh", ".py", ".yml"}:
                yield path, path.read_text()

    def test_every_host_in_the_core_s_shipped_text_is_listed(self):
        # Every address, wherever it sits (a curl line, a prose instruction, a template), not only the ones beside a
        # trigger word: a host is listed in PRIVACY.md, is a service the statement names, or is on NOT_A_CALL.
        found = set()
        for path, text in self.shipped_text():
            found |= {host.lower() for host in re.findall(r"https?://([a-z0-9.-]+)", text, re.I)}
        for expected in ["registry.npmjs.org", "nextjs.org", "turborepo.dev", "lingui.dev", "www.npmjs.com"]:
            self.assertIn(expected, found, expected)
        for host in sorted(found):
            if host in self.NOT_A_CALL:
                continue
            self.assertTrue(host in self.listed_hosts() or self.NAMED_BY_SERVICE.get(host, "\0") in self.privacy, host)

    def test_the_starters_row_names_each_host_and_each_telemetry_switch(self):
        row = next(line for line in self.core.splitlines() if "Setup suggests a starter" in line)
        for phrase in ["registry.npmjs.org", "github.com", "api.github.com", "codeload.github.com", "telemetry.vercel.com",
                       "plugins-telemetry.labs.vercel.dev", "DO_NOT_TRACK", "TURBO_TELEMETRY_DISABLED", "DISABLE_TELEMETRY"]:
            self.assertIn(phrase, row, phrase)
        self.assertIn("and the starters you run yourself", self.core)

    def test_every_install_the_core_s_text_gives_is_listed(self):
        # The package-runner and global-install commands (npx, dlx, bunx, npm install -g, plugins add) shipped text gives: each package, plugin or
        # tool it names is in the table. Found by command, so a bare instruction with no URL on the line is seen too.
        command = re.compile(r"\b(?:npx(?! plugins add)|pnpm dlx|yarn dlx|bunx|npm install -g|npm i -g|claude plugin marketplace add|npx plugins add)\s+(?:-\S+\s+)*([@\w][\w@./-]*)")
        found = set()
        for path, text in self.shipped_text():
            found |= {m.rstrip(".") for m in command.findall(text)}
        for expected in ["create-bht-app", "create-bht-component-registry", "vercel/vercel-plugin", "create-turbo@latest"]:
            self.assertIn(expected, found, expected)
        for name in sorted(found):
            self.assertRegex(self.core, r"(?<![\w@./-])" + re.escape(name) + r"(?![\w@./-])", name)

    def test_the_installs_and_documentation_reads_are_listed(self):
        for phrase in ["`playwright install chromium`", "`@playwright/test`", "`npm install -g npm@latest`", "Claude in Chrome",
                       "`@behivetech/styles`", "`@behivetech/tokens`", "public documentation", "homepage"]:
            self.assertIn(phrase, self.core, phrase)
        # network.hosts stays the two hosts the work itself uses; the statement says why the others are not in it.
        self.assertIn("public documentation reads, and package or tool installs", self.core)

    def test_agent_memory_is_described_as_the_agents_own_local_notes(self):
        store = section(self.privacy, "## What they store, and where")
        self.assertIn("~/.claude/agent-memory/", store)
        self.assertIn("on their own", store)
        self.assertNotIn("nothing else", store)
        agents = sum(1 for path in (CORE / "agents").glob("*.md") if re.search(r"^memory: user$", path.read_text(), re.M))
        self.assertIn({8: "eight"}.get(agents, str(agents)), store)
        self.assertIn("time (UTC)", store)  # the welcome marker holds a timestamp

    def test_every_kind_of_call_is_in_the_table(self):
        for phrase in ["`gh api`", "GitHub connector", "`git push`", "registry.npmjs.org/-/v1/search", "`npm view`",
                       "component proposal", "behivetech/bht-agent-team", "Figma", "staging site", "claude.ai", "deploy",
                       "`npm publish`", "The hooks make no network call"]:
            self.assertIn(phrase, self.core, phrase)

    def test_the_hooks_really_make_no_call(self):
        call = re.compile(r"(^|[\s;|&(`])(curl|wget|nc|gh|npm|npx|git)\s|https?://", re.M)
        for path in (CORE / "scripts").glob("*.sh"):
            if path.name == "issue-labels.sh":  # not a hook: an agent runs it where it would call gh itself (PRIVACY.md)
                continue
            code = "\n".join(line for line in path.read_text().splitlines() if not line.lstrip().startswith("#"))
            # The lint hook asks local git (never a remote) for the base branch's profile: read-only
            # subcommands on the project folder, and the check that git is there. Nothing else of git is allowed.
            code = code.replace('bht_git() { GIT_NO_LAZY_FETCH=1 git --no-replace-objects -c safe.bareRepository=explicit -C "$BHT_ROOT" "$@"; }', "")
            code = re.sub(r'bht_git (rev-parse|cat-file|symbolic-ref|show-ref|for-each-ref|config|show|--version) ', "", code)
            code = code.replace('bht_git() { GIT_NO_LAZY_FETCH=1 git --no-replace-objects -c safe.bareRepository=explicit -C "$BHT_PROJECT" "$@"; }', "")  # the guard's own, same read-only form
            code = code.replace("command -v git ", "")
            code = re.sub(r'give_up "[^"]*"', "give_up", code)  # the one-line reasons are text, not calls
            self.assertIsNone(call.search(code), path.name)

    def test_the_lint_hook_uses_only_local_git(self):
        code = (CORE / "scripts" / "lint-on-write.sh").read_text()
        calls = re.findall(r'bht_git (\S+)', code)
        self.assertEqual(sorted(set(calls)), ["--version", "cat-file", "config", "for-each-ref", "rev-parse", "show-ref", "symbolic-ref"])
        self.assertIn('GIT_NO_LAZY_FETCH=1 git --no-replace-objects -c safe.bareRepository=explicit -C "$BHT_ROOT"', code)

    def test_what_the_extras_add_is_listed(self):
        extras = section(self.privacy, "## What the extras plugin adds")
        for phrase in ["bht-cli MCP server", "Codex", "OpenAI", "Copilot", "installer", "update notice", "BHT_PROJECT_TOKEN",
                       "npm publishing", "cloud setup"]:
            self.assertIn(phrase, extras, phrase)
        # The hosts the extras' own code calls.
        for path in [EXTRAS / "mcp" / "src" / "github.ts", EXTRAS / "scripts" / "update-notice.py", EXTRAS / "scripts" / "codex-review.py"]:
            for host in set(re.findall(r"https://([a-z0-9.-]+)/", path.read_text())):
                self.assertIn(host, extras, (path.name, host))


class NoCurrencyAmount(unittest.TestCase):
    """Criterion 6: searched for a currency amount, the repository has none."""

    AMOUNT = re.compile(r"[€£¥]\s?\d|\$\s?\d{1,3}(,\d{3})+|\$\d+\.\d{2}\b|\$\d{2,}|\$ \d|\b\d[\d,.]*\s?(USD|EUR|GBP|dollars?|euros?)\b"
                        r"|\b(USD|EUR|GBP)\s?\d", re.I)

    def test_the_pattern_finds_an_amount(self):
        # Built from parts, so this file holds no amount itself.
        for sample in ["$" + "1,234", "$" + "12", "$" + "1.23", "€" + "12", "£" + "3", "123" + " USD", "USD " + "123", "12" + " dollars"]:
            self.assertRegex(sample, self.AMOUNT, sample)
        for shell in ['"$1"', "$2", "${10}", "$#"]:
            self.assertNotRegex(shell, self.AMOUNT, shell)

    def test_no_tracked_file_holds_one(self):
        listed = subprocess.run(["git", "ls-files", "-z"], cwd=ROOT, capture_output=True, text=True)
        if listed.returncode != 0:
            self.skipTest("not a git checkout")
        checked = 0
        for name in filter(None, listed.stdout.split("\0")):
            path = ROOT / name
            if not path.is_file() or path.suffix in {".png", ".jpg", ".ico"}:
                continue
            text = path.read_text(errors="replace")
            checked += 1
            self.assertIsNone(self.AMOUNT.search(text), f"{name}: {self.AMOUNT.search(text) and self.AMOUNT.search(text).group(0)}")
        self.assertGreater(checked, 100)


class TheSubmissionAnswersAreReady(unittest.TestCase):
    """Criterion 7: docs/directory-submission.md answers the form's data-handling and compliance steps and gives
    three example prompts; the listing gates stay open."""

    def setUp(self):
        self.doc = (ROOT / "docs" / "directory-submission.md").read_text()

    def test_it_answers_the_data_handling_questions(self):
        data = section(self.doc, "## Step 3: Data handling")
        for question in ["read or store personal data", "send data to services other than its declared connectors",
                         "How long does it keep data", "intended for people under 18"]:
            self.assertIn(question, data, question)
        self.assertIn("`PRIVACY.md`", data)
        self.assertIn("agent-memory", data)
        self.assertIn("hooks.log", data)

    def test_it_answers_the_compliance_step(self):
        compliance = section(self.doc, "## Step 4: Compliance")
        for phrase in ["Contact email", "acknowledgements", "Software Directory Terms", "Software Directory Policy"]:
            self.assertIn(phrase, compliance, phrase)

    def test_it_gives_three_example_prompts(self):
        prompts = section(self.doc, "## Three example prompts")
        self.assertEqual(len(re.findall(r"^\d\. \*\*", prompts, re.M)), 3)
        for command in ["/bht-team:setup-project", "/bht-team:plan-feature", "/bht-team:work-issue"]:
            self.assertIn(command, prompts, command)

    def test_the_gates_are_open_and_nothing_is_claimed(self):
        gates = section(self.doc, "## Before submitting: the gates (open)")
        boxes = re.findall(r"^- \[( |x)\] (.*)$", gates, re.M)
        self.assertGreaterEqual(len(boxes), 6)
        # The release steps may be ticked as they happen; the owner's three gates stay open until the owner ticks them.
        for gate in ["on the owner's own work", "outside the company", "explicit go"]:
            self.assertEqual([box for box, line in boxes if gate in line], [" "], gate)
        self.assertIn("nothing here has been submitted", self.doc)

    def test_it_names_the_plugin_folder_and_what_the_listing_reads(self):
        source = section(self.doc, "## Step 1: Source")
        self.assertIn("`plugins/bht-team`", source)
        listing = section(self.doc, "## Step 2: Listing details")
        for field in ["`displayName`", "`description`", "`icon`", "`documentationUrl`", "`supportUrl`", "`privacyPolicyUrl`",
                      "`plugins/bht-team/README.md`"]:
            self.assertIn(field, listing, field)


class TheChangelogSaysWhatToDo(unittest.TestCase):
    """The 3.0.0 entry carries every handover item of #26, #27 and #28, and the core and extras split."""

    def setUp(self):
        log = (ROOT / "CHANGELOG.md").read_text()
        self.entry = log[log.index("## 3.0.0"):log.index("## 2.1.0")]

    def test_the_after_updating_items(self):
        after = self.entry[self.entry.index("**After updating:**"):]
        for phrase in ["claude plugin marketplace add behivetech/bht-agent-team#v3.0.0", "claude plugin install bht-team@bht-agent-team",
                       "bht-team-extras@bht-agent-team", "run `/bht-team:setup-project` once", "`components`",
                       "`ciBudget`", "`manualDeploys`", "`toolchainPins`", "no setting lets an agent deploy",
                       "`.claude/bht-profile.json`", "`BHT_ALLOW_LINT_CONFIG=1`", "init --update", "release/2.x"]:
            self.assertIn(phrase, after, phrase)

    def test_a_repo_with_its_own_copy_is_not_told_to_install_the_plugins(self):
        after = self.entry[self.entry.index("**After updating:**"):]
        own = next(line for line in after.splitlines() if "its own copy" in line)
        self.assertNotIn("install the extras plugin", own)
        self.assertIn("needs Node and git", own)
        self.assertIn("run twice", own)

    def test_the_2_1_0_entry_is_untouched(self):
        log = (ROOT / "CHANGELOG.md").read_text()
        entry = log[log.index("## 2.1.0"):log.index("## 2.0.0")]
        self.assertIn("Review rounds got expensive: one pull request ran eleven of them.", entry)
        self.assertIn("**After updating:** nothing to do. The next `/bht-team:work-issue` run uses the new flow", entry)


class TheUpdateNoticeNamesAMajor(unittest.TestCase):
    """The unhooked notice of the extras plugin says a new major is one and points at the changelog."""

    def setUp(self):
        self.un = load("update-notice")

    def test_a_new_major_says_so_and_points_at_the_changelog(self):
        line = self.un.notice((2, 1, 0), (3, 0, 0), "npx @behivetech/agent-team@<version> update")
        self.assertIn("3.0.0 is available (you have 2.1.0)", line)
        self.assertIn("new major version", line)
        self.assertIn(f"{REPO_URL}/blob/main/CHANGELOG.md", line)
        self.assertIn("run the team's setup once in every repo", line)
        self.assertNotIn("\n", line)

    def test_a_minor_or_a_patch_does_not(self):
        for newest in [(2, 2, 0), (2, 1, 1)]:
            line = self.un.notice((2, 1, 0), newest, "x")
            self.assertNotIn("major", line)
            self.assertNotIn("setup", line)
            self.assertNotIn("CHANGELOG", line)



class ClosingReview(unittest.TestCase):
    """The closing review of epic #13 before it merges: the docs say what the tools do."""

    def test_the_changelog_points_at_the_manual_path_first(self):
        intro = (ROOT / "CHANGELOG.md").read_text().split("\n## ")[0]
        self.assertIn("To update, follow `docs/updating.md`", intro)
        self.assertNotIn("To update: `npx @behivetech/agent-team@<version> update` (the plugin)", intro)
        self.assertLess(intro.index("docs/updating.md"), intro.index("npx @behivetech/agent-team@<version> update"))

    def test_the_installer_section_says_the_extras_plugin_is_kept_only_when_installed(self):
        updating = (ROOT / "docs" / "updating.md").read_text()
        self.assertNotIn("which does the same in one command", updating)
        self.assertIn("installs `bht-team-extras` again only when that plugin was installed before the move", updating)
        self.assertIn("`init`, which installs no plugin", updating)
        self.assertNotIn("moves both plugins", (EXTRAS / "README.md").read_text())

    def test_staying_on_2x_says_2_1_0_was_never_tagged(self):
        for text in [(ROOT / "CHANGELOG.md").read_text(), (ROOT / "docs" / "updating.md").read_text()]:
            self.assertIn("never tagged or published", text)
            self.assertIn("v2.0.0", text)

    def test_the_hooks_doc_names_every_tool_the_matcher_names(self):
        hooks = json.loads((CORE / "hooks" / "hooks.json").read_text())["hooks"]
        doc = (ROOT / "docs" / "hooks.md").read_text()
        self.assertEqual(hooks["PreToolUse"][0]["matcher"], "Edit|Write|MultiEdit")
        self.assertIn("(PreToolUse on Edit, Write and MultiEdit)", doc)
        self.assertIn("(PostToolUse on Edit, Write and MultiEdit)", doc)

    def test_the_human_gate_is_the_merge_into_the_base_with_the_child_exception(self):
        gate = next(line for line in (CORE / "skills" / "issue-spec" / "SKILL.md").read_text().splitlines() if line.startswith("- **Human gates.**"))
        self.assertIn("merging a pull request into the base branch", gate)
        self.assertIn("a child pull request into a feature branch", gate)
        self.assertIn("# Child pull requests into a feature branch", (CORE / "skills" / "work-issue" / "child-prs.md").read_text())

    def test_every_statement_of_the_human_gate_agrees(self):
        schema = json.loads((CORE / "templates" / "bht-profile.schema.json").read_text())
        firm = next(choice for choice in schema["$defs"]["firmRule"]["oneOf"] if choice.get("const") == "humanGates")["description"]
        lines = lambda rel, start: [line for line in rel.read_text().splitlines() if line.startswith(start)]
        statements = {
            "schema humanGates": firm,
            "setup-project table": lines(CORE / "skills" / "setup-project" / "SKILL.md", "| `humanGates` |")[0],
            "CLAUDE.md template": lines(CORE / "templates" / "CLAUDE.md.template", "- Gates are the human's:")[0],
            "issue-spec firm rule": lines(CORE / "skills" / "issue-spec" / "SKILL.md", "- **Human gates.**")[0],
            "issue-spec status": lines(CORE / "skills" / "issue-spec" / "SKILL.md", "The human's labels (`design-approved`, `contract-approved`)")[0],
            "README": lines(ROOT / "README.md", "- **Human gates.**")[0],
        }
        exception = "a child pull request into a feature branch, which an agent may merge when the owner authorized merging children for that Feature or epic"
        for name, text in statements.items():
            self.assertRegex(text, r"merg(e|ing) a pull request into the base branch", name)
            self.assertIn(exception, text, name)
        self.assertNotIn("and never merge.", statements["CLAUDE.md template"])
        work = lines(CORE / "skills" / "work-issue" / "SKILL.md", "- Never add or remove `design-approved`")[0]
        self.assertIn("Never merge, with one exception: a child PR into a feature branch", work)
        self.assertIn("A PR into the base branch is always the human's to merge.", work)

    def test_the_team_doc_speaks_to_users(self):
        team = (ROOT / "docs" / "the-team.md").read_text()
        self.assertNotIn("a skill here, commit", team)
        self.assertNotIn("connector or the plugin's server", team)
        self.assertIn("connector or the extras plugin's server", team)
        self.assertIn("## Maintaining the agents", (ROOT / "CLAUDE.md").read_text())

    def test_the_follow_up_title_takes_the_type_in_a_personal_repo(self):
        work = (CORE / "skills" / "work-issue" / "follow-up-issue.md").read_text()
        self.assertIn("`Story: deferred review items from <issue>`", work)
        self.assertIn("`chore: deferred review items from <issue>`", work)

    def test_the_updating_guide_refreshes_the_marketplace_before_updating(self):
        guide = (CORE / "skills" / "setup-guides" / "guides" / "updating.md").read_text()
        not_pinned = guide[guide.index("**Not pinned:**"):]
        self.assertLess(not_pinned.index("claude plugin marketplace update bht-agent-team"), not_pinned.index("claude plugin update bht-team@bht-agent-team"))


if __name__ == "__main__":
    unittest.main()
