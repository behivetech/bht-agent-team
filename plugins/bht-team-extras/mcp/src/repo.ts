import { execFileSync } from "node:child_process";
import { existsSync, readFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";

/**
 * The bht-team root: the plugin checkout, or `.claude/bht` in a repo's own copy (made by `agent-team init`). Both
 * src/*.ts and the bundled dist/index.js sit two levels below it.
 */
export const TEAM_ROOT = join(dirname(fileURLToPath(import.meta.url)), "..", "..");
export const SCRIPTS_DIR = join(TEAM_ROOT, "scripts");
const LABELS_FILE = join(TEAM_ROOT, "templates", "labels.json");
const FALLBACK_HUMAN_ONLY = ["design-approved", "contract-approved"];
// Each component needs a non-dot character: `..` or `.` would be normalised out of the API path.
const SLUG = /^(?=[^/]*[A-Za-z0-9_-])[A-Za-z0-9_.-]+\/(?=[^/]*[A-Za-z0-9_-])[A-Za-z0-9_.-]+$/;

interface LabelDefinition {
  name: string;
  humanOnly?: boolean;
}

/** The session's project directory: Claude Code sets CLAUDE_PROJECT_DIR, else the server's cwd. */
export function projectDir(): string {
  return process.env.CLAUDE_PROJECT_DIR || process.cwd();
}

function git(args: string[], cwd: string): string {
  let out = "";
  try {
    out = execFileSync("git", args, { cwd, encoding: "utf8", stdio: ["ignore", "pipe", "ignore"] }).trim();
  } catch {
    out = "";
  }
  return out;
}

/** The repo's top-level directory, or the project directory when it is not a git checkout. */
export function repoRoot(): string {
  return git(["rev-parse", "--show-toplevel"], projectDir()) || projectDir();
}

const HTTPS_ORIGIN = /^https:\/\/(?:[^@/]+@)?github\.com\/([^/]+\/[^/]+?)(?:\.git)?\/?$/i;
const GITHUB_SSH_ORIGIN = /^(?:git@|ssh:\/\/(?:[^@/]+@)?)github\.com[:/]([^/]+\/[^/]+?)(?:\.git)?\/?$/i;
const SCP_ORIGIN = /^(?:[^@/:\s]+@)?([A-Za-z0-9][A-Za-z0-9._-]*):([^/:]+\/[^/:]+?)(?:\.git)?\/?$/;
const SSH_URL_ORIGIN = /^ssh:\/\/(?:[^@/]+@)?([A-Za-z0-9][A-Za-z0-9._-]*)(?::\d+)?\/([^/]+\/[^/]+?)(?:\.git)?\/?$/;
const SSH_TIMEOUT_MS = 3000;
const aliasCache = new Map<string, boolean>();

/** True when `ssh -G <host>` resolves the host (an alias in ~/.ssh/config) to github.com. Any error is false. */
function sshHostIsGithub(host: string): boolean {
  let known = aliasCache.get(host);
  if (known === undefined) {
    try {
      const out = execFileSync("ssh", ["-G", host], { encoding: "utf8", timeout: SSH_TIMEOUT_MS, stdio: ["ignore", "pipe", "ignore"] });
      const name = out.match(/^hostname\s+(\S+)/im)?.[1]?.toLowerCase() ?? "";
      known = name === "github.com" || name === "ssh.github.com";
    } catch {
      known = false;
    }
    aliasCache.set(host, known);
  }
  return known;
}

/**
 * The `owner/name` of the checkout's `origin` remote, or "" when it is not on GitHub. The host is
 * anchored (github.com/o/r inside another host's path does not count); an ssh origin whose host is
 * an alias counts when `ssh -G` resolves it to github.com.
 */
function originSlug(): string {
  const url = git(["remote", "get-url", "origin"], projectDir());
  let slug = (HTTPS_ORIGIN.exec(url) ?? GITHUB_SSH_ORIGIN.exec(url))?.[1] ?? "";
  if (!slug) {
    const [, host, path] = SSH_URL_ORIGIN.exec(url) ?? (url.includes("://") ? null : SCP_ORIGIN.exec(url)) ?? [];
    if (host && path && sshHostIsGithub(host)) {
      slug = path;
    }
  }
  return slug;
}

/**
 * The repos besides `origin` the server may act on: the comma- or space-separated `owner/name` list
 * in BHT_CLI_ALLOWED_REPOS, set by the person in the environment Claude Code starts from. Lower case,
 * since GitHub owner and repo names are case-insensitive.
 */
export function allowedRepos(): string[] {
  return (process.env.BHT_CLI_ALLOWED_REPOS ?? "")
    .split(/[\s,]+/)
    .filter(Boolean)
    .map((slug) => slug.toLowerCase());
}

/**
 * `owner/name` for the repo: parsed from `origin`, or the explicit argument. An argument that names
 * another repo than `origin` is refused unless BHT_CLI_ALLOWED_REPOS lists it, so a tool call cannot
 * reach any repo the signed-in person can. Every tool that takes `repo` goes through here.
 */
export function repoSlug(given?: string): string {
  const origin = originSlug();
  const slug = given || origin;
  if (!SLUG.test(slug)) {
    throw new Error(`Not a GitHub repo slug: "${slug}". Pass repo as owner/name, or run inside a GitHub checkout.`);
  }
  const key = slug.toLowerCase();
  if (given && key !== origin.toLowerCase() && !allowedRepos().includes(key)) {
    throw new Error(
      `This server acts only on the checkout's own repo${origin ? ` (${origin})` : ""}, not on ${slug}. ` +
        "The owner can allow another repo by listing it in BHT_CLI_ALLOWED_REPOS (see the extras README).",
    );
  }
  return slug;
}

/** Project owners besides the repo's owner and the signed-in user: BHT_CLI_ALLOWED_PROJECT_OWNERS, comma or space separated, lower case. */
export function allowedProjectOwners(): string[] {
  return (process.env.BHT_CLI_ALLOWED_PROJECT_OWNERS ?? "")
    .split(/[\s,]+/)
    .filter(Boolean)
    .map((owner) => owner.toLowerCase());
}

/**
 * Labels only a human may add or remove (the gates): the fixed gates, plus any the team's labels.json marks
 * humanOnly. The file can only add: in a repo's own copy it is an editable file, so it can never lift a gate.
 */
export function humanOnlyLabels(file: string = LABELS_FILE): string[] {
  const names = [...FALLBACK_HUMAN_ONLY];
  if (existsSync(file)) {
    const labels = JSON.parse(readFileSync(file, "utf8")) as LabelDefinition[];
    for (const label of labels) {
      if (label.humanOnly && !names.includes(label.name)) {
        names.push(label.name);
      }
    }
  }
  return names;
}
