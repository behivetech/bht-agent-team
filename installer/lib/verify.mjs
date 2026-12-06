// `npx @behivetech/agent-team verify [--live]`: proves a repo's copy of the team works.
// - the copied files are all there, as installed;
// - each hook fires through run-hook.sh, is logged, and a broken hook blocks (fails closed);
// - every agent and skill has the frontmatter Claude Code loads it by;
// - a sample issue walks the label state machine end to end: offline against the repo's labels, or with
//   --live on a real issue in the GitHub repo, which it closes again.
import { join } from "node:path";
import { githubRepo } from "./preflight.mjs";
import { readManifest } from "./plan.mjs";
import { CONTACT } from "./run.mjs";
import { AGENTS_DIR, HOOK_RUNNER, IMPORT_LINE, LOG_DIR, NS, PACKAGE_NAME, SKILL_PREFIX, WALKS, frontmatterField, sha256 } from "./team.mjs";

/** A sample hook input per script, and the exit status a working hook gives for it. */
const SAMPLES = {
  "guard-lint-config.sh": [
    { input: { hook_event_name: "PreToolUse", tool_name: "Edit", tool_input: { file_path: "eslint.config.js" } }, expect: 2, what: "blocks an edit to eslint.config.js" },
    { input: { hook_event_name: "PreToolUse", tool_name: "Edit", tool_input: { file_path: "src/index.ts" } }, expect: 0, what: "lets an edit to src/index.ts through" },
  ],
  "lint-on-write.sh": [{ input: { hook_event_name: "PostToolUse", tool_name: "Write", tool_input: { file_path: "README.md" } }, expect: 0, what: "passes a file no linter covers" }],
  "filter-test-output.sh": [{ input: { hook_event_name: "PostToolUse", tool_name: "Bash", tool_input: { command: "echo hi" }, tool_response: { stdout: "hi" } }, expect: 0, what: "leaves short output alone" }],
  "welcome-once.sh": [{ input: { hook_event_name: "SessionStart", source: "startup" }, expect: 0, what: "runs (quiet under verify)" }],
  "update-notice.sh": [{ input: { hook_event_name: "SessionStart", source: "startup" }, expect: 0, what: "runs (offline under verify)" }],
};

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

const runHook = (system, root, script, input) =>
  system.capture("bash", [join(root, HOOK_RUNNER), script], {
    cwd: root,
    input: JSON.stringify({ cwd: root, ...input }),
    // Quiet and offline: no welcome marker written, no update check, whatever the computer.
    env: { ...system.env, CLAUDE_PROJECT_DIR: root, CI: "1", BHT_TEAM_NO_UPDATE_NOTICE: "1" },
  });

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

const checkHooks = (system, root) => {
  const wired = wiredHooks(system, root);
  const results = [{ ok: wired.length > 0, text: wired.length > 0 ? `${wired.length} hooks wired in .claude/settings.json` : "No team hooks in .claude/settings.json (run init again)" }];
  for (const script of wired) {
    for (const sample of SAMPLES[script] ?? [{ input: {}, expect: 0, what: "runs" }]) {
      const before = logLines(system, root);
      const result = runHook(system, root, script, sample.input);
      const logged = logLines(system, root) > before;
      const ok = result.status === sample.expect && logged;
      results.push({ ok, text: `${script} ${sample.what}${ok ? "" : ` (exit ${result.status}, expected ${sample.expect}${logged ? "" : ", nothing logged"}): ${(result.stderr || "").trim().split("\n")[0]}`}` });
    }
  }
  const broken = runHook(system, root, "no-such-hook.sh", { hook_event_name: "PreToolUse", tool_name: "Edit" });
  results.push({ ok: broken.status === 2, text: broken.status === 2 ? "A missing hook script blocks (fails closed)" : `A missing hook script did not block (exit ${broken.status})` });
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
    system.error(`agent-team verify: ${root ? "this repo doesn't carry the team yet" : "this folder isn't a git repository"}. Run \`npx ${PACKAGE_NAME} init\` first.\n\n${CONTACT}`);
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
  log(failed === 0 ? `All checks passed. Next: .claude/bht/GETTING-STARTED.md.` : `${failed} check${failed > 1 ? "s" : ""} failed. \`npx ${PACKAGE_NAME}@latest init --update\` restores the team's files.\n\n${CONTACT}`);
  return failed === 0 ? 0 : 1;
};
