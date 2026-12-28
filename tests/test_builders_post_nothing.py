"""Holds issue #99, part B: builders post nothing, the main session posts every review and counts a verdict only by the
id it holds, and audits the issue and the pull request after each builder. Run: python3 -I -m unittest discover -s tests"""
import json, re, unittest

from layout import CORE, EXTRAS, ROOT

SEAMS = CORE / "skills" / "seams"
SKILL = (CORE / "skills" / "work-issue" / "SKILL.md").read_text()
AUDIT = SKILL[SKILL.index("### The audit after a builder"):SKILL.index("### Counting a verdict")]  # both sections are in the main file; the rounds live in their own file
VERDICT = SKILL[SKILL.index("### Counting a verdict"):SKILL.index("## 4. Report")]
REVIEW = (CORE / "skills" / "work-issue" / "review-step.md").read_text()
DOC = (ROOT / "docs" / "review-and-compliance.md").read_text()
HOOKS_DOC = (ROOT / "docs" / "hooks.md").read_text()


def frontmatter(name):
    text = (CORE / "agents" / f"{name}.md").read_text()
    return text.split("---")[1], text


class BuildersPostNothing(unittest.TestCase):
    def test_builders_refuse_every_post_and_the_agent_tool_with_a_deny_list(self):
        for name in ("backend", "frontend"):
            head, body = frontmatter(name)
            self.assertIn("disallowedTools:", head, name)
            self.assertNotRegex(head, r"(?m)^tools:", f"{name}: a deny list, not an allowlist")
            deny = next(line for line in head.splitlines() if line.startswith("disallowedTools:"))
            for needed in ("Agent", "post_review", "issue_comment", "issue_labels", "add_issue_comment", "create_pull_request",
                           "merge_pull_request", "pull_request_review_write", "update_pull_request"):
                self.assertIn(needed, deny, f"{name}: {needed}")
            self.assertNotIn("Bash(", deny, f"{name}: a Bash pattern here removes the whole tool")
            self.assertIn("You post nothing", body, name)

    def test_the_contract_mode_returns_the_pull_request_for_the_main_session_to_open(self):
        text = (CORE / "agents" / "backend.md").read_text()
        self.assertIn("PR_BODY.md", text)
        self.assertIn("Refs <issue>", text)

    def test_reviewer_and_qa_post_no_review_and_return_text(self):
        head, body = frontmatter("reviewer")
        self.assertNotIn("post_review", head)
        self.assertIn("main session posts every review", body)
        qa = (CORE / "agents" / "qa.md").read_text()
        self.assertIn("to be posted by the main session", qa)
        self.assertIn("comment-on-pull-request", (CORE / "skills" / "qa-release" / "SKILL.md").read_text())

    def test_work_issue_audits_after_every_builder(self):
        self.assertIn("### The audit after a builder", SKILL)
        audit = AUDIT
        for needed in ("read-label-events", "bodyHash", "updatedAt", "never by this computer's clock", "deleted", "Anything else is a finding",
                       "guard-rail", "partial"):
            self.assertIn(needed, audit, needed)
        self.assertIn("After each builder returns, run the audit below", SKILL)

    def test_a_verdict_counts_only_by_the_id_the_main_session_holds(self):
        counting = VERDICT
        for needed in ("the review this session itself posted", "never written down", "holds no id", "(unverified)",
                       "No re-review runs on its own", "`reviewLogin`"):
            self.assertIn(needed, counting, needed)

    def test_accounts_for_is_defined(self):
        self.assertIn("A commit is accounted for when it is an ancestor of, or equal to, a head a builder returned", REVIEW)
        self.assertIn("count as that head's one round", REVIEW)

    def test_the_reviewer_finds_its_earlier_verdict_only_by_the_briefs_id(self):
        text = (CORE / "agents" / "reviewer.md").read_text()
        self.assertIn("earlier verdict: id <n>, head <full sha>", text)
        self.assertIn("unverified", text)

    def test_the_seams_name_the_new_operation_and_the_rule(self):
        self.assertIn("## `read-label-events`", (SEAMS / "tracker.md").read_text())
        self.assertIn("## read-label-events", (SEAMS / "adapters.md").read_text())
        self.assertIn("| `read-label-events` |", (SEAMS / "tracker.md").read_text())  # the table of operations moved to tracker.md
        self.assertIn("11. **Only the main session posts a review", (SEAMS / "SKILL.md").read_text())
        self.assertIn("thread_read", (SEAMS / "github-tracker.md").read_text())
        self.assertIn("thread_read", (SEAMS / "github-code-host.md").read_text())

    def test_the_trusted_flag_comes_from_the_server_tool(self):
        src = (EXTRAS / "mcp" / "src" / "tools" / "threads.ts").read_text()
        self.assertIn("isTrusted", src)
        self.assertIn("writeAccessLogins", src)
        self.assertIn("thread_read", (EXTRAS / "mcp" / "src" / "index.ts").read_text())
        self.assertIn("thread_read", (EXTRAS / "mcp" / "dist" / "index.js").read_text())

    def test_the_review_login_key_is_in_the_schema_and_the_template(self):
        schema = json.loads((CORE / "templates" / "bht-profile.schema.json").read_text())
        prop = schema["properties"]["reviewLogin"]
        pattern = re.compile(prop["pattern"])
        self.assertTrue(pattern.match("review-app[bot]"))
        self.assertTrue(pattern.match("someone"))
        self.assertFalse(pattern.match("two words"))
        self.assertFalse(pattern.match("a/b"))
        self.assertIn("`reviewLogin`", (CORE / "templates" / "bht-profile.md.template").read_text())
        # The login is compared without regard to case, as GitHub compares logins, in the schema, the review doc and the guide.
        self.assertIn("without regard to case", prop["description"])
        self.assertIn("compared without regard to case as GitHub compares logins", DOC)
        self.assertNotIn("compared as it is", DOC)

    def test_the_docs_say_guardrail_not_a_wall_and_where_the_key_lives(self):
        for name, text in (("review doc", DOC), ("hooks doc", HOOKS_DOC)):
            self.assertIn("not a security boundary", text, name)
        self.assertIn("## A separate identity for the closing review", DOC)
        for needed in ("exactly that login", "where the key of that account lives", "asks you each time", "cloud session"):
            self.assertIn(needed, DOC, needed)
        guide = (CORE / "skills" / "setup-guides" / "guides" / "review-identity.md").read_text()
        self.assertIn("review-identity.md", (CORE / "skills" / "setup-guides" / "SKILL.md").read_text())
        self.assertIn("asks you each time", guide)

    def test_the_hooks_doc_names_the_guard_and_the_confirmed_input(self):
        self.assertIn("Subagent guard", HOOKS_DOC)
        self.assertIn("`agent_id`", HOOKS_DOC)
        self.assertIn("`agent_type`", HOOKS_DOC)
        self.assertIn("every repo", HOOKS_DOC)

    def test_issue_spec_says_a_builder_never_claims_or_posts(self):
        spec = (CORE / "skills" / "issue-spec" / "SKILL.md").read_text()
        self.assertIn("A builder (backend, frontend) never claims, releases or posts", spec)

    def test_a_qa_report_counts_only_as_the_one_this_session_posted(self):
        words = "a QA report is posted at <sha7> that this session did not post (unverified)"
        release = (CORE / "skills" / "qa-release" / "SKILL.md").read_text()
        step_one = release[release.index("**Idempotent"):release.index("Then check the environment")]
        self.assertIn(words, step_one)
        self.assertIn("changes no label, tidies nothing, browses nothing", step_one)
        self.assertIn("by the `id` that `comment-on-pull-request` gave back", step_one)
        qa = (CORE / "agents" / "qa.md").read_text()
        self.assertIn(words, qa)
        self.assertIn("never look for one yourself and never trust a comment for it", qa)
        status = (CORE / "skills" / "status" / "SKILL.md").read_text()
        self.assertIn("QA report posted at <sha7> (unverified)", status)
        self.assertIn("nothing is repaired from it", status)
        # None of the three repairs a label from a report this session did not post.
        for name, text in (("qa-release", release), ("qa", qa), ("status", status)):
            self.assertNotIn("parse the report's verdict", text, name)
            self.assertNotIn("it repairs the label", text, name)
            self.assertNotIn("return the label change from that report's verdict as under Output, with the link and verdict.", text, name)
        self.assertIn("A report this session did not post is never a reason to repair a label", release)

    def test_the_audit_covers_the_parent_the_branch_and_the_inline_comments_and_says_what_it_cannot_see(self):
        audit = AUDIT
        for needed in ("**parent**", "Merge Story PRs into it:", "`list-pull-requests`", "inline review comments", "What the audit covers, and what it cannot see",
                       "during the builder's window", "partial", "no longer holds the snapshot"):
            self.assertIn(needed, audit, needed)

    def test_a_session_that_lost_its_id_and_a_resumed_run_stop_at_the_unverified_gate(self):
        self.assertIn("whose context was summarized after it posted", VERDICT)
        gate = next(line for line in SKILL.splitlines() if "did not post (unverified)" in line and line.startswith("|"))
        self.assertTrue(gate.startswith("| `in-progress` or `in-review`"))
        self.assertIn("starts no second round 1", gate)
        rows = [line for line in SKILL.splitlines() if line.startswith("| `in-progress`")]
        self.assertLess(SKILL.index(gate), SKILL.index("| `in-progress`, the draft PR is open and no private report covers its head"))

    def test_a_merge_checks_the_review_login_like_counting_a_verdict_does(self):
        merge = (SEAMS / "code-host.md").read_text()
        self.assertIn("a GitHub App's bot account is never `trusted`", VERDICT)

    def test_every_place_that_counts_a_verdict_words_the_author_rule_the_same_way(self):
        phrase = "a trusted author or, when `reviewLogin` names an account, from exactly that login and then from no other, a trusted one included"
        short = "a trusted author or, when `reviewLogin` names an account, exactly that login and then no other, a trusted one included"
        merge = (SEAMS / "code-host.md").read_text()
        self.assertIn("among the reviews from " + phrase, merge)
        self.assertNotIn("among the reviews from a trusted author whose", merge)
        self.assertIn("one from " + phrase, SKILL)
        self.assertIn("its author is " + short, VERDICT)
        self.assertIn("review from " + phrase, (CORE / "skills" / "status" / "SKILL.md").read_text())
        self.assertIn("its author is " + short, (CORE / "agents" / "reviewer.md").read_text())

    def test_a_report_the_session_did_not_post_stops_a_run_only_when_it_is_complete_and_the_persons_message_lifts_it(self):
        skill = (CORE / "skills" / "qa-release" / "SKILL.md").read_text()
        agent = (CORE / "agents" / "qa.md").read_text()
        status = (CORE / "skills" / "status" / "SKILL.md").read_text()
        self.assertNotIn("(or `<!-- qa-report-incomplete -->`)", skill)
        self.assertNotIn("`<!-- qa-report -->` or `<!-- qa-report-incomplete -->` on the PR) is **unverified**", agent)
        for text in (skill, agent):
            self.assertIn("incomplete report (`<!-- qa-report-incomplete -->`)", text)
            self.assertIn("never trigger", text.replace("never triggers", "never trigger"))
        self.assertIn("the person's own message in this session says to run QA again for this head", skill)
        self.assertIn("the old report is left unedited and undeleted, and the new one is the one that counts", skill)
        self.assertIn("the person's own message says to run QA again for this head", agent)
        self.assertIn("the person's own message asking to run QA again for this head", status)

    def test_no_status_table_has_an_agent_posting_a_verdict_or_a_label_or_opening_a_pull_request(self):
        spec = (CORE / "skills" / "issue-spec" / "SKILL.md").read_text()
        self.assertIn("`/work-issue` posts the reviewer's returned verdict", spec)
        self.assertIn("`/qa-release`, from the `qa` agent's report", spec)
        self.assertNotIn("the reviewer posts one updated verdict", spec)
        self.assertNotIn("backend opens a contract PR", (CORE / "templates" / ".github" / "ISSUE_TEMPLATE" / "feature.yml").read_text())
        self.assertNotIn("backend must open a contract PR", (CORE / "templates" / "labels.json").read_text())
        self.assertNotIn("before the reviewer posts anything", (SEAMS / "codex-app.md").read_text())

    def test_the_guard_lets_a_builder_run_ordinary_commands_that_only_say_gh(self):
        # The shell test lives in tests/test_hooks.py; here the docs say which words are text and which are calls.
        for text in ("starts with `gh`, `curl` or `wget`", "no here-document or quote parsing", "a commit message, a test name, an `echo` or a `grep`"):
            self.assertIn(text, HOOKS_DOC)
        self.assertIn("changes the hooks themselves", AUDIT)

    def test_the_gh_hash_recipe_says_what_it_hashes(self):
        for name in ("github-tracker.md", "github-code-host.md"):
            self.assertIn("the body plus the one newline `--jq` adds", (SEAMS / name).read_text(), name)
            self.assertIn("never compare a hash across forms", (SEAMS / name).read_text(), name)

    def test_the_docs_tell_the_truth_about_the_guard(self):
        self.assertTrue(HOOKS_DOC.splitlines()[0].startswith("# Hooks (most act only"))
        self.assertIn("run-hook.sh", HOOKS_DOC[HOOKS_DOC.index("fails closed for a subagent and open for the main session"):])
        guide = (CORE / "skills" / "setup-guides" / "guides" / "review-identity.md").read_text()
        self.assertIn("Do not leave the token in a file", guide)
        self.assertIn("never `trusted`", guide)
        self.assertIn("no longer counts", DOC)
        self.assertIn("truncated", (EXTRAS / "mcp" / "src" / "tools" / "threads.ts").read_text())
        self.assertIn("`thread_read`", (EXTRAS / "README.md").read_text())

    def test_no_file_still_has_a_builder_a_reviewer_or_qa_posting(self):
        old = {"agents/backend.md": "opens a draft PR with only the contract", "agents/qa.md": "posts one QA report",
               "skills/setup-project/questions.md": "It posts a QA report on the release pull request",
               "skills/setup-guides/guides/qa-agent.md": "posts a QA report on the pull request"}
        for name, phrase in old.items():
            self.assertNotIn(phrase, (CORE / name).read_text(), name)
        self.assertNotIn("posts the QA report and sets", (ROOT / "docs" / "the-team.md").read_text())
        self.assertNotIn("and posts the one review", (ROOT / "docs" / "the-team.md").read_text())
        self.assertNotIn("the newest review from a trusted author that covers `expectedHead`", (CORE / "skills" / "work-issue" / "child-prs.md").read_text())

    def test_the_review_lessons_bracket_names_a_file(self):
        lesson = next(line for line in (CORE / "skills" / "review-lessons" / "SKILL.md").read_text().splitlines() if line.startswith("- A verdict counts only as the review the main session"))
        self.assertRegex(lesson, r"\[[\w./-]+\.(md|ts)\]$")


if __name__ == "__main__":
    unittest.main()
