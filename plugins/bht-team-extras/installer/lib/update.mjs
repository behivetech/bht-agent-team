// `npx @behivetech/agent-team update`: show what's new, then update the plugin, a vendored copy if this
// repo carries one, and the repo's setup. It runs only when the person runs it; nothing updates on its own.
import { join } from "node:path";
import { compareVersions, newerThan, parseVersion } from "./changelog.mjs";
import { addMissingSections } from "./claude-md.mjs";
import { CHECKS, describeFailure, findRepo, runChecks } from "./preflight.mjs";
import { readManifest } from "./plan.mjs";
import { git, openPullRequest, profileBase } from "./pr.mjs";
import { currentMarketplace, pinPlugin, releaseRef } from "./plugin.mjs";
import { CONTACT, CORE_ROOT, EXTRAS_PLUGIN, EXTRAS_ROOT, PACKAGE_ROOT, PLUGIN } from "./run.mjs";

const NEEDED = ["Node", "Claude Code"];

/** Where the installer records which release it last installed on this computer. */
export const markerPath = ({ env }) => join(env.CLAUDE_CONFIG_DIR || join(env.HOME ?? "", ".claude"), "bht-team", "installed-version");

export const packageVersion = (system) => JSON.parse(system.read(join(PACKAGE_ROOT, "package.json"))).version;

/** Record the installed release. Best effort: a computer where it can't be written still works. */
export const writeMarker = (system, version) => {
  let written = true;
  try {
    system.makeDir(join(markerPath(system), ".."));
    system.write(markerPath(system), `${version}\n`);
  } catch {
    written = false;
  }
  return written;
};

/** The plugin's own installed version, as Claude Code reports it; null when it can't be read. */
const pluginVersion = (system) => {
  let found = null;
  try {
    const listed = JSON.parse(system.capture("claude", ["plugin", "list", "--json"]).stdout || "[]");
    found = (Array.isArray(listed) ? listed : []).find((plugin) => plugin?.id === PLUGIN)?.version ?? null;
  } catch {
    found = null;
  }
  return found;
};

/**
 * The release this computer or this repo last had. A vendored repo's own record and the installer's marker
 * can disagree (the marker is per computer), so the older one wins: its notes are the ones still unseen.
 * With neither (installed before the marker existed, or updated by Claude Code), the plugin's own version.
 */
const installedVersion = (system, root) => {
  const marker = markerPath(system);
  const vendored = root ? join(root, ".claude", "bht-team", "VENDORED") : null;
  const fromMarker = system.exists(marker) ? system.read(marker).trim() : null;
  const fromVendored = vendored && system.exists(vendored) ? (/from version (\S+) on /.exec(system.read(vendored)) ?? [])[1] : null;
  const known = [fromMarker, fromVendored].filter((version) => parseVersion(version)).sort(compareVersions);
  const fromPlugin = known.length === 0 ? pluginVersion(system) : null;
  return known[0] ?? (parseVersion(fromPlugin) ? fromPlugin : null);
};

const showWhatsNew = (system, installed, version) => {
  const { log } = system;
  const changelog = system.exists(join(PACKAGE_ROOT, "CHANGELOG.md")) ? system.read(join(PACKAGE_ROOT, "CHANGELOG.md")) : "";
  const entries = installed === version ? [] : newerThan(changelog, installed);
  if (installed === version) {
    log(`You already have the newest release this command knows about (${version}). Refreshing the setup anyway.`);
    log("If a session told you a newer one exists, run it as: npx @behivetech/agent-team@latest update");
  } else {
    log(installed ? `Updating the agent team from ${installed} to ${version}. What's new:` : `Updating the agent team to ${version}. In this release:`);
    entries.forEach((entry) => {
      log(`\n## ${entry.version}\n`);
      log(entry.body);
    });
  }
};

const refreshFiles = (system, { root, repo }) => {
  const { log } = system;
  const isVendored = system.exists(join(root, ".claude", "bht-team", "VENDORED"));
  let code = 0;
  if (isVendored) {
    log("\nThis repo carries its own copy of the team. Refreshing it...");
    code = system.passthrough("bash", [join(EXTRAS_ROOT, "scripts", "vendor-into-repo.sh"), root]).status === 0 ? 0 : 1;
  }
  if (code === 0) {
    log("\nRefreshing the repo's setup (labels, templates and workflows; the profile is /bht-team:setup-project's, and nothing you set is overwritten)...");
    // setup-project.sh prints what went wrong, its guide and the contact line itself.
    code = system.passthrough("bash", [join(EXTRAS_ROOT, "scripts", "setup-project.sh"), repo, root, "--refresh"]).status === 0 ? 0 : 1;
  }
  const path = join(root, "CLAUDE.md");
  if (code === 0 && system.exists(path)) {
    const { text, added } = addMissingSections(system.read(path), system.read(join(CORE_ROOT, "templates", "CLAUDE.md.template")));
    if (added.length > 0) {
      system.write(path, text);
      log(`Added to CLAUDE.md, with placeholders for your next session to fill in: ${added.map((name) => `"${name}"`).join(", ")}. Your existing sections are unchanged.`);
    }
  }
  return code;
};

/** Every path the refresh can write: the vendored copy, the setup script's files and CLAUDE.md. */
const REFRESH_PATHS = [".claude", ".github", "CLAUDE.md", ".mcp.json"];

const refreshTitle = (version) => `chore: refresh the agent team's setup in this repo (${version})`;

const refreshBody = (version, files) =>
  `Refreshed by \`npx @behivetech/agent-team update\` (release ${version}): labels, issue templates, workflows and missing CLAUDE.md sections. Nothing you set is overwritten.\n\nFiles changed:\n\n${files.map((file) => `- ${file}`).join("\n")}`;

/** Paths changed in the working tree under the refresh's paths, as git status prints them. */
const changedPaths = (system, root) => {
  const status = git(system, root, ["status", "--porcelain", "--untracked-files=all", "--", ...REFRESH_PATHS]);
  return status.status === 0 ? status.stdout.split("\n").filter(Boolean).map((line) => line.slice(3)) : [];
};

/** Where the refresh's pull request goes and what it is called, or { stop } with the reason it can't run. */
const planRefresh = (system, flags, { root, repo }, version) => {
  const dirty = changedPaths(system, root);
  const current = git(system, root, ["rev-parse", "--abbrev-ref", "HEAD"]).stdout.trim();
  const base = flags.base || profileBase(system, root).base || current;
  const branch = flags.branch || `bht/agent-team-setup-${version}`;
  const github = system.capture("gh", ["auth", "status"]).status === 0;
  let stop = null;
  if (dirty.length > 0) {
    stop = `${dirty.join(", ")} ${dirty.length > 1 ? "have" : "has"} uncommitted changes, and the refresh writes there, so its pull request would mix your changes with its own. Nothing in the repo was changed. Commit or stash them, then run this again.`;
  } else if (!current) {
    stop = "git could not tell which branch you're on. Nothing in the repo was changed.";
  } else if (current !== base) {
    stop = `You're on ${current}, and the refresh's pull request goes into ${base}. Nothing in the repo was changed. Switch first (\`git switch ${base} && git pull\`), then run this again.`;
  } else if (git(system, root, ["rev-parse", "--verify", "--quiet", `refs/heads/${branch}`]).status === 0) {
    stop = `The branch ${branch} already exists here. Nothing in the repo was changed. Merge or delete it, or pick another name with --branch <name>.`;
  }
  return stop ? { stop } : { found: { root, gitDir: git(system, root, ["rev-parse", "--absolute-git-dir"]).stdout.trim() || join(root, ".git"), repo, github, branch, base } };
};

const confirmed = async (system, flags, found) => {
  let answer = flags.yes ? "yes" : "";
  if (!answer && system.interactive) {
    answer = (await system.ask(`The repo's setup will be refreshed on a new branch, ${found.branch}, with one pull request into ${found.base}. Type "yes" to go ahead: `)).trim().toLowerCase();
  }
  return answer === "yes" || answer === "y";
};

/** The refresh failed or changed nothing: say where its files are, and go back to the base branch when none are. */
const finishWithout = (system, found, files) => {
  const { root, branch, base } = found;
  if (files.length === 0) {
    git(system, root, ["switch", "-q", base]);
    git(system, root, ["branch", "-q", "-D", branch]);
    system.log("The repo's setup is already up to date: no files changed, so there's no pull request.");
    return;
  }
  system.error(`The refresh stopped partway (its message is above), and nothing was committed. You're on ${branch} with these changed files: ${files.join(", ")}. To keep them, commit them; to throw them away, run \`git restore --staged --worktree -- ${REFRESH_PATHS.join(" ")}\` and \`git clean -fd -- ${REFRESH_PATHS.join(" ")}\`, then \`git switch ${base}\`.`);
};

/**
 * Refresh the repo's setup on a branch of its own, the way init puts the team there: ask first, one commit
 * of only the refresh's files, a push and one pull request, then back to the base branch. A refresh that
 * changes nothing leaves no branch behind.
 */
const updateRepo = async (system, flags, repoFound, version) => {
  const { log } = system;
  const planned = planRefresh(system, flags, repoFound, version);
  if (planned.stop) {
    system.error(`agent-team stopped: ${planned.stop}\n\n${CONTACT}`);
    return 1;
  }
  const { found } = planned;
  if (!(await confirmed(system, flags, found))) {
    log(system.interactive ? "The repo's setup was left as it is. Run update again when you're ready." : "The repo's setup was left as it is: update needs a yes. Run it in a terminal, or add --yes.");
    return system.interactive ? 0 : 1;
  }
  if (git(system, found.root, ["switch", "-c", found.branch]).status !== 0) {
    system.error(`agent-team stopped: could not create the branch ${found.branch}.\n\n${CONTACT}`);
    return 1;
  }
  const code = refreshFiles(system, repoFound);
  const files = changedPaths(system, found.root);
  if (code !== 0 || files.length === 0) {
    finishWithout(system, found, files);
    return code;
  }
  const committed = git(system, found.root, ["add", "-A", "--", ...REFRESH_PATHS]).status === 0 && git(system, found.root, ["commit", "-m", refreshTitle(version), "--", ...REFRESH_PATHS]).status === 0;
  if (!committed) {
    system.error(`agent-team stopped: the commit failed. The refreshed files are in your working tree on ${found.branch}: ${files.join(", ")}. Commit them yourself (\`git add -A ${REFRESH_PATHS.join(" ")} && git commit\`), or discard them.\n\n${CONTACT}`);
    return 1;
  }
  const opened = openPullRequest(system, found, { title: refreshTitle(version), body: refreshBody(version, files) });
  git(system, found.root, ["switch", "-q", found.base]);
  log(`You're back on ${found.base}. The refresh is on ${found.branch}${opened.url ? " and in the pull request above" : ""}.`);
  return opened.code;
};

export const update = async (flags, system) => {
  const { log } = system;
  const checks = runChecks(system, CHECKS.filter((check) => NEEDED.includes(check.name)));
  const found = checks.ok ? findRepo(system, system.cwd) : null;
  const version = packageVersion(system);
  const have = checks.ok ? installedVersion(system, found.ok ? found.root : null) : null;
  let code = 0;
  const copy = checks.ok && found.ok ? readManifest(system, found.root) : null;
  if (!checks.ok) {
    system.error(describeFailure(system, checks.failure));
    code = 1;
  } else if (copy) {
    // A repo copy is updated through its own pull request, never in place.
    log(`This repo carries its own copy of the team (${copy.version}), so update doesn't touch it. To move it to the newest release, run:\n\n  npx @behivetech/agent-team@latest init --update\n\nThat shows every change and opens a pull request for it.`);
  } else if (have && compareVersions(have, version) > 0) {
    // An older copy of this command (npx's cache, say) would vendor and set up an older release over a newer one.
    system.error(`agent-team stopped: this copy of the command is ${version}, older than the ${have} already installed, so it changed nothing. Run the newest one: npx @behivetech/agent-team@latest update\n\n${CONTACT}`);
    code = 1;
  } else {
    showWhatsNew(system, have, version);
    const isVendored = found.ok && system.exists(join(found.root, ".claude", "bht-team", "VENDORED"));
    const hasPlugin = currentMarketplace(system) !== null;
    if (!hasPlugin && isVendored) {
      log("\nThe plugin isn't installed on this computer (this repo carries its own copy), so only the repo is updated.");
    } else if (!hasPlugin) {
      system.error(`agent-team stopped: the plugin isn't installed on this computer. Run \`npx @behivetech/agent-team init\` instead.\n\n${CONTACT}`);
      code = 1;
    } else {
      log(`\nMoving the plugin in Claude Code to release ${releaseRef(version)}...`);
      const pinned = pinPlugin(system, version);
      if (pinned.note) {
        log(pinned.note);
      }
      if (pinned.ok && pinned.extras === "absent") {
        log(`Updated ${PLUGIN} only: ${EXTRAS_PLUGIN} isn't installed on this computer, so update left it out. Install it with \`claude plugin install ${EXTRAS_PLUGIN}\` if you want its tools.`);
      } else if (pinned.ok && pinned.extras === "unknown") {
        log(`Updated ${PLUGIN}. Claude Code's plugin list could not be read, so update could not tell whether ${EXTRAS_PLUGIN} was installed; if you had it, install it with \`claude plugin install ${EXTRAS_PLUGIN}\`.`);
      } else if (pinned.ok && pinned.extras === "disabled") {
        log(pinned.stillDisabled ? `${EXTRAS_PLUGIN} was installed but turned off, so it was installed again and left off.` : `${EXTRAS_PLUGIN} was installed but turned off. It was installed again, and turning it off again failed: run \`claude plugin disable ${EXTRAS_PLUGIN}\` to keep it off.`);
      }
      if (pinned.failed === "remove" || pinned.failed === "add") {
        system.error(`agent-team stopped: Claude Code could not add the bht-agent-team marketplace at release ${releaseRef(version)}; its message is above. Check that this computer can reach github.com, then run this again; it picks up where this left off.\n\n${CONTACT}`);
        code = 1;
      } else if (pinned.failed === "install") {
        system.error(`agent-team stopped: Claude Code could not install ${PLUGIN} at release ${releaseRef(version)}; its message is above. Run this again to retry.\n\n${CONTACT}`);
        code = 1;
      }
    }
    if (code === 0 && found.ok) {
      code = await updateRepo(system, flags, found, version);
    } else if (code === 0) {
      log("\nThis folder isn't a GitHub repository, so only the plugin was updated. Run this again inside each repo that uses the team.");
    }
    if (code === 0) {
      writeMarker(system, version);
      log(`\nDone. You're on ${version}. Restart Claude Code, or run /reload-plugins in an open session, to load it.`);
      log(`\n${CONTACT}`);
    }
  }
  return code;
};
