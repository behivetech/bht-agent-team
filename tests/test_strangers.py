"""Holds issue #30: the plugin reads for someone who has never heard of the company that wrote it.
Run: python3 -I -m unittest discover -s tests

The skills and agents are prompts, so these checks read their text. One class per acceptance criterion that a
text check can hold: no leftover company names or promises in rule text, the drift and personal-data
statements agreeing, and each skill's description saying what it is for and when it applies. The fourth
criterion (a stranger's repo taken from plan to an open pull request) is a walk, recorded in the PR body."""
import json, os, pathlib, re, subprocess, tempfile, unittest

from layout import CORE, EXTRAS, script as find_script, skill_text  # noqa: E402

# Every file an agent reads as instructions: both plugins' skills and agents, and the core's templates.
RULE_FILES = sorted(
    [p for p in (CORE / "skills").rglob("*.md")]
    + [p for p in (CORE / "agents").glob("*.md")]
    + [p for p in (EXTRAS / "skills").rglob("*.md")]
    + [p for p in (CORE / "templates").rglob("*") if p.is_file() and p.suffix in (".md", ".template", ".json", ".yml")]
)
SKILL_FILES = sorted((CORE / "skills").glob("*/SKILL.md")) + sorted((EXTRAS / "skills").glob("*/SKILL.md"))

# The company's own design file, and the phrases a stranger cannot act on.
LEFTOVERS = [
    re.compile(r"Modular App Designs", re.I),
    re.compile(r"once (it'?s|it is|they are|they're) published", re.I),
    re.compile(r"solo developer", re.I),
]
# A reference to an issue or pull request of this repo: `#30`, `bht-agent-team#9`, `.../bht-agent-team/issues/9`.
ISSUE_REF = re.compile(r"bht-agent-team(?:#|/issues/|/pull/)\d+|(?<![\w&/#-])#\d+\b")
# A code span is an example or a placeholder (`feat(#123): ...`), so it is not a reference.
CODE_SPAN = re.compile(r"`[^`\n]*`")
# Lines that carry a number after `#` that is not a reference: a CWE's rank in the CWE Top 25, and a form
# field's placeholder, which is a labelled example of what to type.
NOT_AN_ISSUE = re.compile(r"\*\*CWE-\d+\*\*|^\s*placeholder:")


def rel(path):
    return str(path.relative_to(CORE.parent))


def front_matter(path):
    text = path.read_text()
    block = text.split("---", 2)[1]
    return {line.split(":", 1)[0]: line.split(":", 1)[1].strip().strip("'\"") for line in block.splitlines() if ":" in line and not line.startswith(" ")}


class NoLeftoversInRuleText(unittest.TestCase):
    """Criterion 1: searched for the company design file's name, "once it's published", "solo developer" and a
    reference to an issue in this repo, no rule text matches."""

    def test_the_rule_files_were_found(self):
        self.assertGreater(len(RULE_FILES), 60)
        self.assertIn("bht-team/agents/reviewer.md", [rel(p) for p in RULE_FILES])
        self.assertIn("bht-team-extras/skills/extras-scripts/SKILL.md", [rel(p) for p in RULE_FILES])

    def test_no_company_design_file_and_no_unkept_promise(self):
        for path in RULE_FILES:
            for pattern in LEFTOVERS:
                self.assertIsNone(pattern.search(path.read_text()), f"{rel(path)}: {pattern.pattern}")

    def test_no_reference_to_an_issue_of_this_repo(self):
        for path in RULE_FILES:
            for number, line in enumerate(path.read_text().splitlines(), 1):
                if NOT_AN_ISSUE.search(line):
                    continue
                found = ISSUE_REF.findall(CODE_SPAN.sub("", line))
                self.assertEqual(found, [], f"{rel(path)}:{number}: a bare number means nothing outside this repo")

    def test_the_search_finds_what_it_is_meant_to(self):
        # The patterns themselves, so a typo in one cannot make the checks above pass on nothing.
        for line in ["see #38", "on behivetech/bht-agent-team#9", "https://github.com/behivetech/bht-agent-team/issues/12"]:
            self.assertTrue(ISSUE_REF.findall(CODE_SPAN.sub("", line)), line)
        for line in ["`feat(#123): ...`", "`TEMPORARY(bht-agent-team#<proposal number>)`", "color #ffffff", "page#anchor", "a `#<n>` link"]:
            self.assertFalse(ISSUE_REF.findall(CODE_SPAN.sub("", line)), line)
        self.assertTrue(LEFTOVERS[1].search("start from it once it's published"))
        self.assertTrue(LEFTOVERS[0].search('the "Modular App Designs" file'))

    def test_a_company_example_is_labelled_as_one(self):
        # A company example may stay when it is labelled; a rule may not depend on one.
        figma = (CORE / "skills/figma-design-system/SKILL.md").read_text()
        self.assertIn("written from the restructure of a real product file", figma)
        kit = (CORE / "skills/setup-guides/guides/figma.md").read_text()
        self.assertNotIn("BEhive Tech UI kit", kit)
        self.assertIn("If your team already has a UI kit in Figma", kit)
        nextjs = (CORE / "skills/nextjs/SKILL.md").read_text()
        self.assertNotIn("the versions the `@behivetech` packages are built against", nextjs)
        lessons = (CORE / "skills/review-lessons/SKILL.md").read_text()
        self.assertNotIn("BHT__", lessons)
        self.assertNotIn("our own PRs", lessons)
        self.assertIn("it is never a file of the repo under review", lessons)
        generators = next(l for l in (CORE / "skills/frontend-standards/components.md").read_text().splitlines() if l.startswith("- **A new component is generated"))
        self.assertNotIn("Every registry repo ships plop generators", generators)
        self.assertIn("for example, a registry made from the house starter", generators)
        self.assertIn("A repo whose profile lists no generator for components is asked for none", generators)


class DriftAndPersonalDataAgree(unittest.TestCase):
    """Criterion 2: the statements about profile drift and about personal data, read side by side, agree."""

    def test_profile_drift_is_a_leftover_and_a_leftover_is_must_fix_everywhere(self):
        reviewer = (CORE / "agents/reviewer.md").read_text()
        item_11 = next(l for l in reviewer.splitlines() if l.startswith("11. **Repo rules**"))
        self.assertIn("without updating the profile or compliance doc leaves them describing the old state: a leftover (item 13), naming the drift", item_11)
        item_13 = next(l for l in reviewer.splitlines() if l.startswith("13. **Leftovers**"))
        self.assertIn("Every leftover below is must-fix, on every PR including the small ones", item_13)
        guide = (CORE / "templates/bht-profile.md.template").read_text()
        self.assertIn("without updating the profile leaves it describing the old state. The reviewer raises that as a leftover.", guide)
        work = (CORE / "skills/work-issue/SKILL.md").read_text()
        self.assertIn("A leftover is a must-fix, never a deferred item", work)

    def test_no_file_gives_drift_a_lower_severity(self):
        lower = re.compile(r"(drift|describing the old state)[^.]*\b(should-fix|nit)\b|\b(should-fix|nit)\b[^.]*(drift|describing the old state)", re.I)
        for path in RULE_FILES:
            self.assertIsNone(lower.search(path.read_text()), rel(path))

    def test_the_floor_has_no_opt_out_and_none_means_no_personal_data_held(self):
        pii = (CORE / "skills/pii-compliance/SKILL.md").read_text()
        self.assertIn("These rules apply everywhere, with no opt-out.", pii)
        self.assertIn("`compliance.data: none` states a fact, not a switch: it means the repo holds no personal data.", pii)
        self.assertIn("That narrows what there is to check", pii)
        self.assertIn("every rule still applies to a change that adds personal data", pii)
        schema = json.loads((CORE / "templates/bht-profile.schema.json").read_text())
        data = schema["properties"]["compliance"]["properties"]["data"]["description"]
        for phrase in ["says the repo holds no personal data", "narrows what there is to check", "the personal-data rules still apply to a change that adds some"]:
            self.assertIn(phrase, data)
        self.assertIn("personalDataFloor", [c["const"] for c in schema["$defs"]["firmRule"]["oneOf"]])
        guide = (CORE / "templates/bht-profile.md.template").read_text()
        self.assertIn("it says the repo holds no personal data. That narrows what there is to check, and the personal-data rules still apply to a change that adds some.", guide)
        setup = (CORE / "skills/setup-project/SKILL.md").read_text()
        self.assertIn("`compliance.data: none` states a fact and narrows the checks; it is not a switch.", setup)
        questions = (CORE / "skills/setup-project/questions.md").read_text()
        self.assertIn("`none` means the repo holds no personal data at all", questions)

    def test_no_file_says_none_turns_the_personal_data_rules_off(self):
        off = re.compile(r"compliance\.data[^.\n]{0,80}\bnone\b[^.\n]{0,80}\b(turns|switch(es)?) (the personal-data rules |them |it )?off|personal-data rules[^.\n]{0,60}\b(skipped|do not apply|don't apply)", re.I)
        for path in RULE_FILES:
            self.assertIsNone(off.search(path.read_text()), rel(path))


class DescriptionsForStrangers(unittest.TestCase):
    """Criterion 3: each skill's description says what it is for and when it applies, without assuming the reader
    knows the company."""

    WHEN = re.compile(r"\b(use (it |this )?when|use (it )?(again|once)|load (it|when|before)|loads? it|preloaded|applies|runs once|use for)\b", re.I)

    def test_each_skill_has_a_description_that_says_when_it_applies(self):
        for path in SKILL_FILES:
            description = front_matter(path).get("description", "")
            self.assertGreater(len(description), 60, rel(path))
            self.assertRegex(description, self.WHEN, rel(path))

    def test_no_description_speaks_as_the_company(self):
        first_person = re.compile(r"\b(we|our|us)\b", re.I)
        for path in SKILL_FILES + sorted((CORE / "agents").glob("*.md")):
            description = front_matter(path).get("description", "")
            self.assertIsNone(first_person.search(description), rel(path))
            self.assertNotIn("every BEhive", description, rel(path))

    def test_the_core_manifest_does_not_name_the_extras_server(self):
        manifest = json.loads((CORE / ".claude-plugin/plugin.json").read_text())["description"]
        for gone in ["MCP server", "bht-cli", "Codex", "keep every repo on the same standards"]:
            self.assertNotIn(gone, manifest)
        self.assertIn("the optional bht-team-extras plugin adds tools that need programs on your computer", manifest)


class HandoverItems(unittest.TestCase):
    """The items handed over to #30 by the Stories before it."""

    def test_the_upgrade_removes_the_old_commands_lines_first(self):
        upgrade = (CORE / "skills/setup-project/upgrade.md").read_text()
        table = upgrade[upgrade.index("| In `CLAUDE.md` | Becomes | What is removed |"):upgrade.index("Everything else in `CLAUDE.md` stays")]
        rows = [l for l in table.splitlines() if l.startswith("| `##")]
        self.assertTrue(rows[0].startswith("| `## Commands`: the `Install:`, `Dev:`, `Unit tests:`, `Lint:`, `E2E:` and `Full gate before a PR:` lines"))
        self.assertIn("shown first in the list of removals", rows[0])
        self.assertIn("The `Lint config:` line stays", rows[0])
        example = upgrade[upgrade.index("Removed from CLAUDE.md, because the profile now holds them:"):]
        self.assertLess(example.index("## Commands"), example.index("## Design"))

    def test_no_daily_update_notice_is_described(self):
        for path in RULE_FILES:
            self.assertNotRegex(path.read_text(), re.compile(r"daily update notice|update notice (once a day|every day)", re.I), rel(path))

    def test_a_draft_that_cannot_be_marked_ready_is_said_and_in_review_agrees(self):
        work = (CORE / "skills/work-issue/closing-review.md").read_text()  # the closing review lives in its own file
        self.assertIn("the PR stays a draft, and the rest of this run is unchanged", work)
        self.assertIn("the issue still goes to `in-review` in step 4", work)
        spec = (CORE / "skills/issue-spec/SKILL.md").read_text()
        self.assertIn("where the session could not mark it ready (seams, `mark-ready`), it is still a draft and the handoff asks the owner to mark it ready", spec)

    def test_the_gh_form_of_open_pull_request_sends_the_draft_input(self):
        host = (CORE / "skills/seams/github-code-host.md").read_text()
        row = next(l for l in host.splitlines() if l.startswith("| `open-pull-request`"))
        self.assertNotIn("draft=true", row)
        self.assertIn("-F draft=<draft>", row)

    def test_the_hooks_say_where_their_helper_file_comes_from(self):
        for name in ["guard-lint-config.sh", "filter-test-output.sh", "lint-on-write.sh"]:
            body = (CORE / "scripts" / name).read_text()
            self.assertIn("never from the hook input, so the input cannot point the hook at another file", body, name)


class SetupScriptRegistryLine(unittest.TestCase):
    """setup-project.sh names the component registry only for the source it belongs to."""

    def run_setup(self, profile):
        with tempfile.TemporaryDirectory() as bindir, tempfile.TemporaryDirectory() as repo:
            gh = pathlib.Path(bindir, "gh")
            gh.write_text("#!/usr/bin/env bash\nexit 0\n")
            gh.chmod(0o755)
            if profile is not None:
                os.makedirs(os.path.join(repo, ".claude"))
                pathlib.Path(repo, ".claude", "bht-profile.json").write_text(profile)
            env = dict(os.environ, PATH=bindir + os.pathsep + os.environ["PATH"])
            return subprocess.run(["bash", str(find_script("setup-project.sh")), "someone/app", repo], capture_output=True, text=True, env=env)

    def test_only_the_behivetech_source_is_told_about_a_registry(self):
        for profile, shown in [('{"version": 2, "components": "behivetech"}', True), ('{"version": 2, "components": "@behivetech"}', True),
                               ('{"version": 2, "components": "@acme/ui"}', False), ('{"version": 2, "components": "none"}', False),
                               ('{"version": 2}', False), ("not json", False), (None, False)]:
            r = self.run_setup(profile)
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertEqual("Component registry: not chosen yet" in r.stdout, shown, profile)

    def test_planning_is_not_said_to_stop_without_a_board(self):
        r = self.run_setup(None)
        self.assertIn("lists no GitHub Project", r.stdout)
        self.assertNotIn("Planning stops", r.stdout)


SPLIT = ("skills/coding-standards/SKILL.md",)  # skills whose rules sit in a main file and its subject files: core reads the whole skill


def core(rel):
    return skill_text(rel) if rel in SPLIT else (CORE / rel).read_text()


def line_starting(rel, start):
    return next(l for l in core(rel).splitlines() if l.lstrip().startswith(start))


EXEMPT = "a component that never had a `getClassName` call"
KIND = ("where the repo has no generator for that kind of thing", "where it has generators for that kind and none fits")


class AStrangersRepo(unittest.TestCase):
    """The behaviour the paper walk of a stranger's repo (criterion 4) changed, each held where it is written."""

    def test_an_older_component_without_getclassname_keeps_its_own_way_in_every_place_that_reads_styles(self):
        note = core("skills/frontend-standards/legacy-styles.md")
        note = note[note.index("## Components written before blocks"):note.index("## Stylesheets")]
        for phrase in ["**What \"its own way\" covers for a component that never had a `getClassName` call**", "how it builds its classes, the shape of its stylesheet, and the values that stylesheet already uses",
                       "they do not apply to such a component", "uses the repo's design tokens where the repo has them",
                       "Accessibility holds whatever its way, contrast included, in every repo", "A component the change adds is still a block while `styling` is on"]:
            self.assertIn(phrase, note, phrase)
        places = {
            "frontend-standards, Stylesheets": line_starting("skills/frontend-standards/legacy-styles.md", "These are for the BEM `.module.scss`"),
            "frontend-standards, Fix what you open": line_starting("skills/frontend-standards/legacy-styles.md", "- **Fix what you open.**"),
            "frontend-standards, tokens": line_starting("skills/frontend-standards/SKILL.md", "- **Colors only through design tokens**"),
            "frontend agent": line_starting("agents/frontend.md", "- A component written before blocks keeps its own way"),
            "reviewer, Blocks": line_starting("agents/reviewer.md", "- Blocks, on every component file"),
            "reviewer, Inline styles and tokens": line_starting("agents/reviewer.md", "- Inline styles and tokens"),
            "reviewer, Stylesheets": line_starting("agents/reviewer.md", "- Stylesheets, on every `.scss` file"),
        }
        for name, text in places.items():
            self.assertIn(EXEMPT, text.lower().replace("`getclassname`", "`getClassName`"), name)
        self.assertIn("that is the BEM `.module.scss` of a `getClassName` component", places["reviewer, Stylesheets"])
        self.assertIn("It holds in every repo: the level is a setting and having a target is not", core("agents/reviewer.md"))

    def test_generators_are_read_kind_by_kind_everywhere(self):
        for rel in ["skills/coding-standards/SKILL.md", "agents/frontend.md", "agents/backend.md", "agents/pm.md"]:
            for phrase in KIND:
                self.assertIn(phrase, core(rel), (rel, phrase))
        self.assertIn("Where the repo has generators for components and none fits", core("skills/frontend-standards/components.md"))
        item_10 = line_starting("agents/reviewer.md", "10. **Generators**")
        self.assertIn("A repo with no generator for that kind gets no finding here at all", item_10)
        self.assertNotIn("When no generator fits the thing added, the PR body", item_10)
        for rel in ["skills/coding-standards/SKILL.md", "agents/frontend.md", "agents/backend.md", "agents/pm.md"]:
            self.assertNotIn("When no generator fits, stop", core(rel), rel)
        for rel in ["skills/coding-standards/SKILL.md", "skills/frontend-standards/SKILL.md", "agents/frontend.md", "agents/backend.md", "agents/pm.md"]:
            text = skill_text(rel) if rel == "skills/frontend-standards/SKILL.md" else core(rel)  # the whole skill, not only its main file
            for old in ["none fits, stop", "none fits, tell the owner only", "Never write a new generator", "only the owner can set"]:
                self.assertNotIn(old, text, (rel, old))
        for rel in ["skills/coding-standards/SKILL.md", "agents/frontend.md", "agents/backend.md"]:
            self.assertIn("extend a generator or add one", core(rel), rel)
        self.assertIn("then extend a generator or add one and use it; do not stop and wait", core("skills/coding-standards/SKILL.md"))
        self.assertIn("the PR must carry the generator extended or added for it", line_starting("agents/reviewer.md", "10. **Generators**"))
        # The skill keeps its ban on a hand-built skeleton and a copied package, with the owner's exception it had before this story.
        self.assertIn("Never hand-build the skeleton or copy an existing package as a starting point unless the owner says to. Reason:", core("skills/coding-standards/SKILL.md"))
        self.assertNotIn("where a generator should carry it", core("skills/coding-standards/SKILL.md"))
        self.assertIn("a new package that is a copy of an existing one", line_starting("agents/reviewer.md", "10. **Generators**"))
        self.assertIn("A thing of a kind the repo has generators for, added with no generator extended or added for it, is must-fix, like the hand-built skeleton above; the missing note in the PR body stays a should-fix.", line_starting("agents/reviewer.md", "10. **Generators**"))

    def test_a_new_component_file_is_kebab_case_and_an_existing_convention_wins(self):
        rule = line_starting("skills/coding-standards/SKILL.md", "- Files:")
        for phrase in ["React components `kebab-case.tsx` for new files", "`status-chip.tsx` exporting `StatusChip`", "The repo's existing convention wins over both"]:
            self.assertIn(phrase, rule, phrase)
        self.assertNotIn("PascalCase.tsx", rule)
        names = set()
        for path in CORE.rglob("*.md"):
            names.update(re.findall(r"`([A-Za-z0-9_-]+)\.tsx`", path.read_text()))
        self.assertEqual({n for n in names if n != n.lower()}, set(), "a component file name that is not kebab-case")

    def test_the_block_example_imports_the_module_the_builder_wrote_for_the_platform(self):
        text = core("skills/frontend-standards/blocks.md")
        self.assertIn('import { statusChip } from "./status-chip.block.web";', text)
        self.assertIn('import { statusChip } from "./status-chip.block.native";', text)
        self.assertNotIn('from "./status-chip.block";', text)
        self.assertIn("`block build` writes `<name>.block.css`, `<name>.block.web.ts` and `<name>.block.native.ts` beside every `<name>.block.ts`", text)
        self.assertIn("(`definition-in-renderer`)", text)
        # The reviewer checks the same two things the builder writes and a renderer imports (item 9, Blocks).
        blocks = next(l for l in core("agents/reviewer.md").splitlines() if l.strip().startswith("- Blocks,"))
        self.assertIn("(`<name>.block.css`, `<name>.block.web.ts`, and `<name>.block.native.ts` unless the package's `package.json` sets", blocks)
        self.assertIn("a renderer the diff adds or edits that imports the definition itself, `./<name>.block`, in any form", blocks)
        self.assertIn("where it imports `./<name>.block.web`, or `./<name>.block.native` in a native file (`block lint` names it `definition-in-renderer`)", blocks)

    def test_a_workaround_is_said_undone_and_its_cause_fixed_or_asked_once(self):
        text = core("skills/coding-standards/SKILL.md")
        section = text[text.index("## Workarounds"):]
        for phrase in ["**In every repo:**", "**Reason:**", "what you worked around and why", "Then undo the workaround",
                       "fix the cause in the same task, or raise the cause as one clear ask to the owner",
                       "a hook's refusal, a missing permission, a refused operation, a failing check or scanner and a firm rule are never gone around, not even for a while; stop and report (seams, rule 3)",
                       '"Do not fix unrelated files" (Existing code, above) still holds']:
            self.assertIn(phrase, section, phrase)
        self.assertIn("A failure is never worked around", core("skills/seams/SKILL.md"))
        self.assertEqual(sum(1 for rel in ["agents/frontend.md", "agents/backend.md", "agents/reviewer.md", "skills/work-issue/SKILL.md"] if "undo the workaround" in core(rel)), 0)

    def test_the_follow_up_issue_is_a_story_that_planning_says_is_one_pr(self):
        follow = line_starting("skills/work-issue/follow-up-issue.md", "- Title `chore: deferred review items from <issue>`")
        kind = re.search(r"the type `(\w+)`", follow).group(1)
        self.assertEqual(kind, "Story")
        row = line_starting("skills/planning-breakdown/SKILL.md", f"| **{kind}** |")
        self.assertIn("**one PR**", row)
        rule = line_starting("skills/planning-breakdown/SKILL.md", "- **The follow-up of a review**")
        self.assertIn("is a Story: it is one PR and carries `ready`", rule)
        self.assertIn("The follow-up of a review", core("skills/issue-spec/SKILL.md"))
        self.assertIn("A review's follow-up Story", core("skills/audit-planning/SKILL.md"))
        self.assertIn("that issue's Feature when it is a Story under one", follow)

    def test_a_personal_repo_title_swaps_the_conventional_prefix_for_the_type(self):
        tracker = core("skills/seams/github-tracker.md")
        self.assertIn("in place of the conventional type and scope before the title's first colon", tracker)
        self.assertIn("`feat(ui): Add a toggle` both become `Story: Add a toggle`", tracker)
        self.assertIn("the type takes the place of the conventional type and scope before the first colon, `Story: <title>`", core("skills/plan-feature/SKILL.md"))

    def test_an_in_review_draft_is_read_as_waiting_on_the_owner(self):
        status = core("skills/status/SKILL.md")
        self.assertIn("listed with the next action \"mark PR #<n> ready\" and never as ready to merge", status)
        labels = {label["name"]: label["description"] for label in json.loads(core("templates/labels.json"))}
        self.assertIn("left a draft for the owner to mark ready", labels["in-review"])
        self.assertLessEqual(len(labels["in-review"]), 100)
        step_4 = line_starting("skills/issue-spec/SKILL.md", "4. **Last action: release.**")
        self.assertIn("with the PR still a draft and the handoff asking the owner to mark it ready", step_4)
        self.assertTrue(line_starting("skills/work-issue/SKILL.md", "| `in-review` and the PR is still a draft").count("**gate**"))
        walks = (EXTRAS / "installer/lib/team.mjs").read_text()
        self.assertEqual(walks.count("(where it cannot, you mark it ready)"), 3)


if __name__ == "__main__":
    unittest.main()
