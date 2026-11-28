// The checks `init` runs before it asks or changes anything. Each failure names what is missing,
// prints the setup guide that fixes it when there is one, and ends with the contact line.
import { join } from "node:path";
import { CONTACT, PACKAGE_ROOT } from "./run.mjs";

const MIN_NODE = [18, 0];
// Behind a proxy, the plugin's MCP server needs NODE_USE_ENV_PROXY, which exists from Node 22.21.
const MIN_NODE_PROXY = [22, 21];

const atLeast = (version, [major, minor]) => {
  const [haveMajor = 0, haveMinor = 0] = String(version).split(".").map(Number);
  return haveMajor > major || (haveMajor === major && haveMinor >= minor);
};

const behindProxy = (env) => Boolean(env.HTTPS_PROXY || env.https_proxy || env.HTTP_PROXY || env.http_proxy);

/** `owner/repo` from a github.com remote address, or null for any other host or shape. */
export const githubRepo = (remote) => {
  const match = /^(?:https?:\/\/(?:[^@/]+@)?github\.com\/|git@github\.com:|ssh:\/\/git@github\.com\/)([^/\s]+)\/([^/\s]+?)(?:\.git)?\/?$/.exec(
    String(remote).trim(),
  );
  return match ? `${match[1]}/${match[2]}` : null;
};

/** The scopes on gh's "Token scopes:" line, or null when gh prints none (a fine-grained or environment token). */
export const tokenScopes = (statusOutput) => {
  const line = /Token scopes:\s*(.*)/.exec(statusOutput);
  return line ? line[1].split(",").map((scope) => scope.trim().replace(/^['"]|['"]$/g, "")).filter(Boolean) : null;
};

const fail = (message, guide = null, fix = null) => ({ ok: false, message, guide, fix });
const pass = (note = null) => ({ ok: true, note });

/** Each check returns { ok, message?, guide?, fix?, note? }. They run in order and stop at the first failure. */
export const CHECKS = [
  {
    name: "Node",
    run: ({ nodeVersion, env }) => {
      const needs = behindProxy(env) ? MIN_NODE_PROXY : MIN_NODE;
      return atLeast(nodeVersion, needs)
        ? pass()
        : fail(
            `Node ${nodeVersion} is too old. The agent team needs Node ${needs.join(".")} or newer${behindProxy(env) ? " behind a proxy" : ""}.`,
            null,
            "Install a current Node from https://nodejs.org, open a new terminal and run this command again.",
          );
    },
  },
  {
    name: "git",
    run: ({ capture }) =>
      capture("git", ["--version"]).status === 0
        ? pass()
        : fail("git is not installed.", null, "Install it from https://git-scm.com/downloads, open a new terminal and run this command again."),
  },
  {
    name: "Claude Code",
    run: ({ capture }) =>
      capture("claude", ["--version"]).status === 0
        ? pass()
        : fail("Claude Code is not installed, or its `claude` command isn't on your PATH.", "local-claude.md"),
  },
  {
    name: "GitHub sign-in",
    run: ({ capture }) => {
      let result = pass();
      if (capture("gh", ["--version"]).status !== 0) {
        result = fail("gh, the GitHub command-line tool, is not installed.", "github.md");
      } else {
        const status = capture("gh", ["auth", "status"]);
        const scopes = tokenScopes(`${status.stdout}\n${status.stderr}`);
        const missing = ["repo", "project"].filter((scope) => !(scopes ?? []).includes(scope));
        if (status.status !== 0) {
          result = fail("gh is not signed in to GitHub (part A of the guide).", "github.md");
        } else if (scopes === null) {
          result = pass("gh is signed in with a token that lists no scopes; if planning can't reach your GitHub Project later, see the GitHub guide, part B.");
        } else if (missing.length > 0) {
          result = fail(
            `gh is signed in without the ${missing.map((scope) => `\`${scope}\``).join(" and ")} scope${missing.length > 1 ? "s" : ""} (part B of the guide: \`gh auth refresh -s ${missing.join(",")}\`).`,
            "github.md",
          );
        }
      }
      return result;
    },
  },
  {
    name: "python3",
    run: ({ capture }) =>
      capture("python3", ["--version"]).status === 0
        ? pass()
        : fail("python3 is not installed; the repo profile and the hooks need it.", null, "Install Python 3 from https://www.python.org/downloads/, open a new terminal and run this command again."),
  },
  {
    name: "pnpm",
    run: ({ capture }) =>
      capture("pnpm", ["--version"]).status === 0
        ? pass()
        : fail("pnpm is not installed. The agent team works in pnpm repos.", null, "Install it with `npm install -g pnpm` (or see https://pnpm.io/installation), open a new terminal and run this command again."),
  },
];

/** Run every check in order. Returns { ok, failure?, notes }. */
export const runChecks = (system, checks = CHECKS) => {
  const notes = [];
  let failure = null;
  for (const check of checks) {
    const result = failure ? { ok: true } : check.run(system);
    if (!result.ok) {
      failure = { name: check.name, ...result };
    } else if (result.note) {
      notes.push(result.note);
    }
  }
  return failure ? { ok: false, failure, notes } : { ok: true, notes };
};

/** Where this repo lives on GitHub. Stops when it isn't a git checkout or the remote isn't github.com. */
export const findRepo = ({ capture }, cwd) => {
  const inside = capture("git", ["-C", cwd, "rev-parse", "--show-toplevel"]);
  const root = inside.stdout.trim();
  const remote = inside.status === 0 ? capture("git", ["-C", root, "remote", "get-url", "origin"]) : null;
  const repo = remote?.status === 0 ? githubRepo(remote.stdout) : null;
  let result = { ok: true, root, repo };
  if (inside.status !== 0) {
    result = fail(
      "This folder is not a git repository. Run this command inside your project's folder, after `git init` and after the project has a GitHub repository.",
      "github.md",
    );
  } else if (remote.status !== 0) {
    result = fail("This repository has no `origin` remote yet. Create the repository on GitHub and push to it first, then run this command again.", "github.md");
  } else if (!repo) {
    result = fail(
      `This repository's remote is ${remote.stdout.trim()}, which is not on github.com. The agent team works through GitHub issues, pull requests and Projects, so for now it only supports repositories hosted on GitHub.`,
    );
  }
  return result;
};

const readJson = ({ exists, read }, path) => {
  let parsed = null;
  try {
    parsed = exists(path) ? JSON.parse(read(path)) : null;
  } catch {
    parsed = null;
  }
  return parsed;
};

const dependsOn = (pkg, name) => Boolean(pkg && [pkg.dependencies, pkg.devDependencies, pkg.peerDependencies].some((deps) => deps && name in deps));

const OTHER_LOCKFILES = [["package-lock.json", "npm"], ["npm-shrinkwrap.json", "npm"], ["yarn.lock", "yarn"], ["bun.lock", "bun"], ["bun.lockb", "bun"]];

/**
 * What kind of repo this is: new (no app yet), React or not, and `otherManager` when it is plainly run with a
 * package manager other than pnpm ({ name, evidence }). The team is pnpm-only, so init stops on that.
 */
export const inspectStack = (system, root) => {
  const pkg = readJson(system, join(root, "package.json"));
  const children = ["apps", "packages"].flatMap((group) =>
    system.list(join(root, group)).map((name) => readJson(system, join(root, group, name, "package.json"))),
  );
  const packages = [pkg, ...children].filter(Boolean);
  const usesPnpm = String(pkg?.packageManager ?? "").startsWith("pnpm") || system.exists(join(root, "pnpm-lock.yaml"));
  const usesReact = packages.some((each) => dependsOn(each, "react"));
  const hasFramework = packages.some((each) => ["next", "astro", "vite", "react"].some((name) => dependsOn(each, name)));
  const declared = /^(npm|yarn|bun)@/.exec(String(pkg?.packageManager ?? ""));
  const lockfile = OTHER_LOCKFILES.find(([file]) => system.exists(join(root, file)));
  const otherManager = usesPnpm ? null : declared ? { name: declared[1], evidence: `"packageManager": "${pkg.packageManager}" in package.json` } : lockfile ? { name: lockfile[1], evidence: lockfile[0] } : null;
  const warnings = [];
  if (hasFramework && !usesReact) {
    warnings.push("This repo doesn't use React. The frontend standards and the @behivetech components are React-only; the rest of the team still works.");
  }
  return { isNew: !hasFramework, warnings, otherManager };
};

/** The text to print for a failure: what is wrong, the guide in full when there is one, and the contact line. */
export const describeFailure = (system, failure) => {
  const lines = [`agent-team stopped at "${failure.name}": ${failure.message}`];
  if (failure.fix) {
    lines.push(failure.fix);
  }
  if (failure.guide) {
    const path = join(PACKAGE_ROOT, "skills", "setup-guides", "guides", failure.guide);
    lines.push("", `Here is the guide that fixes it (${failure.guide}):`, "");
    // The guide ends with the contact line itself.
    lines.push(system.exists(path) ? system.read(path).trimEnd() : `https://github.com/behivetech/bht-agent-team/blob/main/skills/setup-guides/guides/${failure.guide}\n\n${CONTACT}`);
  } else {
    lines.push("", CONTACT);
  }
  return lines.join("\n");
};
