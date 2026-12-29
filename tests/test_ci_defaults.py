"""Holds issue #27: the CI, release and cost rules are defaults a repo can change. Each rule names the rule
group it belongs to and gives its reason, a group listed in `standards.off` is not raised at all, the flow
comes from `branches.flow`, and the workflow security checks have no switch.
Run: python3 -I -m unittest discover -s tests

The reviewer and the skills are prompts, so these tests read their text. Where a check sits decides whether a
profile can turn it off, so `reviewer_checks` reads the reviewer's workflow list into the group each check is
under, and `raised` applies the reading rule to it: one class per acceptance criterion of the issue, then the
lines handed over to it and the decisions that bind it."""
import itertools, json, pathlib, re, unittest

from layout import CORE, EXTRAS, ROOT as REPO, locate, reviewer_text, script as find_script, skill_text  # noqa: E402

# Most of what these tests read is the core plugin's; `locate` finds the rest.
ROOT = CORE
SCHEMA = json.loads((ROOT / "templates" / "bht-profile.schema.json").read_text())
SKILL = "skills/ci-cd-standards/SKILL.md"
REVIEWER = "agents/reviewer.md"
# The reviewer's workflow list (section 5, item 2) moved to a file of its review-cases skill.
WORKFLOWS = "skills/review-cases/workflow-checks.md"
BUILDERS = ("agents/frontend.md", "agents/backend.md")
# The rules both builders share word for word are written once, in this skill, and each builder preloads it.
RULES = "skills/builder-rules/SKILL.md"
# The three defaults this issue owns. `performance` is the fourth default, and the style groups are the rest.
OWNED = ("ciBudget", "manualDeploys", "toolchainPins")
# The sections of the skill that hold no rule of their own: the reading rule, the checklist that repeats it, and the
# list of subject files.
NO_RULES = ("Defaults a repo can change", "Reviewing a CI/CD change", "Subject files")
# The one rule for reading a rule group. Issue #25 moved it out of this skill, to a skill every reader of a group loads.
HOME = "skills/issue-spec/SKILL.md"
PERMISSION = "an agent deploys only when the owner's own message to the main session gives permission for that one deploy"
MARK = "**In every repo:**"
# The rules that are not about cost, by the name the skill's list gives each, with words of the line that states it.
# Each sits in a section whose group can be turned off, and belongs to no group itself.
KEPT = {
    "A gate fails closed": "- The gate fails closed:",
    "Selection reaches every dependent": "- With `futureFlags.affectedUsingTaskInputs`",
    "A task lists every file it reads": "- A task that reads a file outside its package",
    "A required check is skipped, never deleted": "- A required check the flow does not need on that PR",
    "The release pull request runs the full e2e suite": "  - It is never skipped or narrowed because the PRs ran e2e.",
    "A release pull request that carries commits not on the base branch runs CI": "- A release PR (into `staging`, or `staging` into `main`)",
    "A change to the e2e harness counts as affecting every app": "- The e2e harness itself",
    "Vendored code comes from the default branch, after it merges": "- Prefer one PR per piece of work.",
    "Two builds never write the same output folder at once": "- Never run two turbo builds that write the same `dist/` at once",
    "A release or publish job is never cancelled halfway": "- **Every workflow has a cancelling `concurrency` group**",
}


def text(rel):
    # The CI skill is a short main file and its subject files: its text is the whole of them. The reviewer's text is its agent file and its case files.
    if rel == REVIEWER:
        return reviewer_text()
    return skill_text(rel) if rel == SKILL else locate(rel).read_text()


def line(rel, start):
    """The one line of a file that starts with `start`: a Markdown paragraph or list item is one line."""
    # A table row is read by its words, whatever padding the table's alignment gives its cells.
    found = [re.sub(r" {2,}", " ", each) if each.startswith("|") else each for each in text(rel).splitlines()]
    found = [each for each in found if each.startswith(start)]
    assert len(found) == 1, (rel, start, len(found))
    return found[0]


def choices(name):
    """The values `$defs.<name>` lists, each with its description."""
    return {option["const"]: option["description"] for option in SCHEMA["$defs"][name]["oneOf"]}


def rule_groups():
    return list(choices("styleGroup")) + list(choices("defaultGroup"))


def sections(rel=SKILL):
    """A skill's `## ` sections: heading to text."""
    parts = re.split(r"^## (.+)$", text(rel), flags=re.M)
    return dict(zip(parts[1::2], parts[2::2]))


def reading_rule():
    """The rule for reading a rule group, where it is written once (issue-spec, "Rule groups")."""
    return sections(HOME)["Rule groups"]


def opening(body):
    """The first paragraph under a heading, where a section says what its rules belong to."""
    return body.strip().split("\n\n", 1)[0]


def named(lines, indent):
    """The bold names that open the list items at one indent, without the mark that ends each."""
    found = [re.match(r"- \*\*(.+?)\*\*", each.strip()) for each in lines if len(each) - len(each.lstrip()) == indent and each.strip().startswith("- **")]
    return [name.group(1).rstrip(".,:") for name in found]


def kept_in_the_skill():
    """The names of the skill's one list of rules that are not about cost."""
    how = sections()["Defaults a repo can change"]
    return named(how[how.index("- **The rules that are not about cost.**"):].splitlines(), 2)


def kept_in_the_reviewer():
    """The names of the same list as the reviewer repeats it (section 5, item 2)."""
    lines = text(WORKFLOWS).splitlines()
    start = next(i for i, each in enumerate(lines) if each.startswith("   - Any change to workflows, git hooks"))
    end = next(i for i, each in enumerate(lines) if each.startswith("   - Any change under `.github/workflows` is read line by line"))
    return named(lines[start + 1:end], 5)


def skill_group(start):
    """The group of the skill's one rule that starts with `start`: none when the line is marked as holding in every
    repo, else the group its own line names, else the group of its section."""
    for body in sections().values():
        found = [each for each in body.splitlines() if each.startswith(start)]
        if found:
            assert len(found) == 1, start
            own = re.search(r"\*\*Group:\*\* `([A-Za-z]+)`", found[0])
            section = re.match(r"\*\*Group:\*\* `([A-Za-z]+)`", opening(body))
            return None if MARK in found[0] else own.group(1) if own else section.group(1) if section else "flow"
    raise AssertionError(start)


def reviewer_checks():
    """The reviewer's workflow list (section 5, item 2), as (check, group): the group is the one the check sits
    under, `flow` for the release rules, and None for a check that sits under no group."""
    lines = text(WORKFLOWS).splitlines()
    start = next(i for i, each in enumerate(lines) if each.startswith("   - Any change under `.github/workflows` is read line by line"))
    end = len(lines)  # the list is the last thing in the file
    found, group = [], None
    for each in lines[start + 1:end]:
        indent, item = len(each) - len(each.lstrip()), each.strip()[2:]
        if indent == 7:
            named = re.match(r"`([A-Za-z]+)` \(", item)
            group = named.group(1) if named else "flow"
            assert named or item.startswith("The flow (no group"), item
            if not named:
                found.append((item, group))
        elif indent == 9:
            found.append((item, group))
        else:
            assert indent == 5 and group is None, each  # a firm check never follows the groups
            found.append((item, None))
    return found


def group_of(phrase):
    """The group the reviewer's one check holding `phrase` sits under."""
    found = [group for check, group in reviewer_checks() if phrase in check]
    assert len(found) == 1, (phrase, found)
    return found[0]


def raised(group, off, flow="release-train"):
    """The reading rule: a check under a group is raised unless the profile's `standards.off` lists the group, a
    check under the flow follows `branches.flow`, and a check under no group is always raised."""
    if group == "flow":
        return flow == "release-train"
    return group not in off


def every_profile():
    """Every `standards.off` a profile can hold: each set of rule groups, the empty one (the default) included."""
    names = rule_groups()
    return [set(picked) for size in range(len(names) + 1) for picked in itertools.combinations(names, size)]


class CiOnPushAllowed(unittest.TestCase):
    """Given a profile that allows CI on push, when a change adds a workflow that runs on push, then the
    reviewer does not raise it."""
    PUSH = "a trigger that runs on every push"

    def test_the_push_trigger_sits_under_the_group_the_profile_turns_off(self):
        self.assertEqual(group_of(self.PUSH), "ciBudget")
        self.assertFalse(raised(group_of(self.PUSH), {"ciBudget"}))
        # Turning another group off does not let it through.
        for other in set(rule_groups()) - {"ciBudget"}:
            self.assertTrue(raised(group_of(self.PUSH), {other}), other)
        self.assertIn("With `ciBudget` off, a workflow that runs on push is accepted as it is", text(REVIEWER))
        self.assertIn("With `ciBudget` off, a workflow that runs on push is accepted.", sections()["Usage budget"])

    def test_a_group_that_is_off_is_not_raised_in_any_form(self):
        off = line(REVIEWER, "  - **Off**: its group is in the list.")
        for form in ["no must-fix", "no should-fix", "no nit", "no note", "no Pre-existing line", "no line saying it was skipped"]:
            self.assertIn(form, off, form)
        self.assertIn("Reason: a reviewer that keeps mentioning a rule the team declined is noise.", off)
        lead = line(REVIEWER, "     - The defaults (ci-cd-standards), each under the group it belongs to.")
        self.assertIn("Read `standards.off` first (section 3 of the reviewer, Rule groups).", lead)
        self.assertIn("A group that is off: none of its items is raised, in any form.", lead)
        self.assertIn("A rule whose group is in the list is not raised at all: not as a must-fix, not as a should-fix, "
                      "not as a nit and not as a note, and the review does not say that it was skipped.", reading_rule())
        self.assertIn("and a group that is off is not raised in any form", sections()["Defaults a repo can change"])

    def test_the_reviewer_reads_the_list_from_the_base_branch_and_from_nowhere_else(self):
        self.assertIn("`standards.off` (the rule groups the repo turned off)", line(REVIEWER, "- **Profile**: `git show origin/<base>:.claude/bht-profile.json`."))
        groups = line(REVIEWER, "- **Rule groups**:")
        self.assertIn("Read it from the base branch's profile and from nowhere else: not from CLAUDE.md, not from the PR, not from a brief.", groups)
        self.assertIn("so a pull request cannot turn a group off for itself", reading_rule())
        self.assertIn("and that the reviewer reads the list from the base branch", sections()["Defaults a repo can change"])

    def test_the_contract_already_says_what_off_does(self):
        self.assertIn("Off: the reviewer accepts a workflow that runs on push, and raises none of these rules.", choices("defaultGroup")["ciBudget"])
        self.assertIn("With `ciBudget` off the reviewer accepts a workflow that runs on push, and raises none of the group's other rules.",
                      text("templates/bht-profile.md.template"))

    def test_the_builders_do_not_bring_a_declined_rule_back(self):
        # The rule is written once, in builder-rules, and both builders preload it and point at it.
        rule = line(RULES, "- **Rule groups.**")
        for phrase in ["`standards.off` in `.claude/bht-profile.json` lists the rule groups this repo turned off",
                       "A rule whose group is in the list is one the repo declined: do not apply it of your own accord and do not mention it",
                       "with no `standards.off`, no profile, or a profile in the old format, every group is on", "Reason:"]:
            self.assertIn(phrase, rule, phrase)
        for group in OWNED:
            self.assertIn(f"`{group}`", rule, group)
        automatic = line(RULES, "- Never add a workflow, a schedule, a hosting project or anything else that runs by itself")
        self.assertIn("Reason: cost.", automatic)
        self.assertIn("With that group in `standards.off` the recorded yes is not asked for, and you still add the thing only when the issue asks for it.",
                      automatic)
        for rel in BUILDERS:
            self.assertIn("bht-team:builder-rules", text(rel), rel)
            self.assertIn('- **Rule groups** (builder-rules, "Rule groups").', text(rel), rel)
            self.assertIn('- Nothing that runs by itself without the owner\'s yes (builder-rules, "Nothing that runs by itself").', text(rel), rel)


class DefaultProfile(unittest.TestCase):
    """Given the default profile, when the same change is reviewed, then it is raised as today, and the finding
    gives cost as the reason."""

    def test_every_default_is_raised_when_nothing_is_turned_off(self):
        checks = reviewer_checks()
        self.assertEqual({group for _, group in checks}, {None, "flow", *OWNED})
        for check, group in checks:
            self.assertTrue(raised(group, set()), check)
        # What the reviewer raised before this change is still in its list, under a group or under the flow.
        for phrase, group in {"a job with no `timeout-minutes`": "ciBudget", "a workflow with no `concurrency` group that cancels in progress": "ciBudget",
                              "a trigger that runs on every push": "ciBudget", "e2e on a PR into the base branch started by anything but `workflow_dispatch`": "ciBudget",
                              "a new workflow or schedule with no owner's yes": "ciBudget", "a cheap check": "ciBudget",
                              "turns automatic deploys back on": "manualDeploys", "a new hosting project": "manualDeploys",
                              "a deploy on a merge into the base branch": "manualDeploys", "a hardcoded `node-version`": "toolchainPins",
                              "the full e2e suite anywhere but the release PR into the staging branch": "flow", "in batches over 9 packages": "flow",
                              "a release workflow outside the shared release concurrency group": "flow"}.items():
            self.assertEqual(group_of(phrase), group, phrase)

    def test_no_list_no_profile_and_an_old_profile_all_mean_every_group_is_on(self):
        on = line(REVIEWER, "  - **On**: its group is not in the list.")
        self.assertIn("with no `standards.off`, with no profile on the base, and with a profile in the old format: every group is on by default", on)
        self.assertIn("So is every group when the profile has no `standards.off`, when the repo has no profile, and when the profile is in the old format",
                      reading_rule())
        self.assertEqual(SCHEMA["properties"]["standards"]["properties"]["off"]["description"].count("Default: an empty list"), 1)

    def test_a_finding_is_must_fix_and_gives_cost_as_the_reason(self):
        self.assertIn("A breach is must-fix, and the finding names the group and gives the rule's reason as the skill states it",
                      line(REVIEWER, "  - **On**: its group is not in the list."))
        lead = line(REVIEWER, "     - The defaults (ci-cd-standards), each under the group it belongs to.")
        self.assertIn("A group that is on: each item below is must-fix, and the finding names the group and gives its reason, which is cost.", lead)
        # The reviewer has each group's cost beside it, in the words of the contract.
        for group, cost in {"ciBudget": "CI minutes are paid for, and a run nobody reads spends them",
                            "manualDeploys": "a build of every branch on every push spends the host's build minutes",
                            "toolchainPins": "with one pin a CI run fails for the code, not for a version that differs between machines"}.items():
            self.assertIn(f"       - `{group}` ({cost}):", text(REVIEWER), group)
            self.assertIn("Reason: cost.", choices("defaultGroup")[group], group)

    def test_every_section_of_the_skill_says_what_its_rules_belong_to_and_gives_a_reason(self):
        belongs = {}
        for heading, body in sections().items():
            if heading in NO_RULES:
                continue
            first = opening(body)
            named = re.match(r"\*\*Group:\*\* `([A-Za-z]+)`", first) or re.match(r"\*\*Belongs to:\*\* the (flow), which is `branches\.flow` in the profile", first)
            self.assertIsNotNone(named, f"`## {heading}` does not say what its rules belong to")
            self.assertRegex(first, r"\*\*Reason:\*\* \S", heading)
            belongs[heading] = named.group(1)
        self.assertEqual(belongs, {"Usage budget": "ciBudget", "The release train": "flow", "Each check runs once, at one point in the flow": "ciBudget",
                                   "Labels never start work they are not for": "ciBudget", "Scope every check to what changed (Turborepo)": "ciBudget",
                                   "Gate expensive setup on the same selection": "ciBudget", "e2e": "ciBudget", "Pushes": "ciBudget",
                                   "One pin for the toolchain": "toolchainPins"})
        # Every group the skill names is one the profile can list, and the three this issue owns are all named.
        named = set(re.findall(r"\*\*Group:\*\* `([A-Za-z]+)`", text(SKILL)))
        self.assertEqual(named, set(OWNED))
        self.assertLessEqual(named, set(choices("defaultGroup")))
        # A rule that sits in another group's section says so on its own line, with its own reason.
        deploys = line(SKILL, "- **No automatic deploys.**")
        self.assertTrue(deploys.startswith("- **No automatic deploys.** **Group:** `manualDeploys`. **Reason:** cost."), deploys)
        yes = line(SKILL, "- **Nothing new and automatic without the owner's yes.**")
        self.assertIn("A new workflow or schedule belongs to `ciBudget`. A new hosting project, and turning automatic deploys back on, belong to `manualDeploys`.", yes)
        self.assertIn("**Group:** `manualDeploys`", line(SKILL, "- **Deploys:** nothing deploys on a merge."))

    def test_the_table_of_the_skill_matches_its_sections(self):
        table = [[cell.strip() for cell in row.strip("|").split("|")] for row in sections()["Defaults a repo can change"].splitlines()
                 if row.startswith("| ") and "---" not in row][1:]
        self.assertEqual([row[2] for row in table], [f"`{group}` in `standards.off`" for group in OWNED] + ["`branches.flow`"])


class UnpinnedAction(unittest.TestCase):
    """Given any profile, when a workflow uses an unpinned action, then the reviewer raises it."""
    PINNED = "third-party actions not pinned to a sha"

    def test_it_is_raised_under_every_list_a_profile_can_hold(self):
        self.assertIsNone(group_of(self.PINNED))
        profiles = every_profile()
        self.assertEqual(len(profiles), 2 ** len(rule_groups()))
        for off in profiles:
            self.assertTrue(raised(group_of(self.PINNED), off), off)
        # So is every other security and correctness check of the workflow list: none sits under a group.
        firm = [check for check, group in reviewer_checks() if group is None]
        for phrase in ["`permissions:` covers every API the steps call", "`pull_request_target` or `workflow_run` running PR code",
                       "`persist-credentials: false`", "Untrusted values written to `GITHUB_ENV`", "fails closed"]:
            self.assertEqual(len([check for check in firm if phrase in check]), 1, phrase)

    def test_the_reviewer_says_the_security_checks_are_firm(self):
        firm = line(REVIEWER, "     - Everything above this line is a security or correctness check:")
        self.assertIn("it is firm, belongs to no rule group, and is raised whatever `standards.off` lists. "
                      "A third-party action not pinned to a sha is must-fix in every repo.", firm)
        lines = text(REVIEWER).splitlines()
        self.assertLess(next(i for i, each in enumerate(lines) if self.PINNED in each), lines.index(firm))
        groups = line(REVIEWER, "- **Rule groups**:")
        self.assertIn("A rule belongs to a group only where the rule says so", groups)
        self.assertIn("A wrong result (item 1) and a security finding (item 2) are no group's rule either, and are raised whatever the list says.",
                      line(REVIEWER, "  - What the three CI groups never cover is one list:"))

    def test_the_toolchain_pins_are_not_the_action_pins(self):
        pins = [check for check, group in reviewer_checks() if group == "toolchainPins"]
        self.assertEqual(len(pins), 1)
        self.assertIn("The versions of the actions a workflow uses are not this group: they are the firm check above.", pins[0])
        self.assertIn("Pinning the actions a workflow uses is a security check and stays.", choices("defaultGroup")["toolchainPins"])
        self.assertIn("Pinning the actions a workflow uses is a security check and stays.", opening(sections()["One pin for the toolchain"]))

    def test_no_group_and_no_key_reaches_the_security_checks(self):
        self.assertIn("the workflow supply-chain checks (pinned actions, least permissions) included", choices("firmRule")["securityChecks"])
        self.assertNotIn("securityChecks", rule_groups())
        skill = sections()["Defaults a repo can change"]
        self.assertIn("- **The workflow security checks** (security-standards, and the reviewer's workflow list): every action a workflow uses is pinned to a commit sha", skill)
        self.assertIn("Reason: one unpinned action is enough to lose the repo's secrets.", skill)
        chain = sections("skills/security-standards/SKILL.md")["Supply chain: OpenSSF Scorecard and SLSA"]
        self.assertIn("These checks are firm: they hold in every repo, and no rule group in the profile's `standards.off` turns one off.", chain)
        self.assertIn("- **Pinned-Dependencies:** actions pinned to a sha", chain)
        # The security reviewer checks it too, and reads no rule group at all.
        security = text("agents/security-reviewer.md")
        self.assertIn("- Third-party actions pinned to a full commit sha.", security)
        self.assertNotIn("standards.off", security)
        self.assertIn('No group turns off a rule that holds in every repo (issue-spec, "Rule groups", lists them)', line(RULES, "- **Rule groups.**"))
        self.assertIn("the security checks, the workflow ones included (every action pinned to a commit sha, least `permissions`)",
                      line(RULES, "- **Rule groups.**"))
        for rel in BUILDERS:
            self.assertIn("bht-team:builder-rules", text(rel), rel)
            self.assertIn('- **Rule groups** (builder-rules, "Rule groups").', text(rel), rel)


class NoLongerOnlyTighter(unittest.TestCase):
    """Given `ci-cd-standards`, when read, then it no longer says a repo can only tighten the defaults."""

    def test_the_skill_says_a_repo_can_change_the_defaults(self):
        skill = text(SKILL)
        for gone in ["only tighten", "can only", "tighten them", "where they say more, they win"]:
            self.assertNotIn(gone, skill, gone)
        how = sections()["Defaults a repo can change"]
        self.assertIn("A team with another budget or another release process changes them in its profile, and is then not held to them.", how)
        self.assertIn("The rules in this skill are defaults, and their reason is cost.", how)
        front = skill.split("---")[1]
        self.assertIn("as defaults a repo can change", front)
        self.assertNotIn("every BEhive Tech repo", front)

    def test_the_other_files_say_default_too(self):
        self.assertIn("by default nothing heavy runs on every push and nothing deploys by itself", text("skills/welcome/SKILL.md"))
        deploy = line("templates/CLAUDE.md.template", "The host and the deploy commands are in the profile (`hosting`)")
        self.assertIn("By default nothing deploys on a push or a merge, because every automatic build spends the host's build minutes", deploy)
        self.assertIn("lists `manualDeploys` under `standards.off` in the profile", deploy)
        # "Whatever the profile says" is said of the deploy alone: the owner's yes follows its group.
        self.assertIn("Whatever the profile says, an agent deploys only when a person gives it permission for that one deploy. By default no agent adds", deploy)
        self.assertIn("with that rule's group under `standards.off` the yes is not asked for, and the issue still has to ask for the thing", deploy)
        self.assertIn("automatic deploys off (on, when you asked for it) under `## Deploy`", text("skills/setup-guides/guides/vercel.md"))
        self.assertIn("record automatic deploys as on under `## Deploy`", text("skills/setup-project/repo-setup.md"))
        # The skills paragraph moved from the README to docs/the-team.md (#31); the README's house-style table names the groups.
        self.assertIn("`ci-cd-standards` (defaults a repo can turn off in its profile, each with cost as its reason:", text("docs/the-team.md"))
        for group in ["`ciBudget`", "`manualDeploys`", "`toolchainPins`"]:
            self.assertIn(group, text("README.md"), group)


class NoSoloDeveloper(unittest.TestCase):
    """Given `planning-breakdown`, when read, then it does not describe the owner as a solo developer."""

    def test_planning_is_written_for_a_small_team_working_with_agents(self):
        skill = text("skills/planning-breakdown/SKILL.md")
        self.assertNotRegex(skill, r"(?i)\bsolo\b|one developer|single developer")
        self.assertIn("It is written for a small team working with agents.", skill)
        pm = text("agents/pm.md")
        self.assertNotRegex(pm, r"(?i)\bsolo\b|one developer|single developer")
        self.assertIn("You are planning for a small team working with agents, not a company.", pm)


class HandedOver(unittest.TestCase):
    """The lines other reviews handed to this issue: the flow comes from `branches.flow`, the deploy template says
    which package manager it is written with, and the Codex budget keys are the extras plugin's."""
    TEMPLATE = "templates/.github/workflows/deploy.yml"

    def test_the_skill_takes_the_flow_from_the_profile(self):
        skill = text(SKILL)
        for gone in ["Flow:", "## Release and QA", "CLAUDE.md `## Deploy`"]:
            self.assertNotIn(gone, skill, gone)
        train = sections()["The release train"]
        self.assertIn("The flow is the repo's choice, and the profile is the one place that records it.", train)
        self.assertEqual(SCHEMA["properties"]["branches"]["properties"]["flow"]["enum"], ["release-train", "main-only"])
        self.assertIn("With `release-train` this section applies, and with `main-only` its last rule does.", train)
        self.assertIn("- **Main only** (`branches.flow` is `main-only`;", train)
        self.assertIn("With no flow recorded (no `branches.flow`, or no profile) neither is assumed: keep `branches.base` as it is, raise nothing from this section",
                      train)
        for key in ["`branches.base`", "`branches.staging`", "`branches.production`", "`branches.releasePrefix`"]:
            self.assertIn(key, train, key)
        # The deploy commands come from the profile as well.
        self.assertIn("with the commands the profile names (`hosting.previewCommand`, `hosting.productionCommand`)", line(SKILL, "- **No automatic deploys.**"))

    def test_the_reviewer_applies_the_release_rules_by_the_flow(self):
        flow = line(REVIEWER, "- **The flow**:")
        self.assertIn("or none recorded, in which case no release rule of ci-cd-standards is raised and `branches.base` is taken as it is", flow)
        self.assertIn("Never read the flow from CLAUDE.md.", flow)
        release = [group for check, group in reviewer_checks() if "Checked against the release train" in check]
        self.assertEqual(release, ["flow"])
        self.assertTrue(raised("flow", set(), "release-train"))
        for other in ("main-only", None):
            self.assertFalse(raised("flow", set(), other), other)

    def test_the_deploy_template_says_it_is_the_pnpm_version_and_what_to_change(self):
        template = text(self.TEMPLATE)
        header = template[:template.index("\nname: Deploy\n")]
        self.assertIn("# This is the pnpm version:", header)
        self.assertIn("To change them by hand:", header)
        steps = re.findall(r"^#   (\d)\. ", header, flags=re.M)
        self.assertEqual(steps, ["1", "2", "3", "4"])
        for told in ["`pnpm/action-setup`", "`cache: pnpm`", "`pnpm install --frozen-lockfile`", "`pnpm exec vercel`", "`npm ci`", "`npm exec --no -- vercel`"]:
            self.assertIn(told, header, told)
        # `npm exec` without `--no` downloads a missing package in CI, in the step that holds the deploy token.
        self.assertNotIn("npm exec -- vercel", header)
        self.assertIn("Keep the `--no`: without it npm, in CI, downloads and runs a", header)
        self.assertIn("from outside the lockfile, in the step that holds the deploy token", " ".join(header.replace("#", " ").split()))
        self.assertIn("in the form that never downloads one", " ".join(header.replace("#", " ").split()))
        # Every line of the workflow that names pnpm is under one of the four marks, so none is missed by hand.
        body = template[len(header):].splitlines()
        marks = [i for i, each in enumerate(body) if each.strip().startswith("# pnpm (")]
        self.assertEqual([re.search(r"\((\d) of 4\)", body[i]).group(1) for i in marks], ["1", "2", "3", "4"])
        named = [i for i, each in enumerate(body) if "pnpm" in each and i not in marks]
        self.assertEqual(len(named), 6)
        for i in named:
            self.assertTrue(any(mark < i <= mark + 3 for mark in marks), body[i])

    def test_setup_fits_the_template_to_the_repo_s_package_manager(self):
        setup = line("skills/setup-project/repo-setup.md", "**Hosting on Vercel**")
        self.assertIn("The template is the pnpm version, and its header marks the four places that name pnpm", setup)
        self.assertIn("with `packageManager: pnpm` in the profile copy it as it is", setup)
        self.assertIn("With `packageManager: none` do not copy it", setup)
        self.assertIn("The `vercel` tool is run in the form that fails when it is not installed and never downloads it, because that step holds the deploy token.", setup)
        for manager in SCHEMA["properties"]["packageManager"]["enum"]:
            self.assertRegex(setup, rf"\b{manager}\b", manager)
        self.assertIn("fitted to the package manager your repo uses", text("skills/setup-guides/guides/vercel.md"))

    def test_the_codex_budget_keys_are_the_extras_plugin_s(self):
        self.assertNotRegex(text(SKILL), r"(?i)codex")
        self.assertIn("`extras.codex`", SCHEMA["properties"]["extras"]["description"])
        reviewer = text(REVIEWER)
        for key in ["app", "accounts", "appWeekly", "pausedUntil", "copilotFallback"]:
            self.assertNotRegex(reviewer, rf"`compliance\.(?:codex)?{key}`", key)
        self.assertIn("are the keys of `extras.codex` in the profile", reviewer)


class Decisions(unittest.TestCase):
    """What binds this issue from outside it: no setting lets an agent deploy, and the rule for reading a group
    is written once, for every group."""

    def test_manual_deploys_off_lets_the_host_deploy_and_no_agent(self):
        check = " ".join(check for check, group in reviewer_checks() if group == "manualDeploys")
        self.assertIn("With `manualDeploys` off, the host's own automatic deploys are not raised, and that is all the group changes: the host's Git deployments, "
                      "and a deploy job started by a merge into the base branch or by a merge or a push to the staging or production branch, "
                      "which are branches no agent writes to.", check)
        # A deploy job that an agent's push would start is under no group: no profile lets it through.
        agent = "A deploy job that a push to a branch agents push to starts"
        self.assertIsNone(group_of(agent))
        for off in every_profile():
            self.assertTrue(raised(group_of(agent), off), off)
        self.assertIn("that is an agent deploying, a human gate and a security check at once, and no setting grants it. `manualDeploys` off does not cover it.",
                      next(each for each, _ in reviewer_checks() if agent in each))
        self.assertIn(f"It gives no agent permission to deploy: {PERMISSION}, so a change that has an agent deploy on its own stays must-fix in every repo.", check)
        self.assertIn("Off: the reviewer stops flagging the host's own automatic deploys, and that is all it does.", choices("defaultGroup")["manualDeploys"])
        skill = sections()["Defaults a repo can change"]
        self.assertIn(f"- **A person's permission for every deploy an agent runs.** An agent deploys only when the owner's own message to the main session "
                      "gives permission for that one deploy, and no setting grants it.", skill)
        self.assertIn("`manualDeploys` in `standards.off` only stops the reviewer flagging the host's own automatic deploys.", skill)
        deploys = line(SKILL, "- **No automatic deploys.**")
        self.assertIn("the host's Git deployments (`git.deploymentEnabled` set to true or left out), and a deploy job started by a merge into the base branch "
                      "or by a merge or a push to the staging or production branch. Those are branches no agent writes to.", deploys)
        self.assertIn("That is all it changes: an agent still deploys only on the owner's permission for that one deploy, and a deploy job that a push to "
                      "a branch agents push to starts stays raised in every repo", deploys)
        self.assertNotIn("a deploy job that a push or a merge starts", text(SKILL))
        self.assertIn("A deploy job that a push to a branch agents push to starts is not one of those. Agents push to working branches and feature branches, "
                      "which is any branch but the base, staging, production and release branches, so the job would deploy code an agent wrote, "
                      "with the deploy token, and that is an agent deploying.", skill)
        self.assertIn("which is any branch but the base, staging, production and release branches. The job deploys code an agent wrote, with the deploy token",
                      next(each for each, _ in reviewer_checks() if agent in each))
        steps = line(REVIEWER, "- **Optional steps**:")
        self.assertIn("an agent deploys only when a person gives it permission for that one deploy, and no key grants it", steps)
        self.assertNotIn("still read against the usage budget", steps)
        self.assertIn("automatic deploys stay off unless `manualDeploys` is in `standards.off`, and whatever the profile says, you never deploy.", text(RULES))
        self.assertIn("the human gates, the rule that you never deploy among them", line(RULES, "- **Rule groups.**"))
        self.assertIn("and no setting grants it", line(RULES, "- Never deploy."))
        for rel in BUILDERS:
            self.assertIn("bht-team:builder-rules", text(rel), rel)
            self.assertIn('- Never deploy (builder-rules, "Never deploy").', text(rel), rel)
            self.assertIn('- Vercel skills (builder-rules, "Vercel").', text(rel), rel)
        setup = text("skills/setup-project/repo-setup.md")
        self.assertIn("`manualDeploys` in `standards.off`, written only when they ask for it", setup)
        self.assertIn("an agent still deploys only when a person gives it permission for that one deploy, and no setting grants that", setup)

    def test_human_gates_are_firm_and_no_group_names_them(self):
        self.assertNotIn("humanGates", rule_groups())
        self.assertIn("No setting grants any of these.", choices("firmRule")["humanGates"])
        groups = line(REVIEWER, "- **Rule groups**:")
        self.assertIn("  - A rule that names no group has no switch here, and neither does anything this file calls firm.", text(REVIEWER))
        self.assertIn("A name in the list that is not a rule group (the profile schema's `$defs/ruleGroup`) turns nothing off", text(REVIEWER))
        self.assertIn("`standards.off` names the rule groups this repo turned off.", groups)

    def test_the_reading_rule_is_written_for_every_group(self):
        how = reading_rule()
        self.assertIn("This is the rule for every group that list can name, in every skill and every agent.", how)
        self.assertIn("A `**Group:**` line under a heading puts every rule of that section in the group.", how)
        self.assertIn("A rule that names no group has no switch in `standards.off`.", how)
        # This skill points at the rule and does not repeat it.
        self.assertIn('The rule for reading it is written once, for every group, in issue-spec, "Rule groups"', sections()["Defaults a repo can change"])
        self.assertNotIn("- **On.**", text(SKILL))
        # The reviewer's rule names no group either: a group is read wherever a rule names one.
        rule = "\n".join(each for each in text(REVIEWER).splitlines()
                         if each.startswith(("- **Rule groups**:", "  - **On**:", "  - **Off**:", "  - A rule that names no group")))
        for group in rule_groups():
            self.assertNotIn(group, rule, group)
        self.assertIn("a `Group:` line beside it in its skill, or the group named beside its check in section 5", rule)
        # Every group a skill or an agent names is one the profile can list.
        for path in sorted((ROOT / "skills").rglob("*.md")) + sorted((ROOT / "agents").glob("*.md")):
            for group in re.findall(r"\*\*Group:\*\* `([A-Za-z0-9]+)`", path.read_text()):
                self.assertIn(group, rule_groups(), path.name)

    def test_what_no_group_turns_off_is_said_with_its_reason(self):
        how = sections()["Defaults a repo can change"]
        kept = how[how.index("**What no group turns off.**"):]
        heads = [each for each in kept.splitlines() if each.startswith("- **")]
        self.assertEqual([each.split("**")[1] for each in heads],
                         ["The workflow security checks", "A person's permission for every deploy an agent runs.", "The rules that are not about cost."])
        # Each of the three, and each rule under the third, gives its reason.
        self.assertEqual(kept.count("Reason:"), 2 + len(KEPT))
        for each in kept.splitlines():
            if each.startswith("  - **"):
                self.assertIn("Reason:", each, each)


class NotAboutCost(unittest.TestCase):
    """Turning `ciBudget` off turns off the rules whose reason is cost, and no other. The rules that sit in one of its
    sections for another reason fall under no group: one list in the skill, repeated in full by the reviewer."""
    REVIEW_NAMED = ("The release pull request runs the full e2e suite", "A release pull request that carries commits not on the base branch runs CI",
                    "A change to the e2e harness counts as affecting every app", "Vendored code comes from the default branch, after it merges",
                    "Two builds never write the same output folder at once", "A release or publish job is never cancelled halfway")

    def test_the_skill_keeps_one_list_and_the_reviewer_repeats_it_in_full(self):
        self.assertEqual(kept_in_the_skill(), list(KEPT))
        self.assertEqual(kept_in_the_reviewer(), list(KEPT))
        self.assertLessEqual(set(self.REVIEW_NAMED), set(KEPT))
        how = sections()["Defaults a repo can change"]
        self.assertIn("This is the one list of what `ciBudget`, `manualDeploys` and `toolchainPins` never cover: the reviewer repeats it in full "
                      "(its section 5, item 2), and every other place that speaks of these three groups points here.", how)
        # It is this skill's list and no other group's: the full list is where the reading rule is (issue #25).
        self.assertIn('It is not the list for the other groups: what holds in every repo, for every group, is in issue-spec, "Rule groups".', how)
        self.assertIn("Ten rules of this skill sit in a section whose group can be turned off, and belong to no group themselves.", how)
        self.assertEqual(len(KEPT), 10)
        lead = line(REVIEWER, "   - Any change to workflows, git hooks")
        self.assertIn('Whatever `standards.off` lists, the rules that skill gives under "What no group turns off" as not about cost. This is that list in full; '
                      "a breach of any of them is must-fix in every repo, and the finding gives the rule's own reason:", lead)

    def test_every_other_place_points_at_the_list(self):
        self.assertIn('What the three CI groups never cover is one list: ci-cd-standards, "What no group turns off", repeated in full in section 5, item 2. '
                      "It speaks for `ciBudget`, `manualDeploys` and `toolchainPins` only.", text(REVIEWER))
        check = line(SKILL, "- In every repo: walk")
        self.assertIn('walk "What no group turns off", above, item by item', check)
        self.assertIn("and the rules marked as holding in every repo", line(RULES, "- **Rule groups.**"))
        for rel in BUILDERS:
            self.assertIn("bht-team:builder-rules", text(rel), rel)
            self.assertIn('- **Rule groups** (builder-rules, "Rule groups").', text(rel), rel)
        # No second list: the old short ones are gone.
        self.assertNotIn("are defects, and each is raised as one in every repo", text(SKILL))
        self.assertNotIn("because these are defects and not defaults", text(REVIEWER))
        self.assertNotIn("A defect is never a group's rule", text(REVIEWER))

    def test_each_rule_is_marked_on_its_own_line_with_its_own_reason(self):
        self.assertIn("A rule marked `**In every repo:**` belongs to no group, whatever section it sits in, and gives its own reason", reading_rule())
        marked = [each for heading, body in sections().items() if heading not in NO_RULES for each in body.splitlines() if MARK in each]
        self.assertEqual(len(marked), len(KEPT))
        for name, start in KEPT.items():
            found = [each for each in marked if each.startswith(start)]
            self.assertEqual(len(found), 1, name)
            reason = found[0].split(MARK, 1)[1]
            self.assertIn(", because ", reason, name)
            self.assertNotIn("cost", reason, name)
            self.assertNotIn("**Group:**", found[0], name)

    def test_no_profile_turns_one_of_them_off(self):
        for name, start in KEPT.items():
            self.assertIsNone(skill_group(start), name)
            for off in every_profile():
                self.assertTrue(raised(skill_group(start), off), (name, off))
        # The rules beside them are still the group's, and go when the group is off.
        for start, group in {"- **One CI run per PR.**": "ciBudget", "- **Every job has `timeout-minutes`,**": "ciBudget",
                             "- Write all the fixes for a round": "ciBudget", "- **No automatic deploys.**": "manualDeploys",
                             "- Node is pinned once": "toolchainPins"}.items():
            self.assertEqual(skill_group(start), group, start)
            self.assertFalse(raised(skill_group(start), {group}), start)
            self.assertTrue(raised(skill_group(start), set(OWNED) - {group}), start)

    def test_the_release_pull_request_s_full_suite_is_in_the_reviewer_s_flow_list(self):
        self.assertEqual(group_of("the release pull request's full suite skipped or narrowed"), "flow")
        self.assertTrue(raised("flow", {"ciBudget"}, "release-train"))
        self.assertEqual(group_of("with `cancel-in-progress: true`"), "flow")

    def test_the_sections_say_their_marked_rules_are_not_the_group_s(self):
        note = 'The rules marked as holding in every repo are not about cost and belong to no group ("What no group turns off").'
        for heading, body in sections().items():
            if any(MARK in each for each in body.splitlines()) and heading not in NO_RULES:
                self.assertIn(note, opening(body), heading)

    def test_the_contract_says_what_the_group_covers_and_what_it_never_covers(self):
        described = choices("defaultGroup")["ciBudget"]
        covers = ("With it go the rules that keep runs few: each check runs once and only on what changed, a label starts only the work it is for, "
                  "expensive setup runs only for a job that needs it, and a round of fixes is pushed once.")
        never = "It never covers a rule that is not about cost."
        row = line("templates/bht-profile.md.template", "| `ciBudget` | default |")
        for where in (described, row):
            self.assertIn("The CI usage budget: nothing runs on every push", where)
            self.assertIn(covers, where)
        self.assertIn("| Cost: CI minutes are paid for, and a run nobody reads spends them. |", row)
        for where in (described, text("templates/bht-profile.md.template")):
            self.assertIn(never, where)
            self.assertIn("the other breaches the ci-cd-standards skill lists are raised in every repo, and so are the workflow security checks", where)
        self.assertTrue(described.endswith("."))


if __name__ == "__main__":
    unittest.main()
