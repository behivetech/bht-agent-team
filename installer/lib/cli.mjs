// `npx @behivetech/agent-team <command>`: the command line itself. Each command is a function that
// takes the parsed flags and the `system` (so tests can fake the terminal, the file system and every program).
import { join } from "node:path";
import { recordAnswers } from "./claude-md.mjs";
import { pinPlugin, releaseRef } from "./plugin.mjs";
import { describeFailure, findRepo, inspectStack, runChecks } from "./preflight.mjs";
import { askAll, terminalAsk } from "./questions.mjs";
import { CONTACT, MARKETPLACE, PACKAGE_ROOT, PLUGIN, system as realSystem } from "./run.mjs";
import { packageVersion, update, writeMarker } from "./update.mjs";

const HELP = `The BEhive Tech agent team: a team of AI agents for Claude Code that works through GitHub issues.

Usage:
  npx @behivetech/agent-team init [--vendor] [--yes]
  npx @behivetech/agent-team@latest update
  npx @behivetech/agent-team --version

init      Checks this computer, asks a few setup questions (each one explained first), installs the
          plugin into Claude Code and sets up the repository in the current folder.
  --vendor  Also copy the team into this repo's .claude/ folder, staged for commit. Needed for
            repos that run in Claude Code cloud sessions, which don't load plugins from your computer.
  --yes     Ask nothing. Every question is left for your first Claude Code session to ask.

update    Shows what's new since the release you have, then updates the plugin, this repo's own copy
          of the team if it carries one, and the repo's setup, without overwriting anything you set.
          Nothing updates unless you run this.

${CONTACT}`;

const WHAT_IS_LEFT = {
  stack: "the stack for the new app",
  figma: "the design step (Figma)",
  qa: "the QA agent",
  hosting: "hosting",
  registry: "your own component registry",
};

/** Whether an answer still needs the first session: "later", or a "yes" that a guide has to walk through. */
const needsSession = (key, answer) => answer === "later" || answer === "yes" || answer === "vercel";

const parse = (argv) => {
  const flags = new Set(argv.filter((arg) => arg.startsWith("-")));
  const [command = "help"] = argv.filter((arg) => !arg.startsWith("-"));
  return {
    command: flags.has("--version") || flags.has("-v") ? "version" : flags.has("--help") || flags.has("-h") ? "help" : command,
    vendor: flags.has("--vendor"),
    yes: flags.has("--yes") || flags.has("-y"),
  };
};

const stop = (system, text) => {
  system.error(text);
  return 1;
};

/** Quote a path for a command the user copies, when it holds anything a shell would split or expand. */
const quote = (path) => (/^[\w@%+=:,./-]+$/.test(path) ? path : `'${path.replaceAll("'", "'\\''")}'`);

const init = async (flags, system) => {
  if (system.platform === "win32") {
    // Without a shell, Node can't find npm's .cmd shims, and `bash` may be WSL's: every check would mislead.
    return stop(system, `agent-team stopped: the installer runs on macOS, Linux, or Windows inside WSL. Open a WSL terminal (https://learn.microsoft.com/windows/wsl/install), go to this repo there, and run the same command again.\n\n${CONTACT}`);
  }
  const checks = runChecks(system);
  const found = checks.ok ? findRepo(system, system.cwd) : null;
  let code = 0;
  if (!checks.ok) {
    code = stop(system, describeFailure(system, checks.failure));
  } else if (!found.ok) {
    code = stop(system, describeFailure(system, { name: "This repository", ...found }));
  } else {
    code = await install(flags, system, checks.notes, found);
  }
  return code;
};

const install = async (flags, system, notes, { root, repo }) => {
  const { log } = system;
  const stack = inspectStack(system, root);
  if (stack.otherManager) {
    const { name, evidence } = stack.otherManager;
    return stop(system, `agent-team stopped: this repo uses ${name} (${evidence}). The agent team works only in pnpm repos.\n\nTo switch: run \`pnpm import\` (it reads your current lockfile and writes pnpm-lock.yaml), delete the old lockfile, set "packageManager": "pnpm@<version>" in package.json (\`pnpm --version\` prints it), run \`pnpm install\`, commit, then run this again.\n\n${CONTACT}`);
  }
  log(`Setting up the agent team for ${repo} (${root}).`);
  [...notes, ...stack.warnings].forEach((line) => log(`Note: ${line}`));

  const skip = flags.yes || !system.interactive;
  if (skip) {
    log("Asking nothing now: your first Claude Code session asks each setup question, with its guide.");
  }
  const answers = await askAll({ ask: system.ask, log, isNew: stack.isNew, skip });

  const version = packageVersion(system);
  log(`\nInstalling the plugin into Claude Code (release ${releaseRef(version)})...`);
  const pinned = pinPlugin(system, version);
  if (pinned.note) {
    log(pinned.note);
  }
  let code = 0;
  if (pinned.failed === "remove" || pinned.failed === "add") {
    code = stop(system, `agent-team stopped: Claude Code could not add the ${MARKETPLACE} marketplace at release ${releaseRef(version)}; its message is above. Check that this computer can reach github.com.\n\n${CONTACT}`);
  } else if (pinned.failed === "install") {
    code = stop(system, `agent-team stopped: Claude Code could not install ${PLUGIN}; its message is above.\n\n${CONTACT}`);
  } else if (system.passthrough("bash", [join(PACKAGE_ROOT, "scripts", "setup-project.sh"), repo, root]).status !== 0) {
    // setup-project.sh prints what went wrong, the guide for it and the contact line itself.
    code = 1;
  } else {
    code = finish(flags, system, answers, { root, repo, isNew: stack.isNew });
  }
  return code;
};

const finish = (flags, system, answers, { root, repo, isNew }) => {
  const { log } = system;
  const path = join(root, "CLAUDE.md");
  const { text, recorded } = system.exists(path) ? recordAnswers(system.read(path), answers) : { text: "", recorded: [] };
  if (recorded.length > 0) {
    system.write(path, text);
    log(`Recorded in CLAUDE.md: ${recorded.map((key) => WHAT_IS_LEFT[key]).join(", ")}. (Setup's summary above was printed before these answers were saved, so it may still list them as open.)`);
  }

  let code = 0;
  if (flags.vendor) {
    log("\nCopying the team into this repo's .claude/ folder (--vendor)...");
    const vendored = system.passthrough("bash", [join(PACKAGE_ROOT, "scripts", "vendor-into-repo.sh"), root]).status === 0;
    const staged = vendored && system.capture("git", ["-C", root, "add", "--", ".claude", ".mcp.json", ...(system.exists(join(root, ".prettierignore")) ? [".prettierignore"] : [])]).status === 0;
    if (!vendored) {
      code = stop(system, `agent-team stopped: the team could not be copied into the repo; the lines above say why.\n\n${CONTACT}`);
    } else {
      log(staged ? "The copy is staged. Review it with `git status`, then commit it." : "The copy is in place, but `git add` failed: add .claude and .mcp.json yourself, then commit.");
    }
  }

  if (code === 0) {
    writeMarker(system, packageVersion(system));
    const left = Object.entries(answers).filter(([key, answer]) => needsSession(key, answer) && !recorded.includes(key)).map(([key]) => WHAT_IS_LEFT[key]);
    log("\nDone. The plugin is installed and this repo is set up.");
    if (isNew) {
      const hasStarter = system.capture("npm", ["view", "create-bht-app", "version"]).status === 0;
      log(
        hasStarter
          ? "This repo has no app yet. `npx create-bht-app <folder>` builds a Next.js and Turborepo app set up for the team; your first session can run it with you."
          : "This repo has no app yet. Your first session can scaffold one with you from the official Turborepo starter (`pnpm dlx create-turbo@latest`).",
      );
      log("For a repo that will hold a component registry instead, the starter is `npx create-bht-component-registry <folder>`.");
    }
    if (answers.hosting === "vercel") {
      log("For Vercel, also add the Vercel plugin to Claude Code (type /plugin in a session, open Discover and search for Vercel): the agents then use its deploy, environment-variable and CLI skills.");
    }
    log("\nNext:");
    log("  1. Open Claude Code in this folder (the Claude desktop app's Code tab, VS Code, or `claude` in a terminal).");
    log("  2. Your first session opens a short welcome that explains the team and what to try first.");
    const where = flags.vendor
      ? `Run /bht-team:setup-project ${repo} ${quote(root)} from a session opened in another folder (this repo now carries its own copy of the team, so the plugin is off inside it)`
      : `Run /bht-team:setup-project ${repo} there`;
    log(`  3. ${where} to finish setup${left.length > 0 ? `: ${left.join(", ")}, and your GitHub Project` : " (your GitHub Project and the repo's details)"}.`);
    log(`\n${CONTACT}`);
  }
  return code;
};

const COMMANDS = {
  init,
  update,
  help: async (_flags, system) => {
    system.log(HELP);
    return 0;
  },
  version: async (_flags, system) => {
    system.log(packageVersion(system));
    return 0;
  },
};

export const main = async (argv, overrides = {}) => {
  const system = { ...realSystem, cwd: process.cwd(), interactive: Boolean(process.stdin.isTTY), ask: terminalAsk, ...overrides };
  const flags = parse(argv);
  const command = COMMANDS[flags.command];
  return command ? command(flags, system) : stop(system, `Unknown command "${flags.command}".\n\n${HELP}`);
};
