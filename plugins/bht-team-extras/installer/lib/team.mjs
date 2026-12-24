// What `agent-team init` copies into a repo: the agents, skills, hook scripts and templates from this
// package, renamed into the plugin's own namespace, plus the generated docs and the hook entries.
// Everything here is pure: it reads only this package's own files, never the user's repo.
import { createHash } from "node:crypto";
import { existsSync, readdirSync, readFileSync, statSync } from "node:fs";
import { join } from "node:path";
import { CORE_ROOT, EXTRAS_ROOT } from "./run.mjs";

export const PACKAGE_NAME = "@behivetech/agent-team";
/** Everything the plugin owns sits under these, so it can't collide with the user's own files. */
export const NS = ".claude/bht";
export const AGENTS_DIR = ".claude/agents/bht";
export const SKILL_PREFIX = "bht-";
export const MANIFEST = `${NS}/manifest.json`;
export const LOG_DIR = `${NS}/logs`;
export const HOOK_RUNNER = `${NS}/scripts/run-hook.sh`;
export const IMPORT_LINE = "@bht/STANDARDS.md";
export const GITIGNORE_LINE = "bht/logs/";

/** The bht-cli server's entry in .mcp.json: the launcher the copy carries. */
export const MCP_SERVER = { command: "bash", args: [`\${CLAUDE_PROJECT_DIR:-.}/${NS}/mcp/bin/bht-cli.sh`], timeout: 660000 };
/** What Prettier is told to leave alone: everything in the repo that is the team's generated copy. */
export const PRETTIER_IGNORE = [`${NS}/`, `${AGENTS_DIR}/`, `.claude/skills/${SKILL_PREFIX}*/`];

/** Every skill is copied, setup-project included: the copied team points to it whenever a repo setting is missing. */
const LEFT_OUT_SKILLS = new Set();
// Files a script reads from its own folder: copied as they are, not rewritten and not executable.
const DATA_FILES = new Set(["codex-seccomp.json"]);
/**
 * Scripts of the plugin that a repo's copy does not carry. The update notice needs python3 and the network, and the hook
 * entry that ran it is gone since 3.0.0, so in a copy nothing would run it: a script nothing runs is not copied.
 * (The extras plugin still ships it, unhooked, for a computer that wires it by hand.)
 */
export const NOT_COPIED = new Set(["update-notice.sh", "update-notice.py"]);

/** A path the team may own: relative, inside one of its own folders, with no way out of them. */
export const isTeamPath = (path) =>
  typeof path === "string" &&
  !path.includes("\\") &&
  !path.startsWith("/") &&
  path.split("/").every((part) => part !== "" && part !== "." && part !== "..") &&
  (path.startsWith(`${AGENTS_DIR}/`) || path.startsWith(`.claude/skills/${SKILL_PREFIX}`) || path.startsWith(`${NS}/`));

export const sha256 = (text) => createHash("sha256").update(text).digest("hex");

const walk = (dir, prefix = "", { hidden = false } = {}) =>
  readdirSync(join(dir, prefix))
    .filter((name) => !name.startsWith(".") || (hidden && name !== ".DS_Store"))
    .sort()
    .flatMap((name) => {
      const rel = prefix ? `${prefix}/${name}` : name;
      return statSync(join(dir, rel)).isDirectory() ? walk(dir, rel, { hidden }) : [rel];
    });

const own = (path) => readFileSync(join(CORE_ROOT, path), "utf8");
/** A file of the extras plugin: its scripts and its skill. */
const extra = (path) => readFileSync(join(EXTRAS_ROOT, path), "utf8");

/** Plugin-only names and paths, rewritten for a repo's own copy. */
export const rewrite = (text) =>
  text
    .replaceAll("mcp__plugin_bht-team-extras_bht-cli__", "mcp__bht-cli__")
    .replaceAll("bht-team-extras:", SKILL_PREFIX)
    .replaceAll("bht-team:", SKILL_PREFIX)
    .replaceAll("${CLAUDE_PLUGIN_ROOT}", `\${CLAUDE_PROJECT_DIR}/${NS}`);

/** The frontmatter `name:` gets the prefix too: Claude Code names agents and skills only by it. */
const renamed = (text) => {
  const end = text.startsWith("---\n") ? text.indexOf("\n---", 4) : -1;
  return end === -1 ? text : text.slice(0, end).replace(/^name:\s*(\S+)\s*$/m, (_line, name) => `name: ${SKILL_PREFIX}${name.replace(/^bht-/, "")}`) + text.slice(end);
};

/** `name` from a markdown file's frontmatter, or null. */
export const frontmatterField = (text, field) => {
  const end = text.startsWith("---\n") ? text.indexOf("\n---", 4) : -1;
  const match = end === -1 ? null : new RegExp(`^${field}:\\s*(.+?)\\s*$`, "m").exec(text.slice(4, end));
  return match ? match[1].replace(/^["']|["']$/g, "") : null;
};

export const agentNames = () => walk(join(CORE_ROOT, "agents")).filter((file) => file.endsWith(".md")).map((file) => `${SKILL_PREFIX}${file.replace(/\.md$/, "")}`);
const skillsIn = (root) =>
  readdirSync(join(root, "skills"))
    .filter((name) => !LEFT_OUT_SKILLS.has(name) && statSync(join(root, "skills", name)).isDirectory())
    .sort();
/** The core plugin's skills, then the extras plugin's (its `extras-scripts` skill names the scripts this copy carries). */
export const skillNames = () => [...skillsIn(CORE_ROOT), ...skillsIn(EXTRAS_ROOT)].map((name) => `${SKILL_PREFIX}${name}`);

/** The hook script a plugin hook command runs, e.g. "guard-lint-config.sh". */
const scriptOf = (command) => (/scripts\/([\w.-]+)"?\s*$/.exec(command) ?? [])[1] ?? null;

/**
 * The hook entries for the repo's .claude/settings.json: the plugin's hooks.json, each command run
 * through run-hook.sh, which logs each run. `sh`, not `bash`: the hooks are POSIX scripts, and `sh` is
 * what Claude Code starts a hook with, so the entry asks for nothing a session does not have.
 */
export const hookGroups = () => {
  const { hooks } = JSON.parse(own("hooks/hooks.json"));
  return Object.fromEntries(
    Object.entries(hooks).map(([event, groups]) => [
      event,
      groups.map((group) => ({
        ...group,
        hooks: group.hooks.map((hook) => ({
          ...hook,
          command: `sh "$CLAUDE_PROJECT_DIR/${HOOK_RUNNER}" ${scriptOf(hook.command)}`,
        })),
      })),
    ]),
  );
};

/** Every hook as { event, matcher, script }, in the order Claude Code lists them. */
export const hookList = () =>
  Object.entries(JSON.parse(own("hooks/hooks.json")).hooks).flatMap(([event, groups]) =>
    groups.flatMap((group) => group.hooks.map((hook) => ({ event, matcher: group.matcher ?? "(every)", script: scriptOf(hook.command), statusMessage: hook.statusMessage ?? null }))),
  );

export const labels = () => JSON.parse(own("templates/labels.json"));

/**
 * The label state machine, as the walks a sample issue takes. `verify` walks them; ISSUE-WORKFLOW.md
 * prints them. Each step is the label set the issue carries after the move, and who makes the move.
 */
export const WALKS = [
  {
    name: "No gates",
    steps: [
      { labels: ["ready"], by: "planning (plan-feature, refine-issue)" },
      { labels: ["ready", "in-progress"], by: "work-issue claims it; builders push and return, work-issue opens the draft PR, and it is reviewed privately" },
      { labels: ["in-review"], by: "work-issue, after a clean review, when it marks the draft PR ready (where it cannot, you mark it ready)" },
      { labels: [], closed: true, by: "you, by merging the PR (its closing line, `Closes #n` on GitHub)" },
    ],
  },
  {
    name: "Contract gate",
    steps: [
      { labels: ["needs-contract"], by: "planning" },
      { labels: ["needs-contract", "in-progress"], by: "backend claims it and drafts the contract PR" },
      { labels: ["contract-review"], by: "backend, at its handoff" },
      { labels: ["contract-review", "contract-approved"], by: "you, after reading the contract PR" },
      { labels: ["contract-approved", "in-progress"], by: "work-issue builds on the approved contract" },
      { labels: ["contract-approved", "in-review"], by: "work-issue, after a clean review, when it marks the PR ready (where it cannot, you mark it ready)" },
      { labels: [], closed: true, by: "you, by merging the PR" },
    ],
  },
  {
    name: "Design gate (the ux agent designs)",
    steps: [
      { labels: ["needs-design"], by: "planning" },
      { labels: ["needs-design", "in-progress"], by: "ux claims it and designs in Figma" },
      { labels: ["design-review"], by: "ux, at its handoff" },
      { labels: ["design-review", "design-approved"], by: "you, after reviewing the frames" },
      { labels: ["design-review", "design-approved", "in-progress"], by: "work-issue builds to the approved frames (design-review stays on the issue; design-approved is what counts)" },
      { labels: ["design-review", "design-approved", "in-review"], by: "work-issue, after a clean review, when it marks the PR ready (where it cannot, you mark it ready)" },
      { labels: [], closed: true, by: "you, by merging the PR" },
    ],
  },
];

const issueWorkflow = () => {
  const rows = labels().map((label) => `| \`${label.name}\` | ${label.description}${label.humanOnly ? " (yours only)" : ""} |`);
  const walks = WALKS.map(
    (walk) => `### ${walk.name}\n\n${walk.steps.map((step, at) => `${at + 1}. ${step.closed ? "closed" : step.labels.map((name) => `\`${name}\``).join(" + ")}: ${step.by}`).join("\n")}`,
  );
  return `# Issue workflow

The agent team's status board is the statuses on each issue (labels on a GitHub issue, or the tracker's own). Every agent reads them to pick its
next step and keeps them true as it works. \`npx ${PACKAGE_NAME}@<version> verify\` walks a sample issue through
the paths below. The full rules are in the \`${SKILL_PREFIX}issue-spec\` skill.

## Labels

| Label | Meaning |
| --- | --- |
${rows.join("\n")}

## Paths

${walks.join("\n\n")}

## Rules

- Gates run in parallel; nothing is built until every gate on the issue is approved.
- \`design-approved\` and \`contract-approved\` are yours: an agent adds one only when you ask it to in so many words.
- A pull request opens as a draft once the build is pushed, is reviewed privately, is marked ready only after a clean review, and only you merge it.
- \`blocked\` replaces \`in-progress\` the moment work can't go on, with a handoff comment saying why.
`;
};

const standards = () => {
  const text = own("skills/coding-standards/SKILL.md");
  const end = text.indexOf("\n---", 4);
  return `<!-- Copied from the ${SKILL_PREFIX}coding-standards skill by ${PACKAGE_NAME} init. Refreshed by init --update; edit your own rules in .claude/CLAUDE.md or the root CLAUDE.md instead. -->\n${rewrite(text.slice(end + 4).replace(/^\n+/, "\n"))}`;
};

/** `version` is the release being installed: the verify command names it exactly (the docs, which have no version, say `<version>`). */
export const gettingStarted = (version = "<version>") => `# Getting started with the agent team

The BEhive Tech agent team is in this repo's \`.claude/\` folder. Once the pull request that added it is
merged, try these in order.

1. Check that it works. In a terminal, in this repo:

   \`\`\`
   npx ${PACKAGE_NAME}@${version} verify
   \`\`\`

2. Open Claude Code in this folder (the Claude desktop app's Code tab, VS Code, or \`claude\` in a
   terminal). The first session on a computer opens a short welcome; type this to see it any time:

   \`\`\`
   /${SKILL_PREFIX}welcome
   \`\`\`

3. Once per repo, set it up in a short conversation. It reads what the repo already shows, asks only
   what it could not read (the branch flow, the data the repo handles, design, QA, hosting), explaining
   each one, and writes the repo profile on your yes. Then, each shown first, it creates the workflow
   labels, the issue template and a starter \`CLAUDE.md\` if there is none, and asks which GitHub
   Project the repo plans in:

   \`\`\`
   /${SKILL_PREFIX}setup-project <owner>/<repo>
   \`\`\`

   Setup ends by putting the files it wrote on a branch of its own and opening a pull request for
   you; merging it is your step. Run it again whenever the team says a
   setting is missing, or the repo's scripts, branches or tools change.

4. Plan a first small piece of work as a GitHub issue:

   \`\`\`
   /${SKILL_PREFIX}plan-feature <one sentence on a small change you want>
   \`\`\`

5. Let the team build it, up to a reviewed pull request for you to merge:

   \`\`\`
   /${SKILL_PREFIX}work-issue <the issue number>
   \`\`\`

6. Any time, see where everything stands:

   \`\`\`
   /${SKILL_PREFIX}status
   \`\`\`

7. Optional, a second line of defense: make Claude Code ask before any raw call that writes GitHub
   labels. The team writes labels through a script that refuses the human-only gate labels
   (\`design-approved\`, \`contract-approved\`); these rules, in \`.claude/settings.json\`, are a second line
   that asks about the common raw forms. They leave paths uncovered: a script file that calls the API, a body
   read from a file, the attached short form (-l<label>), a gh alias, an absolute path to gh, and the connector:

   \`\`\`
   "permissions": { "ask": [
     "Bash(gh api *issues/*/labels*)", "Bash(gh api *labels[]*)", "Bash(gh api *graphql*)",
     "Bash(gh issue create *label*)", "Bash(gh issue edit *label*)", "Bash(gh * -l *)",
     "Bash(gh pr create *label*)", "Bash(gh pr edit *label*)"
   ] }
   \`\`\`

How issues move is in \`.claude/bht/ISSUE-WORKFLOW.md\`. Hook activity is logged to
\`.claude/bht/logs/hooks.log\` (not committed). To update the team later, run
\`npx ${PACKAGE_NAME}@<newest version> init --update\`; it opens a pull request too. Name the exact
version, never \`@latest\`, and check where it came from first (\`docs/updating.md\` in the plugin's repository: \`npm audit signatures\`,
the tag on \`main\`); \`--dry-run\` runs the downloaded code too. \`<version>\` is the one in \`.claude/bht/manifest.json\`. If this computer also has the
bht-team plugin installed, turn the plugin off for this repo (\`/plugin\`) so the hooks don't run twice.

Stuck? BEhive Tech can help: https://www.behivetech.com/contact
`;

/**
 * Every file the plugin owns in the repo, as { path, content, executable }, paths relative to the
 * repo root. The manifest (written last, by the plan) is not in this list.
 */
export const teamFiles = (version = "<version>") => {
  const agents = walk(join(CORE_ROOT, "agents"))
    .filter((file) => file.endsWith(".md"))
    .map((file) => ({ path: `${AGENTS_DIR}/${SKILL_PREFIX}${file}`, content: renamed(rewrite(own(`agents/${file}`))) }));
  const skills = skillNames().flatMap((name) => {
    const source = name.slice(SKILL_PREFIX.length);
    const root = existsSync(join(CORE_ROOT, "skills", source)) ? CORE_ROOT : EXTRAS_ROOT;
    return walk(join(root, "skills", source)).map((rel) => {
      const text = readFileSync(join(root, "skills", source, rel), "utf8");
      // SKILL.md and the files it sends the agent to are rewritten for the new names and paths; the setup
      // guides are written for people, name both commands, and are copied as they are.
      const forPeople = rel.startsWith("guides/");
      return { path: `.claude/skills/${name}/${rel}`, content: rel === "SKILL.md" ? renamed(rewrite(text)) : forPeople ? text : rewrite(text) };
    });
  });
  // The hook scripts of the core plugin and the scripts of the extras plugin land in one folder, as before the split.
  const scriptsOf = (root, read) =>
    walk(join(root, "scripts"))
      .filter((file) => !file.includes("/") && !NOT_COPIED.has(file) && (/\.(sh|py)$/.test(file) || DATA_FILES.has(file)))
      .map((file) =>
        DATA_FILES.has(file)
          ? { path: `${NS}/scripts/${file}`, content: read(`scripts/${file}`) }
          : { path: `${NS}/scripts/${file}`, content: rewrite(read(`scripts/${file}`)), executable: true },
      );
  const scripts = [...scriptsOf(CORE_ROOT, own), ...scriptsOf(EXTRAS_ROOT, extra)].sort((a, b) => (a.path < b.path ? -1 : a.path > b.path ? 1 : 0));
  // The bht-cli server: the launcher and the bundle (dist/index.js has every dependency in it, so the copy needs
  // no install). It lands as mcp/bundle/index.js because nearly every repo gitignores dist/; the launcher looks
  // there first. The server finds scripts/ and templates/ beside mcp/, which is the layout here.
  const server = [
    ...walk(join(EXTRAS_ROOT, "mcp", "bin")).map((rel) => ({ path: `${NS}/mcp/bin/${rel}`, content: extra(`mcp/bin/${rel}`), executable: true })),
    { path: `${NS}/mcp/bundle/index.js`, content: extra("mcp/dist/index.js") },
  ];
  // templates/.github (issue forms, workflows) is copied too; under .claude/bht/templates nothing in it runs.
  // /bht-setup-project copies these into the repo itself (CLAUDE.md, the profile guide, the issue form), so
  // they get the same new names as the skills that will read them.
  const templates = walk(join(CORE_ROOT, "templates"), "", { hidden: true }).map((rel) => ({ path: `${NS}/templates/${rel}`, content: rewrite(own(`templates/${rel}`)) }));
  const docs = [
    { path: `${NS}/STANDARDS.md`, content: standards() },
    { path: `${NS}/ISSUE-WORKFLOW.md`, content: issueWorkflow() },
    { path: `${NS}/GETTING-STARTED.md`, content: gettingStarted(version) },
  ];
  return [...agents, ...skills, ...scripts, ...server, ...templates, ...docs];
};
