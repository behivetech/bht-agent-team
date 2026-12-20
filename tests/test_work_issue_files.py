"""Holds issue #54: work-issue's rarely used parts live in files beside it, and each is still reached.
Run: python3 -I -m unittest discover -s tests

Three checks. Each side file is named in SKILL.md section 2 (and where its trigger also applies), with its
condition beside it, so deleting a pointer fails here. Every citation of a work-issue section in the plugin
resolves to a heading or bold lead-in of the right file: a citation that names no file must find the section
in SKILL.md itself, so a rule that moved to a side file cannot hide behind a stale citation. And the section
names cited inside work-issue's own files resolve too."""
import re, unittest

from layout import CORE, EXTRAS

WORK = CORE / "skills" / "work-issue"
SKILL = (WORK / "SKILL.md").read_text()


def part(start, end):
    """The text of SKILL.md from one heading to the next."""
    begin = SKILL.index(start)
    return SKILL[begin:SKILL.index(end, begin + len(start))]


SECTION_2 = part("## 2. Pick the step from the labels", "| Labels | Step | Agent |")


def names(text):
    """Every heading and bold lead-in of a file, lower-cased, without a closing dot or colon."""
    found = set()
    for line in text.splitlines():
        heading = re.match(r"#+\s+(.*)", line)
        if heading:
            found.add(heading.group(1).strip().lower().rstrip(".:"))
        for lead in re.findall(r"\*\*([^*]+?)\*\*", line):
            found.add(lead.strip().lower().rstrip(".:"))
    return found


NAMES = {each.name: names(each.read_text()) for each in WORK.glob("*.md")}


class EachSideFileIsReached(unittest.TestCase):
    def bullet(self, text, file):
        found = [line for line in text.splitlines() if f"`{file}`" in line]
        self.assertEqual(len(found), 1, (file, found))
        return found[0]

    def test_a_supplied_design_is_read_before_a_row_is_picked(self):
        line = self.bullet(SECTION_2, "supplied-design.md")
        self.assertIn("`design.by` is `supplied`", line)
        self.assertIn("before you pick a row", line)

    def test_a_child_pull_request_is_read_before_a_row_is_picked(self):
        line = self.bullet(SECTION_2, "child-prs.md")
        self.assertIn("base is not `branches.base`", line)
        self.assertIn("before you pick a row", line)
        self.assertIn("child-prs.md", part("### The review step", "**Match the review to the risk.**"))

    def test_the_e2e_rules_are_read_when_the_profile_has_an_e2e_object(self):
        line = self.bullet(SECTION_2, "e2e.md")
        self.assertIn("`e2e` object", line)
        self.assertIn("e2e.md", part("### When e2e runs", "When the agent returns"))

    def test_the_code_host_gap_is_read_before_any_reviewer_is_launched(self):
        line = self.bullet(SECTION_2, "code-host-gap.md")
        self.assertIn("only by a way the reviewer's, security-reviewer's and re-reviewer's tools do not hold", line)
        self.assertIn("before you launch any of them", line)

    def test_a_deferral_or_a_lessons_line_opens_the_follow_up_file_before_any_row(self):
        line = self.bullet(SECTION_2, "follow-up-issue.md")
        self.assertIn("defers anything", line)
        self.assertIn("Lessons lines", line)
        self.assertIn("read `follow-up-issue.md` first", line)
        self.assertIn("follow-up-issue.md", part("### The review step", "### The closing review"))
        header = (WORK / "follow-up-issue.md").read_text().splitlines()[2]
        self.assertIn("(section 2)", header)
        self.assertIn("defers anything or a report carries Lessons lines", header)

    def test_the_e2e_row_says_what_e2e_covers_and_when_a_verdict_stands(self):
        row = next(each for each in SKILL.splitlines() if each.startswith("| `in-review`, the profile has an `e2e` object,"))
        self.assertIn("the e2e harness", row)
        self.assertIn("stands for the current head", row)

    def test_every_side_file_is_named_in_skill_md(self):
        for each in sorted(WORK.glob("*.md")):
            if each.name != "SKILL.md":
                self.assertIn(f"`{each.name}`", SKILL, each.name)


# A citation outside work-issue: `work-issue`, then (within one clause) an optional `file.md`, then a quoted name.
CITE = re.compile(r"work-issue(?:'s)?`?,?\s*(?:`([\w.-]+\.md)`,?\s*)?[^\"\n.`]{0,40}\"([^\"\n]{4,70})\"")
FILE_CITE = re.compile(r"work-issue`?,\s*`([\w.-]+\.md)`")
# A section named inside work-issue's own files: ("The design step"), or SKILL.md ("The review step") in a header.
OWN_QUOTE = re.compile(r'\("([A-Z][^"\n]{3,60})"')
HEADER_CITE = re.compile(r"`skills/work-issue/SKILL\.md` \(([^)]*)\)")


class EveryCitationResolves(unittest.TestCase):
    def test_a_cited_work_issue_section_is_in_the_file_it_names(self):
        checked = 0
        for root in (CORE, EXTRAS):
            for path in root.rglob("*"):
                if not path.is_file() or path.suffix not in (".md", ".template") or WORK in path.parents:
                    continue
                body = path.read_text()
                for file, section in CITE.findall(body):
                    checked += 1
                    wanted = section.strip().lower().rstrip(".:")
                    target = file or "SKILL.md"  # no file named: the section must be in SKILL.md itself
                    self.assertIn(target, NAMES, (str(path), file))
                    self.assertIn(wanted, NAMES[target], (str(path), target, section))
                for file in FILE_CITE.findall(body):
                    checked += 1
                    self.assertIn(file, NAMES, (str(path), file))
        self.assertGreaterEqual(checked, 13)

    def test_the_lessons_lines_citations_name_the_file_that_holds_them(self):
        found = 0
        for root in (CORE, EXTRAS):
            for path in root.rglob("*.md"):
                if WORK in path.parents:
                    continue
                for file in re.findall(r"work-issue, `([\w.-]+\.md)`, Lessons lines", path.read_text()):
                    found += 1
                    self.assertEqual(file, "follow-up-issue.md", str(path))
        self.assertGreaterEqual(found, 3)

    def test_the_sections_work_issues_own_files_cite_exist(self):
        checked = 0
        for file, own in NAMES.items():
            body = (WORK / file).read_text()
            for section in OWN_QUOTE.findall(body):
                checked += 1
                self.assertIn(section.lower().rstrip(".:"), NAMES["SKILL.md"], (file, section))
            for group in HEADER_CITE.findall(body):
                for section in re.findall(r'"([^"]+)"', group):
                    checked += 1
                    self.assertIn(section.lower().rstrip(".:"), NAMES["SKILL.md"], (file, section))
        self.assertGreaterEqual(checked, 18)
