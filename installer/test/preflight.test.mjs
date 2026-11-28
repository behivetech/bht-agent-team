import assert from "node:assert/strict";
import { test } from "node:test";
import { describeFailure, findRepo, githubRepo, inspectStack, runChecks, tokenScopes } from "../lib/preflight.mjs";
import { fakeSystem, READY } from "./helpers.mjs";

const without = (name) => Object.fromEntries(Object.entries(READY).filter(([key]) => !key.startsWith(name)));

test("a ready computer passes every check", () => {
  assert.deepEqual(runChecks(fakeSystem({ programs: READY })), { ok: true, notes: [] });
});

test("each missing prerequisite stops, is named, and later checks do not run", () => {
  for (const [missing, name] of [["git --version", "git"], ["claude", "Claude Code"], ["gh", "GitHub sign-in"], ["python3", "python3"], ["pnpm", "pnpm"]]) {
    const system = fakeSystem({ programs: without(missing) });
    const result = runChecks(system);
    assert.equal(result.ok, false, missing);
    assert.equal(result.failure.name, name);
  }
  const system = fakeSystem({ programs: without("git --version") });
  runChecks(system);
  assert.deepEqual(system.calls, ["git --version"]);
});

test("a failure with a guide prints the whole guide, which ends with the contact line", () => {
  const system = fakeSystem({ programs: without("claude") });
  const text = describeFailure(system, runChecks(system).failure);
  assert.match(text, /agent-team stopped at "Claude Code"/);
  assert.match(text, /# Claude Code on your own computer/);
  assert.match(text, /## Steps/);
  assert.ok(text.endsWith("*Stuck? BEhive Tech can help: https://www.behivetech.com/contact*"));
});

test("a failure without a guide says how to fix it and ends with the contact line", () => {
  const system = fakeSystem({ programs: without("pnpm") });
  const text = describeFailure(system, runChecks(system).failure);
  assert.match(text, /npm install -g pnpm/);
  assert.ok(text.endsWith("Stuck? BEhive Tech can help: https://www.behivetech.com/contact"));
});

test("gh must be signed in with the repo and project scopes", () => {
  const signedOut = runChecks(fakeSystem({ programs: { ...READY, "gh auth status": { status: 1 } } }));
  assert.match(signedOut.failure.message, /not signed in/);
  assert.equal(signedOut.failure.guide, "github.md");
  const noProject = runChecks(fakeSystem({ programs: { ...READY, "gh auth status": { stdout: "  - Token scopes: 'gist', 'repo'\n" } } }));
  assert.match(noProject.failure.message, /without the `project` scope/);
  assert.match(noProject.failure.message, /gh auth refresh -s project/);
  const neither = runChecks(fakeSystem({ programs: { ...READY, "gh auth status": { stdout: "  - Token scopes: 'gist'\n" } } }));
  assert.match(neither.failure.message, /`repo` and `project` scopes/);
});

test("a token that lists no scopes passes with a note, and the token itself is never read", () => {
  const system = fakeSystem({ programs: { ...READY, "gh auth status": { stdout: "Logged in to github.com account me (GH_TOKEN)\n" } } });
  const result = runChecks(system);
  assert.equal(result.ok, true);
  assert.match(result.notes[0], /lists no scopes/);
  assert.equal(system.calls.some((call) => call.includes("auth token") || call.includes("--show-token")), false);
});

test("Node 18 is enough, but behind a proxy it must be 22.21 or newer", () => {
  assert.equal(runChecks(fakeSystem({ programs: READY, nodeVersion: "18.0.0" })).ok, true);
  assert.equal(runChecks(fakeSystem({ programs: READY, nodeVersion: "16.20.0" })).failure.name, "Node");
  const proxied = runChecks(fakeSystem({ programs: READY, nodeVersion: "22.20.0", env: { HTTPS_PROXY: "http://proxy:8080" } }));
  assert.match(proxied.failure.message, /22\.21 or newer behind a proxy/);
  assert.equal(runChecks(fakeSystem({ programs: READY, nodeVersion: "24.1.0", env: { HTTPS_PROXY: "http://proxy:8080" } })).ok, true);
});

test("the remote must be on github.com", () => {
  assert.equal(githubRepo("https://github.com/acme/app.git"), "acme/app");
  assert.equal(githubRepo("git@github.com:acme/app"), "acme/app");
  assert.equal(githubRepo("ssh://git@github.com/acme/app.git"), "acme/app");
  assert.equal(githubRepo("https://gitlab.com/acme/app.git"), null);
  assert.equal(githubRepo("https://github.com.evil.example/acme/app.git"), null);
  assert.deepEqual(findRepo(fakeSystem({ programs: READY }), "/repo"), { ok: true, root: "/repo", repo: "acme/app" });
  const gitlab = findRepo(fakeSystem({ programs: { ...READY, "git -C /repo remote get-url origin": { stdout: "git@gitlab.com:acme/app.git\n" } } }), "/repo");
  assert.equal(gitlab.ok, false);
  assert.match(gitlab.message, /not on github\.com/);
  assert.match(gitlab.message, /only supports repositories hosted on GitHub/);
  assert.equal(findRepo(fakeSystem({ programs: { ...READY, "git -C /repo rev-parse --show-toplevel": { status: 128 } } }), "/repo").ok, false);
});

test("scopes are read from gh's own line", () => {
  assert.deepEqual(tokenScopes("  - Token scopes: 'gist', 'project', 'repo'"), ["gist", "project", "repo"]);
  assert.equal(tokenScopes("no such line"), null);
});

test("a repo that isn't React gets a warning; one run with npm, yarn or bun is named as such", () => {
  const vue = inspectStack(fakeSystem({ files: { "/repo/package.json": JSON.stringify({ dependencies: { vite: "1", vue: "3" } }) } }), "/repo");
  assert.equal(vue.isNew, false);
  assert.equal(vue.warnings.length, 1);
  assert.equal(vue.otherManager, null);
  const npm = inspectStack(fakeSystem({ files: { "/repo/package.json": "{}", "/repo/package-lock.json": "{}" } }), "/repo");
  assert.deepEqual(npm.otherManager, { name: "npm", evidence: "package-lock.json" });
  const yarn = inspectStack(fakeSystem({ files: { "/repo/package.json": JSON.stringify({ packageManager: "yarn@4.0.0" }) } }), "/repo");
  assert.equal(yarn.otherManager.name, "yarn");
  const both = inspectStack(fakeSystem({ files: { "/repo/package.json": "{}", "/repo/pnpm-lock.yaml": "", "/repo/package-lock.json": "{}" } }), "/repo");
  assert.equal(both.otherManager, null);
  const monorepo = inspectStack(
    fakeSystem({
      files: { "/repo/package.json": JSON.stringify({ packageManager: "pnpm@11.0.0" }), "/repo/apps/web/package.json": JSON.stringify({ dependencies: { next: "16", react: "19" } }) },
      dirs: { "/repo/apps": ["web"] },
    }),
    "/repo",
  );
  assert.deepEqual(monorepo, { isNew: false, warnings: [], otherManager: null });
  assert.deepEqual(inspectStack(fakeSystem(), "/repo"), { isNew: true, warnings: [], otherManager: null });
});
