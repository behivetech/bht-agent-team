// The pull request body `agent-team init` opens: the security review packet. A lead or CTO should be
// able to read it and say yes without opening the diff: every hook, when it fires, what it reads and
// writes, whether it touches the network, which secrets it expects, and how to take it all out again.
import { AGENTS_DIR, LOG_DIR, NS, PACKAGE_NAME, SKILL_PREFIX, agentNames, hookList, skillNames } from "./team.mjs";

const LOG = `\`${LOG_DIR}/hooks.log\` (one line per run: time, hook, event, tool, file path, exit status; gitignored)`;
const PROFILE = "`.claude/bht-profile.json`";

/** What each hook script does, reads and writes. A hook in hooks/hooks.json without an entry here fails the tests. */
export const HOOK_FACTS = {
  "welcome-once.sh": {
    does: "Asks Claude to show the welcome walkthrough once per computer",
    reads: "The `CI`, `CLAUDE_CODE_REMOTE`, `CLAUDE_CONFIG_DIR` and `HOME` environment variables",
    writes: `\`bht-team/welcome-shown\` (a timestamp) in \`$CLAUDE_CONFIG_DIR\`, else \`~/.claude\`, outside the repo; ${LOG}`,
    network: "None",
  },
  "guard-lint-config.sh": {
    does: `Once the repo is set up for the team (${PROFILE} exists), blocks edits to lint and formatter config, and to ${PROFILE} itself (its \`commands.lintFile\` is a command the lint hook runs), so an agent can't loosen a rule to get green. Before that it does nothing`,
    reads: `The path of the file about to be edited (from the hook input), whether ${PROFILE} exists, and \`BHT_ALLOW_LINT_CONFIG\` (set to 1, it lifts the guard on purpose)`,
    writes: LOG,
    network: "None",
  },
  "guard-subagent-posts.sh": {
    does: "Inside a subagent only (the main session is never touched, and it needs no profile): blocks posting a review or a verdict comment, and writing a gate label (design-approved, contract-approved) or a QA verdict label, by `gh`, an API call or a GitHub tool. For the builders (backend, frontend) it blocks every other write to GitHub too. A guardrail, not a wall: a builder runs Bash as the person who holds the GitHub sign-in",
    reads: "The tool name and its input (the Bash command, or a GitHub tool's input) and `agent_id`, `agent_type` and `cwd` from the hook input, and a body file a `gh` command names",
    writes: LOG,
    network: "None",
  },
  "lint-on-write.sh": {
    does: `Runs the repo's own lint command (\`commands.lintFile\` in ${PROFILE}) on each file right after it is written and hands problems back to the agent. It reads the command from the profile on the base branch as git has it fetched (the remote's default branch as recorded in \`refs/remotes/origin/HEAD\`, with no network call and no lazy fetch; a missing one is never guessed); on a disk whose file names are not compared byte for byte (macOS, Windows) with git's default ref files, a branch that differs from the base branch only in case can replace the local \`origin/main\` once fetched, which \`git refs migrate --ref-format=reftable\` (git 2.46 or later, optional) closes, and it needs git 2.38 or later and runs it only when ${PROFILE} on disk is the same text, so a new or changed command takes effect once it is merged there and fetched. Only the command's text is tied to the base branch: the linter, its config and any program the command runs are the checked-out branch's; it runs nothing when ${PROFILE} or \`.claude\` is a symlink, git is missing, or there is no recorded default branch (it says to run \`git remote set-head origin --auto\`) (it logs one line and the edit goes through). With no profile or no such command it does nothing`,
    reads: `The path of the file just written (from the hook input), ${PROFILE} and its copy on the base branch (read with local \`git\` commands: \`symbolic-ref\`, \`show-ref\`, \`for-each-ref\`, \`rev-parse\`, \`cat-file\`)`,
    writes: `${LOG}. Runs the command the profile names, from the repo's root folder, with the file's path as one argument; the hook itself changes no files`,
    network: "None of its own (the repo's lint command runs locally)",
  },
  "filter-test-output.sh": {
    does: `Once the repo is set up for the team, trims the long output of a test run that ended with exit 0 to its failure lines and its summary, to save tokens. Before that it does nothing`,
    reads: `The Bash command and its output (from the hook input), and whether ${PROFILE} exists`,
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
  const removed = plan.entries.filter((entry) => entry.action === "remove" && !entry.old);
  const old = plan.entries.filter((entry) => entry.action === "remove" && entry.old);
  const oldFolder = old.filter((entry) => entry.path.startsWith(".claude/bht-team/"));
  const written = plan.entries.filter((entry) => ["create", "update"].includes(entry.action));
  return [
    `Adds the BEhive Tech agent team (${PACKAGE_NAME} ${plan.version}) to this repo's \`.claude/\` folder: ${agentNames().length} agents, ${skillNames().length} skills and ${hookList().length} hooks that work through GitHub issues up to a reviewed pull request. Opened by \`npx ${PACKAGE_NAME} init\`.`,
    "",
    "### What this changes",
    `- Adds or updates ${written.length} files, all inside the team's own folders: \`${AGENTS_DIR}/\`, \`.claude/skills/bht-*/\` and \`${NS}/\`. Outside \`.claude/\` only \`.mcp.json\` (the bht-cli server entry) and, in a repo that uses Prettier, \`.prettierignore\` get lines added; nothing else is touched. In the files it shares with you (\`.claude/settings.json\`, \`.mcp.json\`) only the team's own entries are inserted, in place: every other byte of the file stays, and a file init cannot place an entry in is left alone.`,
    ...merged.map((entry) => `- \`${entry.path}\`: ${entry.why}.`),
    ...(removed.length > 0 ? [`- Removes ${removed.length} of the team's own files that the new release no longer ships: ${list(removed.map((entry) => entry.path))}.`] : []),
    ...(old.length > 0 ? [`- Removes the old vendor script's copy of the team, so the agents and hooks do not load twice: ${old.length} files (${oldFolder.length} in \`.claude/bht-team/\`, ${old.length - oldFolder.length} bare-named agent and skill files the old script wrote), and the old copy's hook entries in \`.claude/settings.json\` and its \`.prettierignore\` line.`] : []),
    ...((plan.left ?? []).length > 0 ? [`- Left for you to check, not deleted, because init was not sure they are the old script's: ${list(plan.left.map((entry) => entry.path))}.`] : []),
    ...(skipped.length > 0 ? [`- Left alone, because they're yours: ${list(skipped.map((entry) => entry.path))}.`] : []),
    `- Coding standards load from \`${NS}/STANDARDS.md\` through \`.claude/CLAUDE.md\`. The root \`CLAUDE.md\` is not changed.`,
    "",
    "### Hooks",
    "The hooks are POSIX shell scripts that need a shell with its standard tools (awk among them) and nothing else: no python3, node, jq or package manager. Each runs through `.claude/bht/scripts/run-hook.sh`, which logs each run. Until the repo is set up for the team (`.claude/bht-profile.json` exists, written by the setup step below) the lint-config guard, the lint hook and the test-log hook do nothing. After that the guard fails closed: when its script is missing or breaks, or it cannot read which file an edit is for, it blocks the edit and names the override (`BHT_ALLOW_LINT_CONFIG=1`), because a guard that fails open is no guard. The other hooks fail open: when one breaks it logs one line and lets the action through, because a hook that can only break must not stop the work. The subagent guard blocks too, but only inside a subagent and in every repo (it needs no profile): when its script is missing or breaks it lets the call through, because a guard that broke would otherwise stop every shell command in the repo. A hook that Claude Code cannot start, or cuts off at its time limit, lets the action through.",
    "",
    ...hookTable(),
    "",
    "No hook needs a secret, token or environment variable. The agents themselves use `gh` with your own sign-in when you ask them to work an issue.",
    "",
    "### The bht-cli server",
    `\`.mcp.json\` gets one server entry, \`bht-cli\` (your other servers stay as they are). It runs \`${NS}/mcp/bin/bht-cli.sh\`, which starts the committed bundle \`${NS}/mcp/bundle/index.js\` with the node already on the computer: no install, no download. The agents use its tools for GitHub (issues, labels, pull request context, reviews, the Codex second opinion). It uses \`GH_TOKEN\` or \`GITHUB_TOKEN\` when set, else your own \`gh\` sign-in, writes nothing in the repo, and talks only to GitHub (and to Codex when the repo's profile names it as the second opinion).`,
    "",
    "### Repo setup, only when you run it",
    `\`/${SKILL_PREFIX}setup-project\` sets up the repo itself, outside the team's own folders, and runs only when someone types it: Claude can't start that skill on its own. It is a conversation and runs no script: it reads the repo, asks what it could not read, and writes the repo profile (\`.claude/bht-profile.json\`) only after showing it and getting your yes. Then, each shown first and only on your yes, it can create or update the workflow labels on GitHub (a label you already have with the same name gets the team's color and description), add \`.github/ISSUE_TEMPLATE/feature.yml\` unless you already have your own, write the profile's guide (\`.claude/bht-profile.md\`) and, when missing, \`.claude/bht-compliance.md\` and a root \`CLAUDE.md\`, create or link a GitHub Project, add the project sync workflow (\`.github/workflows/bht-project-sync.yml\` and \`.github/bht-project-sync.py\`; it runs only when started by hand or by the agents from a cloud session, and needs a \`BHT_PROJECT_TOKEN\` secret you add yourself), create \`dev\` and \`staging\` branches, add the \`@behivetech\` base packages, and add Vercel and QA files (\`vercel.json\`, \`.github/workflows/deploy.yml\`, QA notes). None of it is in this pull request.`,
    "",
    "### GitHub labels",
    `Labels live in GitHub, not in this PR, so reverting it won't remove them. Created by init: ${list(labelsCreated)}. Already there and reused: ${list(labelsReused)}.`,
    "",
    "### Uninstall",
    `Revert this commit. To also remove the labels init created, delete them under Issues > Labels. The per-computer marker of the welcome lives in \`~/.claude/bht-team/\` and can be deleted.`,
    "",
    "### After merging",
    `Run \`npx ${PACKAGE_NAME}@${plan.version} verify\`, then follow \`${NS}/GETTING-STARTED.md\`.`,
  ].join("\n");
};
