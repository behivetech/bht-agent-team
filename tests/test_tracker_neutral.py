"""Holds the tracker-neutral flow: the text of the skills and agents names an issue by its reference and gets
the closing line, the branch key and the done status from the seams skill (rule 12), so a repo whose tracker is
an adapter works end to end, and GitHub's own forms stay as they were.
Run: python3 -I -m unittest discover -s tests"""
import re, unittest

from layout import CORE, skill_text

SEAMS = (CORE / "skills" / "seams" / "SKILL.md").read_text()
ADAPTERS = (CORE / "skills" / "seams" / "adapters.md").read_text()
TEMPLATE = (CORE / "templates" / "adapter-tracker.md.template").read_text()


def text(*parts):
    return (CORE.joinpath(*parts)).read_text()


def whole(*parts):
    """A file's text; for a main SKILL.md that has subject files beside it, the main file and each subject file it lists (for a rule that must hold in none of them)."""
    return skill_text("/".join(parts)) if parts[-1] == "SKILL.md" else text(*parts)


class TrackerNeutral(unittest.TestCase):
    def test_rule_12_defines_the_four_forms_once(self):
        rule = SEAMS[SEAMS.index("\n12. **"):SEAMS.index("\n## Branches no agent writes to")]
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
            body = whole(*path)
            for old in ("Closes #<issue>", "Closes #<n>", "Refs #<issue>", "Refs #<n>", "Refs #n"):
                self.assertNotIn(old, body, f"{'/'.join(path)}: {old}")

    def test_a_branch_is_found_by_its_key_and_never_by_a_number(self):
        for path in [("agents", "backend.md"), ("agents", "frontend.md"), ("skills", "status", "SKILL.md"), ("skills", "work-issue", "SKILL.md"),
                     ("skills", "planning-breakdown", "SKILL.md")]:
            body = whole(*path)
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
        self.assertIn("this audit is the only check", text("skills", "work-issue", "SKILL.md"))
        self.assertIn("A tracker that is not GitHub.", (CORE.parents[1] / "docs" / "hooks.md").read_text())



PM = (CORE / "templates" / "adapter-tracker-pm.md.template").read_text()


def reading(adapter, ref):
    """Rule 12's reading of an adapter's `Closing line` for one reference: what the pull request body carries, and the done status.
    The wording of the rule is what is tested below; this is the same reading, written as code, so a filled adapter can be run through it."""
    field = re.search(r"^- Closing line: (.*)$", adapter, re.M).group(1)
    if field.startswith("none"):
        done = re.search(r"done status (\S+)", field)
        return f"Delivers {ref}", done.group(1) if done else None
    if "{ref}" not in field:
        raise ValueError("refused: a closing line with no {ref} and not none; see adapter-guide.md")
    return field.replace("{ref}", ref), None


def branch(ref, kind="feat", slug="x"):
    key = re.sub(r"[^a-z0-9]+", "-", ref.lower().lstrip("#")).strip("-")
    return f"{kind}/{key}-{slug}"


class FilledAdapter(unittest.TestCase):
    """Rule 12 run against the pm template, filled, and against the older forms of the field."""

    def test_the_pm_template_reads_as_delivers_with_a_done_status(self):
        self.assertEqual(reading(PM, "GAL-12"), ("Delivers GAL-12", "Done"))
        self.assertIn("Delivers <KEY>-12 and nothing closes", PM)

    def test_the_forms_of_the_field_read_as_the_rule_says(self):
        self.assertEqual(reading("- Closing line: Fixes {ref}\n", "PROJ-7"), ("Fixes PROJ-7", None))
        self.assertEqual(reading("- Closing line: none\n", "PROJ-7"), ("Delivers PROJ-7", None))
        self.assertEqual(reading("- Closing line: none, auto-closed by the tracker\n", "PROJ-7"), ("Delivers PROJ-7", None))
        with self.assertRaises(ValueError):
            reading("- Closing line: Closes the issue\n", "PROJ-7")
        rule = SEAMS[SEAMS.index("\n12. **"):SEAMS.index("\n## Branches no agent writes to")]
        for needed in ("The older forms read as follows", "starts with `none`", "is refused with one line that points to `adapter-guide.md`"):
            self.assertIn(needed, rule)

    def test_the_branch_key_and_the_reference_pattern_hold_for_the_pm_forms(self):
        self.assertEqual(branch("GAL-12"), "feat/gal-12-x")
        self.assertEqual(branch("#42"), "feat/42-x")
        self.assertNotEqual(branch("GAL-1")[:-2], branch("GAL-12")[:-2])
        pattern = re.search(r"checked against (\S+) on the text", PM).group(1).rstrip(",")
        for good in ("GAL-12", "AB-1", "ATEAM-999999999"):
            self.assertTrue(re.fullmatch(pattern, good), good)
        for bad in ("gal-12", "GAL-0", "GAL-", "G-1", "GAL-1/x", "GAL-1\n"):
            self.assertFalse(re.fullmatch(pattern, bad), bad)

    def test_the_done_status_is_set_only_after_a_merge_into_the_base_branch(self):
        rule = SEAMS[SEAMS.index("\n12. **"):SEAMS.index("\n## Branches no agent writes to")]
        self.assertIn("merged into `branches.base`", rule)
        self.assertIn("by an account of the team, does not count", rule)
        self.assertIn("merged into `branches.base`", text("skills", "work-issue", "SKILL.md"))

    def test_the_readme_names_pm_and_no_longer_says_github_is_the_only_tracker(self):
        readme = (CORE.parents[1] / "README.md").read_text()
        self.assertNotIn("GitHub is the one tracker and code host", readme)
        self.assertNotIn("the team claims GitHub only", readme)
        self.assertIn("pm.owlvana.com", readme)
        self.assertIn("pm.eventronaut.com", readme)
        self.assertIn("invited organizations only", readme)
        self.assertIn("a stranger's text can end up steering an agent", readme)
        self.assertNotIn("GitHub issues are the handoff", (CORE.parents[1] / "docs" / "the-team.md").read_text())


if __name__ == "__main__":
    unittest.main()
