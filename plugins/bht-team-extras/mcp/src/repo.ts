import { execFileSync } from "node:child_process";
import { existsSync, readFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";

/**
 * The bht-team root: the plugin checkout, or `.claude/bht-team` in a vendored repo. Both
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

/** The `owner/name` of the checkout's `origin` remote, or "" when it has none on GitHub. */
function originSlug(): string {
  const url = git(["remote", "get-url", "origin"], projectDir());
  return url.match(/github\.com[:/]([^/]+\/[^/]+?)(?:\.git)?$/)?.[1] ?? "";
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

/** Labels only a human may add or remove (the gates), from the team's labels.json. */
export function humanOnlyLabels(): string[] {
  let names = FALLBACK_HUMAN_ONLY;
  if (existsSync(LABELS_FILE)) {
    const labels = JSON.parse(readFileSync(LABELS_FILE, "utf8")) as LabelDefinition[];
    names = labels.filter((label) => label.humanOnly).map((label) => label.name);
  }
  return names;
}
