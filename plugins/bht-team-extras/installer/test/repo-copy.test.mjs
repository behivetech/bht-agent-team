// The copy `init` makes, in a repo that already has its own hooks, its own MCP server and a Prettier config:
// made twice in a row, the second run changes nothing, the repo's own entries stay, and the repo's own
// `prettier --check` still passes. Real git and the real command; no network, no GitHub, no install.
import assert from "node:assert/strict";
import { spawnSync } from "node:child_process";
import { existsSync, mkdirSync, mkdtempSync, readFileSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { test } from "node:test";
import { inlineObjects, prettierJson } from "../lib/json-format.mjs";
import { mergeMcp } from "../lib/plan.mjs";
import { EXTRAS_ROOT } from "../lib/run.mjs";

const BIN = join(EXTRAS_ROOT, "installer", "bin", "agent-team.mjs");

// Files as Prettier writes them with printWidth 100: short lists on one line, objects open.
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

const setUp = () => {
  const base = mkdtempSync(join(tmpdir(), "agent-team-copy-"));
  const repo = join(base, "repo");
  mkdirSync(join(repo, ".claude"), { recursive: true });
  writeFileSync(join(repo, ".claude", "settings.json"), SETTINGS);
  writeFileSync(join(repo, ".mcp.json"), MCP);
  writeFileSync(join(repo, ".prettierrc.json"), '{ "printWidth": 100 }\n');
  writeFileSync(join(repo, "package.json"), '{\n  "name": "app",\n  "private": true\n}\n');
  writeFileSync(join(repo, "CLAUDE.md"), "# App\n");
  const git = (...args) => spawnSync("git", ["-C", repo, ...args], { encoding: "utf8" });
  git("init", "-q", "-b", "main");
  git("config", "user.email", "noreply@example.test");
  git("config", "user.name", "Test");
  git("add", "-A");
  git("commit", "-qm", "First commit");
  // No gh and no claude on PATH: nothing here touches GitHub.
  const run = (...args) => spawnSync(process.execPath, [BIN, ...args], { cwd: repo, encoding: "utf8", env: { ...process.env, HOME: base, CLAUDE_CONFIG_DIR: join(base, "config") } });
  return { repo, git, run };
};

const hooksOf = (settings) => Object.values(settings.hooks).flatMap((groups) => groups.flatMap((group) => group.hooks.map((hook) => hook.command)));

test("a second copy changes nothing, and the repo's own hooks and servers are kept", () => {
  const { repo, git, run } = setUp();
  const first = run("init", "--yes");
  assert.equal(first.status, 0, first.stderr + first.stdout);
  assert.equal(git("rev-parse", "--abbrev-ref", "HEAD").stdout.trim(), "bht/agent-team");

  const settings = JSON.parse(readFileSync(join(repo, ".claude", "settings.json"), "utf8"));
  assert.deepEqual(settings.permissions, { allow: ["Bash(ls)", "Bash(pwd)", "Bash(git status)"], deny: [] });
  assert.ok(hooksOf(settings).includes("echo mine"));
  assert.ok(hooksOf(settings).some((command) => command.includes(".claude/bht/scripts/run-hook.sh")));
  const mcp = JSON.parse(readFileSync(join(repo, ".mcp.json"), "utf8"));
  assert.deepEqual(mcp.mcpServers.other, { command: "npx", args: ["-y", "other-server"], env: { TOKEN_NAME: "OTHER_TOKEN" } });
  assert.deepEqual(mcp.mcpServers["bht-cli"].args, ["${CLAUDE_PROJECT_DIR:-.}/.claude/bht/mcp/bin/bht-cli.sh"]);
  assert.ok(existsSync(join(repo, ".claude", "bht", "mcp", "bundle", "index.js")));
  assert.ok(existsSync(join(repo, ".claude", "bht", "mcp", "bin", "bht-cli.sh")));
  // Short lists stay on one line, the way the repo's own Prettier wrote them.
  assert.match(readFileSync(join(repo, ".claude", "settings.json"), "utf8"), /^ {4}"allow": \["Bash\(ls\)", "Bash\(pwd\)", "Bash\(git status\)"\],$/m);
  assert.match(readFileSync(join(repo, ".mcp.json"), "utf8"), /^ {6}"args": \["-y", "other-server"\],$/m);
  // So does an object the repo had on one line.
  assert.match(readFileSync(join(repo, ".mcp.json"), "utf8"), /^ {6}"env": \{ "TOKEN_NAME": "OTHER_TOKEN" \}$/m);
  assert.match(readFileSync(join(repo, ".claude", "settings.json"), "utf8"), /^ {8}"hooks": \[\{ "type": "command", "command": "echo mine" \}\]$/m);
  assert.match(readFileSync(join(repo, ".prettierignore"), "utf8"), /^\.claude\/bht\/$/m);

  const snapshot = () => ({ status: git("status", "--porcelain").stdout, head: git("rev-parse", "HEAD").stdout, files: [".claude/settings.json", ".mcp.json", ".prettierignore", ".claude/.gitignore", ".claude/CLAUDE.md", ".claude/bht/manifest.json"].map((path) => readFileSync(join(repo, path), "utf8")) });
  const before = snapshot();
  const second = run("init", "--yes");
  assert.equal(second.status, 0, second.stderr + second.stdout);
  assert.match(second.stdout, /Nothing to change/);
  assert.deepEqual(snapshot(), before);
});

// Prettier is not a dependency of this repo and the tests never download it: this part runs where a
// `prettier` is on the machine, and is skipped, saying so, where it is not.
const prettier = spawnSync("prettier", ["--version"], { encoding: "utf8" });
test("the repo's own prettier --check passes after the copy, and after a second one", { skip: prettier.status === 0 ? false : "no prettier binary on this machine: the prettier --check assertion was skipped (install one to run it)" }, () => {
  const { repo, run } = setUp();
  const check = () => spawnSync("prettier", ["--check", "."], { cwd: repo, encoding: "utf8" });
  assert.equal(check().status, 0, "the fixture itself must be Prettier-clean before the copy");
  assert.equal(run("init", "--yes").status, 0);
  const after = check();
  assert.equal(after.status, 0, after.stdout + after.stderr);
  assert.equal(run("init", "--yes").status, 0);
  assert.equal(check().status, 0);
});

test("prettierJson keeps short lists on one line up to the print width and spreads longer ones", () => {
  const value = { list: ["aaaa", "bbbb"], nested: { empty: [], none: {} }, objects: [{ a: 1 }] };
  assert.equal(prettierJson(value), '{\n  "list": ["aaaa", "bbbb"],\n  "nested": {\n    "empty": [],\n    "none": {}\n  },\n  "objects": [\n    {\n      "a": 1\n    }\n  ]\n}\n');
  assert.equal(prettierJson({ list: ["aaaa", "bbbb"] }, { width: 18 }), '{\n  "list": [\n    "aaaa",\n    "bbbb"\n  ]\n}\n');
  assert.equal(prettierJson({ list: ["aaaa", "bbbb"] }, { indent: "\t" }), '{\n\t"list": ["aaaa", "bbbb"]\n}\n');
});

test("an object the file had on one line stays on one line while it fits, and opens when it does not", () => {
  const text = '{\n  "a": { "x": 1, "y": ["p", "q"] },\n  "b": {\n    "x": 1\n  },\n  "c": "${HOME} { not an object }"\n}\n';
  const inline = inlineObjects(text);
  assert.deepEqual([...inline], ['{"x":1,"y":["p","q"]}']);
  assert.equal(prettierJson(JSON.parse(text), { inline }), text);
  assert.equal(prettierJson({ a: { x: 1, y: ["p", "q"] } }, { inline, width: 20 }), '{\n  "a": {\n    "x": 1,\n    "y": ["p", "q"]\n  }\n}\n');
});

test("a bht-cli server of the repo's own is never replaced; the team's own is brought up to date", () => {
  const own = JSON.stringify({ mcpServers: { "bht-cli": { command: "mine" } } });
  assert.match(mergeMcp(own).skipped, /already has a "bht-cli" server of your own/);
  const old = JSON.stringify({ mcpServers: { "bht-cli": { command: "bash", args: ["${CLAUDE_PROJECT_DIR:-.}/.claude/bht-team/mcp/bin/bht-cli.sh"], timeout: 660000 } } });
  const moved = mergeMcp(old);
  assert.equal(moved.replaced, true);
  assert.match(moved.text, /\.claude\/bht\/mcp\/bin\/bht-cli\.sh/);
  assert.equal(mergeMcp(moved.text).added, false);
  assert.match(mergeMcp("{ nope").error, /isn't valid JSON/);
});
