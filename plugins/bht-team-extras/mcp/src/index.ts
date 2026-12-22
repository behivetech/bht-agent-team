import { McpServer } from "@modelcontextprotocol/sdk/server/mcp.js";
import { StdioServerTransport } from "@modelcontextprotocol/sdk/server/stdio.js";
import { z } from "zod";
import { githubGet, issueComment, issueLabels, issueList, issueRead } from "./tools/issues.js";
import { ALERT_KINDS, prAlerts } from "./tools/alerts.js";
import { postReview, prContext, prDiff } from "./tools/pull-requests.js";
import { threadRead } from "./tools/threads.js";
import { PROJECT, projectSync } from "./tools/projects.js";
import { codexBudget, codexReview, repoProfile } from "./tools/scripts.js";

// Narrow, typed tools only. There is deliberately no "run a command" tool: the server runs
// outside the Bash sandbox, and a generic runner would undo it. Writes are comments, labels and
// Project placement.
const server = new McpServer({
  name: "bht-cli",
  version: "0.1.0",
});

const repo = z
  .string()
  .regex(/^[A-Za-z0-9_.-]+\/[A-Za-z0-9_.-]+$/)
  .optional()
  .describe("owner/name. Defaults to the origin remote of the session's repo; another repo is refused unless the owner listed it in BHT_CLI_ALLOWED_REPOS.");
const pr = z.number().int().positive().describe("Pull request number");
const issue = z.number().int().positive().describe("Issue number");
const body = z.string().min(1).describe("Markdown body");

function json(value: unknown) {
  return { content: [{ type: "text" as const, text: typeof value === "string" ? value : JSON.stringify(value, null, 2) }] };
}

server.registerTool(
  "repo_profile",
  {
    title: "Repo profile",
    description:
      "The repo's .claude/bht-profile.json (base branch, commands, generators, PR rules, compliance flags) next to what detection finds now: missing keys, drift, keys only the owner can answer, and suggested vendors and personal fields. Read-only.",
    inputSchema: {},
  },
  async () => json(await repoProfile()),
);

server.registerTool(
  "pr_context",
  {
    title: "Pull request context",
    description:
      "Everything a review starts from, in one call: base branch, head sha, draft state, labels, linked issues, body, changed files, CI checks on the head, and the reviewer's earlier markers (lastReviewedHead, codexRan, codexRequestedHead). A marker counts from a trusted author (write access) or, when the profile on the repo's base branch names a reviewLogin, only from that exact login (reviewLogin in the answer; none else counts, a trusted author included). Read-only, GitHub REST.",
    inputSchema: { pr, repo },
  },
  async (args) => json(await prContext(args.pr, args.repo)),
);

server.registerTool(
  "pr_diff",
  {
    title: "Pull request diff",
    description:
      "The PR's unified diff, or with `since` (a commit sha, usually the last reviewed head) only what changed from that commit to the current head. Read-only, GitHub REST.",
    inputSchema: {
      pr,
      since: z.string().regex(/^[0-9a-f]{7,40}$/).optional().describe("Commit sha of the last reviewed head"),
      repo,
    },
  },
  async (args) => json(await prDiff(args.pr, args.since, args.repo)),
);

server.registerTool(
  "thread_read",
  {
    title: "Read an issue or pull request thread",
    description:
      "An issue or a pull request read to its end, for the seams' read-issue and read-pull-request and for the audit after a builder: the body, every comment, every posted review (a pending one is left out) and every inline review comment, each with its GitHub id, author, `trusted` (already resolved: the owner, or a member or collaborator with write access; a failed lookup is not trusted), GitHub's own timestamps and the SHA-256 of its body, and every label event (added or removed, by whom, when). `truncated` names any list that reached the cap of 10,000 and may be longer. Read-only, GitHub REST.",
    inputSchema: { number: z.number().int().positive().describe("Issue or pull request number"), repo },
  },
  async (args) => json(await threadRead(args.number, args.repo)),
);

server.registerTool(
  "pr_alerts",
  {
    title: "Scanner alerts for a pull request",
    description:
      "What the repo's scanners found for one pull request, by kind: `dependency` (known-vulnerable packages the diff adds, from GitHub's dependency graph), `secret` (open secret-scanning alerts located in the PR's commits, by type and location only: the secret's value is never returned) and `code` (open code-scanning alerts, such as CodeQL's, on the PR's merge ref). A kind that cannot be read (not turned on, no permission) answers `unreadable` with a reason, which is not the same as no alerts. Read-only, GitHub REST.",
    inputSchema: {
      pr,
      kinds: z.array(z.enum(ALERT_KINDS)).min(1).optional().describe("Which kinds to read; all three when left out"),
      repo,
    },
  },
  async (args) => json(await prAlerts(args.pr, args.kinds, args.repo)),
);

server.registerTool(
  "post_review",
  {
    title: "Post a review comment",
    description: "Post a review on a PR. Always a COMMENT review: this tool cannot approve or request changes.",
    inputSchema: { pr, body, repo },
  },
  async (args) => json(await postReview(args.pr, args.body, args.repo)),
);

server.registerTool(
  "issue_read",
  {
    title: "Read an issue",
    description: "An issue (or PR conversation) with its labels, body and every comment. Read-only, GitHub REST.",
    inputSchema: { issue, repo },
  },
  async (args) => json(await issueRead(args.issue, args.repo)),
);

server.registerTool(
  "issue_list",
  {
    title: "List issues",
    description: "Issues (not PRs) carrying every given label, in the given state. Read-only, GitHub REST.",
    inputSchema: {
      labels: z.array(z.string()).optional().describe("All must match"),
      state: z.enum(["open", "closed", "all"]).optional().describe("Default open"),
      repo,
    },
  },
  async (args) => json(await issueList(args.labels, args.state, args.repo)),
);

server.registerTool(
  "issue_comment",
  {
    title: "Comment on an issue",
    description: "Post a comment on an issue or PR conversation, e.g. the four-heading handoff.",
    inputSchema: { issue, body, repo },
  },
  async (args) => json(await issueComment(args.issue, args.body, args.repo)),
);

server.registerTool(
  "issue_labels",
  {
    title: "Change issue labels",
    description:
      "Add and remove issue labels in one call and return the labels now on the issue. Refuses the human-only gate labels (marked humanOnly in the team's labels.json, e.g. design-approved, contract-approved); a gate change is the owner's to make. Removing a label the issue lacks is not an error.",
    inputSchema: {
      issue,
      add: z.array(z.string()).optional(),
      remove: z.array(z.string()).optional(),
      repo,
    },
  },
  async (args) => json(await issueLabels(args.issue, args.add, args.remove, args.repo)),
);

const project = z
  .string()
  .regex(PROJECT)
  .describe("OWNER/NUMBER of the GitHub Project, e.g. acme/3 (from the Project's address; CLAUDE.md ## Projects)");
const issues = z.array(issue).min(1).max(100).describe("Issue numbers in this repo: one call per planning batch");
const PROJECT_HOW =
  "Locally it uses GraphQL with your gh sign-in (needs the project scope). In a cloud session, where the proxy refuses GraphQL, it dispatches the repo's bht-project-sync.yml workflow once for the batch (needs the BHT_PROJECT_TOKEN secret), waits up to three minutes for the run, and reports how it ended, or that it is not yet confirmed. Every issue and field is checked before the first write.";

server.registerTool(
  "project_add_item",
  {
    title: "Add issues to a GitHub Project",
    description: `Add issues to a GitHub Project (Projects v2), optionally setting fields on each (e.g. Status, a phase or size). Adding an issue already in the Project is not an error. ${PROJECT_HOW}`,
    inputSchema: {
      project,
      issues,
      fields: z
        .record(z.string().min(1).max(100), z.string().max(1000))
        .optional()
        .describe("Field name to value, at most 20, set on every issue: text, number, YYYY-MM-DD date, a single-select option name or an iteration title"),
      repo,
    },
  },
  async (args) => json(await projectSync(args)),
);

server.registerTool(
  "project_set_field",
  {
    title: "Set a GitHub Project field",
    description: `Set one field of a GitHub Project (Projects v2) on issues, adding any that are not in the Project yet. ${PROJECT_HOW}`,
    inputSchema: {
      project,
      issues,
      field: z.string().min(1).max(100).describe("The field's name as the Project shows it"),
      value: z.string().max(1000).describe("Text, number, YYYY-MM-DD date, a single-select option name or an iteration title"),
      repo,
    },
  },
  async (args) => json(await projectSync({ project: args.project, issues: args.issues, fields: { [args.field]: args.value }, repo: args.repo })),
);

server.registerTool(
  "github_get",
  {
    title: "GitHub REST GET",
    description:
      "Any read-only GitHub REST GET inside this repo's API (the path must start with repos/<owner>/<name>/), for what the typed tools do not cover.",
    inputSchema: {
      path: z.string().min(1).describe("e.g. repos/o/r/actions/runs?branch=dev"),
      repo,
    },
  },
  async (args) => json(await githubGet(args.path, args.repo)),
);

server.registerTool(
  "codex_budget",
  {
    title: "Codex usage budget",
    description:
      "The Codex usage budget from the newest local Codex session snapshot: 5-hour and weekly use, reset times, snapshot age, and the tier a review would run at (full, lean, skip). Sends nothing.",
    inputSchema: {},
  },
  async () => json(await codexBudget()),
);

server.registerTool(
  "codex_review",
  {
    title: "Second opinion (Codex or a named command)",
    description:
      "The reviewer's once-per-PR second opinion (scripts/codex-review.py), for the tool the repo's default-branch profile names (secondOpinion.tool): checks the profile, leaves out lockfiles, build output, sensitive paths and files with a secret-like string, refuses diffs with secret-like strings or health data without a recorded agreement, then runs Codex (read-only without the user's config, or in a Docker container that sees only the export when secondOpinion.container is true; with Docker missing nothing is sent) or the command the profile names (only where its owner allowed that exact command), and returns the first line CODEX:, COPILOT: or COMMAND: (ran, or skipped: <why>), the BUDGET line (Codex only) plus findings JSON, shown only after a secret check. With scan it only runs the guards, for Copilot (first line COPILOT:) and the Codex GitHub App. The call is cut off at 650 seconds. A skip is a normal result, not an error.",
    inputSchema: {
      pr,
      risk: z.enum(["high", "normal"]).optional().describe("Default normal"),
      phi: z.boolean().optional().describe("The issue names health data even if the profile does not"),
      scan: z
        .boolean()
        .optional()
        .describe(
          "Only the guards, no Codex CLI: secret strings, sensitive paths, size, and for the Codex GitHub App also the budget (owner pause, local snapshot, weekly App cap). Run before asking Copilot or the Codex GitHub App; a FALLBACK: copilot line means ask Copilot instead. Skipped when Codex's container is chosen",
        ),
      repo,
    },
  },
  async (args) => json(await codexReview(args.pr, args.risk, args.phi, args.repo, args.scan)),
);

const transport = new StdioServerTransport();
await server.connect(transport);
