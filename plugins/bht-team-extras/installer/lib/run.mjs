// Everything the installer runs or reads goes through one of these, so tests can swap them out.
import { spawnSync } from "node:child_process";
import { chmodSync, existsSync, lstatSync, mkdirSync, mkdtempSync, readFileSync, readdirSync, realpathSync, rmSync, rmdirSync, statSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";

/**
 * The folder this package is installed in (the repo's root in a checkout): plugins/bht-team-extras/installer/lib
 * is four folders below it. The two plugins sit side by side under plugins/: the core one holds the agents,
 * skills, hooks and templates, the extras one this installer and the scripts only it and the server need.
 */
export const PACKAGE_ROOT = join(dirname(fileURLToPath(import.meta.url)), "..", "..", "..", "..");
export const CORE_ROOT = join(PACKAGE_ROOT, "plugins", "bht-team");
export const EXTRAS_ROOT = join(PACKAGE_ROOT, "plugins", "bht-team-extras");
export const CONTACT = "Stuck? BEhive Tech can help: https://www.behivetech.com/contact";
export const MARKETPLACE = "behivetech/bht-agent-team";
export const PLUGIN = "bht-team@bht-agent-team";
export const EXTRAS_PLUGIN = "bht-team-extras@bht-agent-team";

/**
 * The variables that point git at a repository: one inherited from a hook or a script (a GIT_DIR, say) would send every git call
 * of the installer to some other repository than the one it was asked about.
 */
export const GIT_ENV = ["GIT_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE", "GIT_COMMON_DIR", "GIT_OBJECT_DIRECTORY", "GIT_ALTERNATE_OBJECT_DIRECTORIES", "GIT_NAMESPACE"];

/**
 * The options for spawning any command: the environment without the variables above. Not only for git itself: `gh`, `claude` and
 * a hook script start git of their own, and would hand the same variables on.
 */
export const spawnOptions = (command, options = {}) => ({
  ...options,
  env: Object.fromEntries(Object.entries(options.env ?? process.env).filter(([name]) => !GIT_ENV.includes(name))),
});

/** Run a command and capture its output. A missing program is `{ status: null, missing: true }`, never a throw. */
export const capture = (command, args = [], options = {}) => {
  const result = spawnSync(command, args, { encoding: "utf8", ...spawnOptions(command, options) });
  return {
    status: result.status,
    missing: result.error?.code === "ENOENT",
    stdout: result.stdout ?? "",
    stderr: result.stderr ?? "",
  };
};

/** Run a command with its output going straight to the person's terminal. */
export const passthrough = (command, args = [], options = {}) => {
  const result = spawnSync(command, args, { stdio: "inherit", ...spawnOptions(command, options) });
  return { status: result.status, missing: result.error?.code === "ENOENT" };
};

export const system = {
  capture,
  passthrough,
  exists: existsSync,
  read: (path) => readFileSync(path, "utf8"),
  write: (path, text) => writeFileSync(path, text),
  makeDir: (path) => mkdirSync(path, { recursive: true }),
  remove: (path) => rmSync(path, { force: true }),
  // A new empty folder under the computer's temp folder, by its real path (never inside a repo).
  makeTempDir: (prefix) => realpathSync(mkdtempSync(join(tmpdir(), prefix))),
  realPath: (path) => {
    try {
      return realpathSync(path);
    } catch {
      return null;
    }
  },
  // Removes a folder and everything in it. Only for a folder the installer made itself (verify's samples).
  removeTree: (path) => rmSync(path, { recursive: true, force: true }),
  // Removes a folder only while it's empty.
  removeDir: (path) => {
    try {
      rmdirSync(path);
    } catch {
      // not empty, or already gone
    }
  },
  chmod: (path, mode) => chmodSync(path, mode),
  mode: (path) => statSync(path).mode & 0o7777,
  // A symlink, dangling or not (existsSync follows links, so it can't tell).
  isLink: (path) => {
    try {
      return lstatSync(path).isSymbolicLink();
    } catch {
      return false;
    }
  },
  list: (path) => {
    try {
      return readdirSync(path);
    } catch {
      return [];
    }
  },
  // A real folder (not a link to one).
  isDir: (path) => {
    try {
      return lstatSync(path).isDirectory();
    } catch {
      return false;
    }
  },
  env: process.env,
  nodeVersion: process.versions.node,
  platform: process.platform,
  log: (line = "") => console.log(line),
  error: (line = "") => console.error(line),
};
