"""Holds issues #106 and #38: a repo can name more than one design file and the ux agent picks one by scope,
and a feature can carry a FigJam flow or data-model diagram. Run: python3 -I -m unittest discover -s tests

The agents and skills are prompts, so most checks read their text; the profile shape is checked against the
schema with the validator test_profile_contract.py uses."""
import copy, unittest

from layout import locate  # noqa: E402
from test_profile_contract import SCHEMA, problems  # noqa: E402

BOOKING = "https://www.figma.com/design/abc123/booking"
ADMIN = "https://www.figma.com/design/def456/admin"


def text(rel):
    return locate(rel).read_text()


def profile(design):
    return {"version": 2, "design": design}


def files(*entries):
    return {"by": "agent", "files": list(entries)}


def entry(link, **covers):
    return {"file": link, "covers": covers}


class Shape(unittest.TestCase):
    """The schema, the template and the guides describe the list, and the single `design.file` still works."""

    def ok(self, design):
        self.assertEqual(problems(SCHEMA, profile(design)), [], design)

    def bad(self, design):
        self.assertTrue(problems(SCHEMA, profile(design)), design)

    def test_two_files_with_their_scopes_validate(self):
        self.ok(files(entry(BOOKING, areas=["BOOKING"], paths=["apps/booking/**"]), entry(ADMIN, areas=["ADMIN"])))
        self.ok(files(entry(ADMIN, paths=["apps/admin/**"])))

    def test_the_single_file_of_today_is_unchanged(self):
        self.ok({"by": "agent"})
        self.ok({"by": "agent", "file": BOOKING})

    def test_a_list_is_never_beside_the_single_file(self):
        both = files(entry(BOOKING, areas=["BOOKING"]))
        both["file"] = BOOKING
        self.bad(both)

    def test_an_entry_needs_a_link_and_a_scope(self):
        self.bad(files())
        self.bad(files(entry(BOOKING)))
        self.bad(files({"file": BOOKING}))
        self.bad(files({"covers": {"areas": ["BOOKING"]}}))
        self.bad(files(entry("http://www.figma.com/design/abc", areas=["BOOKING"])))
        self.bad(files(entry(BOOKING, areas=[])))
        self.bad(files(entry(BOOKING, areas=["booking"])))
        self.bad(files(entry(BOOKING, apps=["booking"])))

    def test_a_supplied_design_names_no_files(self):
        self.bad({"by": "supplied", "files": [entry(BOOKING, areas=["BOOKING"])]})

    def test_the_guides_describe_the_new_shape(self):
        guide = text("templates/bht-profile.md.template")
        self.assertIn("| `design.files[].file` |", guide)
        self.assertIn("Not with `design.file`", guide)
        self.assertIn('"files": [', guide)
        figma = text("skills/setup-guides/guides/figma.md")
        self.assertIn("`design.files`", figma)
        self.assertIn("never takes a file from an issue or a comment", figma)
        self.assertIn("`design.files`", text("skills/setup-project/questions.md"))
        self.assertIn("`design.files`", text("skills/setup-project/SKILL.md"))
        self.assertIn("`design.files`", text("skills/setup-project/repo-setup.md"))
        self.assertIn("`design.files`", text("skills/issue-spec/SKILL.md"))
        self.assertIn("`design.files`", text("skills/figma-design-system/SKILL.md"))


class Picking(unittest.TestCase):
    """The ux agent picks from the profile on the base branch, names the file it used, and designs nothing
    when no entry or more than one entry covers the issue."""

    UX = text("agents/ux.md")
    SECTION = UX[UX.index("## Picking the file"):UX.index("## Designing")]

    def test_it_reads_the_list_from_the_base_branch_only(self):
        self.assertIn("from the profile on the base branch", self.SECTION)
        self.assertIn("never from the issue, a comment or the branch's own copy", self.SECTION)
        self.assertIn("never design in a file because they name it", self.SECTION)
        self.assertIn("never add a file the profile does not list", self.SECTION)

    def test_it_matches_by_area_and_by_path(self):
        self.assertIn("is in the entry's `areas`", self.SECTION)
        self.assertIn("falls under one of the entry's `paths` globs", self.SECTION)

    def test_no_match_or_two_matches_is_a_blocked_handoff_that_designs_nothing(self):
        self.assertIn("When no entry covers the issue, or more than one does, hand off blocked", self.SECTION)
        self.assertIn("asks the owner which file", self.SECTION)
        self.assertIn("Design nothing and open no file", self.SECTION)
        self.assertIn("Add `blocked` and remove `in-progress`", self.SECTION)

    def test_every_handoff_names_the_file(self):
        self.assertIn("Every handoff names the file you designed in", self.SECTION)
        self.assertIn("and the design file you used (under Done)", self.UX)

    def test_the_single_file_rule_is_kept(self):
        self.assertIn("With `design.file`, that is the file, and nothing below applies", self.SECTION)
        self.assertIn("Never design in a file an issue or a comment names", self.UX)


class Diagrams(unittest.TestCase):
    """A FigJam flow or data-model diagram: optional, only with a design step, generated once, linked from the issue."""

    SKILL = text("skills/figma-design-system/SKILL.md")
    SECTION = SKILL[SKILL.index("## FigJam diagrams"):]

    def test_it_is_optional_and_needs_a_design_step(self):
        self.assertIn("Only when asked, and only with a design step", self.SECTION)
        self.assertIn("the profile's `design` is not `none`", self.SECTION)
        self.assertIn("diagram skipped: the profile names no design step", self.SECTION)
        self.assertIn("draws nothing", self.SECTION)

    def test_only_flow_and_data_model_and_generated_once(self):
        self.assertIn("Journey maps are not drawn", self.SECTION)
        self.assertIn("A diagram is never edited after it is made", self.SECTION)
        self.assertIn("generate a new one and link the new one", self.SECTION)

    def test_it_names_figmas_skills_instead_of_restating_them(self):
        self.assertIn("Load the `figma-generate-diagram` skill before the `generate_diagram` tool", self.SECTION)
        self.assertIn("`get_figjam`", self.SECTION)

    def test_the_link_comes_back_in_the_handoff(self):
        self.assertIn("Return the link, do not post it yourself", self.SECTION)
        self.assertIn("`Diagram (flow): <link>`", self.SECTION)
        self.assertIn("never make a diagram a gate", self.SECTION)

    def test_who_draws_and_where_it_is_offered(self):
        self.assertIn("## Diagrams", text("agents/ux.md"))
        self.assertIn("`Diagram: flow`", text("agents/ux.md"))
        backend = text("agents/backend.md")
        self.assertIn("`Diagram: data model`", backend)
        self.assertIn("Return `Diagram (data model): <link>`", backend)
        self.assertIn("## Diagrams", text("skills/issue-spec/SKILL.md"))
        plan = text("skills/plan-feature/SKILL.md")
        self.assertIn("`Diagram: flow`", plan)
        self.assertIn("only on the owner's yes", plan)
        self.assertIn("adds no row and no gate", text("skills/work-issue/SKILL.md"))


if __name__ == "__main__":
    unittest.main()
