"""Holds the tracker-neutral flow: the text of the skills and agents names an issue by its reference and gets
the closing line, the branch key and the done status from the seams skill (rule 12), so a repo whose tracker is
an adapter works end to end, and GitHub's own forms stay as they were.
Run: python3 -I -m unittest discover -s tests"""
import re, unittest

from layout import CORE

SEAMS = (CORE / "skills" / "seams" / "SKILL.md").read_text()
ADAPTERS = (CORE / "skills" / "seams" / "adapters.md").read_text()
TEMPLATE = (CORE / "templates" / "adapter-tracker.md.template").read_text()


def text(*parts):
    return (CORE.joinpath(*parts)).read_text()


class TrackerNeutral(unittest.TestCase):
    def test_rule_12_defines_the_four_forms_once(self):
        rule = SEAMS[SEAMS.index("\n12. **"):SEAMS.index("\n## Tracker operations")]
        for needed in ("**In text**", "**Branch key.**", "**Closing line.**", "**Mention line.**", "**After the merge.**",
                       "`Closes #<n>`", "`Delivers <issue>`", "`Refs <issue>`", "`feat/gal-12-<slug>`", "`*/<key>-*`", "`none, done status <name>`"):
            self.assertIn(needed, rule)

    def test_the_closing_line_field_is_read_with_its_placeholder_in_both_places(self):
        line = re.search(r"- Closing line: .*", TEMPLATE).group(0)
        self.assertIn("{ref}", line)
        self.assertIn(line, ADAPTERS)

    def test_no_flow_text_writes_only_the_github_closing_text(self):
        for path in [("agents", "backend.md"), ("agents", "frontend.md"), ("agents", "reviewer.md"), ("agents", "qa.md"),
                     ("skills", "work-issue", "SKILL.md"), ("skills", "issue-spec", "SKILL.md"), ("skills", "qa-release", "SKILL.md"),
                     ("skills", "planning-breakdown", "SKILL.md")]:
            body = text(*path)
            for old in ("Closes #<issue>", "Closes #<n>", "Refs #<issue>", "Refs #<n>", "Refs #n"):
                self.assertNotIn(old, body, f"{'/'.join(path)}: {old}")

    def test_a_branch_is_found_by_its_key_and_never_by_a_number(self):
        for path in [("agents", "backend.md"), ("agents", "frontend.md"), ("skills", "status", "SKILL.md"), ("skills", "work-issue", "SKILL.md"),
                     ("skills", "planning-breakdown", "SKILL.md")]:
            body = text(*path)
            self.assertNotIn("<issue>-<slug>", body, "/".join(path))
            self.assertNotIn("*/<n>-*", body, "/".join(path))
            self.assertNotIn("*/$0-*", body, "/".join(path))
        self.assertIn("*/<key>-*", text("skills", "status", "SKILL.md"))
        self.assertIn("*/<key>-*", text("skills", "work-issue", "SKILL.md"))

    def test_a_reference_is_shown_in_both_forms_in_the_planning_text(self):
        self.assertIn("`PROJ-12`", text("skills", "issue-spec", "SKILL.md"))
        self.assertIn("Blocked by <issue>", text("skills", "issue-spec", "SKILL.md"))
        for path in [("skills", "plan-epic", "SKILL.md"), ("skills", "plan-feature", "SKILL.md"), ("skills", "status", "SKILL.md")]:
            self.assertNotIn("blocked by #m", text(*path))
            self.assertNotIn("Blocked by #n", text(*path))

    def test_each_missing_capability_degrades_in_words(self):
        tracker = text("skills", "seams", "tracker.md")
        self.assertIn("a caller never stops because the tracker has no types field", tracker)
        self.assertIn("with no such list every author is false", tracker)
        self.assertIn("done status", tracker)
        self.assertIn("A tracker with no phases", text("skills", "planning-breakdown", "SKILL.md"))
        self.assertIn("is not given one", text("skills", "planning-breakdown", "SKILL.md"))
        self.assertIn("keeps no event history", text("skills", "work-issue", "SKILL.md"))

    def test_the_work_issue_flow_closes_the_loop_after_the_merge(self):
        body = text("skills", "work-issue", "SKILL.md")
        self.assertIn("After the merge", body)
        self.assertIn("On GitHub the closing line closes the issue and this row never applies", body)

    def test_the_hook_gap_is_stated_where_the_audit_is(self):
        self.assertIn("this audit is the only check on it", text("skills", "work-issue", "SKILL.md"))
        self.assertIn("not refused as it happens", (CORE.parents[1] / "docs" / "hooks.md").read_text())


if __name__ == "__main__":
    unittest.main()
