// `npx @behivetech/agent-team verify [--live]`: proves a repo's copy of the team works.
// - the copied files are all there, as installed;
// - each hook does its job through run-hook.sh in a repo set up for the team, and is logged; a broken
//   guard blocks there (fails closed) and any other broken hook lets the action through (fails open);
// - every agent and skill has the frontmatter Claude Code loads it by;
// - a sample issue walks the label state machine end to end: offline against the repo's labels, or with
//   --live on a real issue in the GitHub repo, which it closes again.
import { join } from "node:path";
import { githubRepo } from "./preflight.mjs";
import { readManifest } from "./plan.mjs";
import { CONTACT } from "./run.mjs";
import { AGENTS_DIR, HOOK_RUNNER, IMPORT_LINE, LOG_DIR, NS, PACKAGE_NAME, SKILL_PREFIX, WALKS, frontmatterField, sha256 } from "./team.mjs";

/**
 * The hooks act only in a repo set up for the team, one with .claude/bht-profile.json, and the repo
 * being verified may not be set up yet. So verify makes two small stand-ins, runs the hooks on files
 * inside them, and removes them again. `passing` has a lint command that accepts the file; `failing` has
 * one that refuses it. Both commands are shell built-ins, so the check needs no linter. `passing` also
 * gets a copy of run-hook.sh with no hook script beside it, which is what a broken copy looks like.
 * The lint hook runs a profile's command only when it matches the profile on the base branch as git has it fetched
 * (refs/remotes/origin/HEAD, which must be there: nothing is guessed), so each stand-in is a one-commit git repo of its own whose
 * remote-tracking refs are made by hand: no remote is added and nothing is fetched.
 *
 * The stand-ins are built in a folder made fresh under the computer's temp folder, never inside the repo
 * being checked: a path in a repo can be a committed symlink to another repo, and git runs and a recursive
 * delete there would follow it. Only that folder is removed, and only after it is checked to be the very
 * folder that was made. Every git call must succeed, or the run stops before the next one: a failed
 * `git init` must never leave the add and the commit to run in some enclosing repo.
 */
const profileWith = (lintFile) => `${JSON.stringify({ version: 2, commands: { lintFile } }, null, 2)}\n`;

export const makeSample = (system, root) => {
  const base = system.makeTempDir("agent-team-verify-");
  const made = system.realPath(base);
  const passing = join(base, "passing");
  const failing = join(base, "failing");
  const brokenScripts = join(passing, NS, "scripts");
  const remove = () => {
    // The folder this run made, and nothing a link or a swapped path could point at instead.
    if (system.realPath(base) === made && !system.isLink(base)) {
      system.removeTree(base);
    }
  };
  let lintRuns = true;
  try {
    [join(passing, "src"), brokenScripts, join(failing, ".claude"), join(failing, "src"), join(passing, ".claude")].forEach((dir) => system.makeDir(dir));
    [
      [join(passing, ".claude", "bht-profile.json"), profileWith("test -f {file}")],
      [join(passing, "src", "index.ts"), "export {};\n"],
      [join(failing, ".claude", "bht-profile.json"), profileWith("test ! -f {file}")],
      [join(failing, "src", "index.ts"), "export {};\n"],
      [join(brokenScripts, "run-hook.sh"), system.read(join(root, HOOK_RUNNER))],
    ].forEach(([path, text]) => system.write(path, text));
    // The profile is committed and sits on the base branch, as the lint hook requires of a profile whose command it runs.
    for (const dir of [passing, failing]) {
      const git = (...args) => {
        const result = system.capture("git", ["-C", dir, "-c", "user.name=agent-team verify", "-c", "user.email=verify@localhost", "-c", "commit.gpgsign=false", "-c", "core.hooksPath=/dev/null", ...args]);
        if (result.status !== 0) {
          throw new Error(`git ${args[0]} failed in the verify sample (${(result.stderr || "no output").trim().split("\n")[0]})`);
        }
      };
      // The lint hook runs nothing where refs are files and the disk ignores letter case, so a sample keeps its refs in
      // reftable when this git can (2.46 or later). Otherwise it is a plain repo, and `lintRuns` says whether the hook can run in it.
      const reftable = system.capture("git", ["-C", dir, "init", "-q", "--ref-format=reftable"]).status === 0;
      if (!reftable) {
        git("init", "-q");
      }
      lintRuns = reftable || !system.exists(join(dir, ".git", "head"));
      git("add", "-f", ".claude/bht-profile.json");
      git("commit", "-q", "--no-verify", "-m", "sample");
      git("update-ref", "refs/remotes/origin/main", "HEAD");
      git("symbolic-ref", "refs/remotes/origin/HEAD", "refs/remotes/origin/main");
    }
  } catch (error) {
    remove();
    throw error;
  }
  return { lintRuns, passing, failing, brokenRunner: join(brokenScripts, "run-hook.sh"), brokenLog: join(passing, NS, "logs", "hooks.log"), remove };
};

const toolInput = (event, tool, path) => ({ hook_event_name: event, tool_name: tool, tool_input: { file_path: path } });

/** Sample hook inputs per script: the folder that stands for the project, the exit status a working hook gives, and what it prints. */
const samples = ({ passing, failing }) => ({
  "guard-lint-config.sh": [
    { project: passing, input: toolInput("PreToolUse", "Edit", join(passing, "eslint.config.js")), expect: 2, what: "blocks an edit to eslint.config.js in a repo set up for the team" },
    { project: passing, input: toolInput("PreToolUse", "Edit", join(passing, "src", "index.ts")), expect: 0, what: "lets an edit to src/index.ts through" },
  ],
  "lint-on-write.sh": [
    { project: passing, input: toolInput("PostToolUse", "Write", join(passing, "src", "index.ts")), expect: 0, prints: /^$/, what: "runs the profile's lint command on the file just written" },
    { project: failing, input: toolInput("PostToolUse", "Write", join(failing, "src", "index.ts")), expect: 0, prints: /"decision":"block"/, what: "hands a failed lint back to Claude" },
  ],
  "filter-test-output.sh": [{ project: passing, input: { hook_event_name: "PostToolUse", tool_name: "Bash", tool_input: { command: "echo hi" }, tool_response: { stdout: "hi" } }, expect: 0, prints: /^$/, what: "leaves short output alone" }],
  "welcome-once.sh": [{ project: passing, input: { hook_event_name: "SessionStart", source: "startup" }, expect: 0, what: "runs (quiet under verify)" }],
});

/** The scripts the repo's settings.json runs through run-hook.sh. */
const wiredHooks = (system, root) => {
  let settings = {};
  try {
    settings = JSON.parse(system.read(join(root, ".claude", "settings.json")));
  } catch {
    settings = {};
  }
  return Object.values(settings.hooks ?? {})
    .flat()
    .flatMap((group) => group.hooks ?? [])
    .map((hook) => String(hook.command ?? ""))
    .filter((command) => command.includes(HOOK_RUNNER))
    .map((command) => command.split(" ").pop());
};

const runHook = (system, runner, script, input, project) =>
  system.capture("sh", [runner, script], {
    cwd: project,
    input: JSON.stringify({ cwd: project, ...input }),
    // Quiet: no welcome marker written, whatever the computer. The guard's override is switched off, so a
    // person who has it set still sees the guard checked.
    env: { ...system.env, CLAUDE_PROJECT_DIR: project, CI: "1", BHT_ALLOW_LINT_CONFIG: "0" },
  });

// After a block, run-hook.sh writes its log line in the background (the block must not wait on it), so
// a check of the log waits a moment for that line.
const pause = (ms) => Atomics.wait(new Int32Array(new SharedArrayBuffer(4)), 0, 0, ms);
const waitFor = (test, ms = 5000) => {
  const end = Date.now() + ms;
  while (!test() && Date.now() < end) {
    pause(25);
  }
  return test();
};

const logLines = (system, root) => {
  const path = join(root, LOG_DIR, "hooks.log");
  return system.exists(path) ? system.read(path).split("\n").filter(Boolean).length : 0;
};

const checkFiles = (manifest, system, root) => {
  const missing = Object.keys(manifest.files).filter((path) => !system.exists(join(root, path)));
  const edited = Object.entries(manifest.files).filter(([path, hash]) => system.exists(join(root, path)) && sha256(system.read(join(root, path))) !== hash);
  const results = [{ ok: missing.length === 0, text: missing.length === 0 ? `All ${Object.keys(manifest.files).length} of the team's files are there` : `Missing: ${missing.join(", ")} (run init --update to restore them)` }];
  if (edited.length > 0) {
    results.push({ ok: true, text: `Note: ${edited.length} of the team's files were edited since install (${edited.slice(0, 3).map(([path]) => path).join(", ")}${edited.length > 3 ? ", ..." : ""}); init --update replaces them` });
  }
  const claudeMd = join(root, ".claude", "CLAUDE.md");
  const imported = system.exists(claudeMd) && system.read(claudeMd).split("\n").some((line) => line.trim() === IMPORT_LINE);
  results.push({ ok: imported, text: imported ? `.claude/CLAUDE.md imports the coding standards` : `.claude/CLAUDE.md is missing the line ${IMPORT_LINE}` });
  return results;
};

const firstLine = (text) => (text || "").trim().split("\n")[0];

const checkHooks = (system, root) => {
  const wired = wiredHooks(system, root);
  const results = [{ ok: wired.length > 0, text: wired.length > 0 ? `${wired.length} hooks wired in .claude/settings.json` : "No team hooks in .claude/settings.json (run init again)" }];
  if (wired.length === 0 || !system.exists(join(root, HOOK_RUNNER))) {
    return results;
  }
  const runner = join(root, HOOK_RUNNER);
  let sample;
  try {
    sample = makeSample(system, root);
  } catch (error) {
    return [...results, { ok: false, text: `Could not set up the hook sample: ${error.message}` }];
  }
  try {
    const known = samples(sample);
    for (const script of wired) {
      if (script === "lint-on-write.sh" && !sample.lintRuns) {
        results.push({ ok: true, text: "Not checked: lint-on-write.sh runs nothing where this disk ignores letter case and the refs are files; run `git refs migrate --ref-format=reftable` in a repo (git 2.46 or later) to use it here" });
        continue;
      }
      for (const each of known[script] ?? [{ project: sample.passing, input: {}, expect: 0, what: "runs" }]) {
        const before = logLines(system, root);
        const result = runHook(system, runner, script, each.input, each.project);
        const logged = waitFor(() => logLines(system, root) > before);
        const printed = !each.prints || each.prints.test(result.stdout.trim());
        const ok = result.status === each.expect && logged && printed;
        const why = [result.status === each.expect ? null : `exit ${result.status}, expected ${each.expect}`, logged ? null : "nothing logged", printed ? null : "it did not print what a working hook prints"].filter(Boolean).join(", ");
        results.push({ ok, text: `${script} ${each.what}${ok ? "" : ` (${why}): ${firstLine(result.stderr)}`}` });
      }
    }
    const edit = toolInput("PreToolUse", "Edit", join(sample.passing, "src", "index.ts"));
    const guard = runHook(system, sample.brokenRunner, "guard-lint-config.sh", edit, sample.passing);
    const named = guard.stderr.includes("BHT_ALLOW_LINT_CONFIG=1");
    // Its log line comes in the background; it is waited for so the sample can be removed whole.
    waitFor(() => system.exists(sample.brokenLog));
    results.push({ ok: guard.status === 2 && named, text: guard.status === 2 && named ? "A guard whose script is missing blocks and names the override (fails closed)" : `A guard whose script is missing did not block and name the override (exit ${guard.status}): ${firstLine(guard.stderr)}` });
    const lint = runHook(system, sample.brokenRunner, "lint-on-write.sh", toolInput("PostToolUse", "Write", join(sample.passing, "src", "index.ts")), sample.passing);
    results.push({ ok: lint.status === 0, text: lint.status === 0 ? "Any other hook whose script is missing lets the action through (fails open)" : `A lint hook whose script is missing stopped the action (exit ${lint.status}): ${firstLine(lint.stderr)}` });
  } finally {
    sample.remove();
  }
  return results;
};

const checkLoads = (system, root) => {
  const results = [];
  const agentDir = join(root, AGENTS_DIR);
  const agents = system.list(agentDir).filter((file) => file.endsWith(".md"));
  const badAgents = agents.filter((file) => {
    const text = system.read(join(agentDir, file));
    return frontmatterField(text, "name") !== file.replace(/\.md$/, "") || !frontmatterField(text, "description");
  });
  results.push({ ok: agents.length > 0 && badAgents.length === 0, text: badAgents.length === 0 ? `${agents.length} agents load (name and description in each)` : `Agents that won't load by their name: ${badAgents.join(", ")}` });
  const skills = system.list(join(root, ".claude", "skills")).filter((name) => name.startsWith(SKILL_PREFIX));
  const badSkills = skills.filter((name) => {
    const path = join(root, ".claude", "skills", name, "SKILL.md");
    const text = system.exists(path) ? system.read(path) : "";
    return frontmatterField(text, "name") !== name || !frontmatterField(text, "description");
  });
  results.push({ ok: skills.length > 0 && badSkills.length === 0, text: badSkills.length === 0 ? `${skills.length} skills load (SKILL.md with name and description)` : `Skills that won't load: ${badSkills.join(", ")}` });
  return results;
};

/** Every walk's moves must use labels the repo has, in an order the rules allow. */
const walkOffline = (names) =>
  WALKS.map((walk) => {
    const unknown = [...new Set(walk.steps.flatMap((step) => step.labels))].filter((name) => !names.includes(name));
    return { ok: unknown.length === 0, text: unknown.length === 0 ? `Every label the "${walk.name}" path uses is defined (checked offline; --live moves a real issue): ${walk.steps.map((step) => (step.closed ? "closed" : step.labels.join("+"))).join(" > ")}` : `"${walk.name}" needs labels the repo doesn't have: ${unknown.join(", ")}` };
  });

const walkLive = (system, repo) => {
  const results = [];
  const created = system.capture("gh", ["api", `repos/${repo}/issues`, "-f", `title=agent-team verify: sample issue (closes itself)`, "-f", `body=Opened by \`npx ${PACKAGE_NAME} verify --live\` to walk the label state machine. It closes itself when the walk ends.`, "--jq", ".number"]);
  const number = created.stdout.trim();
  if (created.status !== 0 || !number) {
    return [{ ok: false, text: `Could not open the sample issue in ${repo}: ${(created.stderr || "").trim()}` }];
  }
  const [walk] = WALKS;
  for (const step of walk.steps.filter((each) => !each.closed)) {
    const set = system.capture("gh", ["api", "-X", "PUT", `repos/${repo}/issues/${number}/labels`, ...step.labels.flatMap((name) => ["-f", `labels[]=${name}`]), "--jq", "[.[].name]|sort|join(\",\")"]);
    const ok = set.status === 0 && set.stdout.trim() === [...step.labels].sort().join(",");
    results.push({ ok, text: `#${number} carries ${step.labels.join(" + ")}${ok ? "" : ` (GitHub says: ${set.stdout.trim() || set.stderr.trim()})`}` });
  }
  const closed = system.capture("gh", ["api", "-X", "PATCH", `repos/${repo}/issues/${number}`, "-f", "state=closed", "-f", "state_reason=not_planned", "--jq", ".state"]);
  system.capture("gh", ["api", "-X", "DELETE", `repos/${repo}/issues/${number}/labels`]);
  results.push({ ok: closed.stdout.trim() === "closed", text: `#${number} closed again` });
  return results;
};

const checkWorkflow = (system, root, flags) => {
  let bundled = [];
  try {
    bundled = JSON.parse(system.read(join(root, NS, "templates", "labels.json"))).map((label) => label.name);
  } catch {
    bundled = [];
  }
  const remote = system.capture("git", ["-C", root, "remote", "get-url", "origin"]);
  const repo = remote.status === 0 ? githubRepo(remote.stdout) : null;
  const listed = repo ? system.capture("gh", ["api", `repos/${repo}/labels?per_page=100`, "--jq", ".[].name"]) : null;
  const onGitHub = listed?.status === 0 ? listed.stdout.split("\n").filter(Boolean) : null;
  const results = walkOffline(bundled);
  if (onGitHub) {
    const missing = bundled.filter((name) => !onGitHub.some((have) => have.toLowerCase() === name.toLowerCase()));
    results.push({ ok: missing.length === 0, text: missing.length === 0 ? `All ${bundled.length} labels exist in ${repo}` : `Labels missing in ${repo}: ${missing.join(", ")} (init creates them)` });
  } else {
    results.push({ ok: true, text: "Note: GitHub not reachable (no github.com origin, or gh not signed in), so the labels in GitHub weren't checked" });
  }
  if (flags.live) {
    results.push(...(onGitHub ? walkLive(system, repo) : [{ ok: false, text: "--live needs a GitHub repo and gh signed in" }]));
  } else {
    results.push({ ok: true, text: "Add --live to walk a real sample issue in GitHub (it opens one and closes it again)" });
  }
  return results;
};

export const verify = async (flags, system) => {
  const { log } = system;
  const top = system.capture("git", ["-C", system.cwd, "rev-parse", "--show-toplevel"]);
  const root = top.status === 0 ? top.stdout.trim() : null;
  const manifest = root ? readManifest(system, root) : null;
  if (!manifest) {
    system.error(`agent-team verify: ${root ? "this repo doesn't carry the team yet" : "this folder isn't a git repository"}. Run \`npx ${PACKAGE_NAME}@<version> init\` first.\n\n${CONTACT}`);
    return 1;
  }
  log(`Checking the agent team (${PACKAGE_NAME} ${manifest.version}) in ${root}.\n`);
  const sections = [
    ["Files", checkFiles(manifest, system, root)],
    ["Hooks", checkHooks(system, root)],
    ["Agents and skills", checkLoads(system, root)],
    ["Issue workflow", checkWorkflow(system, root, flags)],
  ];
  let failed = 0;
  for (const [title, results] of sections) {
    log(title);
    results.forEach((result) => {
      failed += result.ok ? 0 : 1;
      log(`  ${result.ok ? "ok  " : "FAIL"}  ${result.text}`);
    });
    log("");
  }
  log(failed === 0 ? `All checks passed. Next: .claude/bht/GETTING-STARTED.md.` : `${failed} check${failed > 1 ? "s" : ""} failed. \`npx ${PACKAGE_NAME}@${manifest.version} init --update\` restores the team's files.\n\n${CONTACT}`);
  return failed === 0 ? 0 : 1;
};
