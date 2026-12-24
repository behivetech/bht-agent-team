// `npx @behivetech/agent-team update`: show what's new, then update the plugin and the repo's setup. It runs only when the person runs it; nothing updates on its own.
import { join } from "node:path";
import { compareVersions, newerThan, parseVersion } from "./changelog.mjs";
import { addMissingSections } from "./claude-md.mjs";
import { CHECKS, describeFailure, findRepo, runChecks } from "./preflight.mjs";
import { readManifest } from "./plan.mjs";
import { chooseBase, git, hasBranch, openPullRequest } from "./pr.mjs";
import { currentMarketplace, pinPlugin, releaseRef } from "./plugin.mjs";
import { CONTACT, CORE_ROOT, EXTRAS_PLUGIN, EXTRAS_ROOT, PACKAGE_ROOT, PLUGIN } from "./run.mjs";

const NEEDED = ["Node", "Claude Code"];

/** Where the installer records which release it last installed on this computer. */
export const markerPath = ({ env }) => join(env.CLAUDE_CONFIG_DIR || join(env.HOME ?? "", ".claude"), "bht-team", "installed-version");

export const packageVersion = (system) => JSON.parse(system.read(join(PACKAGE_ROOT, "package.json"))).version;

const COMMIT = /^[0-9a-f]{40}$/;

/**
 * The plugin commit this copy of the installer was built from, and the release tag on it when there is one:
 * { commit, tag }, where commit is null when it cannot be told. npm does not write `gitHead` into a published
 * package.json; the release workflow sets it before `npm publish` (.github/workflows/release-installer.yml), and
 * that is where the commit comes from for a published package. Failing that, a checkout of the plugin repo says it
 * through git, but only when git's top folder is this package's own folder and the plugin folders have no
 * uncommitted change (a copy of the files that differ from HEAD must not claim HEAD). Anything else is null.
 * The tag is only named when git shows `v<version>` on that very commit.
 */
export const sourceOf = (system) => {
  const manifest = JSON.parse(system.read(join(PACKAGE_ROOT, "package.json")));
  const fromGit = (args) => {
    const result = system.capture("git", ["-C", PACKAGE_ROOT, ...args]);
    return result.status === 0 ? result.stdout.trim() : "";
  };
  const isRepoRoot = () => {
    const top = fromGit(["rev-parse", "--show-toplevel"]);
    const own = system.realPath ? system.realPath(PACKAGE_ROOT) : PACKAGE_ROOT;
    return top !== "" && top === own;
  };
  const unchanged = () => {
    const result = system.capture("git", ["-C", PACKAGE_ROOT, "status", "--porcelain", "--untracked-files=all", "--", "plugins/bht-team", "plugins/bht-team-extras"]);
    return result.status === 0 && result.stdout.trim() === "";
  };
  const head = fromGit(["rev-parse", "HEAD"]);
  const commit = COMMIT.test(manifest.gitHead ?? "") ? manifest.gitHead : COMMIT.test(head) && isRepoRoot() && unchanged() ? head : null;
  const tag = commit && fromGit(["tag", "--points-at", commit]).split("\n").includes(`v${manifest.version}`) ? `v${manifest.version}` : null;
  return { commit, tag };
};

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
 * The release this computer last had, from the installer's marker. With no marker (installed before it existed,
 * or updated by Claude Code), the plugin's own version.
 */
const installedVersion = (system) => {
  const marker = markerPath(system);
  const fromMarker = system.exists(marker) ? system.read(marker).trim() : null;
  const fromPlugin = parseVersion(fromMarker) ? null : pluginVersion(system);
  return parseVersion(fromMarker) ? fromMarker : parseVersion(fromPlugin) ? fromPlugin : null;
};

const showWhatsNew = (system, installed, version) => {
  const { log } = system;
  const changelog = system.exists(join(PACKAGE_ROOT, "CHANGELOG.md")) ? system.read(join(PACKAGE_ROOT, "CHANGELOG.md")) : "";
  const entries = installed === version ? [] : newerThan(changelog, installed);
  if (installed === version) {
    log(`You already have the newest release this command knows about (${version}). Refreshing the setup anyway.`);
    log("If a session told you a newer one exists, run it with that exact version, after the provenance check in docs/updating.md: npx @behivetech/agent-team@<newer version> update");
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
  log("\nRefreshing the repo's setup (labels, templates and workflows; the profile is /bht-team:setup-project's, and nothing you set is overwritten)...");
  // setup-project.sh prints what went wrong, its guide and the contact line itself.
  let code = system.passthrough("bash", [join(EXTRAS_ROOT, "scripts", "setup-project.sh"), repo, root, "--refresh"]).status === 0 ? 0 : 1;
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

/** Where the refresh writes: the setup script's files and CLAUDE.md. (.mcp.json and .prettierignore are init's: the refresh never writes them.) */
const REFRESH_PATHS = [".claude", ".github", "CLAUDE.md"];

const refreshTitle = (version) => `chore: refresh the agent team's setup in this repo (${version})`;

const refreshBody = (version, files) =>
  [
    `Refreshed by \`npx @behivetech/agent-team update\` (release ${version}): labels, issue templates, workflows and missing CLAUDE.md sections. Nothing you set is overwritten.`,
    `Files changed:\n\n${files.map(({ path }) => `- ${path}`).join("\n")}`,
    "## Removed / Left behind\n\n- Removed: update no longer stages the refreshed copy and leaves the commit to you; it commits and opens this pull request itself.\n- Left behind: a repo where an earlier update left refreshed files uncommitted still has them; check `git status`.\n- Outside setup: none.",
  ].join("\n\n");

/** Every file git sees as changed, as a Map of path to its two-letter status, read from `git status --porcelain -z`. */
const snapshot = (system, root) => {
  const status = git(system, root, ["status", "--porcelain", "-z", "--untracked-files=all"]);
  const entries = status.status === 0 ? status.stdout.split("\0").filter(Boolean) : [];
  const files = new Map();
  for (let at = 0; at < entries.length; at += 1) {
    files.set(entries[at].slice(3), entries[at].slice(0, 2));
    // A rename or copy is followed by its old path as an entry of its own.
    at += /^[RC]/.test(entries[at]) ? 1 : 0;
  }
  return files;
};

/** The files that are changed now and were not, or were changed differently, in the snapshot taken before. */
const changedSince = (before, after) => [...after].filter(([path, state]) => before.get(path) !== state).map(([path, state]) => ({ path, state }));

/** Files under the paths the refresh writes that already have uncommitted changes (tracked ones). Untracked files elsewhere (worktrees) don't count. */
const dirtyPaths = (system, root) => {
  const tracked = git(system, root, ["status", "--porcelain", "-z", "--untracked-files=no", "--", ...REFRESH_PATHS]);
  return tracked.status === 0 ? tracked.stdout.split("\0").filter(Boolean).map((entry) => entry.slice(3)) : [];
};

/** Where the refresh's pull request goes and what it is called, or { stop } with the reason it can't run. */
const planRefresh = async (system, flags, { root, repo }, version) => {
  const signedIn = runChecks(system, CHECKS.filter((check) => check.name === "GitHub sign-in"));
  if (!signedIn.ok) {
    return { stop: `${describeFailure(system, signedIn.failure)}\nThe repo's setup needs it, so nothing in the repo was changed.` };
  }
  const dirty = dirtyPaths(system, root);
  const current = git(system, root, ["rev-parse", "--abbrev-ref", "HEAD"]).stdout.trim();
  const chosen = await chooseBase(system, flags, root, repo);
  const base = chosen.base || current;
  const branch = flags.branch || `bht/agent-team-setup-${version}`;
  let stop = chosen.stop ? `${chosen.stop} Nothing in the repo was changed.` : null;
  if (stop) {
    // The base could not be chosen.
  } else if (dirty.length > 0) {
    stop = `${dirty.join(", ")} ${dirty.length > 1 ? "have" : "has"} uncommitted changes, and the refresh writes there, so its pull request would mix your changes with its own. Nothing in the repo was changed. Commit or stash them, then run this again.`;
  } else if (!current) {
    stop = "git could not tell which branch you're on. Nothing in the repo was changed.";
  } else if (current !== base) {
    stop = `You're on ${current}, and the refresh's pull request goes into ${base}. Nothing in the repo was changed. Switch first (\`git switch ${base} && git pull\`), then run this again.`;
  } else if (hasBranch(system, root, branch)) {
    stop = `The branch ${branch} already exists here or on GitHub. Nothing in the repo was changed. Merge or delete it, or pick another name with --branch <name>.`;
  }
  if (chosen.note && !stop) {
    system.log(`Note: ${chosen.note}`);
  }
  return stop ? { stop } : { found: { root, gitDir: git(system, root, ["rev-parse", "--absolute-git-dir"]).stdout.trim() || join(root, ".git"), repo, github: true, branch, base } };
};

const confirmed = async (system, flags, found) => {
  let answer = flags.yes ? "yes" : "";
  if (!answer && system.interactive) {
    answer = (await system.ask(`The repo's setup will be refreshed on a new branch, ${found.branch}, with one pull request into ${found.base}. Type "yes" to go ahead: `)).trim().toLowerCase();
  }
  return answer === "yes" || answer === "y";
};

/** Commands that throw the given changes away: restore the tracked ones, delete the new ones. */
const discardCommands = (files) => {
  const list = (picked) => picked.map(({ path }) => path).join(" ");
  const tracked = files.filter(({ state }) => state !== "??");
  const fresh = files.filter(({ state }) => state === "??");
  return [tracked.length > 0 ? `\`git restore --staged --worktree -- ${list(tracked)}\`` : null, fresh.length > 0 ? `\`git clean -f -- ${list(fresh)}\`` : null].filter(Boolean).join(" and ");
};

/** The refresh failed or changed nothing. With no files changed, go back and drop the branch; otherwise say where the files are. */
const finishWithout = (system, found, files, failed) => {
  const { root, branch, base } = found;
  if (files.length === 0) {
    git(system, root, ["switch", "-q", base]);
    git(system, root, ["branch", "-q", "-D", branch]);
    system.log(failed ? `The refresh stopped before changing anything (its message is above). You're on ${base} again.` : "The repo's setup is already up to date: no files changed, so there's no pull request.");
    return;
  }
  system.error(`The refresh stopped partway (its message is above), and nothing was committed. You're on ${branch} with these changed files: ${files.map(({ path }) => path).join(", ")}. To keep them, commit them; to throw them away, run ${discardCommands(files)}, then \`git switch ${base}\`.`);
};

/**
 * Refresh the repo's setup on a branch of its own, the way init puts the team there: ask once, one commit
 * of exactly the files the refresh changed, a push and one pull request, then back to the base branch. A
 * refresh that changes nothing leaves no branch behind.
 */
const updateRepo = async (system, flags, repoFound, version) => {
  const { log } = system;
  const planned = await planRefresh(system, flags, repoFound, version);
  if (planned.stop) {
    system.error(`agent-team stopped: ${planned.stop}\n\n${CONTACT}`);
    return 1;
  }
  const { found } = planned;
  if (!(await confirmed(system, flags, found))) {
    log(system.interactive ? "The repo's setup was left as it is. Run update again when you're ready." : "The repo's setup was left as it is: update needs a yes. Run it in a terminal, or add --yes.");
    return system.interactive ? 0 : 1;
  }
  const before = snapshot(system, found.root);
  if (git(system, found.root, ["switch", "-c", found.branch]).status !== 0) {
    system.error(`agent-team stopped: could not create the branch ${found.branch}.\n\n${CONTACT}`);
    return 1;
  }
  const code = refreshFiles(system, repoFound);
  const files = changedSince(before, snapshot(system, found.root));
  if (code !== 0 || files.length === 0) {
    finishWithout(system, found, files, code !== 0);
    return code;
  }
  const paths = files.map(({ path }) => path);
  const committed = git(system, found.root, ["add", "-A", "--", ...paths]).status === 0 && git(system, found.root, ["commit", "-m", refreshTitle(version), "--", ...paths]).status === 0;
  if (!committed) {
    system.error(`agent-team stopped: the commit failed. The refreshed files are in your working tree on ${found.branch}: ${paths.join(", ")}. Commit them yourself (\`git add -A -- ${paths.join(" ")} && git commit\`), or discard them with ${discardCommands(files)}.\n\n${CONTACT}`);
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
  const have = checks.ok ? installedVersion(system) : null;
  let code = 0;
  let moved = false;
  const copy = checks.ok && found.ok ? readManifest(system, found.root) : null;
  if (!checks.ok) {
    system.error(describeFailure(system, checks.failure));
    code = 1;
  } else if (found.ok && system.exists(join(found.root, ".claude", "bht-team", "VENDORED"))) {
    // The old vendor script no longer exists: init makes the replacement copy and removes the old one in the same pull request.
    system.error(`agent-team stopped: this repo carries a copy of the team made by the old vendor script, which update does not touch. Run \`npx @behivetech/agent-team@${version} init\`: it shows every change, moves the repo to a copy it can update, and opens a pull request that also removes the old one (docs/updating.md at https://github.com/behivetech/bht-agent-team, "A copy made by the old vendor script").\n\n${CONTACT}`);
    code = 1;
  } else if (copy) {
    // A repo copy is updated through its own pull request, never in place.
    log(`This repo carries its own copy of the team (${copy.version}), so update doesn't touch it. To move it to the newest release, run:\n\n  npx @behivetech/agent-team@<newest version> init --update\n\nName the exact version (the newest tag on main, after the provenance check in docs/updating.md), never @latest. That shows every change and opens a pull request for it.`);
  } else if (have && compareVersions(have, version) > 0) {
    // An older copy of this command (npx's cache, say) would install and set up an older release over a newer one.
    system.error(`agent-team stopped: this copy of the command is ${version}, older than the ${have} already installed, so it changed nothing. Run the newest one by its exact version (docs/updating.md has the provenance check first): npx @behivetech/agent-team@<newest version> update\n\n${CONTACT}`);
    code = 1;
  } else {
    showWhatsNew(system, have, version);
    const hasPlugin = currentMarketplace(system) !== null;
    if (!hasPlugin) {
      system.error(`agent-team stopped: the plugin isn't installed on this computer. Run \`npx @behivetech/agent-team@${version} init\` instead.\n\n${CONTACT}`);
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
    moved = hasPlugin && code === 0;
    if (code === 0 && found.ok) {
      code = await updateRepo(system, flags, found, version);
    } else if (code === 0) {
      log("\nThis folder isn't a GitHub repository, so only the plugin was updated. Run this again inside each repo that uses the team.");
    }
    if (code !== 0 && moved) {
      log("\nThe plugin was updated, but the repo's refresh did not finish (see above).");
    }
    if (code === 0 || moved) {
      writeMarker(system, version);
      log(`\nDone. You're on ${version}. Start a new Claude Code session to load it (in the terminal, /reload-plugins does the same).`);
      log(`\n${CONTACT}`);
    }
  }
  return code;
};
