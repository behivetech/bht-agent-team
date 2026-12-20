// Every git call the installer makes runs with GIT_DIR and its siblings cleared, not only the migration's.
import assert from "node:assert/strict";
import { spawnSync } from "node:child_process";
import { mkdtempSync, readdirSync, readFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { dirname, join } from "node:path";
import { test } from "node:test";
import { fileURLToPath } from "node:url";
import { git } from "../lib/pr.mjs";
import { capture, GIT_ENV, passthrough, system as realSystem } from "../lib/run.mjs";

const repoIn = (prefix) => {
  const root = mkdtempSync(join(tmpdir(), prefix));
  spawnSync("git", ["init", "-q", "-b", "main", root]);
  return root;
};

test("a git call of any module, through capture, passthrough or the pr helper, ignores a GIT_DIR in the environment", () => {
  const asked = repoIn("agent-team-asked-");
  const elsewhere = repoIn("agent-team-elsewhere-");
  const set = Object.fromEntries(GIT_ENV.map((name) => [name, join(elsewhere, ".git")]));
  Object.assign(process.env, set);
  try {
    const top = (result) => result.stdout.trim().replace(/^\/private/, "");
    const want = asked.replace(/^\/private/, "");
    assert.equal(top(capture("git", ["-C", asked, "rev-parse", "--show-toplevel"])), want, "capture");
    assert.equal(top(git(realSystem, asked, ["rev-parse", "--show-toplevel"])), want, "the helper pr.mjs, init.mjs and update.mjs use");
    assert.equal(passthrough("git", ["-C", asked, "rev-parse", "--is-inside-work-tree"], { stdio: "ignore" }).status, 0, "passthrough");
    // a program that is not git loses them too: gh, claude and a hook script start git of their own
    assert.equal(capture(process.execPath, ["-e", "process.stdout.write(process.env.GIT_DIR ?? 'unset')"]).stdout, "unset");
    assert.equal(capture(process.execPath, ["-e", "process.stdout.write(process.env.PATH ? 'kept' : 'lost')"]).stdout, "kept");
  } finally {
    Object.keys(set).forEach((name) => delete process.env[name]);
  }
});

test("no module spawns a process except through run.mjs, so no git call can skip the clearing", () => {
  const lib = join(dirname(fileURLToPath(import.meta.url)), "..", "lib");
  for (const file of readdirSync(lib).filter((each) => each.endsWith(".mjs") && each !== "run.mjs")) {
    assert.doesNotMatch(readFileSync(join(lib, file), "utf8"), /child_process/, `${file} must use capture or passthrough from run.mjs`);
  }
});
