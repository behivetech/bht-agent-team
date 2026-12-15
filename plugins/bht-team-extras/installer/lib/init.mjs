// `npx @behivetech/agent-team init [--dry-run] [--update] [--branch <name>] [--base <name>] [--vendor-anyway] [--yes]`
// Copies the team into the current repo's .claude/ folder through one branch, one commit and one pull
// request. It shows the full manifest first and writes nothing without an explicit yes.
import { dirname, join } from "node:path";
import { describeFailure, githubRepo, inspectStack, runChecks, CHECKS } from "./preflight.mjs";
import { changes, buildPlan, readManifest } from "./plan.mjs";
import { prBody } from "./packet.mjs";
import { CONTACT } from "./run.mjs";
import { AGENTS_DIR, MANIFEST, NS, PACKAGE_NAME, gettingStarted, labels } from "./team.mjs";
import { packageVersion } from "./update.mjs";

export const DEFAULT_BRANCH = "bht/agent-team";
const NEEDED = ["Node", "git"];
const ACTION_WORDS = { create: "add", update: "update", merge: "add to", remove: "remove" };

const WHY_PNPM =
  "pnpm is suggested, not required: the agents run the commands your repo's profile names, whatever its package manager, but Turborepo and workspaces work best with pnpm, and npm has caused install and workspace problems in repos set up like this. To switch later: `pnpm import`, delete the old lockfile, set \"packageManager\" in package.json, `pnpm install`.";

const git = (system, root, args) => system.capture("git", ["-C", root, ...args]);

const packageManager = (system, root) => {
  let pkg = null;
  try {
    pkg = system.exists(join(root, "package.json")) ? JSON.parse(system.read(join(root, "package.json"))) : null;
  } catch {
    pkg = null;
  }
  const declared = /^(pnpm|npm|yarn|bun)@/.exec(String(pkg?.packageManager ?? ""));
  const locks = [["pnpm-lock.yaml", "pnpm"], ["package-lock.json", "npm"], ["npm-shrinkwrap.json", "npm"], ["yarn.lock", "yarn"], ["bun.lock", "bun"], ["bun.lockb", "bun"]];
  const lock = locks.find(([file]) => system.exists(join(root, file)));
  return declared ? declared[1] : lock ? lock[1] : pkg ? "npm" : null;
};

/** branches.base from the repo's .claude/bht-profile.json: { profile: whether the file is there, base: the branch or null }. */
const profileBase = (system, root) => {
  const path = join(root, ".claude", "bht-profile.json");
  if (!system.exists(path)) {
    return { profile: false, base: null };
  }
  try {
    const base = JSON.parse(system.read(path))?.branches?.base;
    return { profile: true, base: typeof base === "string" && base.trim() ? base.trim() : null };
  } catch {
    return { profile: true, base: null };
  }
};

const hasBranch = (system, root, name) =>
  [`refs/heads/${name}`, `refs/remotes/origin/${name}`].some((ref) => git(system, root, ["rev-parse", "--verify", "--quiet", ref]).status === 0);

/**
 * The branch the pull request goes into: --base, else branches.base from the profile, else (with no
 * profile and a dev branch in the repo) the owner's answer, else GitHub's default branch, said out loud.
 * Returns { base, note } or { stop }.
 */
const chooseBase = async (system, flags, root, repo) => {
  if (flags.base) {
    return { base: flags.base, note: null };
  }
  const fromProfile = profileBase(system, root);
  if (fromProfile.base) {
    return { base: fromProfile.base, note: null };
  }
  const fallback = system.capture("gh", ["api", `repos/${repo}`, "--jq", ".default_branch"]).stdout.trim();
  const named = `${fallback ? `GitHub's default branch, ${fallback}` : "the current branch"}`;
  if (!fromProfile.profile && fallback && fallback !== "dev" && hasBranch(system, root, "dev")) {
    const how = `run this again with --base dev or --base ${fallback}, or set branches.base in .claude/bht-profile.json`;
    if (!system.interactive || flags.yes) {
      return { stop: `This repo has a dev branch, and nothing says whether the team's pull request goes into dev or ${fallback}. To choose, ${how}.` };
    }
    const answer = (await system.ask(`This repo has a dev branch. Open the team's pull request into dev or ${fallback}? Type dev or ${fallback}: `)).trim();
    return answer === "dev" || answer === fallback ? { base: answer, note: null } : { stop: `No branch was chosen for the pull request. To choose, ${how}.` };
  }
  return {
    base: fallback || null,
    note: `The pull request goes into ${named}, because ${fromProfile.profile ? ".claude/bht-profile.json has no branches.base" : "this repo has no .claude/bht-profile.json"}. To send it elsewhere, run this again with --base <branch>.`,
  };
};

/** Where the bht-team plugins are turned on: { names, places }, both empty when they aren't. */
const enabledPlugins = (system, root) => {
  const config = system.env.CLAUDE_CONFIG_DIR || join(system.env.HOME ?? "~", ".claude");
  const settings = [
    [join(root, ".claude", "settings.json"), "this repo's .claude/settings.json"],
    [join(root, ".claude", "settings.local.json"), "this repo's .claude/settings.local.json"],
    [join(config, "settings.json"), "this computer's Claude Code settings"],
  ].map(([path, where]) => ({ where, on: pluginsEnabled(system, path) }));
  // Both plugins count: the copy carries the extras plugin's scripts and skill too.
  return {
    names: TEAM_PLUGINS.filter((name) => settings.some(({ on }) => on.includes(name))),
    places: settings.filter(({ on }) => on.length > 0).map(({ where }) => where),
  };
};

/** Everything init looks at before it plans. Stops (with a reason) only where writing would be unsafe. */
export const detect = async (system, flags) => {
  const top = system.capture("git", ["-C", system.cwd, "rev-parse", "--show-toplevel"]);
  if (top.status !== 0) {
    return {
      stop: `This folder isn't a git repository yet, so there's nowhere to put the team. To start one here:\n\n  git init\n  git add -A && git commit -m "First commit"\n  gh repo create <name> --private --source . --push   (optional: puts it on GitHub, so init can open the pull request and add the labels)\n\nThen run \`npx ${PACKAGE_NAME} init\` again.`,
    };
  }
  const root = top.stdout.trim();
  if (git(system, root, ["rev-parse", "--verify", "--quiet", "HEAD"]).status !== 0) {
    return { stop: "This repository has no commits yet. Make a first commit (`git add -A && git commit -m \"First commit\"`), then run this again, so the team can go on a branch of its own." };
  }
  // An update gets a branch of its own, so it never collides with the first install's.
  const branch = flags.branch || (flags.update ? `${DEFAULT_BRANCH}-${packageVersion(system)}` : DEFAULT_BRANCH);
  if (git(system, root, ["check-ref-format", "--branch", branch]).status !== 0) {
    return { stop: `"${branch}" isn't a valid branch name. Pick another with --branch <name>.` };
  }
  if (git(system, root, ["status", "--porcelain", "--", ".claude", ".github"]).stdout.trim()) {
    return { stop: "There are uncommitted changes under .claude/ or .github/. Commit or stash them first, so the team's pull request holds only its own changes." };
  }
  const plugins = enabledPlugins(system, root);
  const which = plugins.names.length > 1 ? `The ${plugins.names.join(" and ")} plugins are` : `The ${plugins.names[0]} plugin is`;
  if (plugins.names.length > 0 && !flags.vendorAnyway) {
    return {
      stop: `${which} turned on in ${plugins.places.join(" and ")}, so this repo already has the team. A copy beside the plugin would load every agent and hook twice, so nothing was changed. If the repo needs its own copy anyway (for cloud sessions, say), run this again with --vendor-anyway, and turn the plugin off for this repo once the pull request is merged.`,
    };
  }
  const remote = git(system, root, ["remote", "get-url", "origin"]);
  const repo = remote.status === 0 ? githubRepo(remote.stdout) : null;
  const signedIn = system.capture("gh", ["auth", "status"]).status === 0;
  const github = Boolean(repo && signedIn);
  const current = git(system, root, ["rev-parse", "--abbrev-ref", "HEAD"]).stdout.trim();
  const chosen = github ? await chooseBase(system, flags, root, repo) : { base: current, note: null };
  if (chosen.stop) {
    return { stop: chosen.stop };
  }
  const base = chosen.base || current;
  if (github && current !== base) {
    return { stop: `You're on ${current}, and the team's pull request goes into ${base}. Switch first (\`git switch ${base} && git pull\`), then run this again.` };
  }
  const claude = system.capture("claude", ["--version"]);
  const claudeVersion = claude.status === 0 ? (/(\d+\.\d+\.\d+)/.exec(claude.stdout) ?? [])[1] ?? claude.stdout.trim() : null;
  const manager = packageManager(system, root);
  const existing = [".claude/settings.json", ".claude/CLAUDE.md", "CLAUDE.md"].filter((path) => system.exists(join(root, path)));
  const notes = [];
  if (!claudeVersion) {
    notes.push("Claude Code isn't installed here (no `claude` command). The files can go in now; install Claude Code before you open a session: https://code.claude.com/docs/en/setup");
  }
  if (system.capture("python3", ["--version"]).status !== 0) {
    notes.push("python3 isn't installed. The hooks do not need it. The Codex second opinion and the project sync script do: install it from https://www.python.org/downloads/ if you use either.");
  }
  if (manager && manager !== "pnpm") {
    notes.push(`This repo uses ${manager}. ${WHY_PNPM}`);
  }
  notes.push(...inspectStack(system, root).warnings);
  if (chosen.note) {
    notes.push(chosen.note);
  }
  if (plugins.names.length > 0) {
    const many = plugins.names.length > 1;
    notes.push(`${which} turned on in ${plugins.places.join(" and ")}, and --vendor-anyway asked for a copy too. Until one goes, the agents and hooks load twice: once init's pull request is merged, turn ${many ? "both plugins" : "the plugin"} off for this repo (\`/plugin\`, or set ${many ? "their enabledPlugins entries" : "its enabledPlugins entry"} to false).`);
  }
  if (system.exists(join(root, ".claude", "bht-team", "VENDORED"))) {
    notes.push("This repo already carries a copy made by the older vendor script (.claude/bht-team/). With both, the agents and hooks load twice: once init's pull request is merged, delete the old copy's folders and hook entries.");
  }
  if (!repo) {
    notes.push("This repo isn't on GitHub (no github.com `origin`), so init commits on a branch here and skips the labels and the pull request. Push it to GitHub and open the PR yourself.");
  } else if (!signedIn) {
    notes.push("gh isn't installed or signed in, so init commits on a branch here and skips the labels and the pull request. After `gh auth login`, push the branch and open the PR, or run init again from a fresh checkout.");
  }
  const gitDir = git(system, root, ["rev-parse", "--absolute-git-dir"]).stdout.trim() || join(root, ".git");
  return { root, gitDir, repo, github, base, branch, claudeVersion, manager, existing, notes };
};

/** Label names already in the GitHub repo, read a page at a time. */
const existingLabels = (system, repo) => {
  const names = [];
  for (let page = 1; page < 20; page += 1) {
    const result = system.capture("gh", ["api", `repos/${repo}/labels?per_page=100&page=${page}`, "--jq", ".[].name"]);
    const batch = result.status === 0 ? result.stdout.split("\n").filter(Boolean) : [];
    names.push(...batch);
    if (batch.length < 100) {
      break;
    }
  }
  return names;
};

/** True when version a is newer than version b ("2.1.0" vs "2.0.3"). */
const newer = (a, b) => {
  const [x, y] = [a, b].map((v) => String(v).split(".").map((part) => Number.parseInt(part, 10) || 0));
  const at = x.findIndex((part, i) => part !== (y[i] ?? 0));
  return at !== -1 && x[at] > (y[at] ?? 0);
};

/** The core plugin and the extras plugin: a copy of the team stands in for both. */
const TEAM_PLUGINS = ["bht-team", "bht-team-extras"];

/** Which of the two plugins a Claude Code settings file turns on (enabledPlugins "bht-team@...", "bht-team-extras@..."). */
const pluginsEnabled = (system, path) => {
  try {
    const enabled = system.exists(path) ? JSON.parse(system.read(path)).enabledPlugins : null;
    const on = enabled ? Object.entries(enabled).filter(([, value]) => value === true).map(([name]) => name.split("@")[0]) : [];
    return TEAM_PLUGINS.filter((name) => on.includes(name));
  } catch {
    return [];
  }
};

const group = (entries, test) => entries.filter((entry) => test(entry.path));

/** The manifest, in full: every file and line init would change, what it skips and why, labels and git. */
export const describePlan = (found, plan, labelPlan) => {
  const pending = changes(plan);
  const files = pending.filter((entry) => entry.action !== "merge");
  const lines = [`Here is everything init would change in ${found.repo ?? "this repo"} (${found.root}), from ${PACKAGE_NAME} ${plan.version}:`, ""];
  const sections = [
    ["Agents", (path) => path.startsWith(`${AGENTS_DIR}/`)],
    ["Skills", (path) => path.startsWith(".claude/skills/")],
    [`The team's own folder (${NS}/)`, (path) => path.startsWith(`${NS}/`)],
    ["Other files", (path) => !path.startsWith(`${AGENTS_DIR}/`) && !path.startsWith(".claude/skills/") && !path.startsWith(`${NS}/`)],
  ];
  for (const [title, test] of sections) {
    const picked = group(files, test);
    if (picked.length > 0) {
      lines.push(`${title} (${picked.length} files):`, ...picked.map((entry) => `  ${ACTION_WORDS[entry.action]}  ${entry.path}${entry.why && entry.action !== "create" ? `  (${entry.why})` : ""}`), "");
    }
  }
  const merged = pending.filter((entry) => entry.action === "merge");
  if (merged.length > 0) {
    lines.push("Your files (only the team's own lines are added or removed; yours stay as they are):", ...merged.map((entry) => `  ${entry.path}: ${entry.why}`), "");
  }
  const skipped = plan.entries.filter((entry) => entry.action === "skip");
  if (skipped.length > 0) {
    lines.push("Skipped (nothing of yours is overwritten):", ...skipped.flatMap((entry) => [`  ${entry.path}: ${entry.why}`, ...(entry.diff ? entry.diff.split("\n").map((line) => `    ${line}`) : [])]), "");
  }
  if (labelPlan) {
    lines.push(`GitHub labels: creates ${labelPlan.create.length > 0 ? labelPlan.create.join(", ") : "none"}; reuses ${labelPlan.reuse.length} already there.`, "");
  }
  lines.push(
    pending.length === 0
      ? "Git: no files change, so no branch or commit."
      : found.github
      ? `Git: a new branch ${found.branch} from ${found.base}, one commit, pushed, and one pull request into ${found.base} whose description is the security review.`
      : `Git: a new branch ${found.branch} from ${found.base}, with one commit. Nothing is pushed.`,
  );
  return lines.join("\n");
};

const confirmed = async (system, flags, question) => {
  let answer = flags.yes ? "yes" : null;
  if (!answer && system.interactive) {
    answer = (await system.ask(`${question} Type "yes" to go ahead: `)).trim().toLowerCase();
  }
  return answer === "yes" || answer === "y";
};

/**
 * The first planned path that is a symlink or sits under one (a linked .claude/ folder, or a link left
 * where a team file goes, even one pointing nowhere yet), or null. Writing through a link could create
 * or change a file outside the repo, so init refuses every one below the repo's root.
 */
const escaping = (system, root, entries) =>
  entries.find((entry) => {
    const parts = entry.path.split("/");
    return parts.some((_part, at) => system.isLink?.(join(root, ...parts.slice(0, at + 1))));
  })?.path ?? null;

/** Write the plan's files on the new branch and commit them. Returns null, or the reason it stopped. */
const title = (flags, version) => (flags.update ? `chore: update the BEhive Tech agent team to ${PACKAGE_NAME} ${version}` : `chore: add the BEhive Tech agent team (${PACKAGE_NAME} ${version})`);

const writeAndCommit = (system, found, plan, version, flags) => {
  const { root } = found;
  const outside = escaping(system, root, changes(plan));
  if (outside) {
    return `${outside} is a symlink or sits under one, so writing it could change a file outside this repository. Nothing was changed. Replace the link with a real folder or file, then run this again.`;
  }
  const pending = changes(plan);
  const paths = [...new Set(pending.map((entry) => entry.path))];
  // git won't commit an ignored path (a .gitignore with .claude/, say); stop before anything is written.
  const ignored = git(system, root, ["check-ignore", "--", ...paths]);
  if (typeof ignored.status === "number" && ignored.status > 1) {
    return `could not check your .gitignore: ${(ignored.stderr || ignored.stdout).trim() || "git check-ignore failed"}. Nothing was changed.`;
  }
  if (ignored.status === 0) {
    return `git ignores ${ignored.stdout.trim().split("\n")[0]}${ignored.stdout.trim().includes("\n") ? " and more" : ""} (see your .gitignore), so the team's files can't be committed. Nothing was changed. Stop ignoring .claude/ (your own entries such as .claude/settings.local.json can stay), then run this again.`;
  }
  if (git(system, root, ["switch", "-c", found.branch]).status !== 0) {
    return `could not create the branch ${found.branch}.`;
  }
  // What each path held before, with its mode (null: it wasn't there), and the folders init makes, so a failed commit
  // can undo exactly this.
  const before = new Map(paths.map((path) => [path, system.exists(join(root, path)) ? { text: system.read(join(root, path)), mode: system.mode?.(join(root, path)) } : null]));
  const madeDirs = [];
  for (const entry of pending) {
    const path = join(root, entry.path);
    if (entry.action === "remove") {
      system.remove(path);
    } else {
      for (let dir = dirname(path); dir.startsWith(`${root}/`) && !system.exists(dir); dir = dirname(dir)) {
        madeDirs.push(dir);
      }
      system.makeDir(dirname(path));
      system.write(path, entry.content);
      if (entry.executable) {
        system.chmod(path, 0o755);
      }
    }
  }
  const added = git(system, root, ["add", "-A", "--", ...paths]);
  const commit = added.status === 0 ? git(system, root, ["commit", "-m", title(flags, version), "--", ...paths]) : added;
  if (commit.status === 0) {
    return null;
  }
  // Put every file back exactly as it was before this run (yours too, committed or not), remove only what
  // init created, and return to the base branch, so a failed run leaves nothing behind.
  git(system, root, ["reset", "-q", "--", ...paths]);
  for (const [path, was] of before) {
    if (was === null) {
      system.remove(join(root, path));
    } else {
      system.write(join(root, path), was.text);
      if (was.mode !== undefined) {
        system.chmod(join(root, path), was.mode);
      }
    }
  }
  [...new Set(madeDirs)].sort((a, b) => b.length - a.length).forEach((dir) => system.removeDir?.(dir));
  const back = git(system, root, ["switch", "-q", found.base]).status === 0 && git(system, root, ["branch", "-q", "-D", found.branch]).status === 0;
  return `the commit failed: ${(commit.stderr || commit.stdout).trim()}\n${back ? `Nothing was kept: the files are back as they were, and you're on ${found.base} again.` : `The files are back as they were, but switching back failed: run \`git switch ${found.base} && git branch -D ${found.branch}\`.`}`;
};

const createLabels = (system, repo, names) => {
  const byName = Object.fromEntries(labels().map((label) => [label.name, label]));
  const created = [];
  const failed = [];
  for (const name of names) {
    const { color, description } = byName[name];
    const result = system.capture("gh", ["api", `repos/${repo}/labels`, "-f", `name=${name}`, "-f", `color=${color}`, "-f", `description=${description}`]);
    (result.status === 0 ? created : failed).push(name);
  }
  return { created, failed };
};

export const init = async (flags, system) => {
  const { log } = system;
  const checks = runChecks(system, CHECKS.filter((check) => NEEDED.includes(check.name)));
  if (!checks.ok) {
    system.error(describeFailure(system, checks.failure));
    return 1;
  }
  const found = await detect(system, flags);
  if (found.stop) {
    system.error(`agent-team stopped: ${found.stop}\n\n${CONTACT}`);
    return 1;
  }
  const version = packageVersion(system);
  const recorded = readManifest(system, found.root);
  if (recorded && recorded.version !== version && newer(recorded.version, version)) {
    system.error(`agent-team stopped: this repo has the team at ${recorded.version}, newer than this copy of the command (${version}). Run \`npx ${PACKAGE_NAME}@latest init\` instead, so the repo isn't moved back.\n\n${CONTACT}`);
    return 1;
  }
  if (recorded && recorded.version !== version && !flags.update) {
    system.error(`agent-team stopped: this repo has the team at ${recorded.version}, and this is ${version}. To move it to ${version}, run this again with --update (it shows every change first).\n\n${CONTACT}`);
    return 1;
  }
  log(`Setting up the BEhive Tech agent team in ${found.root}.`);
  log(`Found: ${[found.repo ? `GitHub repo ${found.repo}` : "no GitHub remote", found.manager ? `package manager ${found.manager}` : "no package.json", found.claudeVersion ? `Claude Code ${found.claudeVersion}` : null, found.existing.length > 0 ? `your ${found.existing.join(", ")}` : null].filter(Boolean).join("; ")}.`);
  found.notes.forEach((note) => log(`Note: ${note}`));

  const plan = buildPlan(system, found.root, { update: flags.update, version });
  if (plan.entries.some((entry) => entry.path === MANIFEST && entry.action === "skip")) {
    system.error(`agent-team stopped: ${NS}/manifest.json is already there and isn't this team's, so ${NS}/ looks like a folder of your own. Move it, then run this again.\n\n${CONTACT}`);
    return 1;
  }
  const have = found.github ? existingLabels(system, found.repo).map((name) => name.toLowerCase()) : null;
  const labelPlan = have ? { create: labels().map((label) => label.name).filter((name) => !have.includes(name.toLowerCase())), reuse: labels().map((label) => label.name).filter((name) => have.includes(name.toLowerCase())) } : null;
  log("");
  log(describePlan(found, plan, labelPlan));
  log("");

  const pending = changes(plan);
  if (pending.length === 0 && (labelPlan?.create.length ?? 0) === 0) {
    log(`Nothing to change: this repo already has ${PACKAGE_NAME} ${version}.${plan.entries.some((entry) => entry.action === "skip") ? " Files listed as skipped stay as they are; --update replaces only the team's own." : ""}`);
    return 0;
  }
  const taken = pending.length > 0 && git(system, found.root, ["rev-parse", "--verify", "--quiet", `refs/heads/${found.branch}`]).status === 0;
  const takenText = `The branch ${found.branch} already exists here. Merge or delete it, or pick another name with --branch <name>.`;
  if (flags.dryRun) {
    log(`${taken ? `A real run would stop here: ${takenText}\n` : ""}Dry run: nothing was written, committed or created.`);
    return 0;
  }
  if (taken) {
    system.error(`agent-team stopped: ${takenText}\n\n${CONTACT}`);
    return 1;
  }
  if (!(await confirmed(system, flags, "Make these changes?"))) {
    log(system.interactive || flags.yes ? "Nothing was changed." : "Nothing was changed: init needs a yes. Run it in a terminal, or add --yes to confirm the manifest above.");
    return system.interactive ? 0 : 1;
  }

  const stopped = pending.length > 0 ? writeAndCommit(system, found, plan, version, flags) : null;
  if (stopped) {
    system.error(`agent-team stopped: ${stopped}\n\n${CONTACT}`);
    return 1;
  }
  const made = labelPlan ? createLabels(system, found.repo, labelPlan.create) : { created: [], failed: [] };
  if (labelPlan) {
    log(made.created.length > 0 ? `Created labels: ${made.created.join(", ")}.` : "No labels to create.");
    if (made.failed.length > 0) {
      log(`Could not create: ${made.failed.join(", ")}. Add them under Issues > Labels, or run init again.`);
    }
  }
  const body = prBody({ plan, labelsCreated: made.created, labelsReused: labelPlan?.reuse ?? [] });
  const bodyPath = join(found.gitDir, "BHT_PR_BODY.md");
  let code = 0;
  if (pending.length === 0) {
    log("The files were already in place; only labels changed, so there's no pull request.");
  } else if (found.github) {
    system.write(bodyPath, `${body}\n`);
    const pushed = system.passthrough("git", ["-C", found.root, "push", "-u", "origin", found.branch]).status === 0;
    const pr = pushed
      ? system.capture("gh", ["pr", "create", "--repo", found.repo, "--base", found.base, "--head", found.branch, "--title", title(flags, version), "--body-file", bodyPath])
      : null;
    if (!pushed) {
      system.error(`The commit is on ${found.branch}, but the push failed (its message is above). Push it with \`git push -u origin ${found.branch}\`, then open the PR with \`gh pr create --body-file ${bodyPath}\`.`);
      code = 1;
    } else if (pr.status !== 0) {
      system.error(`The branch is pushed, but the pull request didn't open: ${(pr.stderr || pr.stdout).trim()}\nOpen it with \`gh pr create --base ${found.base} --head ${found.branch} --body-file ${bodyPath}\`.`);
      code = 1;
    } else {
      log(`Opened the pull request: ${pr.stdout.trim()}`);
      log("Its description is the security review: every hook, what it reads and writes, network use, secrets, and how to uninstall.");
    }
  } else {
    system.write(bodyPath, `${body}\n`);
    log(`Committed on ${found.branch}. When the repo is on GitHub, push the branch and open a pull request with the description in ${bodyPath}.`);
  }
  if (pending.length > 0) {
    log(`\nYou're on the branch ${found.branch} now; \`git switch ${found.base}\` takes you back.`);
  }
  log("\nWhat to do next (also in .claude/bht/GETTING-STARTED.md):\n");
  log(gettingStarted().split("\n").slice(4).join("\n").trimEnd());
  return code;
};
