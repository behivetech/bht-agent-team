// A fake `system` for the installer: scripted programs, an in-memory file system, captured output.
import { readFileSync, existsSync } from "node:fs";
import { CORE_ROOT, PACKAGE_ROOT } from "../lib/run.mjs";

const key = (command, args) => [command, ...args].join(" ");

/**
 * `programs` maps a command prefix ("gh auth status") to { status, stdout, stderr }, or to a function
 * of the args. Anything not listed is a missing program. Files under the package itself read from disk.
 */
export const fakeSystem = ({ programs = {}, files = {}, dirs = {}, replies = [], env = { HOME: "/home/me" }, nodeVersion = "22.21.0", interactive = true, cwd = "/repo", links = {}, modes = {}, platform } = {}) => {
  const calls = [];
  const out = [];
  const err = [];
  const asked = [];
  const store = { ...files };
  const answer = (command, args) => {
    const full = key(command, args);
    calls.push(full);
    const match = Object.keys(programs).filter((prefix) => full === prefix || full.startsWith(`${prefix} `)).sort((a, b) => b.length - a.length)[0];
    const found = match === undefined ? null : typeof programs[match] === "function" ? programs[match](args, store) : programs[match];
    return found ? { status: 0, stdout: "", stderr: "", missing: false, ...found } : { status: null, stdout: "", stderr: "", missing: true };
  };
  const pending = [...replies];
  return {
    calls,
    out,
    err,
    asked,
    store,
    capture: answer,
    passthrough: answer,
    exists: (path) => path in store || path in dirs || (path.startsWith(PACKAGE_ROOT) && existsSync(path)),
    read: (path) => (path in store ? store[path] : readFileSync(path, "utf8")),
    write: (path, text) => {
      store[path] = text;
    },
    makeDir: () => {},
    remove: (path) => {
      delete store[path];
    },
    chmod: (path, mode) => {
      calls.push(`chmod ${mode.toString(8)} ${path}`);
    },
    // `modes` maps a path to its permission bits; anything else reads as 0644.
    mode: (path) => modes[path] ?? 0o644,
    // `links` maps a path to where it points, like a symlink (the target need not exist).
    isLink: (path) => path in links,
    list: (path) => dirs[path] ?? [],
    isDir: (path) => path in dirs,
    env,
    nodeVersion,
    interactive,
    cwd,
    platform,
    log: (line = "") => out.push(line),
    error: (line = "") => err.push(line),
    ask: async (prompt) => {
      asked.push(prompt);
      return pending.shift() ?? "";
    },
  };
};

export const TEMPLATE = readFileSync(`${CORE_ROOT}/templates/CLAUDE.md.template`, "utf8");

/** Every program a ready computer has, with a repo on GitHub. setup-project.sh "creates" CLAUDE.md from the template. */
export const READY = {
  "git --version": {},
  "claude --version": {},
  "gh --version": {},
  "gh auth status": { stderr: "github.com\n  - Token scopes: 'gist', 'project', 'read:org', 'repo'\n" },
  "python3 --version": {},
  "pnpm --version": {},
  "git -C /repo rev-parse --show-toplevel": { stdout: "/repo\n" },
  "git -C /repo remote get-url origin": { stdout: "git@github.com:acme/app.git\n" },
  "git -C /repo add": {},
  "claude plugin marketplace add": {},
  "claude plugin install": {},
  bash: (args, store) => {
    if (args[0].endsWith("setup-project.sh")) {
      store["/repo/CLAUDE.md"] ??= TEMPLATE;
    }
    return {};
  },
  "npm view create-bht-app version": { status: 1 },
};
