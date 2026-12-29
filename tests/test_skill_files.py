"""Holds the shape of a long skill: a short main file with its details in subject files beside it. A skill
loads whole, so an agent that needs one rule must not pay for thousands of words, and a pointer must never lead
nowhere. These tests hold the shape every converted skill follows (a short main file, a subject file that says
when to read it and a main-file line that says the same) and the pointers of every skill: each file a main file
names exists where the sentence says it is.
Run: python3 -I -m unittest discover -s tests"""
import re, unittest

from layout import CORE, ROOT

# The skills turned into a short main file and subject files. Each builder of the next skill adds its name here.
CONVERTED = ("frontend-standards", "figma-design-system", "work-issue", "setup-project", "issue-spec", "ci-cd-standards", "seams", "review-lessons", "security-standards", "qa-release", "npm-publishing", "planning-breakdown", "review-cases")
# The most words a converted main file holds: the story's target is about 2,000.
MAIN_LIMIT = 2200
# A main file that cannot reach it without losing a rule that every run needs, with the most words it holds and why.
# work-issue: the status table (about 1,200 words), the gates, the audit after a builder, the verdict rule, and what a report is, how a fix round is counted and where a second-opinion tool's words may go (about 290 words, which every step that reads a report needs, the in-review ones included) are every-run rules.
# figma-design-system: the two hard rules, the screens, the audit before handoff, the tool rules and what goes to Figma (never personal data, which holds in library use as in setup) are read on every design run.
# seams: its twelve numbered rules (about 2,400 words) are cited by number across the plugin and hold on every run of every agent that loads it, with the keys that choose the implementation, the closed branches, the fallbacks when access is missing and the two operation tables (about 390 words), which are read before any operation is called.
# issue-spec: the issue format, the status table, "Rule groups" with what holds in every repo, the optional steps, the pull request base, the status rules, the handoff comment, and how to read an issue, change a status and name the seams operation of each step (about 400 words) are read on every run by every agent.
# planning-breakdown: the types, their sizes and links, the board rules ("Projects", about 530 words, which every planning run that creates issues needs), the phases and the design step are read on every planning run; only the feature-branch rules moved out.
# security-standards: the scanner rules, the threat model, the OWASP and CWE tables, the CERT and Rust checks and the supply-chain checks (about 2,600 words) are firm checks that a review or a build runs on any diff; only the post-quantum section, for one kind of change, moved out.
# review-lessons: the checks on who controls the input, normalising, failing closed, cleanup on every exit, the same guard on every path, state machines, limits, the hardening default, the platform's own rules, what a source check can see, wrappers and rewrites, what the page loads, rules read from the base branch and the description (about 2,850 words) are security and correctness checks the reviewers walk on every diff, and agents that preload the skill read only this file; only the React Native checks, for one kind of change, moved out.
# qa-release: the profile check, the unverified-report stop, the claim, the post-then-verify list, the handoff and the blocked step (about 2,330 words) are one run of the release gate and hold on every run; only the QA-off explanation, the smoke sizing and the rerun note moved out.
# setup-project: the order of the steps, every point where setup asks or waits for a yes, and the profile-writing rules of section 6 (the shape, the schema check, no secret) hold on every run (about 2,290 words); only the tables, the questions, the Node pin, the repo setup and the upgrade moved out.
# frontend-standards: the accessibility rule that holds in every repo, the check for a temporary component that runs at the start of any UI work, and the tests rules read before any change that adds behavior (about 2,530 words) are rules every UI run needs, and the agents that preload the skill read only this file.
MAIN_LIMITS = {"frontend-standards": 2600, "figma-design-system": 2300, "work-issue": 5400, "issue-spec": 4400, "seams": 4700, "planning-breakdown": 2600, "security-standards": 2800, "review-lessons": 2900, "qa-release": 2400, "setup-project": 2400}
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


def skill_named(owner):
    """The folder of a skill by name, or None when the repo has no such skill."""
    path = CORE / "skills" / owner
    return path if (path / "SKILL.md").is_file() else None


def resolve(skill, each):
    """Where a pointer in the skill's main file leads, as a reason, or None when it leads nowhere. A pointer is a file
    in the skill's own folder, a path from the repo root, or a file of a skill that the sentence names and that holds
    it, in one of these forms: "`x.md` in the Y skill", "the Y skill's `x.md`", "Y's `x.md`", "(Y, `x.md`)",
    "Y `x.md`", "setup guide `x.md`" and "`x.md`, <a section heading that file has>". A bare file name that exists
    somewhere else in the repo is not enough: names repeat across skills. Every place the main file names the file is
    judged on its own, so one sentence that names a skill does not cover another that names none."""
    main = (skill / "SKILL.md").read_text()
    if (ROOT / each).is_file():
        return "a path from the repo root"
    if "/" in each and (CORE / "skills" / each).is_file():
        return "a path from the skills folder, which names the skill (setup-guides/guides/x.md)"
    own = (skill / each).is_file()
    homes = "\n".join(path.read_text() for path in (CORE / "skills").rglob(each) if skill not in path.parents)
    headings = re.findall(r"^#{2,3} (.+)$", homes, re.M)
    reasons = set()
    for found in re.finditer(rf"`{re.escape(each)}`", main):
        before, after = main[:found.start()], main[found.end():]
        # the sentence names a skill: "`x.md` in the Y skill", "the Y skill's `x.md`"
        owner = re.match(r" in the ([\w-]+) skill", after) or re.search(r"the ([\w-]+) skill's $", before)
        # "work-issue's `child-prs.md`", "(work-issue, `supplied-design.md`)", "setup-guides `vercel.md`": a word before the name that is a skill
        word = re.search(r"([a-z][a-z-]+)(?:'s|,)? $", before)
        if owner or (word and skill_named(word.group(1))):
            home = skill_named((owner or word).group(1))
            if not (home and any(home.rglob(each))):
                return None
            reasons.add("the skill named in the sentence")
        elif before.endswith("setup guide "):  # "The setup guide `release-train.md`": a guide of the setup-guides skill
            if not (CORE / "skills" / "setup-guides" / "guides" / each).is_file():
                return None
            reasons.add("a setup guide")
        elif own:
            reasons.add("the skill's own folder")
        # "(`tracker.md`, What the tracker stores)": a file of another skill, named with a section that file has
        elif after.startswith(", ") and any(after[2:].startswith(heading) for heading in headings):
            reasons.add("a section of another skill's file")
        else:
            return None
    return ", ".join(sorted(reasons)) or None


class EveryPointerLeadsSomewhere(unittest.TestCase):
    def test_every_file_of_a_skill_is_named_in_its_main_file(self):
        for skill in SKILLS:
            if skill.name in LEFT_OUT:
                continue
            main = (skill / "SKILL.md").read_text()
            for each in extras(skill):
                # in backticks, or as the target of a markdown link (setup-guides lists its guides as links): never as a part of another word
                named = f"`{each}`" in main or f"]({each})" in main
                self.assertTrue(named, f"{skill.name}: {each} is not named in backticks (or as a link) in SKILL.md")

    def test_every_file_a_main_file_points_to_exists(self):
        """Every pointer of every skill resolves as `resolve` says. A name that is a file of another skill does not
        count unless the sentence names that skill and it holds the file."""
        for skill in SKILLS:
            if skill.name in LEFT_OUT:
                continue
            for each in sorted(pointed(skill)):  # in order, so a failure names the same file on every run
                self.assertTrue(resolve(skill, each), f"{skill.name}: SKILL.md points to {each}, which is no file of the skill, of the repo root, or of a skill the sentence names")


class ConvertedSkillsAreShort(unittest.TestCase):
    def test_the_converted_skills_exist_and_have_subject_files(self):
        for name in CONVERTED:
            self.assertTrue((CORE / "skills" / name / "SKILL.md").is_file(), name)
            self.assertTrue(extras(CORE / "skills" / name), f"{name} has no subject file")

    def test_every_file_a_converted_main_file_points_to_is_in_its_folder(self):
        for name in CONVERTED:
            skill = CORE / "skills" / name
            for each in sorted(pointed(skill)):  # in order, so a failure names the same file on every run
                self.assertTrue(resolve(skill, each), f"{name}: SKILL.md points to {each}, which is not in the folder, a repo path or a file of a skill the sentence names")

    def test_every_subject_file_has_a_main_file_line_that_says_when_to_read_it(self):
        """The main file lists each subject file as a bullet that starts with its name in backticks and says when to
        read it ("Read it ...", "Read its part ...", or "Read only ..." for a file kept for one rare case), so an agent
        that loads only the main file knows when to open the file."""
        unfit = []
        for name in CONVERTED:
            skill = CORE / "skills" / name
            lines = (skill / "SKILL.md").read_text().splitlines()
            for each in extras(skill):
                bullets = [line for line in lines if line.startswith(f"- `{each}`")]
                if not any(re.search(r"Read (?:it|its|only) ", line) for line in bullets):
                    unfit.append(f"{name}/{each}: " + (bullets[0][:90] if bullets else "no bullet starts with the name in backticks"))
        self.assertEqual(unfit, [], "main-file lines that do not say when to read the file:\n" + "\n".join(unfit))

    def test_every_file_listed_under_subject_files_is_in_the_skills_own_folder(self):
        """A line of "## Subject files" that starts with a file name lists a file of this skill. A file of the same name in
        another skill does not stand in for it, so a deleted subject file is seen."""
        for skill in SKILLS:
            main = (skill / "SKILL.md").read_text()
            if "\n## Subject files\n" not in main:
                continue
            listed = main.split("\n## Subject files\n", 1)[1].split("\n## ", 1)[0]
            for each in re.findall(r"^- `([^`]+\.md)`", listed, re.M):
                self.assertTrue((skill / each).is_file(), f"{skill.name}: Subject files lists {each}, which is not in its folder")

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


class CodingStandardsStaysOneFile(unittest.TestCase):
    def test_coding_standards_has_no_subject_file(self):
        """The installer copies coding-standards whole, from SKILL.md alone, into a repo's own copy as .claude/bht/STANDARDS.md,
        and every session there loads it. A subject file beside it would never reach that copy, and the pointer to it would lead nowhere."""
        self.assertEqual([path.name for path in (CORE / "skills" / "coding-standards").iterdir()], ["SKILL.md"])


if __name__ == "__main__":
    unittest.main()
