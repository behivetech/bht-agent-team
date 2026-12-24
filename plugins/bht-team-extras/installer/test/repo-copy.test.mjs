// The copy `init` makes, against real git and the real command (no gh, no claude, no network, no install): a repo
// with its own hooks, MCP server and Prettier settings keeps every one of its own bytes, a second run changes
// nothing, a copy made by the old vendor script is moved in the same commit, and the settings that decide
// whether init may run are read the way Claude Code reads them.
import assert from "node:assert/strict";
import { spawnSync } from "node:child_process";
import { existsSync, mkdirSync, mkdtempSync, readFileSync, readdirSync, symlinkSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { dirname, join } from "node:path";
import { test } from "node:test";
import { mergeMcp, mergeSettings } from "../lib/plan.mjs";
import { buildPlan } from "../lib/plan.mjs";
import { isOldHook, oldRewrite, planMigration } from "../lib/migrate.mjs";
import { CORE_ROOT, EXTRAS_ROOT, system as realSystem } from "../lib/run.mjs";
import { hookGroups, MCP_SERVER } from "../lib/team.mjs";
import { fakeSystem } from "./helpers.mjs";

const BIN = join(EXTRAS_ROOT, "installer", "bin", "agent-team.mjs");

const SETTINGS = `{
  "permissions": {
    "allow": ["Bash(ls)", "Bash(pwd)", "Bash(git status)"],
    "deny": []
  },
  "hooks": {
    "PostToolUse": [
      {
        "matcher": "Write",
        "hooks": [{ "type": "command", "command": "echo mine" }]
      }
    ]
  }
}
`;
const MCP = `{
  "mcpServers": {
    "other": {
      "command": "npx",
      "args": ["-y", "other-server"],
      "env": { "TOKEN_NAME": "OTHER_TOKEN" }
    }
  }
}
`;

const put = (root, path, text) => {
  mkdirSync(dirname(join(root, path)), { recursive: true });
  writeFileSync(join(root, path), text);
};

/** A git repo with `files` committed, and `loose` files written but not committed. */
const setUp = ({ files = {}, loose = {}, env = {} } = {}) => {
  const base = mkdtempSync(join(tmpdir(), "agent-team-copy-"));
  const repo = join(base, "repo");
  mkdirSync(repo, { recursive: true });
  const all = { ".claude/settings.json": SETTINGS, ".mcp.json": MCP, ".prettierrc.json": '{ "printWidth": 100 }\n', "package.json": '{\n  "name": "app",\n  "private": true\n}\n', "CLAUDE.md": "# App\n", ...files };
  Object.entries(all).forEach(([path, text]) => text !== null && put(repo, path, text));
  const git = (...args) => spawnSync("git", ["-C", repo, ...args], { encoding: "utf8" });
  git("init", "-q", "-b", "main");
  git("config", "user.email", "noreply@example.test");
  git("config", "user.name", "Test");
  git("add", "-A");
  git("commit", "-qm", "First commit");
  Object.entries(loose).forEach(([path, text]) => put(repo, path, text));
  // No gh and no claude on PATH: nothing here touches GitHub.
  const run = (...args) => spawnSync(process.execPath, [BIN, ...args], { cwd: repo, encoding: "utf8", env: { ...process.env, HOME: base, CLAUDE_CONFIG_DIR: join(base, "config"), ...env } });
  return { base, repo, git, run, read: (path) => readFileSync(join(repo, path), "utf8") };
};

const hooksOf = (settings) => Object.values(settings.hooks).flatMap((groups) => groups.flatMap((group) => group.hooks.map((hook) => hook.command)));

/** Every line of `before` is still in `after`, in order, apart from a comma added where a new entry follows it. */
const keepsEveryLine = (before, after) => {
  const kept = after.split("\n");
  let at = 0;
  for (const line of before.split("\n")) {
    const found = kept.findIndex((each, i) => i >= at && (each === line || each === `${line.replace(/\r$/, "")},` || each === `${line.replace(/\r$/, "")},\r`));
    assert.notEqual(found, -1, `a line of the file changed or went missing: ${JSON.stringify(line)}`);
    at = found + 1;
  }
};

test("a second copy changes nothing, and the repo's own hooks, servers and layout are kept line for line", () => {
  const { repo, git, run, read } = setUp();
  const first = run("init", "--yes");
  assert.equal(first.status, 0, first.stderr + first.stdout);
  assert.equal(git("rev-parse", "--abbrev-ref", "HEAD").stdout.trim(), "bht/agent-team");

  const settings = JSON.parse(read(".claude/settings.json"));
  assert.deepEqual(settings.permissions, { allow: ["Bash(ls)", "Bash(pwd)", "Bash(git status)"], deny: [] });
  assert.ok(hooksOf(settings).includes("echo mine"));
  assert.ok(hooksOf(settings).some((command) => command.includes(".claude/bht/scripts/run-hook.sh")));
  const mcp = JSON.parse(read(".mcp.json"));
  assert.deepEqual(mcp.mcpServers.other, { command: "npx", args: ["-y", "other-server"], env: { TOKEN_NAME: "OTHER_TOKEN" } });
  assert.deepEqual(mcp.mcpServers["bht-cli"], MCP_SERVER);
  assert.ok(existsSync(join(repo, ".claude", "bht", "mcp", "bundle", "index.js")));
  assert.ok(existsSync(join(repo, ".claude", "bht", "mcp", "bin", "bht-cli.sh")));
  keepsEveryLine(SETTINGS, read(".claude/settings.json"));
  keepsEveryLine(MCP, read(".mcp.json"));
  assert.match(read(".prettierignore"), /^\.claude\/bht\/$/m);

  const snapshot = () => ({ status: git("status", "--porcelain").stdout, head: git("rev-parse", "HEAD").stdout, files: [".claude/settings.json", ".mcp.json", ".prettierignore", ".claude/.gitignore", ".claude/CLAUDE.md", ".claude/bht/manifest.json"].map(read) });
  const before = snapshot();
  const second = run("init", "--yes");
  assert.equal(second.status, 0, second.stderr + second.stdout);
  assert.match(second.stdout, /Nothing to change/);
  assert.deepEqual(snapshot(), before);
});

// Prettier is not a dependency of this repo and the tests never download it: these run where a `prettier` is
// on the machine, and are skipped, saying so, where it is not. The golden tests below prove the same layouts
// without it.
const prettier = spawnSync("prettier", ["--version"], { encoding: "utf8" });
const skip = prettier.status === 0 ? false : "no prettier binary on this machine: the prettier --check assertion was skipped (install one to run it)";

const FIXTURES = {
  "print width in package.json": { files: { ".prettierrc.json": null, "package.json": '{\n  "name": "app",\n  "private": true,\n  "prettier": {\n    "printWidth": 60\n  }\n}\n', ".mcp.json": null, ".claude/settings.json": null } },
  "tabs in .prettierrc.json": { files: { ".prettierrc.json": '{ "useTabs": true }\n', "package.json": '{\n\t"name": "app",\n\t"private": true\n}\n', ".mcp.json": null, ".claude/settings.json": null } },
  "the repo's own files": { files: {} },
};
for (const [name, fixture] of Object.entries(FIXTURES)) {
  test(`the repo's own prettier --check passes after the copy, and after a second one (${name})`, { skip }, () => {
    const { repo, run } = setUp(fixture);
    const check = () => spawnSync("prettier", ["--check", "."], { cwd: repo, encoding: "utf8" });
    assert.equal(check().status, 0, "the fixture itself must be Prettier-clean before the copy");
    assert.equal(run("init", "--yes").status, 0);
    const after = check();
    assert.equal(after.status, 0, after.stdout + after.stderr);
    assert.equal(run("init", "--yes").status, 0);
    assert.equal(check().status, 0);
  });
}

test("a file init creates follows the repo's Prettier settings, in full (golden)", () => {
  const MCP_DEFAULT = '{\n  "mcpServers": {\n    "bht-cli": {\n      "command": "bash",\n      "args": ["${CLAUDE_PROJECT_DIR:-.}/.claude/bht/mcp/bin/bht-cli.sh"],\n      "timeout": 660000\n    }\n  }\n}\n';
  const none = { ".prettierrc.json": null, ".mcp.json": null, ".claude/settings.json": null };
  const cases = [
    ["defaults", { ...none }, MCP_DEFAULT],
    ["tabs", { ...none, ".prettierrc.json": '{ "useTabs": true }\n' }, MCP_DEFAULT.replaceAll("  ", "\t")],
    ["four spaces", { ...none, ".prettierrc": '{ "tabWidth": 4 }\n' }, MCP_DEFAULT.replaceAll("  ", "    ")],
    ["a narrow print width in package.json", { ...none, "package.json": '{\n  "name": "app",\n  "prettier": { "printWidth": 60 }\n}\n' }, '{\n  "mcpServers": {\n    "bht-cli": {\n      "command": "bash",\n      "args": [\n        "${CLAUDE_PROJECT_DIR:-.}/.claude/bht/mcp/bin/bht-cli.sh"\n      ],\n      "timeout": 660000\n    }\n  }\n}\n'],
    ["a wide print width keeps the list on a line", { ...none, "package.json": '{\n  "name": "app",\n  "prettier": { "printWidth": 120 }\n}\n' }, MCP_DEFAULT],
    ["CRLF", { ...none, ".prettierrc.json": '{ "endOfLine": "crlf" }\n' }, MCP_DEFAULT.replaceAll("\n", "\r\n")],
  ];
  for (const [name, files, expected] of cases) {
    const { repo, run, read } = setUp({ files });
    assert.equal(run("init", "--yes").status, 0, name);
    assert.equal(read(".mcp.json"), expected, name);
    const settings = read(".claude/settings.json");
    assert.ok(settings.endsWith("}\n") || settings.endsWith("}\r\n"), name);
    assert.equal(JSON.parse(settings).hooks.SessionStart.length > 0, true, name);
    if (name === "tabs") {
      assert.match(settings, /^\{\n\t"hooks": \{\n\t\t"/);
    }
    assert.equal(existsSync(join(repo, ".claude", "bht")), true);
  }
});

test("a configuration init can't read is said in the plan, and the new file uses Prettier's defaults", () => {
  const plan = (files) => buildPlan(fakeSystem({ files: { "/repo/package.json": '{ "name": "app" }\n', ...files } }), "/repo", { version: "1.0.0" });
  assert.match(plan({ "/repo/.prettierrc": "printWidth: 120\n" }).notes.join("\n"), /\.prettierrc is not plain JSON.*Prettier's defaults/s);
  assert.match(plan({ "/repo/prettier.config.mjs": "export default {};\n" }).notes.join("\n"), /prettier\.config\.mjs is a form init does not read/);
  assert.match(plan({ "/repo/package.json": '{ "name": "app", "prettier": "@acme/prettier-config" }\n' }).notes.join("\n"), /shared configuration \(@acme\/prettier-config\)/);
  assert.equal(plan({ "/repo/.prettierrc.json": '{ "printWidth": 100 }\n' }).notes.some((note) => /does not read/.test(note)), false);
});

test("a repo that runs Prettier with its defaults is told what to add, not skipped silently", () => {
  const quiet = buildPlan(fakeSystem({ files: { "/repo/package.json": '{ "name": "app" }\n' } }), "/repo", { version: "1.0.0" });
  assert.equal(quiet.entries.some((entry) => entry.path === ".prettierignore"), false);
  assert.match(quiet.notes.join("\n"), /Prettier was not found here.*\.claude\/bht\/ {2}\.claude\/agents\/bht\/ {2}\.claude\/skills\/bht-\*\//s);
  for (const files of [{ "/repo/.prettierignore": "dist\n" }, { "/repo/package.json": '{ "scripts": { "format": "prettier --write ." } }\n' }]) {
    const found = buildPlan(fakeSystem({ files }), "/repo", { version: "1.0.0" });
    assert.equal(found.entries.find((entry) => entry.path === ".prettierignore")?.action, "merge");
    assert.equal(found.notes.some((note) => /Prettier was not found/.test(note)), false);
  }
});

const crlf = (text) => text.replaceAll("\n", "\r\n");
const FORMAT = { unit: "  ", eol: "\n", width: 80, tabWidth: 2 };

test("a first run on awkward files changes only the team's own lines, byte for byte", () => {
  const mcp = `\uFEFF${crlf(`{
\t"note": "caf\\u00e9 \\ud83d\\ude00 \\/ slash",
\t"version":   1.0,
\t"big": 12345678901234567890,
\t"dup": 1, "dup": 2,
\t"1": "int-like", "0": "first",
\t"inline": { "a":1,"b" : [1,2 ,3] },
\t"mcpServers": {
\t\t"other": { "command":"npx" , "args" : ["-y"] }
\t}
}
`)}`;
  const added = mergeMcp(mcp, { format: FORMAT });
  assert.equal(added.added, true);
  const entry = '"bht-cli": {\r\n\t\t\t"command": "bash",\r\n\t\t\t"args": ["${CLAUDE_PROJECT_DIR:-.}/.claude/bht/mcp/bin/bht-cli.sh"],\r\n\t\t\t"timeout": 660000\r\n\t\t}';
  assert.equal(added.text, mcp.replace('"args" : ["-y"] }\r\n\t}', `"args" : ["-y"] },\r\n\t\t${entry}\r\n\t}`));
  assert.equal(added.text.charCodeAt(0), 0xfeff);
  assert.equal(added.text.split("\n").length, added.text.split("\r\n").length);
  assert.equal(mergeMcp(added.text, { format: FORMAT }).added, false);

  const settings = `\uFEFF${crlf(`{
    "big": 9007199254740993,
    "perm" :  { "allow":[ "a" ,"b" ] },
    "hooks": {
        "PostToolUse": [
            { "matcher": "Write", "hooks": [ { "type": "command", "command": "echo mine" } ] }
        ]
    },
    "é": 2.50
}
`)}`;
  const merged = mergeSettings(settings, hookGroups(), { format: FORMAT });
  assert.equal(merged.added.length > 0, true);
  // Everything of the original is still there, in order, with the new entries only inserted between lines.
  const lines = settings.split("\r\n");
  const out = merged.text.split("\r\n");
  let at = 0;
  for (const line of lines) {
    const found = out.findIndex((each, i) => i >= at && (each === line || each === `${line},`));
    assert.notEqual(found, -1, line);
    at = found + 1;
  }
  assert.equal(merged.text.charCodeAt(0), 0xfeff);
  assert.equal(merged.text.split("\n").length, merged.text.split("\r\n").length);
  assert.match(merged.text, /^ {12}\{ "matcher": "Write", "hooks": \[ \{ "type": "command", "command": "echo mine" \} \] \},$/m);
  assert.equal(JSON.parse(merged.text.slice(1)).big, JSON.parse(settings.slice(1)).big);
  assert.deepEqual(mergeSettings(merged.text, hookGroups(), { format: FORMAT }), { text: merged.text, added: [], dropped: [] });
});

test("the whole file, as the team's lines leave it (golden)", () => {
  const before = '{\n    "keep": [1,  2],\n    "hooks": {\n        "Stop": []\n    }\n}\n';
  const merged = mergeSettings(before, { Stop: [{ hooks: [{ type: "command", command: "run-it" }] }] }, { format: FORMAT });
  assert.equal(merged.text, '{\n    "keep": [1,  2],\n    "hooks": {\n        "Stop": [\n            {\n                "hooks": [\n                    {\n                        "type": "command",\n                        "command": "run-it"\n                    }\n                ]\n            }\n        ]\n    }\n}\n');
  const absent = mergeSettings('{\n\t"keep": true\n}\n', { Stop: [{ hooks: [{ type: "command", command: "run-it" }] }] }, { format: FORMAT });
  assert.equal(absent.text, '{\n\t"keep": true,\n\t"hooks": {\n\t\t"Stop": [\n\t\t\t{\n\t\t\t\t"hooks": [\n\t\t\t\t\t{\n\t\t\t\t\t\t"type": "command",\n\t\t\t\t\t\t"command": "run-it"\n\t\t\t\t\t}\n\t\t\t\t]\n\t\t\t}\n\t\t]\n\t}\n}\n');
  const empty = mergeMcp("{}\n", { format: FORMAT });
  assert.equal(empty.text, '{\n  "mcpServers": {\n    "bht-cli": {\n      "command": "bash",\n      "args": ["${CLAUDE_PROJECT_DIR:-.}/.claude/bht/mcp/bin/bht-cli.sh"],\n      "timeout": 660000\n    }\n  }\n}\n');
});

test("a file the editor can't place an entry in is left untouched, with what to add by hand", () => {
  for (const text of ["{ nope", "[]", '{"mcpServers":{"a":{"command":"x"}}}', '{ "mcpServers": [] }', '{ "mcpServers": {}, "mcpServers": {} }', '{\n  // comment\n}\n']) {
    const result = mergeMcp(text, { format: FORMAT });
    assert.equal(result.text, undefined, text);
    assert.match(result.skipped, /Nothing in it was changed\. To add the bht-cli server yourself, merge this in:/, text);
    assert.match(result.snippet, /"bht-cli"/);
  }
  const hooks = mergeSettings('{ "hooks": [] }', hookGroups(), { format: FORMAT });
  assert.match(hooks.skipped, /"hooks" is not an object/);
  assert.match(hooks.snippet, /"SessionStart"/);
  const twice = mergeSettings('{\n  "hooks": {},\n  "hooks": {}\n}\n', hookGroups(), { format: FORMAT });
  assert.match(twice.skipped, /appears more than once/);
  const plan = buildPlan(fakeSystem({ files: { "/repo/.mcp.json": '{"mcpServers":{"a":{"command":"x"}}}' } }), "/repo", { version: "1.0.0" });
  const entry = plan.entries.find((each) => each.path === ".mcp.json");
  assert.equal(entry.action, "skip");
  assert.match(entry.snippet, /"bht-cli"/);
});

test("the team's bht-cli entry keeps the keys you set on it; one that is yours is never replaced", () => {
  const own = JSON.stringify({ mcpServers: { "bht-cli": { command: "mine" } } });
  assert.match(mergeMcp(own, { format: FORMAT }).skipped, /already has a server named "bht-cli" that is not the team's \(its keys: command\)/);
  const old = '{\n  "mcpServers": {\n    "bht-cli": {\n      "command": "bash",\n      "args": ["${CLAUDE_PROJECT_DIR:-.}/.claude/bht-team/mcp/bin/bht-cli.sh"],\n      "env": { "BHT_CLI_ALLOWED_REPOS": "acme/app" },\n      "timeout": 1000\n    }\n  }\n}\n';
  const moved = mergeMcp(old, { format: FORMAT });
  assert.match(moved.said.join(" | "), /^points its args at this release's copy \| removes env BHT_CLI_ALLOWED_REPOS \(set it in the environment Claude Code starts from/);
  assert.deepEqual(moved.moved, ["BHT_CLI_ALLOWED_REPOS"]);
  assert.equal("env" in JSON.parse(moved.text).mcpServers["bht-cli"], false);
  assert.equal(JSON.parse(moved.text).mcpServers["bht-cli"].timeout, 1000);
  assert.equal(mergeMcp(moved.text, { format: FORMAT }).added, false);
  const missing = mergeMcp('{\n  "mcpServers": {\n    "bht-cli": {\n      "command": "bash",\n      "args": ["${CLAUDE_PROJECT_DIR:-.}/.claude/bht/mcp/bin/bht-cli.sh"],\n      "env": {}\n    }\n  }\n}\n', { format: FORMAT });
  assert.equal(JSON.parse(missing.text).mcpServers["bht-cli"].timeout, 660000);
  assert.match(missing.text, /"env": \{\},\n {6}"timeout": 660000\n/);
});

const TEAM_PLUGIN_OFF = JSON.stringify({ enabledPlugins: { "bht-team@bht-agent-team": false } });
const TEAM_PLUGIN_ON = JSON.stringify({ enabledPlugins: { "bht-team@bht-agent-team": true } });

test("whether the plugin is on follows Claude Code's own order: local settings, then the repo's, then this computer's", () => {
  const stops = (result) => result.status === 1 && /turned on in/.test(result.stderr);
  const user = (base, text) => put(base, "config/settings.json", text);
  {
    // On for the computer, off for this repo: the repo's setting wins, so init goes ahead.
    const { base, run } = setUp({ files: { ".claude/settings.json": TEAM_PLUGIN_OFF, ".mcp.json": null } });
    user(base, TEAM_PLUGIN_ON);
    const result = run("init", "--dry-run");
    assert.equal(result.status, 0, result.stderr);
  }
  {
    // On in the repo's local settings beats off in its shared ones.
    const { run } = setUp({ files: { ".claude/settings.json": TEAM_PLUGIN_OFF, ".claude/settings.local.json": TEAM_PLUGIN_ON, ".mcp.json": null } });
    assert.equal(stops(run("init", "--dry-run")), true);
  }
  {
    // Off in local settings beats on in the shared ones.
    const { run } = setUp({ files: { ".claude/settings.json": TEAM_PLUGIN_ON, ".claude/settings.local.json": TEAM_PLUGIN_OFF, ".mcp.json": null } });
    assert.equal(run("init", "--dry-run").status, 0);
  }
  {
    // Only the computer's settings turn it on.
    const { base, run } = setUp({ files: { ".mcp.json": null } });
    user(base, TEAM_PLUGIN_ON);
    assert.equal(stops(run("init", "--dry-run")), true);
  }
  {
    // Another marketplace's key counts as the same plugin; on in any key of one file is on.
    const { run } = setUp({ files: { ".claude/settings.json": JSON.stringify({ enabledPlugins: { "bht-team@one": false, "bht-team@two": true } }), ".mcp.json": null } });
    assert.equal(stops(run("init", "--dry-run")), true);
  }
});

test("an uncommitted .mcp.json or .prettierignore, new or changed, stops init before it writes anything", () => {
  for (const [path, loose, files] of [
    [".mcp.json", { ".mcp.json": MCP }, { ".mcp.json": null }],
    [".prettierignore", { ".prettierignore": "dist\n" }, {}],
    [".mcp.json", { ".mcp.json": `${MCP}\n` }, {}],
  ]) {
    const { git, run } = setUp({ loose, files });
    const result = run("init", "--yes");
    assert.equal(result.status, 1, path);
    assert.match(result.stderr, /\.mcp\.json or \.prettierignore/);
    assert.equal(git("branch", "--list", "bht/*").stdout.trim(), "");
  }
});

/** What the old vendor script would have left: its folder, bare-named agents and skills, hooks, server and ignore line. */
const OLD_SETTINGS = JSON.stringify(
  {
    enabledPlugins: { "bht-team@bht-agent-team": false, "bht-team-extras@bht-agent-team": false },
    hooks: {
      SessionStart: [{ matcher: "startup", hooks: [{ type: "command", command: 'bash "${CLAUDE_PROJECT_DIR}/.claude/bht-team/scripts/welcome-once.sh"' }] }],
      PreToolUse: [
        { matcher: "Edit|Write|MultiEdit", hooks: [{ type: "command", command: 'bash "${CLAUDE_PROJECT_DIR}/.claude/bht-team/scripts/guard-lint-config.sh"' }] },
        { matcher: "Bash", hooks: [{ type: "command", command: 'bash "${CLAUDE_PROJECT_DIR}/.claude/bht-team/scripts/issue-labels.sh" 1 --add x' }] },
      ],
    },
  },
  null,
  2,
);
const OLD_MCP = JSON.stringify({ mcpServers: { other: { command: "npx" }, "bht-cli": { command: "bash", args: ["${CLAUDE_PROJECT_DIR:-.}/.claude/bht-team/mcp/bin/bht-cli.sh"], env: { BHT_CLI_ALLOWED_REPOS: "acme/app" }, timeout: 660000 } } }, null, 2);

const oldCopy = () => {
  const agent = (name) => oldRewrite(readFileSync(join(CORE_ROOT, "agents", `${name}.md`), "utf8"));
  const skill = (name, file) => readFileSync(join(CORE_ROOT, "skills", name, file), "utf8");
  return {
    ".claude/bht-team/VENDORED": "Generated by x from version 2.1.0 on 2026-01-01.\n",
    ".claude/bht-team/scripts/welcome-once.sh": "#!/bin/sh\n",
    ".claude/bht-team/scripts/issue-labels.sh": "#!/bin/sh\n",
    ".claude/bht-team/mcp/bin/bht-cli.sh": "#!/bin/sh\n",
    ".claude/bht-team/mcp/bundle/index.js": "// bundle\n",
    ".claude/bht-team/templates/labels.json": "[]\n",
    ".claude/agents/reviewer.md": agent("reviewer"),
    // A copy from an older release: a few lines differ.
    ".claude/agents/qa.md": agent("qa").split("\n").map((line, at) => (at === 12 ? `${line} (older wording)` : line)).join("\n"),
    // The owner's own agents: one with a name of its own, one that takes a team name but is something else.
    ".claude/agents/mine.md": "---\nname: mine\n---\nMy own agent.\n",
    ".claude/agents/frontend.md": "---\nname: frontend\ndescription: Our own frontend helper\n---\nWe build things our way.\nNothing here is the team's.\n",
    ".claude/skills/status/SKILL.md": oldRewrite(skill("status", "SKILL.md")),
    ".claude/skills/status/notes.md": "My notes on status.\n",
    ".claude/skills/my-skill/SKILL.md": "---\nname: my-skill\n---\nMine.\n",
    ".claude/bht-profile.md": "guide\n",
    ".claude/settings.json": OLD_SETTINGS,
    ".mcp.json": OLD_MCP,
    ".prettierrc.json": "{}\n",
    ".prettierignore": "dist\n.claude/bht-team/mcp/bundle/\n",
  };
};

test("a copy made by the old vendor script is moved by init: removed in the same commit, anything unsure left for you", () => {
  const { repo, git, run, read } = setUp({ files: oldCopy() });
  const dry = run("init", "--dry-run");
  assert.equal(dry.status, 0, dry.stderr + dry.stdout);
  assert.match(dry.stdout, /remove {2}\.claude\/bht-team\/ {2}\(6 files/);
  assert.match(dry.stdout, /remove {2}\.claude\/agents\/reviewer\.md/);
  assert.match(dry.stdout, /remove {2}\.claude\/agents\/qa\.md.*differs from this release's copy by about \d+% of its lines \(an older release, or your own edits\)/);
  assert.match(dry.stdout, /remove {2}\.claude\/skills\/status\/SKILL\.md/);
  assert.match(dry.stdout, /Left for you to check[^]*\.claude\/agents\/frontend\.md: has the name of a team agent but only \d+% of its lines/);
  assert.match(dry.stdout, /\.claude\/skills\/status\/notes\.md: not a file the team's skill has/);
  assert.equal(existsSync(join(repo, ".claude", "bht-team")), true, "a dry run removes nothing");

  const result = run("init", "--yes");
  assert.equal(result.status, 0, result.stderr + result.stdout);
  assert.equal(existsSync(join(repo, ".claude", "bht-team")), false);
  assert.equal(existsSync(join(repo, ".claude", "agents", "reviewer.md")), false);
  assert.equal(existsSync(join(repo, ".claude", "agents", "qa.md")), false);
  assert.equal(existsSync(join(repo, ".claude", "skills", "status", "SKILL.md")), false);
  // The owner's own files stay, including the folder that still holds one.
  for (const path of [".claude/agents/mine.md", ".claude/agents/frontend.md", ".claude/skills/status/notes.md", ".claude/skills/my-skill/SKILL.md", ".claude/bht-profile.md"]) {
    assert.equal(existsSync(join(repo, path)), true, path);
  }
  assert.equal(read(".claude/agents/frontend.md"), oldCopy()[".claude/agents/frontend.md"]);
  assert.ok(existsSync(join(repo, ".claude", "bht", "mcp", "bin", "bht-cli.sh")));

  const settings = JSON.parse(read(".claude/settings.json"));
  // The old script's own entries are gone; the owner's entry that runs another script from the old folder stays, and is named.
  assert.deepEqual(hooksOf(settings).filter((command) => command.includes(".claude/bht-team")), ['bash "${CLAUDE_PROJECT_DIR}/.claude/bht-team/scripts/issue-labels.sh" 1 --add x']);
  assert.match(dry.stdout, /\.claude\/settings\.json: your entry .*issue-labels\.sh.* runs a file from the old folder/);
  assert.deepEqual(settings.enabledPlugins, { "bht-team@bht-agent-team": false, "bht-team-extras@bht-agent-team": false });
  assert.equal(hooksOf(settings).filter((command) => command.includes("welcome-once.sh") && command.includes("bht-team/")).length, 0);
  assert.ok(hooksOf(settings).filter((command) => command.includes(".claude/bht/scripts/run-hook.sh")).length > 0);
  const mcp = JSON.parse(read(".mcp.json"));
  assert.deepEqual(mcp.mcpServers["bht-cli"], MCP_SERVER, "the allowlist is no longer in the committed file");
  assert.match(dry.stdout, /\.mcp\.json: init removed BHT_CLI_ALLOWED_REPOS from the bht-cli entry\. Set it in the environment Claude Code starts from/);
  assert.equal(dry.stdout.includes("acme/app"), false, "names only, never values");
  assert.deepEqual(mcp.mcpServers.other, { command: "npx" });
  assert.equal(read(".prettierignore").includes("bht-team"), false);
  assert.match(read(".prettierignore"), /^dist\n/);
  assert.match(read(".prettierignore"), /^\.claude\/bht\/$/m);
  // One commit holds the new copy and the removal of the old one, and nothing is left uncommitted.
  assert.equal(git("rev-list", "--count", "main..HEAD").stdout.trim(), "1");
  const names = git("show", "--name-status", "--no-renames", "--format=", "HEAD").stdout;
  assert.match(names, /^D\t\.claude\/bht-team\/VENDORED$/m);
  assert.match(names, /^D\t\.claude\/agents\/reviewer\.md$/m);
  assert.match(names, /^A\t\.claude\/bht\/manifest\.json$/m);
  assert.doesNotMatch(names, /\.claude\/(agents\/(mine|frontend)\.md|skills\/status\/notes\.md)/);
  assert.equal(git("status", "--porcelain").stdout.trim(), "");
  // Run again: nothing is left to move.
  const again = run("init", "--yes");
  assert.equal(again.status, 0, again.stderr);
  assert.match(again.stdout, /Nothing to change/);
});

// --- Round 2: recognize only the team's own entries; remove only what git can restore; never crash on deep files ---

test("a hook of yours that only mentions the old path is not the old script's: only the exact commands are", () => {
  const mine = ['sh ./my-wrapper.sh # runs ${CLAUDE_PROJECT_DIR}/.claude/bht-team/scripts/welcome-once.sh later', 'bash "${CLAUDE_PROJECT_DIR}/.claude/bht-team/scripts/welcome-once.sh" --extra', 'echo "${CLAUDE_PROJECT_DIR}/.claude/bht-team/scripts/run-hook.sh"', `sh "$CLAUDE_PROJECT_DIR/.claude/bht/scripts/run-hook.sh" mine.sh # note`, `sh "$CLAUDE_PROJECT_DIR/.claude/bht/scripts/run-hook.sh" ../../elsewhere.sh`];
  const theirs = ['sh "${CLAUDE_PROJECT_DIR}/.claude/bht-team/scripts/welcome-once.sh"', 'bash "${CLAUDE_PROJECT_DIR}/.claude/bht-team/scripts/guard-lint-config.sh"'];
  const settings = JSON.stringify({ hooks: { Stop: [{ hooks: [...mine, ...theirs].map((command) => ({ type: "command", command })) }] } }, null, 2);
  const merged = mergeSettings(settings, hookGroups(), { format: FORMAT, dropIf: isOldHook });
  const kept = JSON.parse(merged.text).hooks.Stop.flatMap((group) => group.hooks.map((hook) => hook.command));
  assert.deepEqual(kept, mine);
  // Every command that goes is printed in full, with its event.
  assert.deepEqual(merged.dropped, theirs.map((command) => `Stop: ${command}`));
  // The plan says so, in full, and does not say the others were touched.
  const plan = buildPlan(fakeSystem({ files: { "/repo/.claude/bht-team/VENDORED": "x\n", "/repo/.claude/settings.json": settings } }), "/repo", { version: "1.0.0" });
  const why = plan.entries.find((each) => each.path === ".claude/settings.json").why;
  for (const command of theirs) {
    assert.ok(why.includes(command), command);
  }
  assert.equal(why.includes("--extra"), false);
});

test("a bht-cli entry that is not exactly the team's shape is left alone, and the plan says what to do", () => {
  for (const entry of [{ type: "http", url: "https://example.test/mcp" }, { command: "bash", args: ["${CLAUDE_PROJECT_DIR:-.}/.claude/bht/mcp/bin/bht-cli.sh"], url: "https://example.test/mcp" }, { type: "http", url: "https://example.test/mcp", command: "bash", args: ["${CLAUDE_PROJECT_DIR:-.}/.claude/bht/mcp/bin/bht-cli.sh"] }, { command: "bash", args: ["${CLAUDE_PROJECT_DIR:-.}/.claude/bht/mcp/bin/bht-cli.sh", "--evil"] }, { command: "node", args: ["${CLAUDE_PROJECT_DIR:-.}/.claude/bht/mcp/bin/bht-cli.sh"] }, { command: "bash", args: ["./other/.claude/bht/mcp/bin/bht-cli.sh"] }]) {
    const text = JSON.stringify({ mcpServers: { "bht-cli": entry } }, null, 2);
    const result = mergeMcp(text, { format: FORMAT });
    assert.equal(result.text, undefined, JSON.stringify(entry));
    assert.match(result.skipped, /already has a server named "bht-cli" that is not the team's/);
    assert.match(result.skipped, /rename yours/);
    const plan = buildPlan(fakeSystem({ files: { "/repo/.mcp.json": text } }), "/repo", { version: "1.0.0" });
    assert.equal(plan.entries.find((each) => each.path === ".mcp.json").action, "skip");
  }
});

test("on the team's own entry no env stays: the allowlists are named for the owner to set in the environment, and every key kept or dropped is named in the plan", () => {
  const launcher = "${CLAUDE_PROJECT_DIR:-.}/.claude/bht-team/mcp/bin/bht-cli.sh";
  const text = JSON.stringify({ mcpServers: { "bht-cli": { command: "bash", args: [launcher], env: { BASH_ENV: "/tmp/x.sh", BHT_CLI_ALLOWED_REPOS: "acme/app", NODE_OPTIONS: "--require /tmp/y.js", BHT_CLI_ALLOWED_PROJECT_OWNERS: "acme" }, cwd: "/work" } } }, null, 2);
  const moved = mergeMcp(text, { format: FORMAT });
  const entry = JSON.parse(moved.text).mcpServers["bht-cli"];
  assert.equal("env" in entry, false);
  assert.equal(entry.cwd, "/work");
  assert.deepEqual(moved.moved, ["BHT_CLI_ALLOWED_REPOS", "BHT_CLI_ALLOWED_PROJECT_OWNERS"]);
  assert.deepEqual(moved.said.filter((line) => line.startsWith("removes")).map((line) => line.split(" ")[2]), ["BASH_ENV", "BHT_CLI_ALLOWED_REPOS", "NODE_OPTIONS", "BHT_CLI_ALLOWED_PROJECT_OWNERS"]);
  assert.ok(moved.said.includes("keeps its key cwd"));
  assert.equal(moved.said.join(" ").includes("/tmp/") || moved.said.join(" ").includes("acme"), false, "names only, never values");
  const plan = buildPlan(fakeSystem({ files: { "/repo/.mcp.json": text } }), "/repo", { version: "1.0.0" });
  const why = plan.entries.find((each) => each.path === ".mcp.json").why;
  assert.match(why, /removes env BASH_ENV/);
  assert.match(why, /removes env NODE_OPTIONS/);
  assert.match(why, /removes env BHT_CLI_ALLOWED_REPOS \(set it in the environment Claude Code starts from/);
  const note = plan.notes.find((line) => line.includes("BHT_CLI_ALLOWED_REPOS and BHT_CLI_ALLOWED_PROJECT_OWNERS"));
  assert.match(note, /Set them in the environment Claude Code starts from/);
  assert.equal(note.includes("acme"), false);
  // Nothing but unlisted names: the whole env goes, and nothing is told about the allowlists. A second run changes nothing.
  const onlyBad = mergeMcp(JSON.stringify({ mcpServers: { "bht-cli": { command: "bash", args: [launcher], env: { BASH_ENV: "/x" }, timeout: 5 } } }, null, 2), { format: FORMAT });
  assert.equal("env" in JSON.parse(onlyBad.text).mcpServers["bht-cli"], false);
  assert.deepEqual(onlyBad.moved, []);
  assert.equal(mergeMcp(moved.text, { format: FORMAT }).added, false);
});

test("the migration asks git with GIT_DIR and its siblings cleared, and leaves a tracked file with uncommitted edits", () => {
  const { repo, base } = setUp({ files: { ".claude/bht-team/VENDORED": "x\n", ".claude/bht-team/scripts/welcome-once.sh": "#!/bin/sh\n", ".claude/bht-team/scripts/update-notice.sh": "#!/bin/sh\n" } });
  // Edited but not committed: left. A file that is staged only is edited too.
  put(repo, ".claude/bht-team/scripts/welcome-once.sh", "#!/bin/sh\necho mine\n");
  const elsewhere = mkdtempSync(join(tmpdir(), "agent-team-elsewhere-"));
  spawnSync("git", ["init", "-q", "-b", "main", elsewhere]);
  const set = { GIT_DIR: join(elsewhere, ".git"), GIT_WORK_TREE: elsewhere, GIT_INDEX_FILE: join(elsewhere, ".git", "index") };
  Object.assign(process.env, set);
  let plan;
  try {
    plan = planMigration(realSystem, repo);
  } finally {
    Object.keys(set).forEach((name) => delete process.env[name]);
  }
  assert.ok(plan.remove.some((each) => each.path === ".claude/bht-team/VENDORED"), "git read the repo, not the GIT_DIR");
  assert.equal(plan.remove.some((each) => each.path === ".claude/bht-team/scripts/welcome-once.sh"), false);
  assert.match(plan.left.find((each) => each.path === ".claude/bht-team/scripts/welcome-once.sh").why, /uncommitted edits/);
  assert.ok(plan.remove.some((each) => each.path === ".claude/bht-team/scripts/update-notice.sh"));
  assert.equal(plan.dirs.includes(".claude/bht-team/scripts"), false, "the folder that holds it stays");
  assert.ok(base);
});

test("the plan names, in one line, older hook commands it leaves because their quoting differs from the exact forms it removes", () => {
  const exact = 'sh "${CLAUDE_PROJECT_DIR}/.claude/bht-team/scripts/welcome-once.sh"';
  const odd = 'sh ${CLAUDE_PROJECT_DIR}/.claude/bht-team/scripts/update-notice.sh';
  const odd2 = "sh '$CLAUDE_PROJECT_DIR/.claude/bht-team/scripts/lint-on-write.sh'";
  const hook = (command) => ({ matcher: "", hooks: [{ type: "command", command }] });
  const files = {
    "/repo/.claude/bht-team/VENDORED": "x\n",
    "/repo/.claude/settings.json": JSON.stringify({ hooks: { SessionStart: [hook(exact), hook(odd), hook(odd2)] } }, null, 2),
  };
  const plan = buildPlan(fakeSystem({ files, dirs: { "/repo/.claude/bht-team": [] } }), "/repo", { version: "1.0.0" });
  const lines = plan.left.filter((each) => each.path === ".claude/settings.json");
  assert.equal(lines.length, 1, "one line, not one per command");
  assert.match(lines[0].why, /quoted differently from the exact forms init removes/);
  assert.ok(lines[0].why.includes("update-notice.sh") && lines[0].why.includes("lint-on-write.sh"));
  assert.equal(lines[0].why.includes("welcome-once.sh"), false, "the exact form is removed, not named here");
  const kept = JSON.stringify(JSON.parse(plan.entries.find((each) => each.path === ".claude/settings.json").content));
  assert.ok(kept.includes("update-notice.sh") && !kept.includes("bht-team/scripts/welcome-once.sh"));
});

test("run-hook.sh and filter-test-output.py were never written as hook commands by an earlier release, so they are not old hooks", () => {
  for (const tool of ["sh", "bash", "python3"]) {
    assert.equal(isOldHook(`${tool} "\${CLAUDE_PROJECT_DIR}/.claude/bht-team/scripts/run-hook.sh"`), false);
    assert.equal(isOldHook(`${tool} "\${CLAUDE_PROJECT_DIR}/.claude/bht-team/scripts/filter-test-output.py"`), false);
  }
  assert.equal(isOldHook('sh "${CLAUDE_PROJECT_DIR}/.claude/bht-team/scripts/filter-test-output.sh"'), true);
});

/** `text` with non-blank lines changed one at a time until the old script's copy shares no more than `share` of its lines with it. */
const sharing = (text, share) => {
  const lines = text.split("\n");
  const have = (a, b) => a.filter((line) => new Set(b).has(line)).length / a.length;
  for (let at = 0; at < lines.length && Math.min(have(lines, text.split("\n")), have(text.split("\n"), lines)) > share; at += 1) {
    if (lines[at].trim() !== "") {
      lines[at] = `${lines[at]} (edited ${at})`;
    }
  }
  return lines.join("\n");
};

test("the 80% line: a file at about 85% is removed, one at about 75% is left, and the plan says how far each is from the team's", () => {
  const original = oldRewrite(readFileSync(join(CORE_ROOT, "agents", "qa.md"), "utf8"));
  const near = sharing(original, 0.86);
  const far = sharing(original, 0.76);
  const files = { ".claude/bht-team/VENDORED": "x\n", ".claude/agents/qa.md": near, ".claude/agents/pm.md": oldRewrite(readFileSync(join(CORE_ROOT, "agents", "pm.md"), "utf8")), ".claude/agents/ux.md": sharing(oldRewrite(readFileSync(join(CORE_ROOT, "agents", "ux.md"), "utf8")), 0.76) };
  const { repo } = setUp({ files });
  const plan = planMigration(realSystem, repo);
  const removed = plan.remove.map((each) => each.path);
  assert.ok(removed.includes(".claude/agents/qa.md"), "85% goes");
  assert.ok(removed.includes(".claude/agents/pm.md"));
  assert.equal(removed.includes(".claude/agents/ux.md"), false, "75% stays");
  const said = plan.remove.find((each) => each.path === ".claude/agents/qa.md").why;
  assert.match(said, /differs from this release's copy by about 1[3-7]% of its lines \(an older release, or your own edits\): look at it in the pull request/);
  assert.match(plan.left.find((each) => each.path === ".claude/agents/ux.md").why, /only 7\d% of its lines are the team's/);
  assert.equal(near === original, false);
  assert.equal(far.length > 0, true);
});

test("only what git tracks is removed: an untracked or ignored file in the old folder, or an untracked matching agent, stays, with its folder", () => {
  const agent = oldRewrite(readFileSync(join(CORE_ROOT, "agents", "reviewer.md"), "utf8"));
  const { repo, git } = setUp({
    files: { ".claude/bht-team/VENDORED": "x\n", ".claude/bht-team/scripts/welcome-once.sh": "#!/bin/sh\n", ".gitignore": ".claude/bht-team/local/\n", ".claude/agents/qa.md": oldRewrite(readFileSync(join(CORE_ROOT, "agents", "qa.md"), "utf8")) },
    loose: { ".claude/bht-team/scripts/untracked.sh": "echo mine\n", ".claude/bht-team/local/ignored.txt": "keep me\n", ".claude/agents/reviewer.md": agent },
  });
  assert.match(git("status", "--porcelain", "--ignored").stdout, /!! \.claude\/bht-team\/local\//);
  const plan = planMigration(realSystem, repo);
  const removed = plan.remove.map((each) => each.path);
  assert.ok(removed.includes(".claude/bht-team/VENDORED") && removed.includes(".claude/bht-team/scripts/welcome-once.sh") && removed.includes(".claude/agents/qa.md"));
  for (const path of [".claude/bht-team/scripts/untracked.sh", ".claude/bht-team/local/ignored.txt", ".claude/agents/reviewer.md"]) {
    assert.equal(removed.includes(path), false, path);
    assert.match(plan.left.find((each) => each.path === path).why, /not tracked by git/, path);
  }
  // The folders that hold them stay; the others may go.
  assert.equal(plan.dirs.includes(".claude/bht-team"), false);
  assert.equal(plan.dirs.includes(".claude/bht-team/scripts"), false);
  assert.equal(plan.dirs.includes(".claude/bht-team/local"), false);
  // git cannot say (no repository): nothing is removed at all.
  const outside = mkdtempSync(join(tmpdir(), "agent-team-nogit-"));
  put(outside, ".claude/bht-team/VENDORED", "x\n");
  const none = planMigration(realSystem, outside);
  assert.deepEqual(none.remove, []);
});

test("a linked .claude/bht-team folder is named as a link and nothing outside the repo is listed", () => {
  const outsideDir = mkdtempSync(join(tmpdir(), "agent-team-linked-"));
  put(outsideDir, "VENDORED", "x\n");
  put(outsideDir, "secret.txt", "not yours to list\n");
  const { repo } = setUp({ files: {} });
  mkdirSync(join(repo, ".claude"), { recursive: true });
  symlinkSync(outsideDir, join(repo, ".claude", "bht-team"));
  const plan = planMigration(realSystem, repo);
  assert.deepEqual(plan.remove, []);
  assert.match(plan.left.find((each) => each.path === ".claude/bht-team").why, /a link, so init lists nothing from it/);
  assert.equal(JSON.stringify(plan).includes("secret.txt"), false);
});

test("a file nested 20,000 levels deep is left untouched with what to add by hand, not a crash", () => {
  const deep = `{\n  "x": ${"[".repeat(20000)}${"]".repeat(20000)}\n}\n`;
  const settings = mergeSettings(deep, hookGroups(), { format: FORMAT });
  assert.equal(settings.text, undefined);
  assert.match(settings.skipped, /nested too deeply.*Nothing in it was changed/s);
  assert.match(settings.snippet, /"SessionStart"/);
  const mcp = mergeMcp(deep, { format: FORMAT });
  assert.equal(mcp.text, undefined);
  assert.match(mcp.skipped, /nested too deeply/);
  assert.match(mcp.snippet, /"bht-cli"/);
});

test("the .editorconfig note shows once, and only when init writes a JSON file of its own", () => {
  const system = (files) => fakeSystem({ files: { "/repo/.editorconfig": "root = true\n", ...files } });
  const none = buildPlan(system({ "/repo/.claude/settings.json": "{}\n", "/repo/.mcp.json": "{}\n" }), "/repo", { version: "1.0.0" });
  assert.equal(none.notes.filter((note) => note.includes(".editorconfig")).length, 0);
  const both = buildPlan(system({}), "/repo", { version: "1.0.0" });
  assert.equal(both.notes.filter((note) => note.includes(".editorconfig")).length, 1);
});
