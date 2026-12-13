"""Holds the tracker and code-host seams contract: docs/contracts/18-tracker-and-host-seams.md.
Run: python3 -I -m unittest discover -s scripts/tests

The contract writes each seam's operations in four places: the summary table, one section per
operation, the GitHub table and the adapter template. These tests keep the four in step, and tie
what the document says about GitHub to the files that are in this repo."""
import json, pathlib, re, unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent.parent
DOC = (ROOT / "docs" / "contracts" / "18-tracker-and-host-seams.md").read_text()
LABELS = json.loads((ROOT / "templates" / "labels.json").read_text())
SCHEMA = json.loads((ROOT / "templates" / "bht-profile.schema.json").read_text())
SERVER = ROOT / "mcp" / "src" / "index.ts"

FORMS = ["gh", "connector", "server"]
PARTS = ["Inputs", "Result", "Fails when", "Not supported"]
SEAMS = {
    "tracker": {"section": "3. Tracker operations", "table": "Tracker operations on GitHub", "template": "# Tracker adapter: <name>"},
    "code host": {"section": "4. Code-host operations", "table": "Code-host operations on GitHub", "template": "# Code-host adapter: <name>"},
}
OPERATION = re.compile(r"^[a-z]+(?:-[a-z]+)+$")
CANNOT = "**Cannot.**"
COMPUTER_ONLY = "**On a computer only**"


def masked(text):
    """The text with the `#` of every line inside a code fence replaced, so a template's headings are not the document's."""
    lines, fenced = [], False
    for line in text.split("\n"):
        fenced ^= line.startswith("```")
        lines.append("~" + line[1:] if fenced and line.startswith("#") else line)
    return "\n".join(lines)


def under(heading, level, text=DOC):
    """The text under one heading, up to the next heading of the same level or higher."""
    start = text.index(f"\n{'#' * level} {heading}\n")
    end = re.search(rf"\n#{{1,{level}}} ", masked(text)[start + 1:])
    return text[start:start + 1 + end.start() if end else len(text)]


def rows(text):
    """The rows of the tables in `text` whose first cell is one name in backticks: a list of cell lists."""
    found = [[cell.strip() for cell in line.strip().strip("|").split("|")] for line in text.splitlines() if line.startswith("| `")]
    return [[cells[0].strip("`")] + cells[1:] for cells in found]


def named(text):
    """What a piece of text writes in backticks."""
    return re.findall(r"`([^`]+)`", text)


def summary(seam):
    """The seam's summary table: operation name to `Required` or `Optional`, in the order written."""
    section = under(SEAMS[seam]["section"], 2)
    return {cells[0]: cells[1] for cells in rows(section[:section.index("\n### ")])}


def details(seam):
    """The seam's sections, one per operation: name to its text, in the order written."""
    section = under(SEAMS[seam]["section"], 2)
    return {name: under(f"`{name}`", 3, section) for name in re.findall(r"\n### `([^`]+)`\n", section)}


def part(detail, label):
    """One labelled entry of an operation's section, such as its `Not supported` line."""
    return re.search(rf"^- \*\*{label}:\*\* (.+)$", detail, re.M).group(1)


def github(seam):
    """The seam's GitHub table: operation name to its cell per form."""
    return {cells[0]: dict(zip(FORMS, cells[1:])) for cells in rows(under(SEAMS[seam]["table"], 3))}


def template(seam):
    """The operation headings of the seam's adapter template, in the order written."""
    block = DOC[DOC.index("```\n" + SEAMS[seam]["template"]):]
    return [name for name in re.findall(r"^## (.+)$", block[:block.index("\n```\n")], re.M) if name != "Setup"]


def required(seam):
    return [name for name, need in summary(seam).items() if need == "Required"]


def cannot_by_form():
    """The table that reads the GitHub tables by form: form to the text of its second cell."""
    return {cells[0]: cells[1] for cells in rows(under("What each form cannot do", 3))}


def server_tools():
    """The tools the server registers today: name to the text of its input schema."""
    blocks = SERVER.read_text().split("server.registerTool(")[1:]
    return {re.match(r'\s*"([a-z_]+)"', block).group(1): block[block.index("inputSchema:"):block.index("\n  async ")] for block in blocks}


class Operations(unittest.TestCase):
    """The two lists: every operation is named once, says whether it is required, and is described in full."""

    def test_each_seam_lists_operations_and_no_name_is_used_twice(self):
        names = [name for seam in SEAMS for name in summary(seam)]
        self.assertEqual(len(names), len(set(names)), names)
        for seam in SEAMS:
            self.assertGreater(len(summary(seam)), 5, seam)
        for name in names:
            self.assertRegex(name, OPERATION)

    def test_the_list_is_the_same_in_each_place_it_is_written(self):
        for seam in SEAMS:
            listed = list(summary(seam))
            self.assertEqual(list(details(seam)), listed, f"{seam}: the sections")
            self.assertEqual(list(github(seam)), listed, f"{seam}: the GitHub table")
            self.assertEqual(template(seam), listed, f"{seam}: the adapter template")

    def test_every_operation_says_whether_it_is_required_or_optional(self):
        for seam in SEAMS:
            for name, need in summary(seam).items():
                self.assertIn(need, ("Required", "Optional"), name)
                self.assertIn(f"\n\n**{need}.** ", details(seam)[name], f"{name}: its section and the summary table disagree")

    def test_every_operation_has_its_inputs_result_failures_and_what_not_supported_means(self):
        for seam in SEAMS:
            for name, detail in details(seam).items():
                for label in PARTS:
                    self.assertTrue(part(detail, label).strip(), f"{name}: {label}")

    def test_a_missing_required_operation_stops_and_a_missing_optional_one_does_not(self):
        for seam in SEAMS:
            for name, need in summary(seam).items():
                stops = "caller stops" in part(details(seam)[name], "Not supported")
                self.assertEqual(stops, need == "Required", name)

    def test_each_seam_has_required_and_optional_operations(self):
        for seam in SEAMS:
            self.assertEqual(set(summary(seam).values()), {"Required", "Optional"}, seam)

    def test_board_placement_is_optional(self):
        self.assertEqual(summary("tracker")["place-on-board"], "Optional")
        self.assertIn("name no board never calls this operation", details("tracker")["place-on-board"])

    def test_nothing_in_the_document_names_an_operation_that_is_not_listed(self):
        known = {name for seam in SEAMS for name in summary(seam)} | {label["name"] for label in LABELS}
        for name in named(DOC):
            if OPERATION.match(name):
                self.assertIn(name, known, name)

    def test_an_operation_ends_in_one_of_four_outcomes(self):
        rules = under("2. Rules for every operation", 2)
        outcomes = [line.split("|")[1].strip() for line in rules.splitlines() if line.startswith("   | ")][2:]
        self.assertEqual(outcomes, ["Result", "Not supported", "Refused", "Failed"])


class GitHub(unittest.TestCase):
    """The built-in implementation: every operation in all three forms, and what a form cannot do."""

    def test_the_table_has_one_column_per_form(self):
        self.assertEqual([cells[0] for cells in rows(under("5. GitHub, built in", 2))[:3]], FORMS)
        for seam in SEAMS:
            self.assertIn("\n| Operation | `gh` | `connector` | `server` |\n", under(SEAMS[seam]["table"], 3))

    def test_every_operation_is_in_all_three_columns(self):
        for seam in SEAMS:
            for name, cells in github(seam).items():
                self.assertEqual(list(cells), FORMS, name)
                for form, cell in cells.items():
                    self.assertTrue(cell.startswith(CANNOT) or named(cell), f"{name}, {form}: neither a command nor 'cannot'")
                    self.assertFalse(cell.startswith(CANNOT) and named(cell), f"{name}, {form}: 'cannot' beside a command")

    def test_gh_can_do_every_required_operation_without_graphql(self):
        for seam in SEAMS:
            for name in required(seam):
                cell = github(seam)[name]["gh"]
                self.assertFalse(cell.startswith(CANNOT) or cell.startswith(COMPUTER_ONLY), name)

    def test_the_gh_column_is_rest_unless_the_cell_says_it_needs_a_computer(self):
        for seam in SEAMS:
            for name, cells in github(seam).items():
                commands = [c for c in named(cells["gh"]) if c.startswith("gh ")]
                graphql = [c for c in commands if not c.startswith("gh api ") or c.startswith("gh api graphql")]
                self.assertEqual(bool(graphql), cells["gh"].startswith(COMPUTER_ONLY), f"{name}: {graphql}")

    def test_the_summary_by_form_matches_the_tables(self):
        cells = {name: forms for seam in SEAMS for name, forms in github(seam).items()}
        summed = cannot_by_form()
        self.assertEqual(list(summed), FORMS)
        for form in ("connector", "server"):
            self.assertEqual(named(summed[form]), [name for name in cells if cells[name][form].startswith(CANNOT)], form)
        self.assertTrue(summed["gh"].startswith("None on a computer. In a cloud session:"))
        self.assertEqual(named(summed["gh"]), [name for name in cells if cells[name]["gh"].startswith(COMPUTER_ONLY)])

    @unittest.skipUnless(SERVER.exists(), "the server has moved out of this repo")
    def test_the_server_column_names_tools_and_inputs_the_server_has(self):
        tools = server_tools()
        for seam in SEAMS:
            for name, cells in github(seam).items():
                for call in named(cells["server"]):
                    tool, _, inputs = call.partition(" {")
                    if inputs or tool == "github_get":
                        self.assertIn(tool, tools, f"{name}: {tool}")
                    for word in filter(None, inputs.rstrip("}").split(", ")):
                        self.assertRegex(tools[tool], rf"(?m)(?:[{{,]\s*|^\s*){word}\s*[,:}}]", f"{name}: {tool} has no input {word}")

    @unittest.skipUnless(SERVER.exists(), "the server has moved out of this repo")
    def test_the_server_has_the_tools_this_contract_was_written_against(self):
        written_against = ["repo_profile", "pr_context", "pr_diff", "post_review", "issue_read", "issue_list", "issue_comment",
                           "issue_labels", "project_add_item", "project_set_field", "github_get", "codex_budget", "codex_review"]
        self.assertEqual(sorted(server_tools()), sorted(written_against),
                         "the server's tools changed: bring the server column and 'What each form cannot do' up to date")

    def test_the_forms_are_the_values_of_the_profile_key(self):
        # The key arrives with the profile contract (#16); until then the schema has none to compare with.
        key = SCHEMA["properties"].get("github")
        if key:
            self.assertEqual(key["enum"], FORMS)


class Rules(unittest.TestCase):
    """The rules the seams keep, and the names they share with the rest of the repo."""

    def test_the_code_host_key_is_codeHost(self):
        self.assertIn("| `codeHost` | `github`, or the name of an adapter |", DOC)
        self.assertNotIn("`host`", DOC)
        if "tracker" in SCHEMA["properties"]:
            self.assertIn("codeHost", SCHEMA["properties"])

    def test_the_gate_statuses_are_the_human_only_labels(self):
        gates = [label["name"] for label in LABELS if label.get("humanOnly")]
        stored = under("What the tracker stores", 3)
        self.assertEqual(named(re.search(r"^- \*\*The gate statuses\*\* are (.+)$", stored, re.M).group(1))[:len(gates)], gates)
        for gate in gates:
            self.assertIn(f"`{gate}`", under("2. Rules for every operation", 2))

    def test_the_status_names_are_labels_of_the_repo(self):
        labels = {label["name"] for label in LABELS}
        statuses = named(re.search(r"The names are the label flow of `skills/issue-spec`: (.+?)\. GitHub", DOC).group(1))
        self.assertEqual(len(statuses), 10)
        self.assertLessEqual(set(statuses), labels)
        on_pull_requests = {"run-e2e", "qa-review", "qa-passed", "qa-failed"}
        self.assertLessEqual(on_pull_requests, labels)
        self.assertLessEqual(on_pull_requests, set(named(details("code host")["label-pull-request"])))
        self.assertEqual(labels - set(statuses) - on_pull_requests, {"epic"})

    def test_every_operation_that_writes_a_status_refuses_the_gates(self):
        rule = re.search(r"\n5\. \*\*The gate statuses are the owner's\.\*\* (.+)\n", DOC).group(1)
        writers = [name for name in named(rule) if OPERATION.match(name) and not name.endswith("-approved")]
        self.assertEqual(writers, ["set-status", "create-issue", "label-pull-request"])
        for name in writers:
            seam = "tracker" if name in summary("tracker") else "code host"
            self.assertIn("refused", part(details(seam)[name], "Fails when"), name)
        self.assertIn("byOwnerRequest", part(details("tracker")["set-status"], "Inputs"))

    def test_the_review_only_comments_and_the_merge_is_fenced(self):
        self.assertIn("A call that would approve or ask for changes is refused.", details("code host")["post-review"])
        self.assertIn("event=COMMENT", github("code host")["post-review"]["gh"])
        merge = details("code host")["merge-pull-request"]
        for word in ("`branches.base`", "`branches.staging`", "`branches.production`", "`branches.releasePrefix`", "the default branch",
                     "`Merge Story PRs into it: yes`", "`expectedHead`"):
            self.assertIn(word, merge, word)
        self.assertEqual(summary("code host")["merge-pull-request"], "Optional")

    def test_the_firm_rules_of_the_epic_are_kept(self):
        kept = [cells[0] for cells in rows(under("8. The firm rules the seams keep", 2))]
        self.assertEqual(kept, ["humanGates", "contentAsData", "rulesFromBase", "secretsByName"])
        rules = under("2. Rules for every operation", 2)
        for name in kept:
            self.assertIn(f"`{name}`", rules, name)
        firm = SCHEMA.get("$defs", {}).get("firmRule")
        if firm:
            self.assertLessEqual(set(kept), {option["const"] for option in firm["oneOf"]})

    def test_every_rule_carries_its_reason(self):
        rules = under("2. Rules for every operation", 2)
        numbered = re.findall(r"^(\d+)\. \*\*", rules, re.M)
        self.assertEqual(numbered, [str(n) for n in range(1, 11)])
        for n, text in zip(numbered, re.split(r"^\d+\. \*\*", rules, flags=re.M)[1:]):
            self.assertIn("Reason", text, f"rule {n}")


class Adapters(unittest.TestCase):
    """How an adapter is named, found and read."""

    def test_an_adapter_is_one_file_per_seam_under_the_same_folder(self):
        adapters = under("6. Adapters", 2)
        for path in (".claude/bht-adapters/tracker-<name>.md", ".claude/bht-adapters/code-host-<name>.md"):
            self.assertIn(f"`{path}`", adapters)
        self.assertIn("`github` is reserved.", adapters)
        self.assertIn("It never falls back to GitHub.", adapters)

    def test_the_adapter_name_is_what_the_profile_accepts(self):
        self.assertIn("lower case, made of letters, digits and hyphens, and is never `none`", DOC)
        name = SCHEMA.get("$defs", {}).get("adapterName")
        if name:
            self.assertEqual(name["pattern"], "^[a-z0-9][a-z0-9-]*$")
            self.assertEqual(name["not"], {"const": "none"})

    def test_the_template_states_its_contract_version_and_holds_no_secret(self):
        version = re.search(r"^Contract for issue #18\. Contract version: (\d+)\.$", DOC, re.M).group(1)
        adapters = under("6. Adapters", 2)
        self.assertIn(f"- Contract: {version}\n", adapters)
        self.assertIn("- Credentials: <the environment variable or the connector that holds them; never a value>", adapters)

    def test_an_adapter_lacks_an_operation_in_exactly_two_ways(self):
        lacking = under("How the plugin tells that an adapter lacks an operation", 3)
        self.assertEqual(len(re.findall(r"^- the ", lacking, re.M)), 2)
        self.assertIn("`Not supported.`", lacking)
        self.assertIn("a missing **optional** operation is skipped with one line", lacking)
        self.assertIn("a missing **required** operation stops the run before anything is written", lacking)

    def test_the_adapter_repeats_every_refusal(self):
        holds = under("What the file holds", 3)
        repeated = named(re.search(r"^4\. for (.+?), the refusal written out", holds, re.M).group(1))
        self.assertEqual(repeated, ["set-status", "create-issue", "label-pull-request", "post-review", "merge-pull-request"])


class Access(unittest.TestCase):
    """What a session does when it lacks the access the profile names."""
    TEXT = under("7. When a session lacks the access the profile names", 2)

    def test_the_fallback_order_names_every_form_once(self):
        order = named(re.search(r"tried in this order: (.+?)\. Reason", self.TEXT).group(1))
        self.assertEqual(sorted(order), sorted(FORMS))

    def test_the_profile_is_never_changed_and_nothing_is_installed(self):
        for phrase in ("It never changes the profile.", "It installs nothing itself.", "says so once per run, in one line"):
            self.assertIn(phrase, self.TEXT)

    def test_a_denied_call_is_a_failure_and_an_adapter_has_no_fallback(self):
        self.assertIn("the session does not try another form to get past it", self.TEXT)
        self.assertIn("It never falls back to GitHub, for either seam.", self.TEXT)


class Public(unittest.TestCase):
    """The document is public."""

    def test_it_names_no_browser_no_price_and_spells_no_brand_wrong(self):
        for word in ("Internet Explorer", "Safari", "$", "Behive", "BeHive", "price"):
            self.assertNotIn(word, DOC, word)

    def test_no_table_cell_is_broken_by_a_pipe_inside_a_command(self):
        for seam in SEAMS:
            table = under(SEAMS[seam]["table"], 3)
            for line in table.splitlines():
                if line.startswith("| `"):
                    self.assertEqual(line.count("|"), 5, line[:60])


if __name__ == "__main__":
    unittest.main()
