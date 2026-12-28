"""Issues #64, #65 and #66, and the first criterion of #69: what setup reads and offers for an Expo app, a repo that
plans without a board, and the component source. These hold the shipped text; the skills run no script.
Run: python3 -I -m unittest discover -s tests"""
import json, unittest

from layout import CORE, skill_text

TEXT = {name: (CORE / path).read_text() for name, path in {
    "questions": "skills/setup-project/questions.md",
    "repo": "skills/setup-project/repo-setup.md", "welcome": "skills/welcome/SKILL.md",
    "front": "skills/frontend-standards/SKILL.md", "blocks": "skills/frontend-standards/blocks.md", "reviewer": "agents/reviewer.md",
    "template": "templates/CLAUDE.md.template", "tools": "skills/setup-guides/guides/dev-tools.md",
    "schema": "templates/bht-profile.schema.json", "guide": "templates/bht-profile.md.template",
}.items()}
# The setup skill's main file and its subject files: the rules these tests read sit in several of them.
TEXT["setup"] = skill_text("skills/setup-project/SKILL.md")
STYLING = "built to CSS with BEM class names on the web and to native styles on React Native"


class NoBoard(unittest.TestCase):
    """#66: `Projects: none` is an answer, read like `Component registry: off`."""

    def test_setup_writes_the_choice_and_does_not_ask_again(self):
        self.assertIn("`- Projects: none`", TEXT["repo"])
        self.assertIn("do not ask again", TEXT["repo"])
        # The template holds no marker, so a fresh file with the placeholder never reads as the choice.
        self.assertNotIn("Projects: none", TEXT["template"])

    def test_every_skill_that_reads_the_board_reads_the_choice(self):
        for rel in ["skills/welcome/SKILL.md", "skills/plan-feature/SKILL.md", "skills/plan-epic/SKILL.md",
                    "skills/planning-breakdown/SKILL.md", "agents/pm.md"]:
            # planning-breakdown keeps the marker's one definition in its board.md, so it is read with its subject files.
            body = skill_text(rel) if "planning-breakdown" in rel else (CORE / rel).read_text()
            self.assertIn("exactly `- Projects: none`", body, rel)

    def test_welcome_names_no_guide_for_the_choice_and_keeps_the_old_line_for_the_placeholder(self):
        welcome = TEXT["welcome"]
        choice, placeholder = welcome.index("exactly `- Projects: none`"), welcome.index("still holds `<owner>/<number>`")
        self.assertLess(choice, placeholder)
        self.assertIn("point to no guide", welcome[choice:placeholder])
        self.assertIn("say that no board is named and that `setup-guides/guides/github.md`, part F, sets one up", welcome[placeholder:])


class ExpoCommands(unittest.TestCase):
    """#65: a dev command from `start`, a type-check from `tsc --noEmit`, and the Node the house style needs."""

    def test_the_two_commands_are_proposed_with_their_source_and_written_on_a_yes(self):
        setup = TEXT["setup"]
        self.assertIn("`dev` from `start` when there is no `dev` script", setup)
        self.assertIn("`tsconfig.json` and `typescript` in its dependencies", setup)
        self.assertIn("`pnpm exec tsc --noEmit`", setup)
        self.assertIn("`npm exec --no -- tsc --noEmit`", setup)  # npm answers yes for itself without a terminal
        self.assertNotIn("npm exec -- tsc", setup)
        self.assertIn("written only on the yes of section 6", setup)
        self.assertIn("Do not guess a command", setup)

    def test_the_version_check_names_the_blocks_builder_and_the_guide_says_the_major(self):
        self.assertIn("the blocks builder (`frontend-standards`, \"Blocks\") needs that Node", TEXT["setup"])
        self.assertIn("**Node 26**", TEXT["tools"])
        self.assertIn("block builder needs", TEXT["tools"])


class ReactNative(unittest.TestCase):
    """#64: the five gaps."""

    def test_the_styling_line_says_native_in_every_place_that_states_it(self):
        for name in ("schema", "guide", "setup"):
            self.assertIn(STYLING, TEXT[name], name)
        self.assertIn(STYLING, (CORE.parent.parent / "README.md").read_text())

    def test_the_skill_shows_the_native_twin_from_the_installed_package(self):
        front = TEXT["blocks"]
        for needed in ['from "@behivetech/blocks.core/native"', "status-chip.native.tsx", "{ style, styles }", 'from "./status-chip.block.native"', 'from "./status-chip.block.web"',
                       "the web `useBlock` refuses `style`"]:
            self.assertIn(needed, front, needed)

    def test_the_native_markup_rules_exist_and_the_reviewer_never_asks_for_html(self):
        front = TEXT["front"]
        for needed in ['accessibilityRole="button"', 'accessibilityRole="header"', "nobody asks for an `h1`"]:
            self.assertIn(needed, front, needed)
        self.assertIn("Never ask for an HTML element or an `h1` there", TEXT["reviewer"])
        self.assertIn("React Native is not the web", TEXT["reviewer"])

    def test_the_skill_says_how_a_stock_expo_app_meets_the_module_requirement(self):
        front = TEXT["blocks"]
        for needed in ["could not run the file", "its own `package.json` of `{ \"type\": \"module\" }`", "every CommonJS config file needs the `.cjs` name",
                       "renaming it is the owner's step", "run the app once after adding the folder"]:
            self.assertIn(needed, front, needed)

    def test_a_native_only_app_writes_a_plain_tsx_because_tsc_cannot_resolve_a_lone_native_tsx(self):
        self.assertIn("fails with TS2307 where only the `.native.tsx` does", TEXT["blocks"])
        self.assertIn("never a `.native.tsx` alone", (CORE / "agents/frontend.md").read_text())

    def test_the_title_rule_is_split_between_the_firm_outline_and_the_code_shape_convention(self):
        front = TEXT["front"]
        self.assertIn("The two rules that name `codeShape`", front)
        outline = next(l for l in front.splitlines() if l.startswith("- Headings form an outline."))
        self.assertIn('accessibilityRole="header"', outline)
        self.assertIn("The one title per screen is a house-style convention, raised only under item 9", TEXT["reviewer"])

    def test_no_copy_of_the_old_styling_wording_is_left(self):
        old = "one block with BEM class names"
        for rel in ("skills/issue-spec/SKILL.md", "README.md", "templates/bht-profile.md.template"):
            self.assertNotIn(old, (CORE / rel if not rel == "README.md" else CORE.parent.parent / rel).read_text(), rel)

    def test_setup_says_what_an_expo_app_needs_for_the_base_packages(self):
        self.assertIn("needs no base package", TEXT["repo"])


class ComponentsOffer(unittest.TestCase):
    """#69, first criterion: `behivetech` is offered on a first run, also beside a library of the repo's own."""

    def test_it_is_offered_with_its_reason_and_not_asked_again(self):
        for name in ("setup", "questions"):
            text = TEXT[name]
            self.assertIn("including a repo that already has a component library" if name == "setup" else "also when a component source was found", text)
        self.assertIn("A no to `behivetech` is a full answer", TEXT["questions"])
        self.assertIn("Never write it without a yes", TEXT["setup"])
        self.assertIn("never write it without a yes", TEXT["questions"])
        self.assertIn("not asked again", TEXT["questions"])


if __name__ == "__main__":
    unittest.main()
