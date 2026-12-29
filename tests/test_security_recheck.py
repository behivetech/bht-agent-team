"""Holds issue #90: on a high-risk pull request a fix round that touches what the security report named is
re-checked by the security-reviewer beside the re-reviewer, the cap says who acts next, and the cost is stated.
Run: python3 -I -m unittest discover -s tests"""
import re, unittest

from layout import CORE, EXTRAS, ROOT, skill_text

SKILL = (CORE / "skills" / "work-issue" / "SKILL.md").read_text()
ALL = skill_text("skills/work-issue/SKILL.md")  # the main file and every subject file it lists
REVIEW_FILE = (CORE / "skills" / "work-issue" / "review-step.md").read_text()  # the rounds and the closing review live in their own files
CLOSING_FILE = (CORE / "skills" / "work-issue" / "closing-review.md").read_text()
SECURITY = (CORE / "agents" / "security-reviewer.md").read_text()
RE_REVIEWER = (CORE / "agents" / "re-reviewer.md").read_text()
GUIDE = (ROOT / "docs" / "the-team.md").read_text()


def item(start, end, text=SKILL):
    begin = text.index(start)
    return text[begin:text.index(end, begin)]


RECHECK = item("2. **The re-check:**", "3. **Clean**", REVIEW_FILE)
CLEAN = item("3. **Clean**", "**No new scope during review.**", REVIEW_FILE)  # the cap sits in SKILL.md, so this ends at the next paragraph of the file
CLOSING = CLOSING_FILE[CLOSING_FILE.index("## The closing review"):]  # the only section of its file
ROUTING = next(line for line in SKILL.splitlines() if line.startswith("| `in-progress`, a fix round has pushed"))
CLEAN_ROW = next(line for line in SKILL.splitlines() if line.startswith("| `in-progress`, the latest private report is clean"))
REVIEWER = (CORE / "agents" / "reviewer.md").read_text()
SECOND_OPINION = (CORE / "skills" / "review-cases" / "second-opinion.md").read_text()  # the reviewer's second-opinion tool steps
CHILD = (CORE / "skills" / "work-issue" / "child-prs.md").read_text()
REVIEW_DOC = (ROOT / "docs" / "review-and-compliance.md").read_text()
CAP = item("**Two fix rounds, then stop.**", "When the agent returns, re-read")


class AFixRoundOnAHighRiskPullRequestGetsASecurityRecheck(unittest.TestCase):
    def test_work_issue_runs_the_security_reviewer_beside_the_re_reviewer(self):
        for needed in ("high-risk PR", "a file a security report on this pull request named (round 1's, or a re-check's)", "code on a path it traced",
                       "`bht-team:security-reviewer`", "before the re-reviewer", "its own earlier report's text",
                       "on every path", "looks once for what the fix opened"):
            self.assertIn(needed, RECHECK)

    def test_a_fix_round_that_touches_none_of_it_gets_the_re_reviewer_alone(self):
        self.assertIn("Any other fix round gets the re-reviewer alone", RECHECK)

    def test_the_old_rule_that_it_runs_once_is_gone_everywhere(self):
        self.assertNotIn("only when the fix changed the design", ALL)
        self.assertNotIn("run once beside the reviewer in round 1", SECURITY)
        self.assertNotIn("You run once, in round 1", SECURITY)
        self.assertNotIn("once, in round 1", GUIDE)
        self.assertNotIn("you look again only when the fix changed the design", SECURITY)

    def test_the_agents_and_guides_agree_with_the_skill(self):
        self.assertIn("again on a fix round that touches what it reported", SECURITY.split("---", 2)[1])
        self.assertIn("a file your report named or code on a path it traced", SECURITY)
        self.assertIn("returns findings to the caller and posts nothing", SECURITY)
        self.assertIn("it runs first when the fix touches what the security report named", RE_REVIEWER)
        self.assertIn("security-reviewer re-checks a fix round that touches what it reported", GUIDE)
        for rel in ("docs/review-and-compliance.md", "plugins/bht-team-extras/cloud/README.md"):
            self.assertIn("security-reviewer", (ROOT / rel).read_text())
        self.assertIn("it runs again before the re-reviewer", REVIEWER)


class TheCapSaysWhoActsNext(unittest.TestCase):
    def test_a_real_must_fix_after_round_two_stops_the_run_and_goes_to_the_owner(self):
        for needed in ("the security re-check's included", "no third round", "you do not fix it yourself",
                       "the report's text", "ask the owner"):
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


class TheSecondReportIsWiredIntoEveryPlaceThatUsesARoundsResult(unittest.TestCase):
    """The rule was once added in one paragraph while the routing row, "clean" and the closing review kept the old flow."""

    def test_the_routing_row_names_the_security_re_check_and_runs_it_first(self):
        self.assertIn("`bht-team:security-reviewer`", ROUTING)
        self.assertIn("security re-check", ROUTING)
        self.assertLess(ROUTING.index("`bht-team:security-reviewer`"), ROUTING.index("`bht-team:re-reviewer`"))
        self.assertIn("before the re-reviewer, every time (a report file in the scratchpad never stands in for the run)", RECHECK)
        self.assertNotIn("unless its report", RECHECK)
        self.assertIn("Give the re-reviewer its returned text", RECHECK)

    def test_the_round_has_two_reports_and_is_clean_only_when_both_are(self):
        for needed in ("second one", "real findings are must-fix", "theoretical findings go to the follow-up issue"):
            self.assertIn(needed, RECHECK)
        self.assertIn("security re-check's", CLEAN)
        self.assertIn("both texts", CLEAN)
        self.assertIn("security re-check", CLEAN_ROW)

    def test_the_closing_review_is_given_both_texts_and_posts_both(self):
        self.assertIn("when a security re-check ran, its text too", CLOSING)
        self.assertIn("security re-check's, under its own heading", CLOSING)
        self.assertIn("the text of the security-reviewer's report when it re-checked that round", REVIEWER)
        self.assertIn("holds both, the security re-check's under its own heading", REVIEWER)

    def test_the_agents_say_what_work_issue_does(self):
        # the reviewer does not run on fix rounds: it is the publish pass that is given the second report
        self.assertIn("you do not run on fix rounds", REVIEWER)
        self.assertNotIn("beside you in round 1 (and again on a fix round", REVIEWER)
        # the re-reviewer is given the report and verifies its real findings; a design change is acted on by work-issue
        self.assertIn("security-reviewer's re-check report", RE_REVIEWER)
        self.assertIn("its real findings are must-fix groups you verify", RE_REVIEWER)
        self.assertIn("run it then and hand the re-reviewer its text", RECHECK)
        self.assertIn("or changes the design of what a finding described", RECHECK)
        # a fix-opened finding has its place in the output
        self.assertIn("Opened by the fix", SECURITY)
        self.assertNotIn("and nothing else.\n", SECURITY.split("## Output")[1])

    def test_no_file_says_the_security_reviewer_runs_once(self):
        """The kind: "once" about the security-reviewer or the second opinion, said of the whole PR rather than of round 1 or of the final PR."""
        for name, text in (("reviewer.md", REVIEWER), ("second-opinion.md", SECOND_OPINION), ("child-prs.md", CHILD), ("review-and-compliance.md", REVIEW_DOC), ("security-reviewer.md", SECURITY)):
            self.assertNotIn("both run once", text, name)
            self.assertNotIn("run once, on the final PR", text, name)
            self.assertNotIn("one pass over one PR head", text, name)
        self.assertIn("both run only on the final PR into the base", SECOND_OPINION)
        self.assertIn("both run only on the final PR into the base", CHILD)
        self.assertIn("run only on the final PR into the base", REVIEW_DOC)
        every = [p for p in (ROOT / "plugins").rglob("*.md") if "node_modules" not in p.parts]
        for path in every:
            for line in path.read_text().splitlines():
                if "security" in line.lower():
                    self.assertNotRegex(line, r"(security[- ]review\w*|second opinion)[^.]{0,60}\brun once\b|\brun once, on the final", f"{path}: {line[:120]}")

    def test_the_file_a_section_names_is_named(self):
        self.assertIn("`codex-app.md` in the seams skill, \"Reading the App's answer\"", SKILL)
        self.assertNotIn("reviewer, section 6, \"Reading the App's answer\"", SKILL)
        self.assertIn("`second-opinion.md` in the review-cases skill, \"Reading Copilot's answer\"", SKILL)
        self.assertNotIn("section 6, \"Reading Copilot's answer\"", SKILL)
        text = (CORE / "skills" / "seams" / "codex-app.md").read_text()
        self.assertIn("the reviewer's section 2", text)
        self.assertNotIn("; section 2)", text)
        self.assertIn("the Copilot fallback in `second-opinion.md` of the review-cases skill", text)
        self.assertNotIn("the Copilot fallback in the reviewer's section 6", text)
        self.assertIn("in a repo's own copy of the team, read it from the base branch", SECOND_OPINION)

    def test_the_seams_skill_does_not_call_the_file_in_its_own_folder_outside_it(self):
        seams = (CORE / "skills" / "seams" / "outside.md").read_text()  # "What is outside the seams" moved to its subject file
        outside = seams.split("## What is outside the seams")[1]
        self.assertIn("`codex-app.md`", outside)
        self.assertIn("is not an operation of the seams", outside)

    def test_the_env_allowlist_is_never_offered_a_committed_place(self):
        readme = (EXTRAS / "README.md").read_text()
        self.assertNotIn("`env` of `.claude/settings.json`", readme)
        self.assertIn("the environment Claude Code starts from", readme)
        self.assertIn("never a file the repo commits", readme)
