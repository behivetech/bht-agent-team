"""Holds issue #90: on a high-risk pull request a fix round that touches what the security report named is
re-checked by the security-reviewer beside the re-reviewer, the cap says who acts next, and the cost is stated.
Run: python3 -I -m unittest discover -s tests"""
import re, unittest

from layout import CORE, ROOT

SKILL = (CORE / "skills" / "work-issue" / "SKILL.md").read_text()
SECURITY = (CORE / "agents" / "security-reviewer.md").read_text()
RE_REVIEWER = (CORE / "agents" / "re-reviewer.md").read_text()
GUIDE = (ROOT / "docs" / "the-team.md").read_text()


def item(start, end):
    begin = SKILL.index(start)
    return SKILL[begin:SKILL.index(end, begin)]


RECHECK = item("2. **The re-check:**", "3. **Clean**")
CAP = item("**Two fix rounds, then stop.**", "**No new scope during review.**")


class AFixRoundOnAHighRiskPullRequestGetsASecurityRecheck(unittest.TestCase):
    def test_work_issue_runs_the_security_reviewer_beside_the_re_reviewer(self):
        for needed in ("high-risk PR", "a file the security report named", "code on a path it traced",
                       "`bht-team:security-reviewer`", "beside the re-reviewer", "its own report",
                       "on every path", "looks once for what the fix opened"):
            self.assertIn(needed, RECHECK)

    def test_a_fix_round_that_touches_none_of_it_gets_the_re_reviewer_alone(self):
        self.assertIn("Any other fix round gets the re-reviewer alone", RECHECK)

    def test_the_old_rule_that_it_runs_once_is_gone_everywhere(self):
        self.assertNotIn("only when the fix changed the design", SKILL)
        self.assertNotIn("run once beside the reviewer in round 1", SECURITY)
        self.assertNotIn("You run once, in round 1", SECURITY)
        self.assertNotIn("once, in round 1", GUIDE)
        self.assertNotIn("you look again only when the fix changed the design", SECURITY)

    def test_the_agents_and_guides_agree_with_the_skill(self):
        self.assertIn("again on a fix round that touches what it reported", SECURITY.split("---", 2)[1])
        self.assertIn("a file your report named or code on a path it traced", SECURITY)
        self.assertIn("returns findings to the caller and posts nothing", SECURITY)
        self.assertIn("whenever it touches what the report named", RE_REVIEWER)
        self.assertIn("security-reviewer re-checks a fix round that touches what it reported", GUIDE)
        for rel in ("docs/review-and-compliance.md", "plugins/bht-team-extras/cloud/README.md"):
            self.assertIn("security-reviewer", (ROOT / rel).read_text())
        self.assertIn("again on a fix round", (CORE / "agents" / "reviewer.md").read_text())


class TheCapSaysWhoActsNext(unittest.TestCase):
    def test_a_real_must_fix_after_round_two_stops_the_run_and_goes_to_the_owner(self):
        for needed in ("the security re-check's included", "no third round", "you do not fix it yourself",
                       "the report's path", "ask the owner"):
            self.assertIn(needed, CAP)
        self.assertEqual(CAP.count("third round"), 1)

    def test_the_cap_is_still_two_fix_rounds(self):
        self.assertIn("**Two fix rounds, then stop.**", SKILL)
        self.assertNotIn("Three fix rounds", SKILL)


class TheCostIsStated(unittest.TestCase):
    def test_one_more_run_per_round_and_the_measured_size(self):
        self.assertRegex(RECHECK, r"one more security-reviewer run per such round, about 150,000 tokens")
        self.assertIn("in the measured run", RECHECK)

    def test_the_model_table_names_the_re_check(self):
        row = next(line for line in GUIDE.splitlines() if line.startswith("| `re-reviewer` |"))
        self.assertIn("the security-reviewer now re-checks those rounds (issue #90)", row)
        self.assertRegex(row, r"\| (Measured: |Not measured\. )")
