"""Holds story ATEAM-93: a long skill is a short main file with its details in subject files beside it. A skill
loads whole, so an agent that needs one rule must not pay for thousands of words, and a pointer must never lead
nowhere. These tests hold the shape every converted skill follows, and the pointers of every skill.
Run: python3 -I -m unittest discover -s tests"""
import re, unittest

from layout import CORE, ROOT

# The skills turned into a short main file and subject files. Each builder of the next skill adds its name here.
CONVERTED = ("frontend-standards",)
# The most words a converted main file holds: the story's target is about 2,000.
MAIN_LIMIT = 2200
# The form of the line that opens every subject file, under its heading: it says when to read the file.
WHEN_TO_READ = "Read this when"
# Skills whose pointers these tests do not hold, each with why. None yet: the four that already had extra files
# (seams, setup-project, work-issue, setup-guides) pass as they are.
LEFT_OUT = ()

SKILLS = sorted(path for path in (CORE / "skills").iterdir() if (path / "SKILL.md").is_file())
# A pointer is a file name in backticks, such as `blocks.md` or `guides/figma.md`: lowercase, as the subject files are.
POINTER = re.compile(r"`((?:[a-z0-9-]+/)*[a-z0-9-]+\.md)`")


def pointed(skill):
    return set(POINTER.findall((skill / "SKILL.md").read_text()))


def extras(skill):
    """Every .md file in the skill's folder other than its main file, as a path from the folder."""
    return sorted(str(path.relative_to(skill)) for path in skill.rglob("*.md") if path.name != "SKILL.md")


class EveryPointerLeadsSomewhere(unittest.TestCase):
    def test_every_file_of_a_skill_is_named_in_its_main_file(self):
        for skill in SKILLS:
            if skill.name in LEFT_OUT:
                continue
            main = (skill / "SKILL.md").read_text()
            for each in extras(skill):
                self.assertIn(each, main, f"{skill.name}: {each} is not named in SKILL.md")

    def test_every_file_a_main_file_points_to_exists(self):
        """A skill also names files of another skill, a guide or the repo's docs, so a name that is not in the skill's own
        folder must still be a file of the repo, by its path or by its name. Converted skills are held to the strict form
        in the next class: every pointer is a file in the folder."""
        paths = [path.as_posix() for path in ROOT.rglob("*.md") if ".git" not in path.parts and "node_modules" not in path.parts]
        for skill in SKILLS:
            if skill.name in LEFT_OUT:
                continue
            for each in pointed(skill):
                found = any(path.endswith("/" + each) for path in paths)  # the skill's own file, or one of another skill or of docs/
                self.assertTrue(found, f"{skill.name}: SKILL.md points to {each}, which is no file of the repo")


class ConvertedSkillsAreShort(unittest.TestCase):
    def test_the_converted_skills_exist_and_have_subject_files(self):
        for name in CONVERTED:
            self.assertTrue((CORE / "skills" / name / "SKILL.md").is_file(), name)
            self.assertTrue(extras(CORE / "skills" / name), f"{name} has no subject file")

    def test_every_file_a_converted_main_file_points_to_is_in_its_folder(self):
        for name in CONVERTED:
            skill = CORE / "skills" / name
            for each in pointed(skill):
                self.assertTrue((skill / each).is_file(), f"{name}: SKILL.md points to {each}, which is not in the folder")

    def test_every_subject_file_starts_with_a_heading_and_says_when_to_read_it(self):
        for name in CONVERTED:
            skill = CORE / "skills" / name
            for each in extras(skill):
                lines = (skill / each).read_text().splitlines()
                self.assertTrue(lines[0].startswith("# "), f"{name}/{each} does not start with a heading")
                self.assertEqual(lines[1], "", f"{name}/{each}: a blank line follows the heading")
                self.assertTrue(lines[2].startswith(WHEN_TO_READ), f"{name}/{each}: the line under the heading starts with '{WHEN_TO_READ}'")

    def test_the_main_file_is_short(self):
        for name in CONVERTED:
            words = len((CORE / "skills" / name / "SKILL.md").read_text().split())
            self.assertLessEqual(words, MAIN_LIMIT, f"{name}: SKILL.md holds {words} words")


if __name__ == "__main__":
    unittest.main()
