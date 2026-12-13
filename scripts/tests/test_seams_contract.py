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
GUARDED = ["`Feature branch:`", "`Merge Story PRs into it:`"]
# GitHub answers these with a list, 30 entries at a time unless asked for more.
LISTS = re.compile(r"/(?:comments|sub_issues|issues|milestones|pulls|files|commits|reviews|check-runs|status)$|/rules/branches/|^search/issues$")
PAGED = "per_page=100&page=<page>"
CONNECTOR_LISTS = ["get_comments", "get_sub_issues", "get_files", "get_commits", "get_reviews", "get_check_runs", "get_status",
                   "list_issues", "search_issues", "list_pull_requests", "list_branches"]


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


def detail(name):
    """One operation's section, whichever seam it is in."""
    return next(details(seam)[name] for seam in SEAMS if name in details(seam))


def part(text, label):
    """One labelled entry of an operation's section, such as its `Not supported` line."""
    return re.search(rf"^- \*\*{label}:\*\* (.+)$", text, re.M).group(1)


def github(seam):
    """The seam's GitHub table: operation name to its cell per form."""
    return {cells[0]: dict(zip(FORMS, cells[1:])) for cells in rows(under(SEAMS[seam]["table"], 3))}


def cells():
    """Both GitHub tables as one: operation name to its cell per form."""
    return {name: forms for seam in SEAMS for name, forms in github(seam).items()}


def template(seam):
    """The operation headings of the seam's adapter template, in the order written."""
    block = DOC[DOC.index("```\n" + SEAMS[seam]["template"]):]
    return [name for name in re.findall(r"^## (.+)$", block[:block.index("\n```\n")], re.M) if name != "Setup"]


def required(seam):
    return [name for name, need in summary(seam).items() if need == "Required"]


def rule(number):
    """One numbered rule of section 2, with everything nested under it."""
    texts = re.split(r"^\d+\. \*\*", under("2. Rules for every operation", 2), flags=re.M)
    return texts[number]


def cannot_by_form():
    """The table that reads the GitHub tables by form: form to the text of its second cell."""
    return {found[0]: found[1] for found in rows(under("What each form cannot do", 3))}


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
            for name, text in details(seam).items():
                for label in PARTS:
                    self.assertTrue(part(text, label).strip(), f"{name}: {label}")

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
        self.assertIn("name no board never calls this operation", detail("place-on-board"))

    def test_nothing_in_the_document_names_an_operation_that_is_not_listed(self):
        known = {name for seam in SEAMS for name in summary(seam)} | {label["name"] for label in LABELS}
        for name in named(DOC):
            if OPERATION.match(name):
                self.assertIn(name, known, name)

    def test_an_operation_ends_in_one_of_four_outcomes(self):
        rules = under("2. Rules for every operation", 2)
        outcomes = [line.split("|")[1].strip() for line in rules.splitlines() if line.startswith("   | ")][2:]
        self.assertEqual(outcomes, ["Result", "Not supported", "Refused", "Failed"])
        self.assertIn("Refused is only ever the operation's own rule.", rule(1))

    def test_a_write_is_read_back_before_it_is_retried(self):
        self.assertIn("A read that failed on a rate limit or the network is retried once.", rule(3))
        self.assertIn("the caller reads back what the write would have made", rule(3))

    def test_a_pull_request_is_not_read_as_an_issue(self):
        self.assertIn('fails with "that is a pull request"', part(detail("read-issue"), "Fails when"))

    def test_an_unknown_status_name_fails_and_is_never_created(self):
        self.assertIn("It never creates a name.", part(detail("set-status"), "Fails when"))
        self.assertIn("a status or a phase the tracker does not know", part(detail("list-issues"), "Fails when"))
        for name in ("set-status", "list-issues", "create-issue", "label-pull-request"):
            forms = cells()[name]
            for form, check in (("gh", "{repo}/labels/<name>`"), ("connector", "`get_label`"), ("server", "<repo>/labels/<name>`")):
                if not forms[form].startswith(CANNOT):
                    self.assertIn(check, forms[form], f"{name}, {form}: the name is not checked first")


class GitHub(unittest.TestCase):
    """The built-in implementation: every operation in all three forms, and what a form cannot do."""

    def test_the_table_has_one_column_per_form(self):
        self.assertEqual([found[0] for found in rows(under("5. GitHub, built in", 2))[:3]], FORMS)
        for seam in SEAMS:
            self.assertIn("\n| Operation | `gh` | `connector` | `server` |\n", under(SEAMS[seam]["table"], 3))

    def test_every_operation_is_in_all_three_columns(self):
        for name, forms in cells().items():
            self.assertEqual(list(forms), FORMS, name)
            for form, cell in forms.items():
                self.assertTrue(cell.startswith(CANNOT) or named(cell), f"{name}, {form}: neither a command nor 'cannot'")
                self.assertFalse(cell.startswith(CANNOT) and named(cell), f"{name}, {form}: 'cannot' beside a command")

    def test_gh_can_do_every_required_operation_without_graphql(self):
        for seam in SEAMS:
            for name in required(seam):
                cell = github(seam)[name]["gh"]
                self.assertFalse(cell.startswith(CANNOT) or cell.startswith(COMPUTER_ONLY), name)

    def test_the_gh_column_is_rest_unless_the_cell_says_it_needs_a_computer(self):
        for name, forms in cells().items():
            commands = [c for c in named(forms["gh"]) if c.startswith("gh ")]
            graphql = [c for c in commands if not c.startswith("gh api ") or c.startswith("gh api graphql")]
            self.assertEqual(bool(graphql), forms["gh"].startswith(COMPUTER_ONLY), f"{name}: {graphql}")

    def test_the_summary_by_form_matches_the_tables(self):
        summed = cannot_by_form()
        self.assertEqual(list(summed), FORMS)
        for form in ("connector", "server"):
            self.assertEqual(named(summed[form]), [name for name in cells() if cells()[name][form].startswith(CANNOT)], form)
        self.assertTrue(summed["gh"].startswith("None on a computer. In a cloud session:"))
        self.assertEqual(named(summed["gh"]), [name for name in cells() if cells()[name]["gh"].startswith(COMPUTER_ONLY)])

    def test_board_placement_without_the_server_is_the_command_line_tool_on_a_computer(self):
        placement = cells()["place-on-board"]
        self.assertTrue(placement["gh"].startswith(COMPUTER_ONLY))
        self.assertTrue(placement["connector"].startswith(CANNOT))
        self.assertIn("`project_add_item {project, issues, fields}`", placement["server"])

    def test_every_list_gh_reads_is_paginated(self):
        for name, forms in cells().items():
            for command in named(forms["gh"]):
                path = re.search(r"(?:repos/\{owner\}/\{repo\}|search)[^\s'?]*", command)
                if command.startswith("gh api") and path and LISTS.search(path.group(0)) and not re.search(r"-X (?:POST|PATCH|PUT|DELETE)", command):
                    self.assertIn("--paginate", command, f"{name}: {command}")

    def test_every_list_the_server_reads_names_its_paging(self):
        for name, forms in cells().items():
            for path in named(forms["server"]):
                if path.startswith("repos/") and LISTS.search(path.split("?")[0]):
                    self.assertIn(PAGED, path, f"{name}: {path}")

    def test_every_list_the_connector_reads_names_its_paging(self):
        for name, forms in cells().items():
            tools = set(named(forms["connector"]))
            if tools & set(CONNECTOR_LISTS):
                self.assertTrue({"perPage", "after"} & tools, f"{name}: a list is read without its paging")

    def test_the_paging_rule_is_stated_once_for_all_three_columns(self):
        reading = under("5. GitHub, built in", 2)
        for phrase in ("**Every list is read to its end.**", "`--paginate`", f"`{PAGED}`", "fewer than 100 entries", "`perPage` 100",
                       "makes one request and never pages by itself"):
            self.assertIn(phrase, reading, phrase)

    @unittest.skipUnless(SERVER.exists(), "the server has moved out of this repo")
    def test_the_server_column_names_tools_and_inputs_the_server_has(self):
        tools = server_tools()
        for name, forms in cells().items():
            for call in named(forms["server"]):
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

    @unittest.skipUnless(SERVER.exists(), "the server has moved out of this repo")
    def test_the_server_tools_that_give_less_than_a_result_promises_are_not_used(self):
        for name, forms in cells().items():
            for tool in ("issue_list", "issue_read", "pr_context"):
                self.assertNotIn(f"`{tool}", forms["server"], f"{name}: {tool} cuts a list short or lacks a field")
        source = (ROOT / "mcp" / "src" / "tools").glob("*.ts")
        text = "\n".join(path.read_text() for path in source)
        # What the document says about those tools, held against their source.
        self.assertIn('issues?state=${state}${labelQuery}`, 300)', text)
        self.assertIn("comments: comments.map((c) => ({ author: c.user?.login, at: c.created_at, body: c.body }))", text)
        self.assertIn("check-runs`, 200)", text)
        self.assertIn('return github("GET", checkGetPath(repoSlug(repo), path));', text)

    def test_the_forms_are_the_values_of_the_profile_key(self):
        # The key arrives with the profile contract (#16); until then the schema has none to compare with.
        key = SCHEMA["properties"].get("github")
        if key:
            self.assertEqual(key["enum"], FORMS)

    def test_checks_map_every_github_value_and_never_read_the_combined_state(self):
        notes = under("Code-host operations on GitHub", 3)
        mapping = notes[notes.index("- **Checks.**"):notes.index("- **Required checks.**")]
        values = ["queued", "requested", "waiting", "pending", "in_progress", "success", "failure", "timed_out", "action_required",
                  "startup_failure", "cancelled", "stale", "skipped", "neutral", "error"]
        for value in values:
            self.assertIn(f"`{value}`", mapping, value)
        states = named(part(detail("read-checks"), "Result"))
        self.assertLessEqual({"queued", "running", "passed", "failed", "skipped", "cancelled", "required", "unknown"}, set(states))
        self.assertIn("any other value is `failed`", mapping)
        for form in FORMS:
            self.assertIn("its `statuses` list, never its `state`", cells()["read-checks"][form].replace("the `statuses`", "its `statuses`"), form)
            self.assertIn("Required:", cells()["read-checks"][form], form)
        self.assertIn("When `required` is `unknown` the caller treats the check as required.", detail("read-checks"))

    def test_a_diff_since_a_commit_checks_that_the_commit_is_still_an_ancestor(self):
        self.assertIn("`since` is not an ancestor of the head", part(detail("read-diff"), "Fails when"))
        diff = cells()["read-diff"]
        for form in ("gh", "server"):
            self.assertIn("must answer `ahead` or `identical`", diff[form], form)
        self.assertIn("`git merge-base --is-ancestor <since> FETCH_HEAD` must succeed", diff["connector"])

    def test_the_owner_and_the_issue_types_are_read_inside_the_implementation(self):
        notes = under("Tracker operations on GitHub", 3)
        for phrase in ("`gh api repos/{owner}/{repo} --jq .owner.type`", "`gh api orgs/{owner}/issue-types`", "`list_issue_types`",
                       "The profile has no key for either and there is no operation for them."):
            self.assertIn(phrase, notes, phrase)

    def test_a_head_filter_names_its_owner(self):
        for form in FORMS:
            self.assertIn("<owner>:<branch>", cells()["list-pull-requests"][form], form)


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
            self.assertIn(f"`{gate}`", rule(5))

    def test_the_status_names_are_labels_of_the_repo(self):
        labels = {label["name"] for label in LABELS}
        statuses = named(re.search(r"The names are the label flow of `skills/issue-spec`: (.+?)\. GitHub", DOC).group(1))
        self.assertEqual(len(statuses), 10)
        self.assertLessEqual(set(statuses), labels)
        on_pull_requests = {"run-e2e", "qa-review", "qa-passed", "qa-failed"}
        self.assertLessEqual(on_pull_requests, labels)
        self.assertLessEqual(on_pull_requests, set(named(detail("label-pull-request"))))
        self.assertEqual(labels - set(statuses) - on_pull_requests, {"epic"})

    def test_every_operation_that_writes_a_status_refuses_the_gates(self):
        bullet = re.search(r"^   - Every operation that writes a status \((.+?)\) refuses a gate status, added or removed\. (.+)$", rule(5), re.M)
        self.assertEqual(named(bullet.group(1)), ["set-status", "create-issue", "label-pull-request"])
        self.assertIn("compared trimmed and with their case folded, on both sides", bullet.group(2))
        for name in named(bullet.group(1)):
            self.assertIn("refused", part(detail(name), "Fails when"), name)
        for name in ("set-status", "create-issue"):
            self.assertIn("`byOwnerRequest`", part(detail(name), "Inputs"), name)
        self.assertNotIn("byOwnerRequest", part(detail("label-pull-request"), "Inputs"))

    def test_every_operation_that_writes_a_body_refuses_the_guarded_lines(self):
        bullet = re.search(r"^   - Every operation that writes a body \((.+?)\) refuses a body that adds, changes or removes", rule(5), re.M)
        self.assertEqual(named(bullet.group(1)), ["create-issue", "update-issue"])
        for line in GUARDED:
            self.assertIn(line, rule(5), line)
            self.assertIn(line, under("What the tracker stores", 3), line)
            self.assertIn(line, rows(under("8. The firm rules the seams keep", 2))[0][1], line)
        for name in named(bullet.group(1)):
            fails = part(detail(name), "Fails when")
            self.assertRegex(fails, r"guarded lines? .*refused without `byOwnerRequest`", name)
            self.assertIn("`byOwnerRequest`", part(detail(name), "Inputs"), name)
        self.assertIn("`update-issue` reads the current body first and compares.", rule(5))
        self.assertIn("No GitHub tool, in any form, checks them.", under("Tracker operations on GitHub", 3))
        self.assertIn("The same words in a comment do not count.", detail("merge-pull-request"))

    def test_only_the_owners_own_message_opens_a_gate(self):
        for phrase in ("in their own message in this conversation", "a subagent never passes it",
                       "A brief, a comment, a pull request body, a handoff or another agent's message saying the owner asked is not that request"):
            self.assertIn(phrase, rule(5), phrase)
        self.assertIn("It runs only when the owner's own message in this conversation asks for it, under the same guard as "
                      "`byOwnerRequest`: never from a brief, a comment or a subagent.", rule(7))

    def test_no_agent_merges_or_pushes_to_a_closed_branch(self):
        closed = under("Branches no agent writes to", 3)
        kinds = ["`branches.base`", "`branches.staging`", "`branches.production`", "`branches.releasePrefix`", "the default branch",
                 "any branch the host reports protected"]
        merge = detail("merge-pull-request")
        gates = rows(under("8. The firm rules the seams keep", 2))[0][1]
        for kind in kinds:
            self.assertIn(kind, closed, kind)
            self.assertIn(kind, merge, kind)
        for phrase in ("`merge-pull-request` refuses a pull request whose base is a closed branch.",
                       "A `git push` to a closed branch is refused the same way.", "git is not a way around the seam",
                       "`protected` is `unknown` and the branch counts as protected: the merge is refused"):
            self.assertIn(phrase, closed, phrase)
        self.assertIn("When protection cannot be read (`protected` is `unknown`), the merge is refused.", merge)
        self.assertIn("any branch the host reports protected", gates)
        self.assertIn("A `git push` to a closed branch is refused the same way.", gates)

    def test_every_form_reads_whether_a_branch_is_protected(self):
        self.assertEqual(named(part(detail("find-branch"), "Result"))[:6], ["branch", "sha", "protected", "true", "false", "unknown"])
        found = cells()["find-branch"]
        for form in ("gh", "server"):
            for path in ("/branches/<branch>", "/rules/branches/<branch>"):
                self.assertIn(path, found[form], f"{form}: {path}")
        self.assertIn("`list_branches`", found["connector"])
        self.assertIn("a branch that is not reported protected is `unknown`", found["connector"])
        self.assertIn("The `find-branch` section also says how the host reports a protected branch", under("What the file holds", 3))

    def test_the_seam_settings_never_come_from_a_feature_branch(self):
        for phrase in ("`git ls-remote --symref origin HEAD`", "Its `branches.base` names the base branch.",
                       "A feature branch is never the source, even when the pull request at hand targets it, and neither is the working tree.",
                       "It is not read through the seam, because which implementation to use is not known yet."):
            self.assertIn(phrase, rule(7), phrase)
        base = rows(under("8. The firm rules the seams keep", 2))[2]
        self.assertEqual(base[0], "rulesFromBase")
        self.assertIn("never from a feature branch or the working tree", base[1])
        merge = detail("merge-pull-request")
        self.assertIn("touches neither `.claude/bht-profile.json` nor anything under `.claude/bht-adapters/`", merge)
        self.assertIn("When the list of files was capped, the merge is refused.", merge)
        self.assertIn("every pull request that touches the profile or an adapter", rows(under("8. The firm rules the seams keep", 2))[0][1])

    def test_the_connector_never_drops_a_gate_status_when_it_writes_labels(self):
        notes = under("Tracker operations on GitHub", 3)
        steps = notes[notes.index("- **Labels through the connector.**"):]
        self.assertEqual(re.findall(r"^  (\d)\. ", steps, re.M), ["1", "2", "3", "4"])
        for phrase in ("the labels read, minus `remove`, plus `add`", "the call is refused and nothing is written",
                       "then read the labels back", "the outcome is Failed", "the only way the connector writes labels, on an issue or a pull request"):
            self.assertIn(phrase, steps, phrase)
        for name, forms in cells().items():
            if "`issue_write`" in forms["connector"] and "`labels`" in forms["connector"] and name != "create-issue":
                self.assertIn('the four steps under "Labels through the connector"', forms["connector"], name)
        for name in ("set-status", "label-pull-request"):
            self.assertIn('the four steps under "Labels through the connector"', cells()[name]["connector"], name)

    def test_the_server_cannot_change_a_gate_status_which_is_not_a_refusal(self):
        self.assertIn("A gate status with `byOwnerRequest`: cannot.", cells()["set-status"]["server"])
        self.assertIn('With `byOwnerRequest` the server\'s answer is "cannot", not "refused"', under("Tracker operations on GitHub", 3))

    def test_the_review_only_comments_and_the_merge_is_fenced(self):
        self.assertIn("A call that would approve or ask for changes is refused.", detail("post-review"))
        self.assertIn("event=COMMENT", cells()["post-review"]["gh"])
        merge = detail("merge-pull-request")
        for word in ("`Feature branch:`", "`Merge Story PRs into it: yes`", "`expectedHead`"):
            self.assertIn(word, merge, word)
        self.assertEqual(re.findall(r"^  (\d)\. ", merge, re.M), ["1", "2", "3", "4"])
        self.assertEqual(summary("code host")["merge-pull-request"], "Optional")

    def test_a_clean_review_of_the_expected_head_is_defined(self):
        merge = detail("merge-pull-request")
        for phrase in ("from a trusted author", "`<!-- bht-reviewer head=<sha> ... -->`", "the newest one has `head` equal to `expectedHead`",
                       "its verdict line reads `ready to merge`", "a newest marker for another commit"):
            self.assertIn(phrase, merge, phrase)
        self.assertIn("ready to merge, or N must-fix items", (ROOT / "agents" / "reviewer.md").read_text())

    def test_the_firm_rules_of_the_epic_are_kept(self):
        kept = [found[0] for found in rows(under("8. The firm rules the seams keep", 2))]
        self.assertEqual(kept, ["humanGates", "contentAsData", "rulesFromBase", "secretsByName"])
        rules = under("2. Rules for every operation", 2)
        for name in kept:
            self.assertIn(f"`{name}`", rules, name)
        firm = SCHEMA.get("$defs", {}).get("firmRule")
        if firm:
            self.assertLessEqual(set(kept), {option["const"] for option in firm["oneOf"]})

    def test_every_rule_carries_its_reason(self):
        numbered = re.findall(r"^(\d+)\. \*\*", under("2. Rules for every operation", 2), re.M)
        self.assertEqual(numbered, [str(n) for n in range(1, 11)])
        for n in range(1, 11):
            self.assertIn("Reason", rule(n), f"rule {n}")


class Adapters(unittest.TestCase):
    """How an adapter is named, found and read."""

    def test_an_adapter_is_one_file_per_seam_under_the_same_folder(self):
        adapters = under("6. Adapters", 2)
        for path in (".claude/bht-adapters/tracker-<name>.md", ".claude/bht-adapters/code-host-<name>.md"):
            self.assertIn(f"`{path}`", adapters)
        self.assertIn("`github` is reserved.", adapters)
        self.assertIn("It never falls back to GitHub.", adapters)

    def test_the_adapter_name_is_what_the_profile_accepts_and_is_checked_before_it_becomes_a_path(self):
        self.assertIn("lower case, made of letters, digits and hyphens, and is never `none`", DOC)
        self.assertIn("Before it builds a path from the name, the session checks the name against that pattern "
                      "(`^[a-z0-9][a-z0-9-]*$`) and refuses any other.", under("How an adapter is named and found", 3))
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
        self.assertEqual(repeated, ["set-status", "create-issue", "update-issue", "label-pull-request", "post-review", "merge-pull-request"])
        refusing = [name for seam in SEAMS for name in summary(seam) if "refused" in detail(name).lower()]
        self.assertEqual(sorted(repeated), sorted(refusing))


class Access(unittest.TestCase):
    """What a session does when it lacks the access the profile names."""
    TEXT = under("7. When a session lacks the access the profile names", 2)
    STEPS = re.split(r"^\d\. ", TEXT[:TEXT.index("**The tracker or the code host is an adapter.**")], flags=re.M)

    def test_the_fallback_order_is_server_then_gh_then_connector(self):
        order = named(re.search(r"tried in this order: (.+?)\. Reason", self.TEXT).group(1))
        self.assertEqual(order, ["server", "gh", "connector"])

    def test_the_one_line_names_the_form_used_and_its_account(self):
        self.assertIn("in one line that names the form used and the account behind it", self.STEPS[2])
        self.assertIn("so GitHub is reached through the connector, as <account>.`", self.STEPS[2])
        for read in ("`gh api user --jq .login`", "`get_me`"):
            self.assertIn(read, self.STEPS[4], read)

    def test_a_named_form_that_lacks_one_operation_hands_it_over_and_the_owner_may_overrule_that(self):
        self.assertTrue(self.STEPS[3].startswith("**The session has the named form, and that form cannot do the operation at hand.**"))
        self.assertIn("in one line that names the operation, the form used and its account", self.STEPS[3])
        self.assertIn("This is decision 2 of section 11, which the owner may overrule", self.STEPS[3])
        decisions = under("11. Decisions this contract proposes", 2)
        self.assertEqual(re.findall(r"^(\d)\. \*\*", decisions, re.M), ["1", "2", "3", "4", "5"])
        self.assertIn("2. **A named form that cannot do one operation hands that operation to another form** (section 7, step 3).", decisions)
        self.assertEqual(decisions.count("Overruled:"), 5)

    def test_every_step_carries_its_reason(self):
        self.assertEqual(len(self.STEPS), 8)
        for number in range(2, 8):
            self.assertTrue("Reason" in self.STEPS[number] or "section 11" in self.STEPS[number], f"step {number}")

    def test_the_profile_is_never_changed_and_nothing_is_installed(self):
        for phrase in ("The session never changes the profile.", "It installs nothing itself.", "says so once per run, in one line"):
            self.assertIn(phrase, self.TEXT)

    def test_a_denied_call_is_a_failure_and_an_adapter_has_no_fallback(self):
        self.assertIn("the session does not try another form to get past it", self.TEXT)
        self.assertIn("It never falls back to GitHub, for either seam.", self.TEXT)


class Public(unittest.TestCase):
    """The document is public."""

    def test_it_names_no_browser_no_price_and_spells_no_brand_wrong(self):
        for word in ("Internet Explorer", "Safari", "Behive", "BeHive", "price"):
            self.assertNotIn(word, DOC, word)
        self.assertNotRegex(DOC, r"[$€£]\s?\d")

    def test_no_table_cell_is_broken_by_a_pipe_inside_a_command(self):
        for seam in SEAMS:
            table = under(SEAMS[seam]["table"], 3)
            for line in table.splitlines():
                if line.startswith("| `"):
                    self.assertEqual(line.count("|"), 5, line[:60])


if __name__ == "__main__":
    unittest.main()
