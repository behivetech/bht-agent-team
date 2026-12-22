// The stand-in repos `verify` runs the hooks in: made fresh outside the repo being checked, removed only when they are
// the folder that was made, and never built on after a failed git call.
import assert from "node:assert/strict";
import { spawnSync } from "node:child_process";
import { existsSync, mkdirSync, mkdtempSync, readFileSync, rmSync, symlinkSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { after, test } from "node:test";
import { system as real } from "../lib/run.mjs";
import { makeSample } from "../lib/verify.mjs";
import { HOOK_RUNNER } from "../lib/team.mjs";

// Every folder these tests make is removed when they end, whatever they asserted.
const made = [];
const temp = (prefix) => {
  const folder = mkdtempSync(join(tmpdir(), prefix));
  made.push(folder);
  return folder;
};
after(() => {
  for (const folder of made) rmSync(folder, { recursive: true, force: true });
});

const gitEnv = { ...process.env, GIT_AUTHOR_NAME: "t", GIT_AUTHOR_EMAIL: "noreply@example.com", GIT_COMMITTER_NAME: "t", GIT_COMMITTER_EMAIL: "noreply@example.com" };
const git = (cwd, ...args) => spawnSync("git", ["-C", cwd, ...args], { encoding: "utf8", env: gitEnv });

const repoWithRunner = () => {
  const root = temp("verify-root-");
  mkdirSync(join(root, HOOK_RUNNER, ".."), { recursive: true });
  writeFileSync(join(root, HOOK_RUNNER), "#!/bin/sh\n");
  return root;
};

test("the samples are made outside the repo, as repos of their own, and removed whole", () => {
  const root = repoWithRunner();
  const sample = makeSample(real, root);
  assert.ok(!sample.passing.startsWith(root), "the sample must not be inside the repo being checked");
  assert.equal(git(sample.passing, "log", "--format=%s").stdout.trim(), "sample");
  assert.equal(git(sample.failing, "ls-files").stdout.trim(), ".claude/bht-profile.json");
  // The lint hook reads the profile from the base branch as git has it fetched: the samples carry those refs, with no remote.
  for (const dir of [sample.passing, sample.failing]) {
    assert.equal(git(dir, "symbolic-ref", "refs/remotes/origin/HEAD").stdout.trim(), "refs/remotes/origin/main");
    assert.equal(git(dir, "rev-parse", "refs/remotes/origin/main").stdout, git(dir, "rev-parse", "HEAD").stdout);
    assert.equal(git(dir, "remote").stdout.trim(), "", "no remote is added and nothing is fetched");
    // Refs are reftable when this git can (2.46 or later), which is what lets the lint hook run on a disk that ignores case.
    const format = git(dir, "rev-parse", "--show-ref-format");
    assert.ok(format.status !== 0 || format.stdout.trim() === "reftable" || sample.lintRuns === !existsSync(join(dir, ".git", "head")));
  }
  sample.remove();
  assert.equal(existsSync(sample.passing), false);
  assert.equal(existsSync(join(root, ".claude", "bht", "logs")), false, "nothing was written into the repo");
});

test("a committed symlink where the old sample folder was is never followed", () => {
  const root = repoWithRunner();
  const victim = temp("verify-victim-");
  git(victim, "init", "-q");
  writeFileSync(join(victim, "keep.txt"), "mine\n");
  git(victim, "add", "keep.txt");
  git(victim, "commit", "-q", "-m", "mine");
  mkdirSync(join(root, ".claude", "bht", "logs"), { recursive: true });
  symlinkSync(victim, join(root, ".claude", "bht", "logs", "verify-sample"));
  const sample = makeSample(real, root);
  sample.remove();
  assert.equal(readFileSync(join(victim, "keep.txt"), "utf8"), "mine\n");
  assert.equal(git(victim, "log", "--format=%s").stdout.trim(), "mine", "no commit went into the linked repo");
  assert.equal(existsSync(join(victim, ".git")), true, "its .git is still there");
  assert.equal(existsSync(join(victim, ".claude")), false);
});

test("remove deletes only the folder that was made: a swapped link is left alone", () => {
  const root = repoWithRunner();
  const sample = makeSample(real, root);
  const base = join(sample.passing, "..");
  const other = temp("verify-other-");
  writeFileSync(join(other, "keep.txt"), "mine\n");
  real.removeTree(base);
  symlinkSync(other, base);
  sample.remove();
  assert.equal(readFileSync(join(other, "keep.txt"), "utf8"), "mine\n");
});

test("a failing git init stops the run before any add or commit", () => {
  const root = repoWithRunner();
  const calls = [];
  const removed = [];
  const fake = {
    ...real,
    capture: (command, args) => {
      calls.push([command, ...args].join(" "));
      return { status: args.includes("init") ? 1 : 0, stdout: "", stderr: "fatal: cannot init\n", missing: false };
    },
    removeTree: (path) => {
      removed.push(path);
      real.removeTree(path);
    },
  };
  assert.throws(() => makeSample(fake, root), /git init failed in the verify sample/);
  assert.equal(calls.some((call) => / add | commit /.test(call)), false, calls.join("\n"));
  assert.equal(removed.length, 1, "the temp folder it made is removed");
  assert.equal(removed[0].startsWith(root), false);
});
