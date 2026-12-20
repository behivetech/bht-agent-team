"""Holds issue #54: work-issue's rarely used parts live in files beside it, and each is still reached.
Run: python3 -I -m unittest discover -s tests

Two checks. Each side file is named in SKILL.md, in the section where its trigger belongs, with the condition
beside it, so deleting a pointer fails here. And every citation of a work-issue section anywhere in the plugin
resolves to a heading or a bold lead-in in the file it names."""
import re, unittest

from layout import CORE, EXTRAS

WORK = CORE / "skills" / "work-issue"
SKILL = (WORK / "SKILL.md").read_text()


def part(start, end):
    """The text of SKILL.md from one heading to the next."""
    begin = SKILL.index(start)
    return SKILL[begin:SKILL.index(end, begin + len(start))]


SECTION_2 = part("## 2. Pick the step from the labels", "| Labels | Step | Agent |")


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

    def test_a_deferral_or_a_lessons_line_opens_the_follow_up_file(self):
        review = part("### The review step", "### The closing review")
        line = self.bullet(review, "follow-up-issue.md")
        self.assertIn("defers anything", line)
        self.assertIn("Lessons lines", line)
        header = (WORK / "follow-up-issue.md").read_text().splitlines()[2]
        self.assertIn("defers anything or a report carries Lessons lines", header)

    def test_the_e2e_row_says_what_e2e_covers_and_when_a_verdict_stands(self):
        row = next(each for each in SKILL.splitlines() if each.startswith("| `in-review`, the profile has an `e2e` object,"))
        self.assertIn("the e2e harness", row)
        self.assertIn("stands for the current head", row)

    def test_every_side_file_is_named_in_skill_md(self):
        for each in sorted(WORK.glob("*.md")):
            if each.name != "SKILL.md":
                self.assertIn(f"`{each.name}`", SKILL, each.name)


# A citation: `work-issue`, then (within one clause) an optional `file.md`, then a quoted section name.
CITE = re.compile(r"work-issue(?:'s)?`?[,]?\s*(?:`([\w.-]+\.md)`,?\s*)?[^\"\n.`]{0,40}\"([^\"\n]{4,70})\"")
FILE_CITE = re.compile(r"work-issue,\s*`([\w.-]+\.md)`")


def names(text):
    """Every heading and bold lead-in of a file, lower-cased, without the closing dot."""
    found = set()
    for line in text.splitlines():
        heading = re.match(r"#+\s+(.*)", line)
        if heading:
            found.add(heading.group(1).strip().lower())
        for lead in re.findall(r"\*\*([^*]+?)\*\*", line):
            found.add(lead.strip().rstrip(".:").lower())
    return found


class EveryCitationResolves(unittest.TestCase):
    def test_a_cited_work_issue_section_exists_in_the_file_it_names(self):
        everywhere = {each.name: names(each.read_text()) for each in WORK.glob("*.md")}
        every_name = set().union(*everywhere.values())
        checked = 0
        for root in (CORE, EXTRAS):
            for path in root.rglob("*"):
                if not path.is_file() or path.suffix not in (".md", ".template") or WORK in path.parents:
                    continue
                body = path.read_text()
                for file, section in CITE.findall(body):
                    checked += 1
                    wanted = section.strip().lower().rstrip(".:")
                    pool = everywhere[file] if file else every_name
                    self.assertIn(wanted, {name.rstrip(".:") for name in pool}, (str(path), file, section))
                for file in FILE_CITE.findall(body):
                    self.assertIn(file, everywhere, (str(path), file))
        self.assertGreaterEqual(checked, 4)
