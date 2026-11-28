import assert from "node:assert/strict";
import { test } from "node:test";
import { main } from "../lib/cli.mjs";
import { recordAnswers } from "../lib/claude-md.mjs";
import { QUESTIONS } from "../lib/questions.mjs";
import { PACKAGE_ROOT } from "../lib/run.mjs";
import { fakeSystem, READY, TEMPLATE } from "./helpers.mjs";
import { readFileSync } from "node:fs";

const VERSION = JSON.parse(readFileSync(`${PACKAGE_ROOT}/package.json`, "utf8")).version;
const listed = (marketplace) => ({ stdout: JSON.stringify(marketplace ? [marketplace] : []) });

const APP = { "/repo/package.json": JSON.stringify({ packageManager: "pnpm@11.0.0", dependencies: { next: "16", react: "19" } }) };
const run = async (argv, options) => {
  const system = fakeSystem({ programs: READY, files: APP, ...options });
  const code = await main(argv, system);
  return { code, system, text: system.out.join("\n"), errors: system.err.join("\n") };
};

test("a missing prerequisite stops init before anything is asked, installed or written", async () => {
  const programs = Object.fromEntries(Object.entries(READY).filter(([key]) => !key.startsWith("claude")));
  const { code, system, errors } = await run(["init"], { programs });
  assert.equal(code, 1);
  assert.match(errors, /Claude Code is not installed/);
  assert.match(errors, /## Steps/);
  assert.deepEqual(system.asked, []);
  assert.equal(system.calls.some((call) => call.startsWith("bash") || call.includes("plugin")), false);
});

test("a non-GitHub remote stops init with an explanation", async () => {
  const { code, system, errors } = await run(["init"], { programs: { ...READY, "git -C /repo remote get-url origin": { stdout: "https://bitbucket.org/acme/app.git\n" } } });
  assert.equal(code, 1);
  assert.match(errors, /not on github\.com/);
  assert.match(errors, /Stuck\? BEhive Tech can help/);
  assert.equal(system.calls.some((call) => call.includes("plugin")), false);
});

test("a ready computer: every question is explained before it is asked, then the plugin is installed and the repo set up", async () => {
  const { code, system, text } = await run(["init"], { replies: ["n", "n", "n", "n"] });
  assert.equal(code, 0);
  const existing = QUESTIONS.filter((question) => !question.onlyWhenNew);
  assert.deepEqual(system.asked, existing.map((question) => question.prompt));
  for (const question of existing) {
    assert.ok(text.indexOf(question.explain[0]) !== -1, question.key);
  }
  const order = [`claude plugin marketplace add behivetech/bht-agent-team#v${VERSION}`, "claude plugin install bht-team@bht-agent-team", `bash ${PACKAGE_ROOT}/scripts/setup-project.sh acme/app /repo`];
  const positions = order.map((call) => system.calls.indexOf(call));
  assert.ok(positions.every((position) => position !== -1), system.calls.join("\n"));
  assert.deepEqual([...positions].sort((a, b) => a - b), positions);
  const written = system.store["/repo/CLAUDE.md"];
  for (const line of ["- Figma: off", "- QA agent: off", "- Host: none yet", "- Component registry: off"]) {
    assert.ok(written.includes(`\n${line}\n`), line);
  }
  assert.ok(written.includes("- Flow: <release train, or main only>"), "the flow lines above QA agent stay");
  assert.equal(written.includes("QA account password variable"), false);
  assert.match(text, /first session opens a short welcome/);
  assert.match(text, /\/bht-team:setup-project acme\/app there/);
});

test("yes answers are left for the first session, which has the guides", async () => {
  const { code, system, text } = await run(["init"], { replies: ["y", "y", "v", "y"] });
  assert.equal(code, 0);
  assert.equal(system.store["/repo/CLAUDE.md"], TEMPLATE);
  assert.match(text, /to finish setup: the design step \(Figma\), the QA agent, hosting, your own component registry, and your GitHub Project/);
  assert.match(text, /add the Vercel plugin to Claude Code/);
});

test("a new repo is asked about the stack first, and offered a starter", async () => {
  const { code, system, text } = await run(["init"], { files: {}, replies: ["y", "l", "l", "o", "Netlify", "l"] });
  assert.equal(code, 0);
  assert.equal(system.asked[0], QUESTIONS[0].prompt);
  assert.match(text, /We suggest Next\.js for the app and Turborepo/);
  const written = system.store["/repo/CLAUDE.md"];
  assert.ok(written.includes("- Next.js, TypeScript, pnpm, Turborepo (chosen at install; not scaffolded yet)"));
  assert.ok(written.includes("\n- Host: Netlify\n"));
  assert.equal(written.includes("- Vercel project:"), false);
  assert.match(text, /pnpm dlx create-turbo@latest/);
  assert.match(text, /npx create-bht-component-registry <folder>/);
  const published = await run(["init", "--yes"], { files: {}, programs: { ...READY, "npm view create-bht-app version": { stdout: "1.0.0\n" } } });
  assert.match(published.text, /npx create-bht-app <folder>/);
});

test("--yes and a session with no terminal ask nothing and record nothing", async () => {
  for (const options of [{ argv: ["init", "--yes"] }, { argv: ["init"], interactive: false }]) {
    const { code, system } = await run(options.argv, { interactive: options.interactive ?? true });
    assert.equal(code, 0);
    assert.deepEqual(system.asked, []);
    assert.equal(system.store["/repo/CLAUDE.md"], TEMPLATE);
  }
});

test("--vendor copies the team into the repo and stages it", async () => {
  const { code, system, text } = await run(["init", "--vendor", "--yes"]);
  assert.equal(code, 0);
  assert.ok(system.calls.includes(`bash ${PACKAGE_ROOT}/scripts/vendor-into-repo.sh /repo`));
  assert.ok(system.calls.includes("git -C /repo add -- .claude .mcp.json"));
  assert.match(text, /The copy is staged/);
  assert.match(text, /from a session opened in another folder/);
  const plain = await run(["init", "--yes"]);
  assert.equal(plain.system.calls.some((call) => call.includes("vendor-into-repo.sh")), false);
});

test("a plugin that is already installed is not an error; one that can't be installed stops", async () => {
  const pinnedHere = listed({ name: "bht-agent-team", source: "github", repo: "behivetech/bht-agent-team", ref: `v${VERSION}` });
  const already = await run(["init", "--yes"], {
    programs: { ...READY, "claude plugin marketplace list --json": pinnedHere, "claude plugin install": { status: 1 }, "claude plugin list": { stdout: "bht-team@bht-agent-team\n" } },
  });
  assert.equal(already.code, 0);
  assert.equal(already.system.calls.some((call) => call.startsWith("claude plugin marketplace add") || call.startsWith("claude plugin marketplace remove")), false);
  const broken = await run(["init", "--yes"], { programs: { ...READY, "claude plugin marketplace add": { status: 1 } } });
  assert.equal(broken.code, 1);
  assert.match(broken.errors, /could not add the behivetech\/bht-agent-team marketplace/);
  assert.equal(broken.system.calls.some((call) => call.startsWith("bash")), false);
});

test("a setup-project failure stops init with its exit code and nothing is recorded", async () => {
  const { code, system } = await run(["init"], { replies: ["n", "n", "n", "n"], programs: { ...READY, bash: { status: 1 } } });
  assert.equal(code, 1);
  assert.equal("/repo/CLAUDE.md" in system.store, false);
});

test("an answer already in CLAUDE.md is never overwritten", () => {
  const chosen = TEMPLATE.replace("- Figma: <on or off>", "- Figma: on").replace("- Host: <Vercel, another host by name, or none yet>", "- Host: Vercel");
  const { text, recorded } = recordAnswers(chosen, { figma: "no", hosting: "none", qa: "later", registry: "later" });
  assert.equal(text, chosen);
  assert.deepEqual(recorded, []);
});

test("an unreadable reply is asked once more and then counts as later", async () => {
  const { system } = await run(["init"], { replies: ["maybe", "what", "n", "n", "n"] });
  assert.equal(system.asked.length, 5);
  assert.ok(system.store["/repo/CLAUDE.md"].includes("- Figma: <on or off>"));
  assert.ok(system.store["/repo/CLAUDE.md"].includes("- QA agent: off"));
});

test("help, version and an unknown command", async () => {
  assert.match((await run(["--help"])).text, /npx @behivetech\/agent-team init \[--vendor\] \[--yes\]/);
  assert.match((await run(["--version"])).text, /^\d+\.\d+\.\d+$/);
  const unknown = await run(["frobnicate"]);
  assert.equal(unknown.code, 1);
  assert.match(unknown.errors, /Unknown command "frobnicate"/);
});

test("on Windows outside WSL, init stops before any check and points to WSL", async () => {
  const system = fakeSystem({ programs: READY, files: APP });
  system.platform = "win32";
  const code = await main(["init"], system);
  assert.equal(code, 1);
  assert.match(system.err.join("\n"), /inside WSL/);
  assert.deepEqual(system.calls, []);
});

test("init pins the plugin to this release, moving a marketplace that follows a branch or an older tag", async () => {
  const unpinned = listed({ name: "bht-agent-team", source: "github", repo: "behivetech/bht-agent-team" });
  const { code, system, text } = await run(["init", "--yes"], { programs: { ...READY, "claude plugin marketplace list --json": unpinned, "claude plugin marketplace remove": {} } });
  assert.equal(code, 0);
  const order = ["claude plugin marketplace remove bht-agent-team", `claude plugin marketplace add behivetech/bht-agent-team#v${VERSION}`, "claude plugin install bht-team@bht-agent-team"];
  const positions = order.map((call) => system.calls.indexOf(call));
  assert.ok(positions.every((position) => position !== -1), system.calls.join("\n"));
  assert.deepEqual([...positions].sort((a, b) => a - b), positions);
  assert.match(text, new RegExp(`Moved the plugin from the default branch to release v${VERSION.replaceAll(".", "\\.")}`));
});

test("a marketplace added from a local checkout is left alone", async () => {
  const local = listed({ name: "bht-agent-team", source: "directory", path: "/dev/bht-agent-team" });
  const { code, system, text } = await run(["init", "--yes"], { programs: { ...READY, "claude plugin marketplace list --json": local } });
  assert.equal(code, 0);
  assert.equal(system.calls.some((call) => call.startsWith("claude plugin marketplace add") || call.startsWith("claude plugin marketplace remove")), false);
  assert.match(text, /comes from a local folder, so it was left as it is/);
});

test("a repo run with npm stops before anything is asked or installed, with the steps to switch", async () => {
  const { code, system, errors } = await run(["init"], { files: { "/repo/package.json": JSON.stringify({ dependencies: { next: "16", react: "19" } }), "/repo/package-lock.json": "{}" } });
  assert.equal(code, 1);
  assert.match(errors, /uses npm \(package-lock\.json\)\. The agent team works only in pnpm repos/);
  assert.match(errors, /pnpm import/);
  assert.equal(system.asked.length, 0);
  assert.equal(system.calls.some((call) => call.startsWith("claude plugin")), false);
});
