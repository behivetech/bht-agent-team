// The real command against the real scripts, in a throwaway repo, with stand-ins for gh, claude and pnpm on PATH.
import assert from "node:assert/strict";
import { spawnSync } from "node:child_process";
import { chmodSync, existsSync, mkdirSync, mkdtempSync, readFileSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { test } from "node:test";
import { PACKAGE_ROOT } from "../lib/run.mjs";

const BIN = join(PACKAGE_ROOT, "installer", "bin", "agent-team.mjs");

const standIn = (dir, name, body) => {
  const path = join(dir, name);
  writeFileSync(path, `#!/usr/bin/env bash\n${body}\n`);
  chmodSync(path, 0o755);
};

const setUp = (remote) => {
  const base = mkdtempSync(join(tmpdir(), "agent-team-"));
  const bin = join(base, "bin");
  const repo = join(base, "repo");
  mkdirSync(bin);
  mkdirSync(repo);
  // claude remembers the marketplace it was given, so update sees what init added.
  standIn(
    bin,
    "claude",
    `echo "claude $*" >> "$CALLS"
added="$(dirname "$CALLS")/marketplace-ref"
case "$*" in
  "plugin marketplace list --json") if [ -f "$added" ]; then printf '[{"name":"bht-agent-team","source":"github","repo":"behivetech/bht-agent-team","ref":"%s"}]' "$(cat "$added")"; else echo "[]"; fi ;;
  "plugin marketplace add "*) echo "\${4#*#}" > "$added" ;;
  "plugin marketplace remove "*) rm -f "$added" ;;
esac`,
  );
  standIn(bin, "pnpm", "echo 11.0.0");
  standIn(
    bin,
    "gh",
    `echo "gh $*" >> "$CALLS"
case "$1 $2" in
  "auth status") echo "  - Token scopes: 'project', 'repo'" ;;
  "api repos/acme/app") case "$*" in *owner.type*) echo Organization ;; *) echo acme/app ;; esac ;;
esac`,
  );
  const git = (...args) => spawnSync("git", ["-C", repo, ...args], { encoding: "utf8" });
  git("init", "-q");
  git("remote", "add", "origin", remote);
  writeFileSync(join(repo, "package.json"), JSON.stringify({ name: "app", packageManager: "pnpm@11.0.0", dependencies: { next: "16", react: "19" } }));
  const calls = join(base, "calls.log");
  writeFileSync(calls, "");
  const run = (...args) => spawnSync(process.execPath, [BIN, ...args], { cwd: repo, encoding: "utf8", env: { ...process.env, PATH: `${bin}:${process.env.PATH}`, CALLS: calls, HOME: base, CLAUDE_CONFIG_DIR: join(base, "config") } });
  return { base, repo, git, run, calls: () => readFileSync(calls, "utf8") };
};

test("init --yes --vendor sets a repo up from start to finish", { skip: !existsSync(join(PACKAGE_ROOT, "mcp", "dist", "index.js")) }, () => {
  const { base, repo, git, run, calls } = setUp("https://github.com/acme/app.git");
  const result = run("init", "--yes", "--vendor");
  assert.equal(result.status, 0, result.stderr + result.stdout);
  assert.match(calls(), /claude plugin marketplace add behivetech\/bht-agent-team#v\d+\.\d+\.\d+\nclaude plugin install bht-team@bht-agent-team/);
  assert.match(calls(), /gh label create ready --repo acme\/app/);
  assert.equal(calls().includes("auth token --"), false);
  for (const path of ["CLAUDE.md", ".claude/bht-profile.json", ".github/ISSUE_TEMPLATE/feature.yml", ".claude/agents/frontend.md", ".claude/bht-team/VENDORED", ".mcp.json"]) {
    assert.ok(existsSync(join(repo, path)), path);
  }
  const staged = git("diff", "--cached", "--name-only").stdout;
  assert.match(staged, /\.claude\/agents\/frontend\.md/);
  assert.match(staged, /\.mcp\.json/);
  assert.match(readFileSync(join(repo, ".claude", "bht-team", "VENDORED"), "utf8"), /from (commit [0-9a-f]+|version \d+\.\d+\.\d+) on /);
  assert.match(result.stdout, /Done\. The plugin is installed and this repo is set up\./);
  const version = JSON.parse(readFileSync(join(PACKAGE_ROOT, "package.json"), "utf8")).version;
  assert.equal(readFileSync(join(base, "config", "bht-team", "installed-version"), "utf8").trim(), version);

  // update, in the same repo: the plugin, the vendored copy and the setup are refreshed, and a section
  // the owner deleted comes back without touching one they filled in.
  const claudeMd = join(repo, "CLAUDE.md");
  const edited = readFileSync(claudeMd, "utf8").replace("- Figma: <on or off>", "- Figma: off").replace(/## Component registry\n[\s\S]*?(?=## Release and QA)/, "");
  writeFileSync(claudeMd, edited);
  const updated = run("update");
  assert.equal(updated.status, 0, updated.stderr + updated.stdout);
  // init already pinned this release, so update leaves the marketplace where it is.
  const updateCalls = calls().split("claude plugin marketplace add")[1];
  assert.match(updateCalls, /claude plugin marketplace list --json\nclaude plugin install bht-team@bht-agent-team/);
  assert.doesNotMatch(updateCalls, /marketplace (add|remove)/);
  assert.match(updated.stdout, /You already have the newest release/);
  assert.match(updated.stdout, /The refreshed copy is staged/);
  assert.match(updated.stdout, /Added to CLAUDE\.md.*"Component registry"/);
  const after = readFileSync(claudeMd, "utf8");
  assert.ok(after.includes("- Figma: off"));
  assert.ok(after.indexOf("## Component registry") < after.indexOf("## Release and QA"));
});

test("init stops on a remote that isn't GitHub, with nothing installed", () => {
  const { repo, run, calls } = setUp("https://gitlab.com/acme/app.git");
  const result = run("init", "--yes");
  assert.equal(result.status, 1);
  assert.match(result.stderr, /not on github\.com/);
  assert.equal(calls().includes("plugin"), false);
  assert.equal(existsSync(join(repo, "CLAUDE.md")), false);
});
