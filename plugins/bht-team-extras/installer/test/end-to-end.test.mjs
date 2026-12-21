// The real command against real git and the real hook scripts, in a throwaway repo whose `origin` is a
// bare repository on disk, with stand-ins for gh and claude on PATH.
import assert from "node:assert/strict";
import { spawnSync } from "node:child_process";
import { chmodSync, existsSync, mkdirSync, mkdtempSync, readFileSync, realpathSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { test } from "node:test";
import { EXTRAS_ROOT, PACKAGE_ROOT } from "../lib/run.mjs";

const BIN = join(EXTRAS_ROOT, "installer", "bin", "agent-team.mjs");
const REMOTE = "https://github.com/acme/app.git";

const standIn = (dir, name, body) => {
  const path = join(dir, name);
  writeFileSync(path, `#!/usr/bin/env bash\n${body}\n`);
  chmodSync(path, 0o755);
};

const setUp = () => {
  const base = mkdtempSync(join(tmpdir(), "agent-team-"));
  const bin = join(base, "bin");
  const repo = join(base, "repo");
  const bare = join(base, "origin.git");
  mkdirSync(bin);
  mkdirSync(repo);
  standIn(bin, "claude", `[ "$1" = "--version" ] && echo "2.1.300 (Claude Code)"`);
  // gh remembers the labels it was asked to create, so verify sees them.
  standIn(
    bin,
    "gh",
    `echo "gh $*" >> "$CALLS"
labels="$(dirname "$CALLS")/labels"
touch "$labels"
case "$*" in
  "auth status") echo "  - Token scopes: 'project', 'repo'" ;;
  "api repos/acme/app --jq .default_branch") echo main ;;
  "api repos/acme/app/labels?"*) echo bug; cat "$labels" ;;
  "api repos/acme/app/labels -f name="*) echo "\${4#name=}" >> "$labels" ;;
  "pr create "*) echo https://github.com/acme/app/pull/1 ;;
esac`,
  );
  const git = (...args) => spawnSync("git", ["-C", repo, ...args], { encoding: "utf8" });
  spawnSync("git", ["init", "-q", "--bare", bare]);
  git("init", "-q", "-b", "main");
  git("config", "user.email", "noreply@example.com");
  git("config", "user.name", "Test");
  git("remote", "add", "origin", REMOTE);
  git("config", `url.${bare}.pushInsteadOf`, REMOTE);
  mkdirSync(join(repo, ".claude"));
  writeFileSync(join(repo, ".claude", "settings.json"), JSON.stringify({ permissions: { allow: ["Bash(ls)"] } }, null, 2));
  writeFileSync(join(repo, "CLAUDE.md"), "# App\n");
  writeFileSync(join(repo, "package.json"), JSON.stringify({ name: "app", dependencies: { next: "16", react: "19" } }));
  writeFileSync(join(repo, "package-lock.json"), "{}");
  git("add", "-A");
  git("commit", "-qm", "First commit");
  const calls = join(base, "calls.log");
  writeFileSync(calls, "");
  const run = (...args) => spawnSync(process.execPath, [BIN, ...args], { cwd: repo, encoding: "utf8", env: { ...process.env, PATH: `${bin}:${process.env.PATH}`, CALLS: calls, HOME: base, CLAUDE_CONFIG_DIR: join(base, "config") } });
  return { base, bare, repo, git, run, calls: () => readFileSync(calls, "utf8") };
};

// No hook needs python3 any more, so this runs wherever node, git and a shell with awk are.
test("init --yes puts the team in .claude/ through one pushed commit and one pull request, and verify passes", () => {
  const { bare, repo, git, run, calls } = setUp();
  const dry = run("init", "--dry-run");
  assert.equal(dry.status, 0, dry.stderr + dry.stdout);
  assert.match(dry.stdout, /This repo uses npm\. pnpm is suggested, not required/);
  assert.equal(existsSync(join(repo, ".claude", "bht")), false);

  const result = run("init", "--yes");
  assert.equal(result.status, 0, result.stderr + result.stdout);
  assert.equal(git("rev-parse", "--abbrev-ref", "HEAD").stdout.trim(), "bht/agent-team");
  const changed = git("show", "--name-only", "--format=", "HEAD").stdout.trim().split("\n");
  assert.ok(changed.every((path) => path.startsWith(".claude/") || path === ".mcp.json"), changed.join("\n"));
  assert.equal(readFileSync(join(repo, "CLAUDE.md"), "utf8"), "# App\n");
  assert.deepEqual(JSON.parse(readFileSync(join(repo, ".claude", "settings.json"), "utf8")).permissions, { allow: ["Bash(ls)"] });
  assert.equal(spawnSync("git", ["--git-dir", bare, "rev-parse", "--verify", "--quiet", "refs/heads/bht/agent-team"]).status, 0);
  assert.match(calls(), /gh api repos\/acme\/app\/labels -f name=in-progress/);
  assert.match(calls(), /gh pr create --repo acme\/app --base main --head bht\/agent-team --title chore: add the BEhive Tech agent team/);
  // The copy says which commit of the plugin its files came from (#107): this test runs from a checkout, so git names it, but only
  // when the plugin folders have no uncommitted change (a checkout under edit must not claim HEAD).
  const manifest = JSON.parse(readFileSync(join(repo, ".claude", "bht", "manifest.json"), "utf8"));
  const head = spawnSync("git", ["-C", PACKAGE_ROOT, "rev-parse", "HEAD"], { encoding: "utf8" }).stdout.trim();
  const top = spawnSync("git", ["-C", PACKAGE_ROOT, "rev-parse", "--show-toplevel"], { encoding: "utf8" }).stdout.trim();
  const dirty = spawnSync("git", ["-C", PACKAGE_ROOT, "status", "--porcelain", "--untracked-files=all", "--", "plugins/bht-team", "plugins/bht-team-extras"], { encoding: "utf8" }).stdout.trim() !== "";
  if (top === realpathSync(PACKAGE_ROOT) && !dirty) {
    assert.equal(manifest.source?.commit, head, "manifest.json must name the plugin commit the files came from");
  } else {
    assert.equal(manifest.source?.commit, null, "an edited or nested checkout must not claim HEAD");
  }
  const body = readFileSync(join(repo, ".git", "BHT_PR_BODY.md"), "utf8");
  assert.match(body, /\| Hook \| Fires \| What it does \| Reads \| Writes \| Network \| Secrets \|/);
  assert.match(body, /### Uninstall\nRevert this commit/);
  assert.match(result.stdout, /Opened the pull request: https:\/\/github\.com\/acme\/app\/pull\/1/);

  const verify = run("verify");
  assert.equal(verify.status, 0, verify.stderr + verify.stdout);
  assert.match(verify.stdout, /ok {4}4 hooks wired in \.claude\/settings\.json/);
  assert.match(verify.stdout, /ok {4}guard-lint-config\.sh blocks an edit to eslint\.config\.js in a repo set up for the team/);
  assert.match(verify.stdout, /ok {4}guard-lint-config\.sh lets an edit to src\/index\.ts through/);
  assert.match(verify.stdout, /ok {4}lint-on-write\.sh runs the profile's lint command on the file just written/);
  assert.match(verify.stdout, /ok {4}lint-on-write\.sh hands a failed lint back to Claude/);
  assert.match(verify.stdout, /ok {4}filter-test-output\.sh leaves short output alone/);
  assert.match(verify.stdout, /ok {4}welcome-once\.sh runs \(quiet under verify\)/);
  assert.match(verify.stdout, /ok {4}A guard whose script is missing blocks and names the override \(fails closed\)/);
  assert.match(verify.stdout, /ok {4}Any other hook whose script is missing lets the action through \(fails open\)/);
  assert.match(verify.stdout, /All \d+ labels exist in acme\/app/);
  const log = readFileSync(join(repo, ".claude", "bht", "logs", "hooks.log"), "utf8");
  assert.match(log, /guard-lint-config\.sh\tPreToolUse\tEdit\t[^\t]*\/agent-team-verify-[^\t]*\/passing\/eslint\.config\.js\t2\tblocked\n/);
  assert.match(log, /lint-on-write\.sh\tPostToolUse\tWrite\t[^\t]*\/agent-team-verify-[^\t]*\/failing\/src\/index\.ts\t0\tok\n/);
  // verify leaves nothing behind but its log lines, and the repo itself is not set up yet: its own
  // lint config can still be edited, because no hook acts before .claude/bht-profile.json exists.
  assert.equal(existsSync(join(repo, ".claude", "bht", "logs", "verify-sample")), false);
  assert.equal(git("status", "--porcelain").stdout.trim(), "");
  const guard = (path) => spawnSync("sh", [join(repo, ".claude", "bht", "scripts", "run-hook.sh"), "guard-lint-config.sh"], { cwd: repo, encoding: "utf8", input: JSON.stringify({ hook_event_name: "PreToolUse", tool_name: "Edit", tool_input: { file_path: path } }), env: { ...process.env, CLAUDE_PROJECT_DIR: repo, BHT_ALLOW_LINT_CONFIG: "0" } });
  assert.deepEqual([guard(join(repo, "eslint.config.js")).status, guard(join(repo, "eslint.config.js")).stderr], [0, ""]);
  writeFileSync(join(repo, ".claude", "bht-profile.json"), '{ "version": 2 }\n');
  assert.equal(guard(join(repo, "eslint.config.js")).status, 2);
  assert.match(guard(join(repo, "eslint.config.js")).stderr, /BHT_ALLOW_LINT_CONFIG=1/);
  spawnSync("rm", [join(repo, ".claude", "bht-profile.json")]);
  assert.equal(git("status", "--porcelain").stdout.trim(), "");

  git("switch", "-q", "main");
  git("merge", "-q", "bht/agent-team");
  const again = run("init", "--yes");
  assert.equal(again.status, 0, again.stderr + again.stdout);
  assert.match(again.stdout, /Nothing to change/);
});

test("verify in a repo without the team says to run init", () => {
  const { run } = setUp();
  const result = run("verify");
  assert.equal(result.status, 1);
  assert.match(result.stderr, /doesn't carry the team yet\. Run `npx @behivetech\/agent-team@<version> init` first/);
});
