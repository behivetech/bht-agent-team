// `update` against a real temporary git repo: the faked git in update.test.mjs accepts any path, so only
// real git can show that the commit holds exactly the files the refresh changed.
import assert from "node:assert/strict";
import { spawnSync } from "node:child_process";
import { existsSync, mkdirSync, mkdtempSync, readFileSync, realpathSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { dirname, join } from "node:path";
import { test } from "node:test";
import { main } from "../lib/cli.mjs";
import { fakeSystem, READY, TEMPLATE } from "./helpers.mjs";

const realGit = (cwd, ...args) => spawnSync("git", args, { cwd, encoding: "utf8" });
const put = (root, path, text) => {
  mkdirSync(dirname(join(root, path)), { recursive: true });
  writeFileSync(join(root, path), text);
};

test("update commits exactly the files the refresh changed: no .mcp.json needed, .prettierignore included, untracked worktrees ignored", async () => {
  const root = realpathSync(mkdtempSync(join(tmpdir(), "bht-update-")));
  realGit(root, "init", "-q", "-b", "main");
  realGit(root, "config", "user.email", "noreply@example.test");
  realGit(root, "config", "user.name", "T");
  realGit(root, "remote", "add", "origin", "git@github.com:acme/app.git");
  put(root, ".claude/bht-team/VENDORED", "Generated from version 0.9.0 on 2026-01-01.\n");
  put(root, ".prettierignore", "dist\n");
  put(root, "CLAUDE.md", TEMPLATE);
  realGit(root, "add", "-A");
  realGit(root, "commit", "-q", "-m", "first");
  put(root, ".claude/worktrees/agent-x/file.txt", "someone else's worktree\n");
  const programs = {
    ...READY,
    "git -C /repo rev-parse --show-toplevel": undefined,
    "git -C /repo remote get-url origin": undefined,
    "git -C /repo add": undefined,
    git: (args) => {
      const done = realGit(root, ...args.slice(2));
      return { status: done.status, stdout: done.stdout, stderr: done.stderr };
    },
    [`git -C ${root} push`]: {},
    "gh pr create": { stdout: "https://github.com/acme/app/pull/9\n" },
    "gh api repos/acme/app": { stdout: "main\n" },
    "claude plugin marketplace list --json": { stdout: "[]" },
    bash: (args) => {
      if (args[0].endsWith("vendor-into-repo.sh")) {
        put(root, ".prettierignore", "dist\n.claude/bht-team\n");
        put(root, ".claude/bht-team/NEW", "new\n");
      } else {
        put(root, ".github/ISSUE_TEMPLATE/feature.yml", "name: feature\n");
      }
      return {};
    },
  };
  for (const key of Object.keys(programs)) {
    if (programs[key] === undefined) {
      delete programs[key];
    }
  }
  const system = fakeSystem({ programs, cwd: root });
  const real = { ...system };
  Object.assign(system, {
    exists: (path) => (path.startsWith(root) ? existsSync(path) : real.exists(path)),
    read: (path) => (path.startsWith(root) ? readFileSync(path, "utf8") : real.read(path)),
    write: (path, text) => (path.startsWith(root) ? put(root, path.slice(root.length + 1), text) : real.write(path, text)),
  });
  const code = await main(["update", "--yes"], system);
  assert.equal(code, 0, `${system.err.join("\n")}\n${system.calls.join("\n")}`);
  const branch = realGit(root, "branch", "--list", "bht/agent-team-setup-*").stdout.trim();
  assert.match(branch, /bht\/agent-team-setup-/);
  assert.equal(realGit(root, "rev-list", "--count", `main..${branch}`).stdout.trim(), "1");
  const committed = realGit(root, "show", "--name-only", "--format=", branch).stdout.trim().split("\n").sort();
  assert.deepEqual(committed, [".claude/bht-team/NEW", ".github/ISSUE_TEMPLATE/feature.yml", ".prettierignore"]);
  assert.equal(realGit(root, "rev-parse", "--abbrev-ref", "HEAD").stdout.trim(), "main");
  assert.equal(realGit(root, "status", "--porcelain").stdout.trim(), "?? .claude/worktrees/");
});
