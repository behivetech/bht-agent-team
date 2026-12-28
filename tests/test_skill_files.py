"""Holds story ATEAM-93: a long skill is a short main file with its details in subject files beside it. A skill
loads whole, so an agent that needs one rule must not pay for thousands of words, and a pointer must never lead
nowhere. These tests hold the shape every converted skill follows, and the pointers of every skill.
Run: python3 -I -m unittest discover -s tests"""
import re, unittest

from layout import CORE, ROOT

# The skills turned into a short main file and subject files. Each builder of the next skill adds its name here.
CONVERTED = ("frontend-standards", "figma-design-system", "work-issue", "setup-project", "issue-spec", "ci-cd-standards", "seams", "review-lessons", "coding-standards", "security-standards", "qa-release", "npm-publishing", "planning-breakdown")
# The most words a converted main file holds: the story's target is about 2,000.
MAIN_LIMIT = 2200
# A main file that cannot reach it without losing a rule that every run needs, with the most words it holds and why.
# work-issue: the status table (about 1,200 words), the gates, the audit after a builder and the verdict rule are every-run rules.
# seams: its twelve numbered rules (about 2,400 words) are cited by number across the plugin and hold on every run of every agent that loads it, with the keys that choose the implementation, the closed branches and the fallbacks when access is missing.
# issue-spec: the issue format, the status table, "Rule groups" with what holds in every repo, the optional steps, the pull request base, the status rules and the handoff comment are read on every run by every agent.
# coding-standards: the shape rules, the limits table, the one-source-of-truth rules, naming, lint, tests, existing code and workarounds (about 3,100 words) are held by the reviewer on every diff and by every builder on every run; only the generator rules, needed when something new is made, moved out.
# security-standards: the scanner rules, the threat model, the OWASP and CWE tables, the CERT and Rust checks and the supply-chain checks (about 2,600 words) are firm checks that a review or a build runs on any diff; only the post-quantum section, for one kind of change, moved out.
# review-lessons: the checks on who controls the input, normalising, failing closed, cleanup on every exit, the same guard on every path, state machines, limits, the hardening default, rules read from the base branch and the description (about 2,350 words) are security and correctness checks the reviewers walk on every diff, and agents that preload the skill read only this file; only the checks for one kind of change moved out.
# qa-release: the profile check, the unverified-report stop, the claim, the post-then-verify list, the handoff and the blocked step (about 2,330 words) are one run of the release gate and hold on every run; only the QA-off explanation, the smoke sizing and the rerun note moved out.
MAIN_LIMITS = {"work-issue": 5100, "issue-spec": 4100, "seams": 4200, "coding-standards": 3200, "security-standards": 2800, "review-lessons": 2400, "qa-release": 2400}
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
            main = (skill / "SKILL.md").read_text()
            for each in sorted(pointed(skill)):  # in order, so a failure names the same file on every run
                if "/" in each and (ROOT / each).is_file():  # a file of the repo's docs, named by its path
                    continue
                if re.search(rf"`{re.escape(each)}` in the [\w-]+ skill|the [\w-]+ skill's `{re.escape(each)}`", main):  # a file of another skill, said so: the check above holds that it exists
                    continue
                # "(`tracker.md`, What the tracker stores)": a file of another skill, named with a section that file has
                after = [main[found.end():] for found in re.finditer(rf"`{re.escape(each)}`, (?=[A-Z])", main)]
                homes = "\n".join(path.read_text() for path in (CORE / "skills").rglob(each) if skill not in path.parents)
                headings = re.findall(r"^#{2,3} (.+)$", homes, re.M)
                if after and all(any(rest.startswith(heading) for heading in headings) for rest in after):
                    continue
                # "work-issue's `child-prs.md`", "(work-issue, `supplied-design.md`)", "setup-guides `vercel.md`": the skill is named, and it holds the file
                named = re.findall(rf"([a-z][a-z-]+)(?:'s|,)? `{re.escape(each)}`", main)
                owners = [owner for owner in named if (CORE / "skills" / owner).is_dir()]
                if owners and all(any((CORE / "skills" / owner).rglob(each)) for owner in owners):
                    continue
                # "The setup guide `release-train.md`": a guide of the setup-guides skill, and it holds the file
                if re.search(rf"setup guide `{re.escape(each)}`", main) and (CORE / "skills" / "setup-guides" / "guides" / each).is_file():
                    continue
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
            self.assertLessEqual(words, MAIN_LIMITS.get(name, MAIN_LIMIT), f"{name}: SKILL.md holds {words} words")


if __name__ == "__main__":
    unittest.main()
