// The real command against real git and the real hook scripts, in a throwaway repo whose `origin` is a
// bare repository on disk, with stand-ins for gh and claude on PATH.
import assert from "node:assert/strict";
import { spawnSync } from "node:child_process";
import { chmodSync, existsSync, mkdirSync, mkdtempSync, readFileSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { test } from "node:test";
import { PACKAGE_ROOT } from "../lib/run.mjs";

const BIN = join(PACKAGE_ROOT, "installer", "bin", "agent-team.mjs");
const REMOTE = "https://github.com/acme/app.git";
const hasPython = spawnSync("python3", ["--version"]).status === 0;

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

test("init --yes puts the team in .claude/ through one pushed commit and one pull request, and verify passes", { skip: !hasPython }, () => {
  const { bare, repo, git, run, calls } = setUp();
  const dry = run("init", "--dry-run");
  assert.equal(dry.status, 0, dry.stderr + dry.stdout);
  assert.match(dry.stdout, /This repo uses npm\. pnpm is suggested, not required/);
  assert.equal(existsSync(join(repo, ".claude", "bht")), false);

  const result = run("init", "--yes");
  assert.equal(result.status, 0, result.stderr + result.stdout);
  assert.equal(git("rev-parse", "--abbrev-ref", "HEAD").stdout.trim(), "bht/agent-team");
  const changed = git("show", "--name-only", "--format=", "HEAD").stdout.trim().split("\n");
  assert.ok(changed.every((path) => path.startsWith(".claude/")), changed.join("\n"));
  assert.equal(readFileSync(join(repo, "CLAUDE.md"), "utf8"), "# App\n");
  assert.deepEqual(JSON.parse(readFileSync(join(repo, ".claude", "settings.json"), "utf8")).permissions, { allow: ["Bash(ls)"] });
  assert.equal(spawnSync("git", ["--git-dir", bare, "rev-parse", "--verify", "--quiet", "refs/heads/bht/agent-team"]).status, 0);
  assert.match(calls(), /gh api repos\/acme\/app\/labels -f name=in-progress/);
  assert.match(calls(), /gh pr create --repo acme\/app --base main --head bht\/agent-team --title chore: add the BEhive Tech agent team/);
  const body = readFileSync(join(repo, ".git", "BHT_PR_BODY.md"), "utf8");
  assert.match(body, /\| Hook \| Fires \| What it does \| Reads \| Writes \| Network \| Secrets \|/);
  assert.match(body, /### Uninstall\nRevert this commit/);
  assert.match(result.stdout, /Opened the pull request: https:\/\/github\.com\/acme\/app\/pull\/1/);

  const verify = run("verify");
  assert.equal(verify.status, 0, verify.stderr + verify.stdout);
  assert.match(verify.stdout, /guard-lint-config\.sh blocks an edit to eslint\.config\.js/);
  assert.match(verify.stdout, /A missing hook script blocks \(fails closed\)/);
  assert.match(verify.stdout, /All \d+ labels exist in acme\/app/);
  assert.match(readFileSync(join(repo, ".claude", "bht", "logs", "hooks.log"), "utf8"), /guard-lint-config\.sh\tPreToolUse\tEdit\teslint\.config\.js\t2\tblocked/);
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
  assert.match(result.stderr, /doesn't carry the team yet\. Run `npx @behivetech\/agent-team init` first/);
});
