import assert from "node:assert/strict";
import { test } from "node:test";
import { main } from "../lib/cli.mjs";
import { HOOK_FACTS, hookTable, prBody } from "../lib/packet.mjs";
import { buildPlan, mergeSettings } from "../lib/plan.mjs";
import { AGENTS_DIR, MANIFEST, NS, agentNames, gettingStarted, hookGroups, hookList, labels, sha256, skillNames, teamFiles } from "../lib/team.mjs";
import { PACKAGE_ROOT } from "../lib/run.mjs";
import { fakeSystem, READY } from "./helpers.mjs";

/** A repo on GitHub, on its default branch, with nothing of the team in it yet. */
const REPO = {
  ...READY,
  "claude --version": { stdout: "2.1.300 (Claude Code)\n" },
  "git -C /repo rev-parse --verify --quiet HEAD": {},
  "git -C /repo rev-parse --verify --quiet refs/heads/bht/agent-team": { status: 1 },
  "git -C /repo check-ref-format": {},
  "git -C /repo status --porcelain": {},
  "git -C /repo rev-parse --abbrev-ref HEAD": { stdout: "main\n" },
  "git -C /repo rev-parse --absolute-git-dir": { stdout: "/repo/.git\n" },
  "gh api repos/acme/app --jq .default_branch": { stdout: "main\n" },
  "gh api repos/acme/app/labels?per_page=100&page=1": { stdout: "bug\nready\n" },
  "gh api repos/acme/app/labels -f": {},
  "git -C /repo switch -c": {},
  "git -C /repo commit": {},
  "git -C /repo push": {},
  "gh pr create": { stdout: "https://github.com/acme/app/pull/7\n" },
};
const PKG = { "/repo/package.json": JSON.stringify({ packageManager: "pnpm@11.0.0", dependencies: { next: "16", react: "19" } }) };

const run = async (args, options = {}) => {
  const system = fakeSystem({ programs: REPO, files: PKG, ...options });
  const code = await main(["init", ...args], system);
  return { code, system, text: system.out.join("\n"), errors: system.err.join("\n") };
};
const wrote = (system) => Object.keys(system.store).filter((path) => path.startsWith("/repo/.claude/"));

test("outside a git repository, init stops and says how to start one", async () => {
  const { code, errors } = await run(["--yes"], { programs: { ...REPO, "git -C /repo rev-parse --show-toplevel": { status: 128 } } });
  assert.equal(code, 1);
  assert.match(errors, /isn't a git repository yet/);
  assert.match(errors, /git init/);
  assert.match(errors, /gh repo create/);
});

// Claude Code's own untracked worktrees live under .claude/worktrees/: they are not a change init would mix in.
const dirtyOnly = (dirty) => ({ ...REPO, "git -C /repo status --porcelain": (args) => ({ stdout: args.includes("--untracked-files=no") ? dirty : args.includes(".mcp.json") ? "" : "?? .claude/worktrees/\n" }) });

test("untracked .claude/worktrees/ does not stop init", async () => {
  const { code, errors } = await run(["--dry-run"], { programs: dirtyOnly("") });
  assert.equal(code, 0, errors);
});

test("a real uncommitted change to a tracked file under .claude/ still stops init", async () => {
  const { code, errors, system } = await run(["--yes"], { programs: dirtyOnly(" M .claude/settings.json\n") });
  assert.equal(code, 1);
  assert.match(errors, /uncommitted changes to tracked files under \.claude\/ or \.github\//);
  assert.deepEqual(wrote(system), []);
});

test("--dry-run prints the whole manifest and changes nothing", async () => {
  const { code, system, text } = await run(["--dry-run"]);
  assert.equal(code, 0);
  assert.match(text, /Here is everything init would change in acme\/app/);
  assert.match(text, new RegExp(`add  ${AGENTS_DIR}/bht-reviewer\\.md`));
  assert.match(text, /add  \.claude\/skills\/bht-work-issue\/SKILL\.md/);
  assert.match(text, /\.claude\/settings\.json: adds 5 hook entries/);
  assert.match(text, /GitHub labels: creates .*in-progress.*; reuses 1 already there/);
  assert.match(text, /Dry run: nothing was written/);
  assert.deepEqual(wrote(system), []);
  assert.equal(system.calls.some((call) => call.includes("switch -c") || call.includes(" commit") || call.startsWith("gh pr") || call.startsWith("gh api repos/acme/app/labels -f")), false);
});

test("without a yes nothing is written; a terminal asks, and a script without --yes is told how", async () => {
  const asked = await run([], { replies: ["no"] });
  assert.equal(asked.code, 0);
  assert.match(asked.system.asked[0], /Make these changes\? Type "yes"/);
  assert.deepEqual(wrote(asked.system), []);
  const script = await run([], { interactive: false });
  assert.equal(script.code, 1);
  assert.match(script.text, /add --yes/);
  assert.deepEqual(wrote(script.system), []);
});

test("on a yes, init writes on a new branch, commits, creates the missing labels and opens one pull request", async () => {
  const { code, system, text } = await run([], { replies: ["yes"] });
  assert.equal(code, 0, system.err.join("\n"));
  const order = ["git -C /repo switch -c bht/agent-team", "git -C /repo add -A --", "git -C /repo commit -m chore: add the BEhive Tech agent team", "gh api repos/acme/app/labels -f name=in-progress", "git -C /repo push -u origin bht/agent-team", "gh pr create --repo acme/app --base main --head bht/agent-team"];
  const positions = order.map((prefix) => system.calls.findIndex((call) => call.startsWith(prefix)));
  assert.ok(positions.every((at) => at !== -1), system.calls.join("\n"));
  assert.deepEqual([...positions].sort((a, b) => a - b), positions);
  assert.equal(system.calls.some((call) => call.startsWith("gh api repos/acme/app/labels -f name=ready")), false);
  assert.ok(wrote(system).every((path) => path.startsWith("/repo/.claude/")));
  assert.ok(system.store[`/repo/${MANIFEST}`]);
  assert.match(system.store["/repo/.claude/CLAUDE.md"], /^@bht\/STANDARDS\.md\n$/);
  assert.ok(system.calls.includes(`chmod 755 /repo/${NS}/scripts/run-hook.sh`));
  assert.match(system.store["/repo/.git/BHT_PR_BODY.md"], /\| `guard-lint-config\.sh` \| PreToolUse/);
  assert.match(text, /Opened the pull request: https:\/\/github\.com\/acme\/app\/pull\/7/);
  assert.match(text, /\/bht-work-issue/);
});

test("a repo that uses npm gets the reason for pnpm as a note, never a stop", async () => {
  const { code, text } = await run(["--dry-run"], { files: { "/repo/package.json": JSON.stringify({ dependencies: { react: "19" } }), "/repo/package-lock.json": "{}" } });
  assert.equal(code, 0);
  assert.match(text, /This repo uses npm\. pnpm is suggested, not required/);
});

test("init goes on the default branch only, and won't reuse a branch that exists", async () => {
  const off = await run(["--yes"], { programs: { ...REPO, "git -C /repo rev-parse --abbrev-ref HEAD": { stdout: "feature\n" } } });
  assert.equal(off.code, 1);
  assert.match(off.errors, /You're on feature, and the team's pull request goes into main/);
  const taken = await run(["--yes"], { programs: { ...REPO, "git -C /repo rev-parse --verify --quiet refs/heads/bht/agent-team": {} } });
  assert.equal(taken.code, 1);
  assert.match(taken.errors, /The branch bht\/agent-team already exists/);
  assert.deepEqual(wrote(taken.system), []);
});

test("without GitHub, init commits on a branch and skips labels, push and pull request", async () => {
  const { code, system, text } = await run(["--yes"], { programs: { ...REPO, "git -C /repo remote get-url origin": { status: 2 } } });
  assert.equal(code, 0, system.err.join("\n"));
  assert.ok(system.calls.some((call) => call.startsWith("git -C /repo commit")));
  assert.equal(system.calls.some((call) => call.startsWith("gh api repos/") || call.startsWith("gh pr") || call.includes(" push")), false);
  assert.match(text, /Committed on bht\/agent-team/);
});

test("the user's own files are never overwritten: a clash is skipped with a diff, even with --update", () => {
  const mine = `/repo/${AGENTS_DIR}/bht-reviewer.md`;
  const system = fakeSystem({ files: { [mine]: "my own reviewer\n" } });
  for (const update of [false, true]) {
    const entry = buildPlan(system, "/repo", { update, version: "1.0.0" }).entries.find((each) => each.path === `${AGENTS_DIR}/bht-reviewer.md`);
    assert.equal(entry.action, "skip");
    assert.match(entry.why, /not the team's own; never overwritten/);
    assert.match(entry.diff, /^--- .*\(yours\)\n\+\+\+ .*\(agent-team\)/);
    assert.match(entry.diff, /- my own reviewer/);
  }
});

test("--update replaces the team's own files, keeps yours, and removes what the release dropped", () => {
  const file = teamFiles().find((each) => each.path === `${NS}/STANDARDS.md`);
  const manifest = { package: "@behivetech/agent-team", version: "0.9.0", files: { [file.path]: sha256("old\n"), [`${NS}/scripts/gone.sh`]: sha256("x") } };
  const system = fakeSystem({ files: { [`/repo/${file.path}`]: "old\n", [`/repo/${NS}/scripts/gone.sh`]: "x", [`/repo/${MANIFEST}`]: JSON.stringify(manifest) } });
  const without = buildPlan(system, "/repo", { update: false, version: "1.0.0" }).entries;
  assert.equal(without.find((each) => each.path === file.path).action, "skip");
  assert.match(without.find((each) => each.path === file.path).why, /run with --update/);
  assert.equal(without.some((each) => each.action === "remove"), false);
  const withUpdate = buildPlan(system, "/repo", { update: true, version: "1.0.0" }).entries;
  assert.equal(withUpdate.find((each) => each.path === file.path).action, "update");
  assert.equal(withUpdate.find((each) => each.path === `${NS}/scripts/gone.sh`).action, "remove");
});

test("STANDARDS.md is the whole coding-standards skill: it holds its generator and workaround rules and names no subject file", () => {
  const text = teamFiles().find((each) => each.path === `${NS}/STANDARDS.md`).content;
  assert.match(text, /^## Generators first$/m);
  assert.match(text, /^## Workarounds$/m);
  assert.doesNotMatch(text, /^## Subject files$/m);
});

test("shared files only get lines added: settings.json keeps every key and hook of yours, and isn't touched when it isn't valid JSON", () => {
  const yours = { permissions: { allow: ["Bash(ls)"] }, hooks: { PreToolUse: [{ matcher: "Bash", hooks: [{ type: "command", command: "my-hook" }] }] } };
  const merged = mergeSettings(JSON.stringify(yours, null, 4), hookGroups());
  const settings = JSON.parse(merged.text);
  assert.deepEqual(settings.permissions, yours.permissions);
  assert.equal(settings.hooks.PreToolUse[0].hooks[0].command, "my-hook");
  assert.equal(merged.added.length, hookList().length);
  assert.match(merged.text, /^\{\n {4}"permissions"/);
  assert.deepEqual(mergeSettings(merged.text, hookGroups()), { text: merged.text, added: [], dropped: [] });
  const stale = JSON.parse(merged.text);
  stale.hooks.Stop = [{ hooks: [{ type: "command", command: `sh "$CLAUDE_PROJECT_DIR/${NS}/scripts/run-hook.sh" gone.sh` }] }];
  const cleaned = mergeSettings(JSON.stringify(stale), hookGroups());
  assert.deepEqual(cleaned.dropped, [`Stop: sh "$CLAUDE_PROJECT_DIR/${NS}/scripts/run-hook.sh" gone.sh`]);
  assert.equal("Stop" in JSON.parse(cleaned.text).hooks, false);
  assert.equal(cleaned.text.includes("gone.sh"), false);
  const refused = mergeSettings("{ not json", hookGroups());
  assert.match(refused.skipped, /not valid JSON.*Nothing in it was changed/s);
  assert.match(refused.snippet, /"SessionStart"/);
  const plan = buildPlan(fakeSystem({ files: { "/repo/.claude/CLAUDE.md": "# Mine\n", "/repo/.claude/settings.json": "{ not json" } }), "/repo", { version: "1.0.0" });
  assert.equal(plan.entries.find((each) => each.path === ".claude/settings.json").action, "skip");
  assert.equal(plan.entries.find((each) => each.path === ".claude/CLAUDE.md").content, "# Mine\n@bht/STANDARDS.md\n");
});

test("a copy made by an earlier release loses its old hook entries when it is updated", () => {
  // 2.x wired five hooks through `bash`; this release wires four through `sh` and drops the update notice.
  const old = ["welcome-once.sh", "update-notice.sh", "guard-lint-config.sh", "lint-on-write.sh", "filter-test-output.sh"];
  const entry = (script) => ({ type: "command", command: `bash "$CLAUDE_PROJECT_DIR/${NS}/scripts/run-hook.sh" ${script}` });
  const before = { hooks: { SessionStart: [{ matcher: "startup", hooks: [entry(old[0]), entry(old[1])] }], PreToolUse: [{ matcher: "Edit|Write|MultiEdit", hooks: [entry(old[2])] }, { matcher: "Bash", hooks: [{ type: "command", command: "my-hook" }] }], PostToolUse: [{ matcher: "Edit|Write|MultiEdit", hooks: [entry(old[3])] }, { matcher: "Bash", hooks: [entry(old[4])] }] } };
  const merged = mergeSettings(JSON.stringify(before, null, 2), hookGroups());
  assert.deepEqual(merged.dropped.map((each) => each.split(" ").pop()).sort(), [...old].sort());
  assert.equal(merged.added.length, 5);
  const commands = Object.values(JSON.parse(merged.text).hooks).flat().flatMap((group) => group.hooks.map((hook) => hook.command));
  assert.equal(commands.filter((command) => command.startsWith("bash ")).length, 0);
  assert.equal(commands.some((command) => command.includes("update-notice")), false);
  assert.ok(commands.includes("my-hook"));
  assert.deepEqual(mergeSettings(merged.text, hookGroups()), { text: merged.text, added: [], dropped: [] });
});

test("every hook runs through run-hook.sh", () => {
  const commands = Object.values(hookGroups()).flat().flatMap((group) => group.hooks);
  assert.ok(commands.every((hook) => hook.command.startsWith(`sh "$CLAUDE_PROJECT_DIR/${NS}/scripts/run-hook.sh" `)));
  assert.deepEqual(commands.map((hook) => hook.command.split(" ").pop()), ["welcome-once.sh", "guard-lint-config.sh", "guard-subagent-posts.sh", "lint-on-write.sh", "filter-test-output.sh"]);
  // No `onFailure: "block"`: Claude Code would then block the edit in a repo that is not set up for the team
  // whenever the wrapper could not start. The wrapper itself fails the guard closed, in a set-up repo only.
  assert.equal(JSON.stringify(hookGroups()).includes("onFailure"), false);
});

test("a manifest can only name the team's own files: anything else in it is never updated or removed", () => {
  const manifest = { package: "@behivetech/agent-team", version: "0.9.0", files: { "CLAUDE.md": sha256("# App\n"), "../victim.txt": sha256("x"), [`${NS}/../../CLAUDE.md`]: sha256("x"), [`${NS}/scripts/gone.sh`]: sha256("x") } };
  const system = fakeSystem({ files: { "/repo/CLAUDE.md": "# App\n", "/victim.txt": "x", [`/repo/${NS}/scripts/gone.sh`]: "x", [`/repo/${MANIFEST}`]: JSON.stringify(manifest) } });
  const entries = buildPlan(system, "/repo", { update: true, version: "1.0.0" }).entries;
  assert.deepEqual(entries.filter((each) => each.action === "remove").map((each) => each.path), [`${NS}/scripts/gone.sh`]);
  assert.equal(entries.some((each) => each.path === "CLAUDE.md" || each.path.includes("..")), false);
});

test("a symlink in a team path stops init before anything is written, even one that points nowhere yet", async () => {
  for (const links of [{ "/repo/.claude": "/elsewhere" }, { [`/repo/${NS}/STANDARDS.md`]: "/home/me/new-file" }]) {
    const { code, system, errors } = await run(["--yes"], { links });
    assert.equal(code, 1);
    assert.match(errors, /is a symlink or sits under one.*Nothing was changed/s);
    assert.equal(system.calls.some((call) => call.startsWith("git -C /repo switch")), false);
    assert.deepEqual(wrote(system), []);
  }
});

test("a failed commit puts every file back as it was, yours included, and returns to the base branch", async () => {
  const programs = { ...REPO, "git -C /repo commit": { status: 1, stderr: "pre-commit hook failed" }, "git -C /repo reset": {}, "git -C /repo switch -q main": {}, "git -C /repo branch -q -D bht/agent-team": {} };
  const mine = { ...PKG, "/repo/.claude/settings.json": JSON.stringify({ permissions: { allow: ["Bash(ls)"] } }), "/repo/.claude/CLAUDE.md": "# Mine, never committed\n" };
  const { code, system, errors } = await run(["--yes"], { programs, files: mine });
  assert.equal(code, 1);
  assert.match(errors, /the commit failed: pre-commit hook failed\nNothing was kept: the files are back as they were, and you're on main again/);
  assert.deepEqual(wrote(system).sort(), ["/repo/.claude/CLAUDE.md", "/repo/.claude/settings.json"]);
  assert.equal(system.store["/repo/.claude/CLAUDE.md"], mine["/repo/.claude/CLAUDE.md"]);
  assert.equal(system.store["/repo/.claude/settings.json"], mine["/repo/.claude/settings.json"]);
  assert.ok(system.calls.includes("git -C /repo branch -q -D bht/agent-team"));
  // On --update, a hook script the release dropped comes back with its executable bit.
  const gone = `/repo/${NS}/scripts/gone.sh`;
  const manifest = { package: "@behivetech/agent-team", version: "0.9.0", files: { [`${NS}/scripts/gone.sh`]: sha256("x") } };
  const update = await run(["--yes", "--update"], { programs, files: { ...PKG, [gone]: "x", [`/repo/${MANIFEST}`]: JSON.stringify(manifest) }, modes: { [gone]: 0o755 } });
  assert.equal(update.code, 1);
  assert.equal(update.system.store[gone], "x");
  assert.ok(update.system.calls.includes(`chmod 755 ${gone}`));
});

test("a .gitignore that hides the team's files stops init before anything is written", async () => {
  const { code, system, errors } = await run(["--yes"], { programs: { ...REPO, "git -C /repo check-ignore": { stdout: ".claude/settings.json\n.claude/CLAUDE.md\n" } } });
  assert.equal(code, 1);
  assert.match(errors, /git ignores \.claude\/settings\.json and more.*Nothing was changed/s);
  assert.equal(system.calls.some((call) => call.startsWith("git -C /repo switch")), false);
  assert.deepEqual(wrote(system), []);
  const broken = await run(["--yes"], { programs: { ...REPO, "git -C /repo check-ignore": { status: 128, stderr: "fatal: bad .gitignore" } } });
  assert.equal(broken.code, 1);
  assert.match(broken.errors, /could not check your \.gitignore: fatal: bad \.gitignore\. Nothing was changed/);
  assert.deepEqual(wrote(broken.system), []);
});

const ON = (plugins) => ({ ...PKG, "/repo/.claude/settings.json": JSON.stringify({ enabledPlugins: plugins }) });

test("with a bht-team plugin turned on, init stops before writing anything unless --vendor-anyway", async () => {
  const stopped = await run(["--yes"], { files: ON({ "bht-team@bht-agent-team": true }) });
  assert.equal(stopped.code, 1);
  assert.match(stopped.errors, /The bht-team plugin is turned on in this repo's \.claude\/settings\.json, so this repo already has the team/);
  assert.match(stopped.errors, /--vendor-anyway/);
  assert.deepEqual(wrote(stopped.system).filter((path) => path !== "/repo/.claude/settings.json"), []);
  assert.equal(stopped.system.calls.some((call) => call.includes("switch -c") || call.startsWith("gh ")), false);
  // On this computer counts too.
  const computer = await run(["--dry-run"], { files: { ...PKG, "/home/me/.claude/settings.json": JSON.stringify({ enabledPlugins: { "bht-team-extras@bht-agent-team": true } }) } });
  assert.equal(computer.code, 1);
  assert.match(computer.errors, /The bht-team-extras plugin is turned on in this computer's Claude Code settings/);
  const off = await run(["--dry-run"], { files: ON({ "bht-team@bht-agent-team": false }) });
  assert.equal(off.code, 0);
  assert.doesNotMatch(off.text, /plugin is turned on/);
  // With the flag it goes on, and says to turn the plugins off after the merge.
  const both = await run(["--dry-run", "--vendor-anyway"], { files: ON({ "bht-team@bht-agent-team": true, "bht-team-extras@bht-agent-team": true }) });
  assert.equal(both.code, 0, both.errors);
  assert.match(both.text, /The bht-team and bht-team-extras plugins are turned on in .*--vendor-anyway asked for a copy too.*turn both plugins off/);
});

const DEV = { ...REPO, "git -C /repo rev-parse --verify --quiet refs/remotes/origin/dev": {}, "git -C /repo rev-parse --abbrev-ref HEAD": { stdout: "dev\n" } };
const PROFILE = (branches) => ({ ...PKG, "/repo/.claude/bht-profile.json": JSON.stringify({ branches }) });

test("the pull request goes into branches.base from the profile, not GitHub's default branch", async () => {
  const { code, system, text } = await run(["--yes"], { programs: DEV, files: PROFILE({ base: "dev" }) });
  assert.equal(code, 0, system.err.join("\n"));
  assert.ok(system.calls.some((call) => call.startsWith("gh pr create --repo acme/app --base dev --head bht/agent-team")), system.calls.join("\n"));
  assert.match(text, /one pull request into dev/);
  assert.doesNotMatch(text, /GitHub's default branch/);
  // Still on the default branch: told to switch to the profile's base first.
  const wrong = await run(["--yes"], { programs: { ...DEV, "git -C /repo rev-parse --abbrev-ref HEAD": { stdout: "main\n" } }, files: PROFILE({ base: "dev" }) });
  assert.equal(wrong.code, 1);
  assert.match(wrong.errors, /You're on main, and the team's pull request goes into dev/);
});

test("with no profile and a dev branch, init asks which branch the pull request goes into", async () => {
  const asked = await run([], { programs: DEV, replies: ["dev", "yes"] });
  assert.equal(asked.code, 0, asked.errors);
  assert.match(asked.system.asked[0], /This repo has a dev branch\. Open the team's pull request into dev or main\?/);
  assert.ok(asked.system.calls.some((call) => call.startsWith("gh pr create --repo acme/app --base dev")));
  const nonsense = await run([], { programs: DEV, replies: ["staging"] });
  assert.equal(nonsense.code, 1);
  assert.match(nonsense.errors, /No branch was chosen.*--base dev or --base main/s);
  assert.deepEqual(wrote(nonsense.system), []);
  // A script can't be asked: it stops and says how to choose.
  const script = await run(["--yes"], { programs: DEV });
  assert.equal(script.code, 1);
  assert.match(script.errors, /has a dev branch, and nothing says whether .* goes into dev or main.*--base dev/s);
  assert.deepEqual(wrote(script.system), []);
  // --base settles it without a question.
  const flagged = await run(["--yes", "--base", "dev"], { programs: DEV });
  assert.equal(flagged.code, 0, flagged.errors);
  assert.deepEqual(flagged.system.asked, []);
  assert.ok(flagged.system.calls.some((call) => call.startsWith("gh pr create --repo acme/app --base dev")));
});

test("falling back to GitHub's default branch is said, not silent", async () => {
  const { text } = await run(["--dry-run"]);
  assert.match(text, /Note: The pull request goes into GitHub's default branch, main, because this repo has no \.claude\/bht-profile\.json\. .*--base <branch>/);
  const bare = await run(["--dry-run"], { files: PROFILE({}) });
  assert.match(bare.text, /because \.claude\/bht-profile\.json has no branches\.base/);
  const empty = await run(["--base"]);
  assert.equal(empty.code, 1);
  assert.match(empty.errors, /--base needs a name/);
});

test("a repo with an older copy of the team is pointed at --update, and an unknown option changes nothing", async () => {
  const older = await run(["--yes"], { files: { ...PKG, [`/repo/${MANIFEST}`]: JSON.stringify({ package: "@behivetech/agent-team", version: "0.9.0", files: {} }) } });
  assert.equal(older.code, 1);
  assert.match(older.errors, /has the team at 0\.9\.0.*run this again with --update/s);
  assert.deepEqual(wrote(older.system), [`/repo/${MANIFEST}`]);
  const newer = await run(["--yes", "--update"], { files: { ...PKG, [`/repo/${MANIFEST}`]: JSON.stringify({ package: "@behivetech/agent-team", version: "99.0.0", files: {} }) } });
  assert.equal(newer.code, 1);
  assert.match(newer.errors, /newer than this copy of the command.*npx @behivetech\/agent-team@99\.0\.0 init/s);
  const typo = await run(["--dry-rnu", "--yes"]);
  assert.equal(typo.code, 1);
  assert.match(typo.errors, /unknown option --dry-rnu\. Nothing was changed/);
  assert.deepEqual(typo.system.calls, []);
});

test("the copied team is renamed into its own namespace, and nothing plugin-only is left in it", () => {
  const files = teamFiles();
  assert.ok(files.every((file) => file.path.startsWith(`${AGENTS_DIR}/`) || file.path.startsWith(".claude/skills/bht-") || file.path.startsWith(`${NS}/`)));
  // Guides are written for people and name both commands; templates are rewritten like everything else,
  // since /bht-setup-project copies them into the repo (CLAUDE.md, the profile guide, the issue form).
  const generated = files.filter((file) => !file.path.includes("/guides/"));
  assert.deepEqual(generated.filter((file) => file.content.includes("${CLAUDE_PLUGIN_ROOT}") || file.content.includes("mcp__plugin_bht-team")).map((file) => file.path), []);
  assert.ok(agentNames().length > 0 && skillNames().length > 0);
  assert.ok(files.some((file) => file.path.startsWith(`${NS}/templates/.github/`)));
  assert.deepEqual(generated.filter((file) => /bht-team:|[`\s]\/setup-project/.test(file.content)).map((file) => file.path), []);
});

test("setup-project is copied as /bht-setup-project, a conversation that reads the copy's own templates and runs no script", () => {
  const files = teamFiles();
  assert.ok(skillNames().includes("bht-setup-project"));
  const skill = files.find((file) => file.path === ".claude/skills/bht-setup-project/SKILL.md").content;
  assert.match(skill, /^name: bht-setup-project$/m);
  // The skill and the subject files it sends the agent to read the templates from the repo's own copy, and none runs a script.
  const setup = files.filter((file) => file.path.startsWith(".claude/skills/bht-setup-project/"));
  assert.deepEqual(setup.map((file) => file.path.split("/").at(-1)).sort(), [
    "SKILL.md", "ask-list.md", "branch-and-pr.md", "first-message.md", "house-style.md", "questions.md", "read-repo.md", "repo-setup.md",
    "rerun.md", "upgrade.md", "write-profile.md",
  ]);
  assert.deepEqual(setup.filter((file) => /setup-project\.sh|repo-profile\.py|python3/.test(file.content)).map((file) => file.path), []);
  const templates = [...setup.flatMap((file) => [...file.content.matchAll(/\$\{CLAUDE_PROJECT_DIR\}\/(\.claude\/bht\/templates\/[^`\s]+)/g)])].map((match) => match[1]);
  assert.ok(templates.length > 5);
  assert.deepEqual(templates.filter((path) => !files.some((file) => file.path === path)), []);
  // The installer's update command still runs the script, so it is still copied (the extras plugin takes it over).
  const script = files.find((file) => file.path === `${NS}/scripts/setup-project.sh`);
  assert.equal(script.executable, true);
  // The script finds its own files under "$HERE" (the folder above scripts/, here .claude/bht), and the templates under
  // "$TEAM", which is that same folder in a copy (the core plugin's folder beside the extras one in a checkout).
  assert.match(script.content, /TEAM="\$HERE"\n\[ -d "\$TEAM\/templates" \] \|\|/);
  // Files only: the folder test and the fallback to the core plugin's folder are not reads.
  const reads = [...script.content.matchAll(/"\$(?:HERE|TEAM)\/((?:scripts|templates)\/[^"]+)"/g)].map((match) => `${NS}/${match[1]}`);
  assert.ok(reads.length > 3);
  assert.deepEqual(reads.filter((path) => !files.some((file) => file.path === path)), []);
  assert.match(gettingStarted(), /\/bht-setup-project <owner>\/<repo>/);
  // The guides are copied as written, for both the plugin and a copy: each one naming the plugin's command names the copy's too.
  const guides = files.filter((file) => file.path.includes("/guides/") && file.content.includes("/bht-team:setup-project"));
  assert.ok(guides.length > 0);
  assert.deepEqual(guides.filter((file) => !file.content.includes("/bht-setup-project")).map((file) => file.path), []);
});

test("the security packet describes every hook, and says how to uninstall", () => {
  assert.deepEqual(Object.keys(HOOK_FACTS).sort(), [...new Set(hookList().map((hook) => hook.script))].sort());
  assert.equal(hookTable().length, hookList().length + 2);
  const plan = buildPlan(fakeSystem(), "/repo", { version: "1.0.0" });
  const body = prBody({ plan, labelsCreated: ["in-progress"], labelsReused: ["ready"] });
  assert.match(body, /### Uninstall\nRevert this commit/);
  assert.match(body, /reverting it won't remove them\. Created by init: `in-progress`\. Already there and reused: `ready`\./);
  assert.match(body, /No hook needs a secret/);
  assert.ok(labels().length > 0);
});

test("on GitHub, init stops when the default branch can't be read; with no GitHub remote it still uses the current branch", async () => {
  const unreadable = await run(["--yes"], { programs: { ...REPO, "gh api repos/acme/app --jq .default_branch": { status: 1 } } });
  assert.equal(unreadable.code, 1);
  assert.match(unreadable.errors, /default branch could not be read.*--base <branch>/s);
  assert.deepEqual(wrote(unreadable.system), []);
  const noGithub = await run(["--yes"], { programs: { ...REPO, "git -C /repo remote get-url origin": { status: 1 } } });
  assert.equal(noGithub.code, 0, noGithub.errors);
});

// #107: a repo that carries the copy can say which commit of the plugin it came from, and nothing tells it to run @latest.
const SHA = "0123456789abcdef0123456789abcdef01234567";
const CHECKOUT = (top = PACKAGE_ROOT, changed = "") => ({
  [`git -C ${PACKAGE_ROOT} rev-parse HEAD`]: { stdout: `${SHA}\n` },
  [`git -C ${PACKAGE_ROOT} rev-parse --show-toplevel`]: { stdout: `${top}\n` },
  [`git -C ${PACKAGE_ROOT} status --porcelain`]: { stdout: changed },
});
const FROM_COMMIT = (tags = "", checkout = CHECKOUT()) => ({ ...REPO, ...checkout, [`git -C ${PACKAGE_ROOT} tag --points-at ${SHA}`]: { stdout: tags } });
const recordedSource = (system) => JSON.parse(system.store[`/repo/${MANIFEST}`]).source;

test("init --update records the plugin commit in manifest.json, and the tag when that commit has one", async () => {
  const untagged = await run(["--yes", "--update"], { programs: FROM_COMMIT() });
  assert.equal(untagged.code, 0, untagged.errors);
  assert.deepEqual(recordedSource(untagged.system), { commit: SHA });
  const tagged = await run(["--yes", "--update"], { programs: FROM_COMMIT("v0.0.1\nv3.3.0\n") });
  assert.deepEqual(recordedSource(tagged.system), { commit: SHA, tag: "v3.3.0" });
  // A tag of another version on the commit is not this release's tag.
  const other = await run(["--yes", "--update"], { programs: FROM_COMMIT("v3.0.1\n") });
  assert.deepEqual(recordedSource(other.system), { commit: SHA });
});

test("the git fallback names HEAD only for the plugin repo's own root with unchanged plugin folders", async () => {
  const other = await run(["--yes", "--update"], { programs: FROM_COMMIT("", CHECKOUT("/somewhere/else")) });
  assert.deepEqual(recordedSource(other.system), { commit: null }, "a package inside another repo is not that repo's HEAD");
  const edited = await run(["--yes", "--update"], { programs: FROM_COMMIT("", CHECKOUT(PACKAGE_ROOT, " M plugins/bht-team/scripts/lint-on-write.sh\n")) });
  assert.deepEqual(recordedSource(edited.system), { commit: null }, "an edited plugin folder does not match HEAD");
});

test("a package that carries gitHead (the release workflow sets it before publishing) names that commit without git", async () => {
  const published = JSON.stringify({ ...JSON.parse(fakeSystem().read(`${PACKAGE_ROOT}/package.json`)), gitHead: SHA });
  const { code, system, errors } = await run(["--yes", "--update"], { files: { ...PKG, [`${PACKAGE_ROOT}/package.json`]: published } });
  assert.equal(code, 0, errors);
  assert.equal(recordedSource(system).commit, SHA);
});

test("when the commit cannot be told, manifest.json says null and the plan says what that costs", async () => {
  const { code, system, text } = await run(["--yes", "--update"]);
  assert.equal(code, 0);
  assert.deepEqual(recordedSource(system), { commit: null });
  assert.match(text, /could not tell which commit of the plugin it was built from.*provenance check by that tag/s);
});

test("a copy does not carry the update notice, which no hook runs", () => {
  const paths = teamFiles().map((file) => file.path);
  assert.deepEqual(paths.filter((path) => path.includes("update-notice")), []);
  assert.ok(paths.includes(`${NS}/scripts/lint-on-write.sh`));
  assert.ok(paths.includes(`${NS}/scripts/issue-labels.sh`), "the repo copy holds the label script the gh form runs");
  assert.ok(!hookList().some(({ script }) => script.includes("update-notice")));
});

test("nothing the installer prints or writes tells a repo to run it at @latest", async () => {
  const everything = [gettingStarted(), ...teamFiles().map((file) => file.content), (await run(["--dry-run"])).text];
  for (const text of everything) {
    assert.doesNotMatch(text, /agent-team@latest/);
  }
  const help = fakeSystem();
  await main(["--help"], help);
  assert.doesNotMatch(help.out.join("\n"), /agent-team@latest/);
  assert.match(help.out.join("\n"), /agent-team@<version> init/);
  assert.match(gettingStarted(), /agent-team@<newest version> init --update/);
  // The file a repo gets names the actual version in its verify command; the docs, with no version, say <version>.
  assert.match(gettingStarted("3.1.0"), /npx @behivetech\/agent-team@3\.1\.0 verify/);
  const written = teamFiles("3.1.0").find((file) => file.path.endsWith("GETTING-STARTED.md")).content;
  assert.match(written, /agent-team@3\.1\.0 verify/);
  assert.doesNotMatch(written, /agent-team@<version> verify/);
});
