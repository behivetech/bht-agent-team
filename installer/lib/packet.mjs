// The pull request body `agent-team init` opens: the security review packet. A lead or CTO should be
// able to read it and say yes without opening the diff: every hook, when it fires, what it reads and
// writes, whether it touches the network, which secrets it expects, and how to take it all out again.
import { AGENTS_DIR, LOG_DIR, NS, PACKAGE_NAME, SKILL_PREFIX, agentNames, hookList, skillNames } from "./team.mjs";

const LOG = `\`${LOG_DIR}/hooks.log\` (one line per run: time, hook, event, tool, file path, exit status; gitignored)`;

/** What each hook script does, reads and writes. A hook in hooks/hooks.json without an entry here fails the tests. */
export const HOOK_FACTS = {
  "welcome-once.sh": {
    does: "Asks Claude to show the welcome walkthrough once per computer",
    reads: "The `CI`, `CLAUDE_CODE_REMOTE`, `CLAUDE_CONFIG_DIR` and `HOME` environment variables",
    writes: `\`bht-team/welcome-shown\` (a timestamp) in \`$CLAUDE_CONFIG_DIR\`, else \`~/.claude\`, outside the repo; ${LOG}`,
    network: "None",
  },
  "update-notice.sh": {
    does: "Once a day, one line when a newer release exists; never updates anything",
    reads: `\`${NS}/manifest.json\` (the copied version), the same environment variables, \`BHT_TEAM_NO_UPDATE_NOTICE\` (turns it off) and \`BHT_TEAM_TAGS_URL\` (replaces the address it checks; for tests)`,
    writes: `\`bht-team/update-checked\` (today's date) in \`$CLAUDE_CONFIG_DIR\`, else \`~/.claude\`, outside the repo; ${LOG}`,
    network: "One unauthenticated GET to `api.github.com/repos/behivetech/bht-agent-team/tags` a day (or to `BHT_TEAM_TAGS_URL` when set); skipped offline, in CI and cloud sessions, and with `BHT_TEAM_NO_UPDATE_NOTICE=1`",
  },
  "guard-lint-config.sh": {
    does: "Blocks edits to lint and formatter config, so an agent can't loosen a rule to get green",
    reads: "The path of the file about to be edited (from the hook input), and `BHT_ALLOW_LINT_CONFIG` (set to 1, it lifts the guard on purpose)",
    writes: LOG,
    network: "None",
  },
  "lint-on-write.sh": {
    does: "Lints each JS/TS/CSS file right after it is written and hands problems back to the agent",
    reads: "The file just written and the nearest ESLint or Stylelint config",
    writes: `${LOG}. Runs the repo's own installed \`eslint\` or \`stylelint\`; changes no files`,
    network: "None (the repo's linter runs locally)",
  },
  "filter-test-output.sh": {
    does: "Trims long test-run output to the failures and the summary, to save tokens",
    reads: "The Bash command and its output (from the hook input)",
    writes: `${LOG}. Replaces what Claude sees of a long test log; the log itself is untouched`,
    network: "None",
  },
};

const cell = (text) => String(text).replaceAll("|", "\\|").replaceAll("\n", " ");

export const hookTable = () => [
  "| Hook | Fires | What it does | Reads | Writes | Network | Secrets |",
  "| --- | --- | --- | --- | --- | --- | --- |",
  ...hookList().map(({ event, matcher, script }) => {
    const facts = HOOK_FACTS[script];
    return `| \`${script}\` | ${event}${matcher === "(every)" ? "" : ` (${cell(matcher)})`} | ${cell(facts.does)} | ${cell(facts.reads)} | ${cell(facts.writes)} | ${cell(facts.network)} | None |`;
  }),
];

const list = (items) => (items.length > 0 ? items.map((item) => `\`${item}\``).join(", ") : "none");

/** The PR body, from the plan that was written and the labels that were created. */
export const prBody = ({ plan, labelsCreated = [], labelsReused = [] }) => {
  const merged = plan.entries.filter((entry) => entry.action === "merge");
  const skipped = plan.entries.filter((entry) => entry.action === "skip");
  const removed = plan.entries.filter((entry) => entry.action === "remove");
  const written = plan.entries.filter((entry) => ["create", "update"].includes(entry.action));
  return [
    `Adds the BEhive Tech agent team (${PACKAGE_NAME} ${plan.version}) to this repo's \`.claude/\` folder: ${agentNames().length} agents, ${skillNames().length} skills and ${hookList().length} hooks that work through GitHub issues up to a reviewed pull request. Opened by \`npx ${PACKAGE_NAME} init\`.`,
    "",
    "### What this changes",
    `- Adds or updates ${written.length} files, all inside the team's own folders: \`${AGENTS_DIR}/\`, \`.claude/skills/bht-*/\` and \`${NS}/\`. Nothing outside \`.claude/\` is touched.`,
    ...merged.map((entry) => `- \`${entry.path}\`: ${entry.why}.`),
    ...(removed.length > 0 ? [`- Removes ${removed.length} of the team's own files that the new release no longer ships: ${list(removed.map((entry) => entry.path))}.`] : []),
    ...(skipped.length > 0 ? [`- Left alone, because they're yours: ${list(skipped.map((entry) => entry.path))}.`] : []),
    `- Coding standards load from \`${NS}/STANDARDS.md\` through \`.claude/CLAUDE.md\`. The root \`CLAUDE.md\` is not changed.`,
    "",
    "### Hooks",
    "Every hook runs through `.claude/bht/scripts/run-hook.sh`, which logs each run and fails closed: when a hook script is missing, crashes, can't write its log, or python3 isn't installed, the lint-config guard (PreToolUse) blocks the edit instead of letting it through, and the other hooks, which run after the fact, hand the error to Claude. A hook that times out is cut off by Claude Code, which lets the action through. Every hook needs python3 to read its input.",
    "",
    ...hookTable(),
    "",
    "No hook needs a secret, token or environment variable. The agents themselves use `gh` with your own sign-in when you ask them to work an issue.",
    "",
    "### Repo setup, only when you run it",
    `\`/${SKILL_PREFIX}setup-project\` sets up the repo itself, outside the team's own folders, and runs only when someone types it: Claude can't start that skill on its own. It is a conversation and runs no script: it reads the repo, asks what it could not read, and writes the repo profile (\`.claude/bht-profile.json\`) only after showing it and getting your yes. Then, each shown first and only on your yes, it can create or update the workflow labels on GitHub (a label you already have with the same name gets the team's color and description), add \`.github/ISSUE_TEMPLATE/feature.yml\` unless you already have your own, write the profile's guide (\`.claude/bht-profile.md\`) and, when missing, \`.claude/bht-compliance.md\` and a root \`CLAUDE.md\`, create or link a GitHub Project, add the project sync workflow (\`.github/workflows/bht-project-sync.yml\` and \`.github/bht-project-sync.py\`; it runs only when started by hand or by the agents from a cloud session, and needs a \`BHT_PROJECT_TOKEN\` secret you add yourself), create \`dev\` and \`staging\` branches, add the \`@behivetech\` base packages, and add Vercel and QA files (\`vercel.json\`, \`.github/workflows/deploy.yml\`, QA notes). None of it is in this pull request.`,
    "",
    "### GitHub labels",
    `Labels live in GitHub, not in this PR, so reverting it won't remove them. Created by init: ${list(labelsCreated)}. Already there and reused: ${list(labelsReused)}.`,
    "",
    "### Uninstall",
    `Revert this commit. To also remove the labels init created, delete them under Issues > Labels. The two per-computer markers live in \`~/.claude/bht-team/\` and can be deleted.`,
    "",
    "### After merging",
    `Run \`npx ${PACKAGE_NAME} verify\`, then follow \`${NS}/GETTING-STARTED.md\`.`,
  ].join("\n");
};
