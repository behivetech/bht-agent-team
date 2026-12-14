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

/** `owner/name` for the repo: the explicit argument when given, else parsed from `origin`. */
export function repoSlug(given?: string): string {
  let slug = given ?? "";
  if (!slug) {
    const url = git(["remote", "get-url", "origin"], projectDir());
    slug = url.match(/github\.com[:/]([^/]+\/[^/]+?)(?:\.git)?$/)?.[1] ?? "";
  }
  if (!SLUG.test(slug)) {
    throw new Error(`Not a GitHub repo slug: "${slug}". Pass repo as owner/name, or run inside a GitHub checkout.`);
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
