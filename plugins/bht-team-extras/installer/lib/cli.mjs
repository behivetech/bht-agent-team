// `npx @behivetech/agent-team <command>`: the command line itself. Each command is a function that
// takes the parsed flags and the `system` (so tests can fake the terminal, the file system and every program).
import { init } from "./init.mjs";
import { CONTACT, system as realSystem } from "./run.mjs";
import { terminalAsk } from "./prompt.mjs";
import { packageVersion, update } from "./update.mjs";
import { verify } from "./verify.mjs";

const HELP = `The BEhive Tech agent team: a team of AI agents for Claude Code that works through issues (in pm, GitHub Issues or another tracker) and GitHub pull requests.

Usage:
  npx @behivetech/agent-team@<version> init [--dry-run] [--update] [--branch <name>] [--base <name>] [--vendor-anyway] [--yes]
  npx @behivetech/agent-team@<version> verify [--live]
  npx @behivetech/agent-team@<version> update [--yes] [--branch <name>] [--base <name>]
  npx @behivetech/agent-team@<version> --version

Always name the exact version (the newest tag on main, after the provenance check in docs/updating.md), never
@latest and never no version: npx runs whatever npm serves at that moment, and even --dry-run runs that code.

init      Run inside your repo. Shows every file and line it would add, then, on your yes, copies the
          team into the repo's .claude/ folder (agents, skills, hooks and docs, all under their own
          names, so nothing of yours is overwritten), creates the GitHub labels it needs and opens one
          pull request whose description is the security review.
  --dry-run   Show the changes and stop; nothing is written, committed or created.
  --update    Re-sync the team's own files from this release (yours are never replaced).
  --branch    The branch for the pull request (default: bht/agent-team).
  --base      The branch the pull request goes into (default: branches.base in
              .claude/bht-profile.json, else GitHub's default branch; init asks when a dev branch exists).
  --vendor-anyway  Copy the team even though the bht-team plugin is turned on (init stops otherwise).
  --yes       Confirm without a prompt (for scripts); the changes are still printed first.

verify    Checks a repo's copy of the team: the files, each hook doing its job in a repo set up for
          the team (a broken guard blocking, any other broken hook letting the action through), every
          agent and skill loading, and a sample issue walking the label states.
  --live      Walk a real sample issue in GitHub; it opens one and closes it again.

update    For the bht-team plugin installed in Claude Code: shows what's new, then updates the plugin
          (and bht-team-extras, only when it is already installed) and the repo's setup. The repo's
          changes go on a new branch (bht/agent-team-setup-<version>) as one commit and one pull
          request into the base branch; it asks first, and stops if those files have uncommitted
          changes or gh isn't signed in. A repo that carries its own copy uses init --update instead.

${CONTACT}`;

const KNOWN = new Set(["--dry-run", "--update", "--live", "--branch", "--base", "--vendor-anyway", "--yes", "-y", "--version", "-v", "--help", "-h"]);

/** A flag that takes a value, as `--name value` or `--name=value`: its value, whether it was given, and where its value sits. */
const valued = (argv, name) => {
  const at = argv.indexOf(name);
  const value = at === -1 ? (argv.find((arg) => arg.startsWith(`${name}=`)) ?? "").slice(name.length + 1) : (argv[at + 1] ?? "");
  return { value: value || null, given: at !== -1 || argv.some((arg) => arg.startsWith(`${name}=`)), valueAt: at === -1 ? -1 : at + 1 };
};

const parse = (argv) => {
  const flags = new Set(argv.filter((arg) => arg.startsWith("-")));
  const unknown = [...flags].filter((flag) => !KNOWN.has(flag) && !flag.startsWith("--branch=") && !flag.startsWith("--base="));
  const branch = valued(argv, "--branch");
  const base = valued(argv, "--base");
  const words = argv.filter((arg, index) => !arg.startsWith("-") && index !== branch.valueAt && index !== base.valueAt);
  const [command = "help"] = words;
  return {
    command: flags.has("--version") || flags.has("-v") ? "version" : flags.has("--help") || flags.has("-h") ? "help" : command,
    dryRun: flags.has("--dry-run"),
    update: flags.has("--update"),
    live: flags.has("--live"),
    branch: branch.value,
    branchGiven: branch.given,
    base: base.value,
    baseGiven: base.given,
    vendorAnyway: flags.has("--vendor-anyway"),
    yes: flags.has("--yes") || flags.has("-y"),
    unknown,
  };
};

const stop = (system, text) => {
  system.error(text);
  return 1;
};

const windowsGuard = (command) => async (flags, system) =>
  system.platform === "win32"
    ? // Without a shell, Node can't find npm's .cmd shims, and `bash` may be WSL's: every check would mislead.
      stop(system, `agent-team stopped: the installer runs on macOS, Linux, or Windows inside WSL. Open a WSL terminal (https://learn.microsoft.com/windows/wsl/install), go to this repo there, and run the same command again.\n\n${CONTACT}`)
    : flags.branchGiven && !flags.branch
      ? stop(system, `agent-team stopped: --branch needs a name, as in --branch bht/agent-team.\n\n${CONTACT}`)
      : flags.baseGiven && !flags.base
        ? stop(system, `agent-team stopped: --base needs a name, as in --base dev.\n\n${CONTACT}`)
        : command(flags, system);

const COMMANDS = {
  init: windowsGuard(init),
  verify: windowsGuard(verify),
  update: windowsGuard(update),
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
  if (flags.unknown.length > 0) {
    // A mistyped --dry-run next to --yes must not turn into a real run.
    return stop(system, `agent-team stopped: unknown option ${flags.unknown.join(", ")}. Nothing was changed.\n\n${HELP}`);
  }
  return command ? command(flags, system) : stop(system, `Unknown command "${flags.command}".\n\n${HELP}`);
};
