"""Issue #104: where a scanner owns a check, the reviewers read its results instead of repeating the check.
Run: python3 -I -m unittest discover -s tests

One class per acceptance criterion of the issue, then the seams operation that reads the alerts and the server
tool behind it. The agents and skills are prompts, so most checks read their text. What the server does with a
secret alert is held by running it, in the MCP's own `alerts.spec.ts`; here the bundled server is held to contain it."""
import json, re, unittest

from layout import CORE, EXTRAS, ROOT as REPO  # noqa: E402
from test_profile_contract import problems  # noqa: E402

SCHEMA = json.loads((CORE / "templates" / "bht-profile.schema.json").read_text())


def read(*parts):
    return (CORE.joinpath(*parts)).read_text()


REVIEWER = read("agents", "reviewer.md")
SECURITY_REVIEWER = read("agents", "security-reviewer.md")
STANDARDS = read("skills", "security-standards", "SKILL.md")
GUIDE = read("skills", "setup-guides", "guides", "scanners.md")
SETUP = read("skills", "setup-project", "ask-list.md")  # the questions of setup's section 3 sit in this subject file
QUESTIONS = read("skills", "setup-project", "questions.md")
PROFILE_GUIDE = read("templates", "bht-profile.md.template")
SEAMS = CORE / "skills" / "seams"
ONE_LINE = "scanner not read: <check> (<scanner>): <reason>"
OPERATION = "read-security-alerts"


def under(text, start, end):
    begin = text.index(start)
    return text[begin:text.index(end, begin + len(start))]


class ANoScannerChangesNothing(unittest.TestCase):
    """Given a profile that names no scanner, the review is the same as today."""

    def test_the_key_is_optional_and_none_is_the_default(self):
        self.assertNotIn("scanners", SCHEMA.get("required", []))
        self.assertIn("`none` (the default)", SCHEMA["properties"]["scanners"]["description"])
        self.assertEqual(problems(SCHEMA, {"version": 2}), [])
        self.assertEqual(problems(SCHEMA, {"version": 2, "scanners": "none"}), [])
        self.assertEqual(problems(SCHEMA, {"version": 2, "scanners": {}}), [])

    def test_the_schema_accepts_only_a_scanner_for_the_check_it_owns(self):
        ok = {"version": 2, "scanners": {"dependencies": "dependabot", "secrets": "gitleaks", "code": "semgrep", "workflows": "zizmor"}}
        self.assertEqual(problems(SCHEMA, ok), [])
        for bad in ({"dependencies": "gitleaks"}, {"secrets": "codeql"}, {"code": "dependabot"}, {"workflows": "codeql"},
                    {"deps": "dependabot"}, {"secrets": ["gitleaks"]}):
            self.assertTrue(problems(SCHEMA, {"version": 2, "scanners": bad}), bad)
        self.assertTrue(problems(SCHEMA, {"version": 2, "scanners": "dependabot"}))

    def test_every_scanner_step_of_a_reviewer_is_conditional_on_the_base_profile_naming_one(self):
        self.assertIn("Where the base branch's profile names a scanner for a check", REVIEWER)
        self.assertIn("With the key absent or `none` the review is the one this file describes without that bullet, unchanged.", REVIEWER)
        self.assertIn("Omit the line when the profile names none.", REVIEWER)
        self.assertIn("(only where the base branch's profile names one in `scanners`", SECURITY_REVIEWER)
        self.assertIn("a repo that names no scanner is reviewed exactly as before", STANDARDS)

    def test_none_is_not_a_skip_that_needs_a_line(self):
        row = next(line for line in PROFILE_GUIDE.splitlines() if line.startswith("| `scanners` | Not a skip"))
        self.assertIn("as before, and say nothing about it", row)

    def test_naming_a_scanner_turns_nothing_on(self):
        for text in (SCHEMA["properties"]["scanners"]["description"], PROFILE_GUIDE):
            self.assertIn("turns nothing on", text)


class ADependencyScanner(unittest.TestCase):
    """Given a profile that names a dependency scanner, the reviewer reports its alerts and makes no claim of its own."""

    def test_the_reviewer_reports_the_alerts_and_claims_nothing_of_its_own(self):
        for text in (REVIEWER, SECURITY_REVIEWER):
            self.assertIn("`scanners.dependencies`", text)
        self.assertIn("no known-vulnerable version, no committed secret, no known unsafe pattern, no workflow pattern it covers", REVIEWER)
        self.assertIn("`dependency` for `dependabot`", REVIEWER)
        self.assertIn("Whether a version has a known advisory is the scanner's, where one owns it", SECURITY_REVIEWER)

    def test_it_is_the_diffs_own_additions_that_are_read_and_not_every_open_alert(self):
        text = (SEAMS / "code-host.md").read_text()
        self.assertIn("It is read from the host's comparison of the base with the head, so it covers what this diff adds and not every open alert of the repository.", text)

    def test_what_no_scanner_judges_stays_with_the_reviewers(self):
        row = next(line for line in STANDARDS.splitlines() if line.startswith("| Known-vulnerable versions of a dependency"))
        self.assertIn("name (typosquats), maintainer, install scripts and pinning", row)
        self.assertIn("no scanner judges those", SCHEMA["properties"]["scanners"]["oneOf"][1]["properties"]["dependencies"]["description"])


class ASecretScanner(unittest.TestCase):
    """Given a profile that names a secret scanner, open alerts are reported by location, and no value is printed."""

    def test_the_reviewers_report_by_type_and_location_and_a_secret_alert_is_must_fix(self):
        for text in (REVIEWER, SECURITY_REVIEWER):
            self.assertIn("A secret", text)
            self.assertIn("never by value", text)
        self.assertIn("A secret alert is always must-fix", REVIEWER)
        self.assertIn("A secret alert is always must-fix", STANDARDS)

    def test_the_contract_says_never_the_value(self):
        text = (SEAMS / "code-host.md").read_text()
        self.assertIn("**Never the secret's value, and no field that holds part of it.**", text)
        self.assertIn("`type` (what kind of secret), `location` (`commit`, or which part of the pull request's text), `path`, `line`, `commit` (the last three only for a commit), `state` and `url`", text)

    def test_every_form_keeps_the_value_out_before_a_session_sees_it(self):
        row = next(line for line in (SEAMS / "github-code-host.md").read_text().splitlines() if line.startswith(f"| `{OPERATION}`"))
        gh, connector, server = [cell.strip() for cell in row.strip().strip("|").split("|")[1:]]
        self.assertIn("--jq 'map({number, state, secret_type, secret_type_display_name, html_url})'", gh)
        self.assertIn("never run it without the `--jq`", gh)
        self.assertTrue(connector.startswith("**Cannot.**"))
        self.assertIn("holds the secret's value", connector)
        self.assertEqual(server, "`pr_alerts {pr, kinds}`")

    def test_the_self_test_does_not_read_alerts_because_the_answer_can_hold_a_value(self):
        row = next(line for line in (SEAMS / "adapter-self-test.md").read_text().splitlines() if line.startswith(f"| `{OPERATION}`"))
        self.assertIn("Read only.", row)
        self.assertIn("can hold the secret's value", row)

    def test_the_server_builds_each_alert_from_named_fields_and_refuses_the_generic_read(self):
        source = (EXTRAS / "mcp" / "src" / "tools" / "alerts.ts").read_text()
        self.assertIn("copies that field", source)
        self.assertNotIn("...alert", source)
        self.assertNotIn("...l,", source)
        guards = (EXTRAS / "mcp" / "src" / "guards.ts").read_text()
        self.assertIn('s.toLowerCase() === "secret-scanning"', guards)
        # The tracked bundle is the one that runs, so it carries both.
        bundle = (EXTRAS / "mcp" / "dist" / "index.js").read_text()
        for needle in ("pr_alerts", "A secret's value reached the result of pr_alerts", "github_get does not read secret-scanning alerts"):
            self.assertIn(needle, bundle, needle)


class AnUnreadableScanner(unittest.TestCase):
    """Given a named scanner whose results cannot be read, the review says so in one line and does the check by hand."""

    def test_the_one_line_is_worded_one_way_everywhere(self):
        for text in (REVIEWER, SECURITY_REVIEWER, STANDARDS):
            self.assertIn(ONE_LINE, text)
        self.assertIn("`scanner not read: <check> (<scanner>): <reason>; done by hand`", REVIEWER)

    def test_a_result_that_could_not_be_read_is_never_an_empty_list(self):
        text = (SEAMS / "code-host.md").read_text()
        self.assertIn("an empty list is a result: the scanner found nothing, which is not the same as \"could not be read\"", text)
        self.assertIn("a kind the scanner or the host does not give is never a failure of the operation", text.replace("A kind", "a kind"))
        self.assertIn("A check nobody did must not read as a check that found nothing", STANDARDS.replace("a check nobody did", "A check nobody did"))

    def test_a_session_that_cannot_run_the_operation_says_so_and_checks_by_hand(self):
        text = (SEAMS / "code-host.md").read_text()
        notes = under(text, f"## `{OPERATION}`", "## `post-review`")
        self.assertIn("does each scanner-owned check by hand", notes)
        self.assertIn("**Optional.**", notes)

    def test_a_tool_changes_who_does_a_check_never_whether(self):
        for text in (STANDARDS, PROFILE_GUIDE, SCHEMA["properties"]["scanners"]["description"], GUIDE):
            self.assertIn("never whether it is done", text)


class ACiScannerIsReadOnlyWhenItCanBeTrusted(unittest.TestCase):
    """A scanner result that does not cover this head, or that the pull request could have changed, is not "no findings". The conditions have one home, the standards; the two agents preload it and point to it."""

    CONDITIONS = ["`.github/workflows/` or `.github/actions/` (a local composite action", "`.github/zizmor.yaml`", "any file a workflow passes to the scanner by a path flag (`--config`, `--config-path`, `--baseline-path`)", "any file under `.github/workflows/`", "in either spelling (`.gitleaks.toml`, `.gitleaksignore`, `.semgrep.yml`, `.semgrep.yaml`, `.semgrep/`, `.semgrepignore`, zizmor's `zizmor.yml` and `zizmor.yaml`",
                  "`gitleaks:allow`, `nosemgrep`, `zizmor: ignore`", "a check run (`source` `run`) whose name is exactly `gitleaks`, `semgrep` or `zizmor`",
                  "not a commit status, and not a name that merely contains the word", "do that check by hand, and flag the change"]

    def test_the_conditions_live_in_the_standards_and_both_agents_point_to_them(self):
        for phrase in self.CONDITIONS:
            self.assertIn(phrase, STANDARDS, phrase)
        for name, text in (("reviewer", REVIEWER), ("security-reviewer", SECURITY_REVIEWER)):
            frontmatter = text.split("---")[1]
            self.assertIn("  - bht-team:security-standards", frontmatter, name)
            for phrase in ("When a scanner owns the check for this pull request", "security-standards", "Scanners: who does each check"):
                self.assertIn(phrase, text, (name, phrase))
            self.assertNotIn("in either spelling (`.gitleaks.toml`", text, name)

    def test_only_passed_means_no_finding_and_every_other_state_cannot_be_read(self):
        for name, text in (("reviewer", REVIEWER), ("security-reviewer", SECURITY_REVIEWER), ("standards", STANDARDS)):
            self.assertRegex(text, r"(?i)only `passed` on this head means", name)
            for state in ("`skipped`", "`queued`", "`running`", "`cancelled`", "`neutral`"):
                self.assertIn(state, text, (name, state))
            self.assertIn("does not run on a draft", text, name)
            self.assertIn("done by hand", text, name)

    def test_the_profile_the_schema_and_the_guide_say_so_too(self):
        description = SCHEMA["properties"]["scanners"]["description"]
        for text in (description, PROFILE_GUIDE):
            self.assertIn("only `passed` on the head means no finding", text)
            self.assertIn("only when the diff changes no workflow file or local action (`.github/workflows/`, `.github/actions/`), none of the scanner's", text)
        self.assertIn("does not run while the pull request is a draft", GUIDE)
        self.assertIn("Name the jobs exactly `gitleaks`, `semgrep` and `zizmor`", GUIDE)

    def test_checks_say_where_they_came_from(self):
        self.assertIn("`source` (`run` for a check a workflow job or an app reports, `status` for a commit status", (SEAMS / "code-host.md").read_text())

    def test_a_kind_is_read_only_when_the_answer_covers_this_head(self):
        text = (SEAMS / "code-host.md").read_text()
        self.assertIn("**A kind is `read` only when the answer covers this head.**", text)
        self.assertIn("no analysis of this head", text)
        self.assertIn("When the diff changes a manifest or a lockfile and the comparison has no entry for it, the kind is `unreadable`", text)
        notes = (SEAMS / "github-code-host.md").read_text()
        self.assertIn("refs/pull/N/head", notes)
        self.assertNotIn("code-scanning/alerts?state=open&ref=refs/pull/N/merge", notes)
        self.assertIn("hide_secret=true", notes)

    def test_the_private_repo_dependency_read_and_the_pricing_are_worded_as_things_to_confirm(self):
        for text in (GUIDE, QUESTIONS, SETUP):
            self.assertIn("pricing page", text)
        self.assertIn("may answer only on a paid plan", GUIDE)
        self.assertIn("redact", GUIDE)
        self.assertIn("readable by anyone", GUIDE)
        self.assertIn("Only an alert the diff adds is a finding", STANDARDS)
        self.assertIn("error is high, warning medium, note low", STANDARDS)
        self.assertIn("listed under Pre-existing", REVIEWER)
        self.assertIn("no workflow changed", REVIEWER)

    def test_a_manifest_the_graph_does_not_parse_and_a_partial_codeql_analysis_are_unreadable_and_said_so(self):
        host = (SEAMS / "code-host.md").read_text()
        notes = (SEAMS / "github-code-host.md").read_text()
        for text in (host, notes, GUIDE):
            self.assertIn("`bun.lockb`, `build.gradle`", text.replace("`bun.lockb`, `build.gradle` or `mix.exs`", "`bun.lockb`, `build.gradle`"))
        self.assertIn("analysis of this head may be incomplete", host)
        self.assertIn("one analysis for each language default setup is configured for", host)
        self.assertIn("Only CodeQL's own analyses of this commit count", host)
        self.assertIn("/language:javascript-typescript", notes)
        self.assertIn("(200 open alerts, 50 locations of one alert) or at a cap, for the two lists GitHub itself stops at (250 commits of a pull request, 3000 files)", notes)
        self.assertIn("CodeQL analysis of this head that may be incomplete", STANDARDS)
        for needle in ("`java` and `kotlin` under `/language:java-kotlin`", "`c` and `cpp` under `/language:c-cpp`", "so is a head with more than 300 check runs",
                       "a job such as analyze-bundle does not count", "**A limit that stays:** with an advanced setup that has a language matrix"):
            self.assertIn(needle, notes)

    def test_the_server_readme_lists_the_tool_and_the_closed_path(self):
        readme = (EXTRAS / "README.md").read_text()
        self.assertIn("| `pr_alerts` |", readme)
        self.assertIn("refuses any secret-scanning path", readme)


class APullRequestThatRemovesAScanner(unittest.TestCase):
    """Given a pull request that removes a scanner from the profile, the base's scanners still apply and the change is flagged."""

    def test_the_reviewer_reads_the_key_from_the_base_and_flags_the_removal(self):
        self.assertIn("read from the base branch's profile like every rule, never from the PR head or the brief", REVIEWER)
        self.assertIn('is a should-fix that names the check and the scanner ("scanner removed from the profile: <check>, <scanner>")', REVIEWER)
        self.assertIn("the pull request is reviewed with the scanners the base names", REVIEWER)
        # The high-risk list is in the reviewer itself (section 6), which every pass loads, and never only in a file read for a second-opinion tool.
        self.assertIn("or which checks a scanner owns (the profile's `scanners` key)", REVIEWER)
        self.assertNotIn("which checks a scanner owns", read("skills", "review-cases", "second-opinion.md"))

    def test_the_security_reviewer_and_the_standards_say_the_same(self):
        self.assertIn("A diff that removes a scanner from the profile is a finding: the base's scanners still apply to this review.", SECURITY_REVIEWER)
        self.assertIn("A diff that removes a scanner is flagged, and is still reviewed with the scanners the base names.", STANDARDS)

    def test_the_profile_guide_and_the_schema_say_a_pull_request_cannot_switch_a_check_off(self):
        self.assertIn("a pull request cannot switch a check off for itself", SCHEMA["properties"]["scanners"]["description"])
        self.assertIn("The key is read from the base branch, so a pull request cannot switch a check off for itself", PROFILE_GUIDE)


class SetupOffersTheFreeScanners(unittest.TestCase):
    """Given setup on a public repo it offers the free scanners and names the guide; on a private repo, the free stand-ins and which GitHub features are paid."""

    def test_setup_asks_public_or_private_and_names_the_guide(self):
        # The question and its sub-bullets, up to the paragraph that follows the list.
        item = SETUP[SETUP.index("9. **Scanners**"):SETUP.index("\n\nOne key is written without a question")]
        for phrase in ("whether the repo is public or private", "setup-guides `scanners.md`", "Dependabot alerts, GitHub secret scanning with push protection, and CodeQL",
                       "secret scanning and CodeQL code scanning are paid add-ons", "gitleaks and Semgrep as the free stand-ins",
                       "setup never changes a repo setting or adds a scanner workflow without their yes", "per-release step",
                       "only where the guide gives the reason", "Default: `none`"):
            self.assertIn(phrase, item, phrase)

    def test_the_question_has_its_words_beside_the_others(self):
        scanners = QUESTIONS[QUESTIONS.index("## Scanners"):]
        for phrase in ("**Public:**", "**Private:**", "paid add-ons", "free stand-ins", "A scanner with a free limit", "Nothing is turned on by naming it."):
            self.assertIn(phrase, scanners, phrase)

    def test_the_guide_gives_both_free_paths_and_says_which_is_paid(self):
        table = under(GUIDE, "| Check | Public repo", "GitHub's plans change")
        for phrase in ("Dependabot alerts", "Secret scanning and push protection", "CodeQL", "gitleaks", "Semgrep", "zizmor", "paid add-on"):
            self.assertIn(phrase, table, phrase)
        self.assertIn("A scanner with a free limit", GUIDE)
        self.assertIn("by hand on each release", GUIDE)
        self.assertIn("Two tools on one check", GUIDE)
        self.assertIn("because the publish workflow is where its risk sits", GUIDE)
        self.assertIn("each turn-on below is your step", GUIDE)

    def test_the_guide_is_in_the_guides_table_and_the_upgrade_table(self):
        self.assertIn("[guides/scanners.md](guides/scanners.md)", read("skills", "setup-guides", "SKILL.md"))
        self.assertIn("| `scanners` |", read("skills", "setup-project", "upgrade.md"))

    def test_the_profile_guide_lists_each_scanner_with_its_free_and_paid_side(self):
        keys = re.findall(r"^\| `scanners(?:\.\w+)?` \|", under(PROFILE_GUIDE, "### Optional steps", "### Components"), re.M)
        self.assertEqual(len(keys), 5)
        self.assertIn("free on a public repo and paid on a private one, as GitHub's pricing page lists it: the owner confirms", PROFILE_GUIDE)


class OneTableInTheSecurityStandards(unittest.TestCase):
    """Given the security standards, one table names each check, whether a tool can own it, and what the reviewers always do."""

    def test_the_table(self):
        section = under(STANDARDS, "## Scanners: who does each check", "## Threat model first")
        header = "| Check | Can a tool own it? | Scanner the profile can name | What the reviewers always do themselves |"
        self.assertEqual(section.count(header), 1)
        table = [line for line in section.splitlines() if line.startswith("| ") and not line.startswith("| ---")][1:]
        self.assertEqual(len(table), 6)
        owned = [line.split("|")[2].strip() for line in table]
        self.assertEqual(owned, ["Yes", "Yes, for the shapes it knows", "Partly: patterns only", "Partly", "Yes, by hand once per release", "No"])
        for line in table:
            self.assertTrue(line.split("|")[4].strip(), line)
        self.assertIn("**A tool changes who does a check, never whether it is done:** these checks stay a rule in every repo", section)

    def test_the_standards_still_say_they_hold_in_every_repo(self):
        self.assertIn("**In every repo:** the security checks are firm.", STANDARDS)
        self.assertIn("see \"Scanners: who does each check\"", STANDARDS)

    def test_the_ci_standards_keep_one_tool_for_each_kind_of_check(self):
        ci = read("skills", "ci-cd-standards", "run-once.md")  # the scanner rule sits in this subject file
        self.assertIn("one tool for each kind of check, run once", ci)
        self.assertIn("never on a draft", ci)


class TheOperationThatReadsAlerts(unittest.TestCase):
    """Reading a pull request's alerts is a read on the code host: one operation, in the same place in every list."""

    def test_it_follows_read_checks_in_every_list_that_names_the_operations(self):
        places = {
            "SKILL.md": r"^\| `(read-checks|read-security-alerts|post-review)` \|",
            "code-host.md": r"^## `(read-checks|read-security-alerts|post-review)`$",
            "github-code-host.md": r"^\| `(read-checks|read-security-alerts|post-review)` \|",
            "adapters.md": r"^## (read-checks|read-security-alerts|post-review)$",
        }
        for name, pattern in places.items():
            self.assertEqual(re.findall(pattern, (SEAMS / name).read_text(), re.M), ["read-checks", OPERATION, "post-review"], name)
        template = (CORE / "templates" / "adapter-code-host.md.template").read_text()
        order = re.findall(r"^## (read-checks|read-security-alerts|post-review)$", template, re.M)
        self.assertEqual(order, ["read-checks", OPERATION, "post-review"])
        guide = (SEAMS / "adapter-guide.md").read_text()
        rows = re.findall(r"^\| `(read-checks|read-security-alerts|post-review)` \|", guide, re.M)
        self.assertEqual(rows, ["read-checks", OPERATION, "post-review"])

    def test_the_gap_doc_and_the_seams_skill_carry_it_to_an_agent_that_cannot_call_it(self):
        gap = read("skills", "work-issue", "code-host-gap.md")
        self.assertIn(f"`{OPERATION}` too", gap)
        self.assertIn("secret alerts by location and type only", gap)
        self.assertIn(f"`read-checks` and, where the profile names a scanner, `{OPERATION}`", (SEAMS / "SKILL.md").read_text())

    def test_the_security_reviewer_can_call_the_server_tool_and_the_reviewer_can_as_well(self):
        tools = re.search(r"^tools: (.+)$", SECURITY_REVIEWER, re.M).group(1)
        self.assertIn("mcp__plugin_bht-team-extras_bht-cli__pr_alerts", tools)
        self.assertIn("mcp__plugin_bht-team-extras_bht-cli__pr_alerts", re.search(r"^tools: (.+)$", REVIEWER, re.M).group(1))  # the reviewer lists its tools one by one (#99)

    def test_the_server_registers_the_tool_with_the_inputs_the_table_names(self):
        index = (EXTRAS / "mcp" / "src" / "index.ts").read_text()
        block = index[index.index('"pr_alerts"'):]
        block = block[:block.index("server.registerTool(")]
        for word in ("pr,", "kinds:", "repo,", "ALERT_KINDS", "never returned"):
            self.assertIn(word, block, word)


if __name__ == "__main__":
    unittest.main()
