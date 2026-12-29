"""Holds issue #26: one profile setting, `components`, says where a repo's components come from, and the ux
agent, the frontend agent, plan-feature, the reviewer and the figma-design-system skill all follow it.
Run: python3 -I -m unittest discover -s tests

The agents and skills are prompts, so the checks here read their text: one class per acceptance criterion of
the issue, then the rules that hold for every value of the setting. The key itself (its values and its
default) is the contract of #16 and is held in test_profile_contract.py."""
import json, pathlib, re, unittest

from layout import CORE, EXTRAS, ROOT as REPO, locate, reviewer_text, script as find_script, skill_text  # noqa: E402

# Most of what these tests read is the core plugin's; `locate` finds the rest.
ROOT = CORE
SCHEMA = json.loads((ROOT / "templates" / "bht-profile.schema.json").read_text())
STANDARDS = "skills/frontend-standards/SKILL.md"
# The subject files of frontend-standards that hold the rules these tests read.
SOURCE, COMPONENTS, BLOCKS = (f"skills/frontend-standards/{name}.md" for name in ("component-source", "components", "blocks"))
FRONTEND, REVIEWER, UX = "agents/frontend.md", "agents/reviewer.md", "agents/ux.md"
PLAN = "skills/plan-feature/SKILL.md"
KIT ="skills/figma-design-system/kit.md"  # the kit's rules sit in a subject file of the Figma skill
QUESTIONS, REPO_SETUP, SETUP, UPGRADE = [f"skills/setup-project/{name}" for name in ("questions.md", "repo-setup.md", "SKILL.md", "upgrade.md")]
# Setup's table of what the repo shows and its list of questions sit in subject files of the setup skill.
READ_REPO, ASK_LIST = "skills/setup-project/read-repo.md", "skills/setup-project/ask-list.md"
SKIP_LINE = "component reuse skipped: the profile names no component source"
# A component or base package of the BEhive registry, as the text names one. The two blocks packages are the
# styling tool and the installer is the plugin's own package: neither is a component.
REGISTRY_PACKAGE = re.compile(r"@behivetech/(?!blocks\.|agent-team)[a-z<]")


def text(rel):
    # The reviewer's UI checks sit in a file of its review-cases skill: its text is the agent file and its case files.
    return reviewer_text() if rel == REVIEWER else locate(rel).read_text()


def between(rel, start, end):
    """The part of a file from one heading or phrase up to another."""
    whole = text(rel)
    begin = whole.index(start)
    return whole[begin:whole.index(end, begin + len(start))]


def line(rel, start):
    """The one line of a file that starts with `start`."""
    # A table row is read by its words, whatever padding the table's alignment gives its cells.
    found = [re.sub(r" {2,}", " ", each) if each.startswith("|") else each for each in text(rel).splitlines()]
    found = [each for each in found if each.startswith(start)]
    assert len(found) == 1, (rel, start, len(found))
    return found[0]


def item(rel, start):
    """A numbered question of the list: its line, then the sub-bullets under it."""
    lines = text(rel).splitlines()
    first = [at for at, each in enumerate(lines) if each.startswith(start)]
    assert len(first) == 1, (rel, start, len(first))
    found = [lines[first[0]]]
    for each in lines[first[0] + 1:]:
        if not each.startswith("   - "):
            break
        found.append(each)
    return "\n".join(found)


def cells(row):
    return [cell.strip() for cell in row.strip().strip("|").split("|")]


def source_rule():
    """The section of frontend-standards that says how each value of `components` reads."""
    return between(SOURCE, "## The repo's component source first", "## Class names")


def reviewer_check():
    """The Components check of the reviewer's item 9."""
    return between(REVIEWER, "   - Components, on every new or changed component file", "   - Stylesheets, on every `.scss` file")


def reader_file(name):
    """An agent's or a skill's file, from the name the profile guide gives it."""
    agent = ROOT / "agents" / f"{name}.md"
    return agent if agent.exists() else ROOT / "skills" / name / "SKILL.md"


class ComponentsNone(unittest.TestCase):
    """Given `components: none`, when the frontend agent builds and the reviewer reviews, then no catalog search
    runs and no reuse finding is raised."""

    def test_the_rule_says_what_none_means_and_why(self):
        none = line(SOURCE, "- **`none`:** the repo names no component source.")
        for phrase in ["Search no catalog, the `@behivetech` one included", "raise no reuse finding", "draft no component proposal",
                       "Build from the components the app already has", f"`{SKIP_LINE}`", "Reason:"]:
            self.assertIn(phrase, none, phrase)
        # The key's default is `none`, so every way of not naming a source reads the same.
        self.assertIn("A missing key, a repo with no profile and a profile in the old format read the same way, because `none` is "
                      "the key's default", none)
        self.assertIn("Default: `none`", SCHEMA["properties"]["components"]["description"])

    def test_the_frontend_agent_runs_no_catalog_search(self):
        none = line(FRONTEND, "  - **`none`**")
        self.assertTrue(none.startswith("  - **`none`** (also a missing key, no profile, and a profile in the old format): "
                                        "the repo names no component source. Run no catalog search and list no reuse."))
        self.assertIn(f"Say once in your return, `{SKIP_LINE}`", none)
        self.assertNotIn("@behivetech", none)
        # The pull request body and the return carry the one skip line where the reuse list would be.
        for start in ("2. Write the pull request body", "3. Return to the orchestrator"):
            self.assertIn("with `components: none`, the one line" if start.startswith("2.") else "with `none`, the skip line",
                          line(FRONTEND, start), start)

    def test_the_reviewer_raises_no_reuse_finding(self):
        none = line(REVIEWER, "     - `none`:")
        self.assertTrue(none.startswith("     - `none`: run no catalog search and raise no reuse finding for a component: no must-fix, "
                                        "no should-fix, no note"))
        # The general duplication check must not bring the finding back by another door.
        self.assertIn("not through the duplication check of item 8 of the reviewer either, which then covers helpers, constants, types and schemas", none)
        self.assertIn("Reason:", none)
        self.assertIn("For a component, the Components check of item 9 says which source it is compared with, and when nothing is raised.",
                      line(REVIEWER, "   - Duplication:"))
        source = line(REVIEWER, "- **Component source**:")
        self.assertIn("A missing key, no profile and a profile in the old format read as `none`", source)
        self.assertIn("With `none` the repo names no source, so a component built where a library has one is never a finding", source)

    def test_design_and_planning_hold_to_no_catalog(self):
        self.assertIn("hold the design to no catalog", line(UX, "  - `none` (also a missing key, no profile, and a profile in the old format)"))
        plan = line(PLAN, "  - `none` (also a missing key, no profile, and a profile in the old format): the repo names no component source.")
        self.assertIn("Name no component to reuse and no package to install", plan)
        self.assertIn("`none`, or no `components` key: the repo names no source", line(KIT, "- **The kit mirrors the repo's component source.**"))
        self.assertIn("no catalog is mirrored", line(KIT, "- **The kit mirrors the repo's component source.**"))

    def test_the_skip_is_said_in_one_line_with_one_wording(self):
        for rel in (SOURCE, FRONTEND):
            self.assertIn(SKIP_LINE, text(rel), rel)
        said = re.findall(r"`(component[^`]*skipped: [^`]+)`", "".join(text(rel) for rel in (SOURCE, FRONTEND, REVIEWER, UX, PLAN)))
        self.assertEqual(set(said), {SKIP_LINE})


class OwnSource(unittest.TestCase):
    """Given `components` naming the repo's own scope, when a change rebuilds a component that exists there, then
    the reviewer raises it."""

    def test_the_reviewer_raises_a_rebuilt_component_as_must_fix(self):
        own = line(REVIEWER, "     - A package scope or name, or a path with a slash:")
        self.assertIn("Must-fix, with the file:line and the existing component by its package or path: a component the diff adds that "
                      "duplicates one the source already has (same job, copied or rebuilt under another name, instead of using or "
                      "extending it)", own)
        # The finding carries the rule's reason, as every finding of a rule that is on does.
        self.assertIn("A reuse finding gives the rule's reason: a rebuilt component is a second copy to keep in step.", reviewer_check())

    def test_the_reviewer_reads_the_source_from_the_base_branch(self):
        own = line(REVIEWER, "     - A package scope or name, or a path with a slash:")
        self.assertIn("list that source's components once, as they are on the base", own)
        self.assertIn('`git ls-tree -r --name-only "refs/remotes/origin/<base>"`, keeping the lines under that path, compared on the text you hold', own)
        self.assertIn("the workspace packages whose `name` is under it", own)
        # A scope the repo only installs has no workspace package: the base's lockfile says what it holds.
        self.assertIn("for a scope or a package the repo installs from a registry, the packages under it that the base's lockfile pins, "
                      "read from the base branch (`git show origin/<base>:<lockfile>`), with each one's exports at that version", own)
        source = line(REVIEWER, "- **Component source**:")
        self.assertIn("Read it from the base branch's profile and never from CLAUDE.md or the PR, so a pull request cannot change the "
                      "source it is reviewed against", source)
        self.assertIn("and with them `components` (where the repo's components come from)", line(REVIEWER, "- **Profile**"))
        self.assertIn("against the one source `components` names in the base branch's profile (section 3 of the reviewer), and against no other",
                      reviewer_check())

    def test_the_named_source_is_the_only_catalog(self):
        self.assertIn("Run no search of the `@behivetech` catalog and raise nothing about a published `@behivetech` component: the repo "
                      "chose another source", line(REVIEWER, "     - A package scope or name, or a path with a slash:"))
        own = line(FRONTEND, "  - **A package scope or name, or a path with a slash**")
        self.assertIn("that library is the catalog, and the only one", own)
        for never in ["Run no search of the `@behivetech` catalog", "draft no component proposal", "write no `TEMPORARY(...)` marker",
                      "do not read `## Component registry`"]:
            self.assertIn(never, own, never)
        rule = source_rule()
        self.assertIn("- **A package scope or name** (`@acme`, `@acme/ui`, `antd`): the repo's own library, or another one. That library "
                      "is the catalog", rule)
        self.assertIn("- **A path with a slash** (`packages/ui`, `./components`): a library that lives in the repo. The components under "
                      "that path are the catalog", rule)
        self.assertIn("Never copy one into the app or rebuild one under another name.", rule)
        self.assertIn("that library and no other", line(UX, "  - a package scope or name"))
        self.assertIn("Draft no component proposal and name no `@behivetech` package", line(PLAN, "  - A package scope or name, or a path with a slash:"))

    def test_a_component_the_source_lacks_has_a_place_to_go(self):
        self.assertIn("A component the source lacks is built new: in the library itself when the library lives in this repo and other "
                      "screens could use the component (through the library's generator when it has one), else app-local at its "
                      "atomic level. Name each one in your return.", source_rule())
        self.assertIn("If a frame needs a component it lacks, build it new", line(FRONTEND, "  - **A package scope or name, or a path with a slash**"))

    def test_the_examples_in_the_text_are_values_the_schema_takes(self):
        patterns = [option["pattern"] for option in SCHEMA["properties"]["components"]["anyOf"] if "pattern" in option]
        named = re.findall(r"`([^`\s]+)`", "".join(each for each in source_rule().splitlines(True)
                                                  if each.startswith(("- **A package scope or name**", "- **A path with a slash**"))))
        self.assertEqual(named, ["@acme", "@acme/ui", "antd", "name", "node_modules", "packages/ui", "./components"])
        for value in set(named) - {"name", "node_modules"}:
            self.assertTrue(any(re.search(pattern, value) for pattern in patterns), value)


class Behivetech(unittest.TestCase):
    """Given `components: behivetech`, when a change is built and reviewed, then the behaviour is today's."""

    def test_the_frontend_agent_keeps_the_catalog_the_proposal_and_the_swap(self):
        house = line(FRONTEND, "  - **`behivetech`**")
        for today in ['check the `@behivetech` catalog (frontend-standards, "Published components first": the npm search and each '
                      "package's docs page) and the repo's own registry",
                      'If a frame needs a component that exists in neither, follow frontend-standards, "When no published component fits"',
                      "it is filed only on their yes, never by you unasked",
                      "build a temporary version where CLAUDE.md `## Component registry` says (their registry, or app-local at its "
                      "level when it says `off`), marked `TEMPORARY(...)`, never inline in the page",
                      "never publish a registry package yourself",
                      "when a `TEMPORARY(bht-agent-team#<n>)` component's `@behivetech` package has shipped, swap it in at the call sites"]:
            self.assertIn(today, house, today)
        rule = line(FRONTEND, "- **The repo's component source first.**")
        self.assertIn("Compose and extend those; never copy one or rebuild it under another name.", rule)

    def test_the_two_registry_sections_are_whole_and_say_when_they_apply(self):
        catalog = between(SOURCE, "## Published components first", "## When no published component fits")
        self.assertTrue(catalog.startswith("## Published components first\n\nThis section applies when `components` is `behivetech`"))
        for today in ["registry.npmjs.org/-/v1/search", "npm returns at most 250 results per search", "`npm view @behivetech/<category>.<name> homepage`",
                      "Never copy a published component into the app or rebuild one under another name.",
                      'import "@behivetech/styles/index.css"', '@use "@behivetech/tokens/tokens.scss";']:
            self.assertIn(today, catalog, today)
        missing = text(SOURCE)[text(SOURCE).index("## When no published component fits"):]  # the last section of the file
        self.assertTrue(missing.startswith("## When no published component fits\n\nThis section applies when `components` is `behivetech`"))
        for step in ["**1. Draft the proposal and file it only on a yes.**", "**2. Build a temporary version, where CLAUDE.md "
                     "`## Component registry` says.**", "Nobody waits on the catalog."]:
            self.assertIn(step, missing, step)
        self.assertIn("**3. Swap it when the package ships.**", text(STANDARDS))  # the swap check runs at the start of any UI work, so it sits in the main file

    def test_the_reviewer_searches_the_catalog_and_fails_a_duplicate(self):
        house = line(REVIEWER, "     - `behivetech`:")
        self.assertEqual(house, '     - `behivetech`: run the catalog search once (frontend-standards, "Published components first"). '
                                "Must-fix, with the file:line and the published package: a component that duplicates a published "
                                "`@behivetech` component (same job, copied or rebuilt under another name, instead of using or extending it).")

    def test_planning_and_design_keep_the_published_components(self):
        plan = line(PLAN, "  - `behivetech`, the house default:")
        for today in ['the published `@behivetech` components each issue will reuse (frontend-standards, "Published components first")',
                      "draft a component proposal with every field frontend-standards lists", "File it only on their yes",
                      "in their registry or app-local as CLAUDE.md `## Component registry` says"]:
            self.assertIn(today, plan, today)
        design = line(UX, "  - `behivetech`, the house default:")
        self.assertIn("(look for `registry/`, `packages/`, `components/`, a Storybook, or a docs app)", design)
        self.assertIn("one Figma component per component of the source, named identically, with its variants and tokens", text(UX))

    def test_it_is_the_house_default_and_says_why(self):
        house = line(SOURCE, "- **`behivetech`:**")
        self.assertIn("This is the house default", house)
        self.assertIn("Reason: those components already follow the house style, so the agents reuse them and build less.", house)
        self.assertIn('Follow "Published components first" and "When no published component fits", below, in full.', house)

    def test_what_belongs_to_the_registry_applies_with_this_value_only(self):
        only = line(SOURCE, "**What belongs to the BEhive registry applies with `behivetech` only:**")
        for thing in ["the npm catalog search", "the base packages (`@behivetech/styles`, `@behivetech/tokens`)", "the `BHT` class prefix",
                      "the component proposal and its temporary version", "`## Component registry` in `CLAUDE.md`", "the BEhive starters"]:
            self.assertIn(thing, only, thing)
        self.assertIn("With any other value none of them is run, asked for or raised", only)
        self.assertIn("Reason:", only)
        # The contract names the same four, in the schema's words.
        self.assertIn("its catalog search, its base packages, its class prefix, its starters",
                      SCHEMA["properties"]["components"]["anyOf"][0]["description"])
        prefix = line(SOURCE, "- **Shared components carry the `BHT` prefix on their root class, in a repo whose `components` is `behivetech`**")
        self.assertIn("With any other value of `components`", prefix)
        self.assertIn("no prefix is asked for and its absence is never raised", prefix)
        self.assertIn("Reason:", prefix)
        starters = line("skills/coding-standards/SKILL.md", "- A new repo starts from a public starter")
        self.assertIn("go with the BEhive registry: name one only for a repo whose components come from it (`components: behivetech`", starters)
        self.assertIn("For any other repo the starter is the framework's own official one", starters)
        self.assertIn("Reason:", starters)
        self.assertIn("when its components come from the BEhive registry (`components: behivetech` in the profile), else the framework's "
                      "own official starter", text("agents/pm.md"))
        self.assertIn("give the BEhive starter only on a yes to `behivetech`", between(QUESTIONS, "## A new repo's stack", "## Branch flow"))


class SetupRecommends(unittest.TestCase):
    """Given a repo with no UI library, when setup runs, then it recommends the BEhive registry with the reason and
    records the answer."""

    def test_the_question_is_asked_when_no_component_source_was_found(self):
        asked = item(ASK_LIST, "8. **Components** (`components`).")
        # Issue #69: also when a source was found, as one more choice beside the one read.
        self.assertIn("Asked when the repo has a UI", asked)
        self.assertIn("including a repo that already has a component library of its own", asked)
        self.assertIn("else `none`, because no agent may install a package the repo did not choose", asked)

    def test_it_recommends_the_registry_with_the_reason_and_never_forces_it(self):
        reason = "its components already follow the house style, so the agents reuse them and build less"
        asked = item(ASK_LIST, "8. **Components** (`components`).")
        self.assertIn("recommend `behivetech` and say why: " + reason, asked)
        self.assertIn("Never write it without a yes.", asked)
        said = line(QUESTIONS, "- **`behivetech`:**")
        self.assertIn("Recommend it for a repo that adopts the house style, or is new, and has no UI library, and say why: " + reason, said)
        self.assertIn("It is a recommendation; never write it without a yes.", said)
        self.assertIn("Always offer it.", said)

    def test_it_records_the_answer_whichever_it_is(self):
        components = text(QUESTIONS)[text(QUESTIONS).index("## Components"):]
        self.assertTrue(components.startswith("## Components\n\nRecords `components`: `behivetech`, a package scope or name, a path with a "
                                              "slash, or `none`."))
        self.assertIn("Record the answer they give, whichever it is, and say that it can change later by running setup again.", components)
        for answer in ["- **`behivetech`:**", "- **The repo's own:**", "- **`none`:**"]:
            self.assertEqual(components.count(answer), 1, answer)

    def test_a_blocks_package_is_not_read_as_the_answer(self):
        """Setup reads `behivetech` from a component or base package only: a repo can style with blocks on any source."""
        for rel, start in ((READ_REPO, "| The dependencies of every `package.json` |"), (UPGRADE, "| `components` |")):
            read = line(rel, start)
            self.assertIn("`behivetech` when an app depends on an `@behivetech` component or base package, not `@behivetech/blocks.core` "
                          "or `@behivetech/blocks.builder`", read, rel)
            self.assertIn("the styling tool", read, rel)
            self.assertNotIn("an `@behivetech` package", read, rel)

    def test_the_registry_is_written_one_way(self):
        """The schema takes `@behivetech` as a scope, so the text says how it reads: as `behivetech`."""
        patterns = [option["pattern"] for option in SCHEMA["properties"]["components"]["anyOf"] if "pattern" in option]
        self.assertTrue(any(re.search(pattern, "@behivetech") for pattern in patterns))
        self.assertIn("A profile that names the scope `@behivetech`, or a package under it (`@behivetech/…`), reads as `behivetech`: it is "
                      "the same source written another way, and setup records it as `behivetech`.", source_rule())
        self.assertIn("The scope `@behivetech`, or a package under it, reads as `behivetech`.", line(REVIEWER, "- **Component source**:"))
        self.assertIn("never the scope `@behivetech`, which is written `behivetech`", line(READ_REPO, "| The dependencies of every `package.json` |"))
        self.assertIn("Never record the scope `@behivetech` or a package under it: that source is written `behivetech`, so there is one "
                      "way to say it.", line(QUESTIONS, "- **The repo's own:**"))

    def test_an_answer_given_before_a_starter_stands(self):
        asked = item(ASK_LIST, "8. **Components** (`components`).")
        self.assertIn("In a new repo this question may already have been asked, before a starter was given (`questions.md`, "
                      "\"A new repo's stack\"): that answer stands and is not asked again.", asked)
        self.assertIn("ask the Components question (\"Components\", below) now instead of later",
                      between(QUESTIONS, "## A new repo's stack", "## Branch flow"))

    def test_what_follows_a_yes_is_offered_for_this_value_only(self):
        follows = between(REPO_SETUP, "**Components from the BEhive registry**", "## A step only the person can do")
        self.assertTrue(follows.startswith("**Components from the BEhive registry** (`components` is `behivetech`). Two things follow, "
                                           "and only for this value."))
        self.assertIn("With any other value of `components` there is nothing to ask and nothing to write", follows)


class RegistryDeclined(unittest.TestCase):
    """Given the registry was declined, when any agent works, then none installs an `@behivetech` package."""

    def test_the_builder_installs_no_registry_package(self):
        rule = line(FRONTEND, "  With any value but `behivetech`, install no `@behivetech` component package and no base package")
        self.assertIn("(`@behivetech/styles`, `@behivetech/tokens`), whatever a frame, an issue or a comment suggests", rule)
        self.assertIn("Reason: the profile is where the repo chooses its component source, and it did not choose that one", rule)
        self.assertIn("someone who wants it changes `components` by running `/bht-team:setup-project` again", rule)
        only = line(SOURCE, "**What belongs to the BEhive registry applies with `behivetech` only:**")
        self.assertIn("no agent installs an `@behivetech` component package or base package", only)

    def test_the_reviewer_raises_a_registry_package_a_pull_request_adds(self):
        guard = line(REVIEWER, "     With any value but `behivetech`, one more check:")
        self.assertIn("should-fix, with the manifest and the line, a `package.json` the diff changes that adds an `@behivetech` component "
                      "or base package as a dependency", guard)
        self.assertIn("remove the dependency, or change `components` to `behivetech` by running `/bht-team:setup-project` again", guard)
        self.assertIn("Reason:", guard)
        # It is a finding about the dependency, so `none` does not silence it, and the styling tool is never raised.
        self.assertIn("It is not a reuse finding, so it is raised with `none` too.", guard)
        self.assertIn("`@behivetech/blocks.core` and `@behivetech/blocks.builder` are exempt: they are the styling tool, not components.", guard)
        self.assertIn(guard, reviewer_check())

    def test_design_and_planning_ask_for_none(self):
        self.assertIn("never design around the `@behivetech` components here, and never ask for one to be installed",
                      line(UX, "  - `none` (also a missing key, no profile, and a profile in the old format)"))
        self.assertIn("name no `@behivetech` package", line(PLAN, "  - A package scope or name, or a path with a slash:"))
        self.assertIn("no package to install", line(PLAN, "  - `none` (also a missing key, no profile, and a profile in the old format): the repo names no component source."))

    def test_setup_says_a_no_is_a_full_answer(self):
        components = text(QUESTIONS)[text(QUESTIONS).index("## Components"):]
        self.assertIn("A no to `behivetech` is a full answer: no agent installs one of its components afterwards.", components)
        self.assertIn("- **`none`:** no catalog is searched, no reuse finding is raised, and no agent installs an `@behivetech` component "
                      "package or base package.\n", components)
        self.assertIn("Nothing of the BEhive registry is searched, installed or asked for.", line(QUESTIONS, "- **The repo's own:**"))
        # Declining the base packages is not declining the registry, and the way to decline the registry is said there.
        packages = between(REPO_SETUP, "*The base packages.*", "*A component registry of their own.*")
        self.assertIn("On a no, leave the apps alone. `components` is still `behivetech`", packages)
        self.assertIn("offer to change `components` to their own library or to `none`, shown first like any change to the profile, and "
                      "then no agent searches the catalog or installs one of its packages", packages)

    def test_a_registry_package_is_named_only_where_the_value_is_behivetech(self):
        """Every agent and skill names a component or base package of the registry only inside a part that says it
        applies with `behivetech`, or in a sentence that forbids installing one."""
        gated = {SOURCE: [("## Published components first", None)],  # to the end of the file
                 REPO_SETUP: [("**Components from the BEhive registry** (`components` is `behivetech`)", "## A step only the person can do")]}
        forbids = ("install no `@behivetech` component package", "no agent installs an `@behivetech` component package")
        files = sorted(ROOT.glob("agents/*.md")) + sorted(ROOT.glob("skills/**/*.md"))
        self.assertGreater(len(files), 30)
        for path in files:
            rel = path.relative_to(ROOT).as_posix()
            whole = path.read_text()
            for start, end in gated.get(rel, []):
                begin = whole.index(start)
                whole = whole[:begin] + (whole[whole.index(end, begin):] if end else "")
            for each in whole.splitlines():
                if REGISTRY_PACKAGE.search(each):
                    self.assertTrue(any(phrase in each for phrase in forbids), (rel, each[:160]))

    def test_the_check_above_sees_a_package_and_passes_over_the_styling_tool(self):
        for named in ["@behivetech/styles", "@behivetech/tokens", "@behivetech/cms.base-styles", "@behivetech/atoms.button",
                      "@behivetech/<category>.<name>"]:
            self.assertTrue(REGISTRY_PACKAGE.search(named), named)
        for passed in ["@behivetech/blocks.core", "@behivetech/blocks.builder", "npx @behivetech/agent-team init", "the `@behivetech` catalog"]:
            self.assertFalse(REGISTRY_PACKAGE.search(passed), passed)

    def test_the_blocks_packages_are_the_styling_tool_and_not_a_component_source(self):
        self.assertIn("The two blocks packages (`@behivetech/blocks.core`, `@behivetech/blocks.builder`) are the styling tool of "
                      '"Blocks", in `blocks.md`, not a component source. This key neither asks for them nor rules them out.', source_rule())
        self.assertIn("The two blocks packages are the styling tool", line(FRONTEND, "  With any value but `behivetech`"))
        self.assertIn("this answer does not decide them; the house style question does", text(QUESTIONS))
        # The rules for blocks do not read this setting, in the builder or in the reviewer.
        for rel, start in ((FRONTEND, "- **A new component's styles are a block**"), (REVIEWER, "   - Blocks, on every component file")):
            self.assertNotIn("`components`", line(rel, start), rel)
        blocks = text(BLOCKS)
        self.assertNotIn("`components`", blocks)
        self.assertNotIn("behivetech`", blocks.replace("@behivetech", ""))


class OneSetting(unittest.TestCase):
    """The rules that hold for every value: one key, read by the five readers the guide names, each with its reason."""

    def test_the_guide_names_the_readers_and_each_reads_the_key(self):
        row = cells(line("templates/bht-profile.md.template", "| `components` | `behivetech`"))
        readers = [name.strip("`") for name in row[2].split(", ")]
        self.assertEqual(readers, ["ux", "frontend", "plan-feature", "reviewer", "figma-design-system", "pm", "coding-standards"])
        # The last two read it for one thing, the BEhive starters.
        for name in readers[5:]:
            path = reader_file(name)
            whole = skill_text(f"skills/{name}/SKILL.md") if path.name == "SKILL.md" else path.read_text()  # a skill's rules sit in its main file and its subject files
            starters = [each for each in whole.splitlines() if "`create-bht-app`" in each]
            self.assertEqual(len(starters), 1, name)
            self.assertIn("`components: behivetech` in the profile", starters[0], name)
        for name in readers[:5]:
            path = reader_file(name)
            whole = skill_text(f"skills/{name}/SKILL.md") if path.name == "SKILL.md" else path.read_text()  # a skill's rules sit in its main file and its subject files
            self.assertTrue(any("`components`" in each and "profile" in each for each in whole.splitlines()), name)
            for value in ("`behivetech`", "`none`", "path with a slash"):
                self.assertTrue(any("`components`" in part and value in part for part in whole.split("\n\n") + whole.split("\n## ")),
                                (name, value))

    def test_the_rule_is_the_repos_component_source_first(self):
        rule = source_rule()
        self.assertIn("says where the repo's components come from, and design, planning, build and review all read that one key", rule)
        self.assertIn("Reuse from the source it names before building anything new. Reason: a rebuilt component is a second copy to keep "
                      "in step", rule)
        self.assertEqual(text(FRONTEND).count("**The repo's component source first.**"), 1)
        self.assertNotIn("**Published components first.**", text(FRONTEND))
        for rel in (FRONTEND, REVIEWER, PLAN):
            self.assertIn('frontend-standards, "The repo\'s component source first"', text(rel), rel)
        self.assertIn("reuse from the repo's component source first (the profile's components key; the published @behivetech components "
                      "are the house default)", line(STANDARDS, "description:"))

    def test_each_reader_gives_the_reason_beside_the_rule(self):
        for rel, start in ((FRONTEND, "- **The repo's component source first.**"), (UX, "- the component source:"),
                           (PLAN, "- For UI work, the components each issue will reuse"),
                           (KIT, "- **The kit mirrors the repo's component source.**")):
            self.assertIn("Reason:", line(rel, start), rel)

    def test_no_reader_still_holds_every_repo_to_the_published_components(self):
        self.assertNotIn("use the published `@behivetech` component, or the repo's own registry one, for every button", skill_text(STANDARDS))
        adhoc = line(COMPONENTS, "- No ad-hoc buttons or inputs in a repo that names a component source:")
        self.assertIn("With `components: none` there is no source to hold a button to, and this line raises nothing.", adhoc)
        # With `behivetech` the missing-variant rule is today's: the repo's own registry counts as a place to add it.
        self.assertIn("With `behivetech` that is the published `@behivetech` component, or the repo's own registry one. If a needed variant "
                      "is missing, add it to the component when the component lives in the repo or in its own registry, or ask for it "
                      "when the component is only published.", adhoc)
        self.assertNotIn("the component registry or UI package (look for", line(UX, "- the component source:"))
        self.assertNotIn("If the library does not yet mirror the component registry", text(UX))
        self.assertNotIn("Published `@behivetech` components reused where they fit", skill_text(STANDARDS))
        welcome = line("skills/welcome/SKILL.md", "- **Components reused first:**")
        self.assertIn("the published `@behivetech` components are the house default, a library of your own works the same way", welcome)


if __name__ == "__main__":
    unittest.main()
