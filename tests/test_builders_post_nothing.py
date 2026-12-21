"""Holds issue #99, part B: builders post nothing, the main session posts every review and counts a verdict only by the
id it holds, and audits the issue and the pull request after each builder. Run: python3 -I -m unittest discover -s tests"""
import json, re, unittest

from layout import CORE, EXTRAS, ROOT

SEAMS = CORE / "skills" / "seams"
SKILL = (CORE / "skills" / "work-issue" / "SKILL.md").read_text()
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
        self.assertIn("Refs #<issue>", text)

    def test_reviewer_and_qa_post_no_review_and_return_text(self):
        head, body = frontmatter("reviewer")
        self.assertNotIn("post_review", head)
        self.assertIn("main session posts every review", body)
        qa = (CORE / "agents" / "qa.md").read_text()
        self.assertIn("to be posted by the main session", qa)
        self.assertIn("comment-on-pull-request", (CORE / "skills" / "qa-release" / "SKILL.md").read_text())

    def test_work_issue_audits_after_every_builder(self):
        self.assertIn("### The audit after a builder", SKILL)
        audit = SKILL[SKILL.index("### The audit after a builder"):SKILL.index("### The draft pull request")]
        for needed in ("read-label-events", "bodyHash", "updatedAt", "never by this computer's clock", "deleted", "Anything else is a finding",
                       "guardrail", "partial"):
            self.assertIn(needed, audit, needed)
        self.assertIn("After each builder returns, run the audit below", SKILL)

    def test_a_verdict_counts_only_by_the_id_the_main_session_holds(self):
        counting = SKILL[SKILL.index("### Counting a verdict"):SKILL.index("### After the pull request exists")]
        for needed in ("the review this session itself posted", "never written down", "holds no id", "(unverified)",
                       "No re-review runs on its own", "`reviewLogin`"):
            self.assertIn(needed, counting, needed)

    def test_accounts_for_is_defined(self):
        self.assertIn("A commit is accounted for when it is an ancestor of, or equal to, a head a builder returned", SKILL)
        self.assertIn("count as that head's one round", SKILL)

    def test_the_reviewer_finds_its_earlier_verdict_only_by_the_briefs_id(self):
        text = (CORE / "agents" / "reviewer.md").read_text()
        self.assertIn("earlier verdict: id <n>, head <full sha>", text)
        self.assertIn("unverified", text)

    def test_the_seams_name_the_new_operation_and_the_rule(self):
        self.assertIn("## `read-label-events`", (SEAMS / "tracker.md").read_text())
        self.assertIn("## read-label-events", (SEAMS / "adapters.md").read_text())
        self.assertIn("`read-label-events`", (SEAMS / "SKILL.md").read_text())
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

    def test_the_docs_say_guardrail_not_a_wall_and_where_the_key_lives(self):
        for name, text in (("review doc", DOC), ("hooks doc", HOOKS_DOC)):
            self.assertIn("guardrail", text, name)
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


if __name__ == "__main__":
    unittest.main()
