import { repoRoot, repoSlug } from "../repo.js";
import { runScript } from "../run.js";

// Preflight (a few 60 s calls) plus the script's own 540 s Codex deadline; the MCP timeout is 660 s.
const CODEX_TIMEOUT_MS = 650_000;
const SKIPPED = 3;

/** The repo profile next to live detection (scripts/repo-profile.py check). */
export async function repoProfile(): Promise<unknown> {
  const out = await runScript("repo-profile.py", ["check", repoRoot()], 60_000);
  if (out.code !== 0) {
    throw new Error(`repo-profile.py failed: ${out.stderr}`);
  }
  return JSON.parse(out.stdout);
}

/** The Codex usage budget and tier (scripts/codex-review.py --budget). Sends nothing. */
export async function codexBudget(): Promise<unknown> {
  const out = await runScript("codex-review.py", ["--budget"], 60_000);
  if (out.code !== 0) {
    throw new Error(`codex-review.py --budget failed: ${out.stderr}`);
  }
  return JSON.parse(out.stdout);
}

/** The reviewer's second opinion (Codex, a named command, or the guards for Copilot). A skip (exit 3) is a normal result, not an error. */
export async function codexReview(pr: number, risk = "normal", phi = false, repo?: string, scan = false): Promise<string> {
  const args = [String(pr), "--repo", repoSlug(repo), "--risk", risk, ...(phi ? ["--phi"] : []), ...(scan ? ["--scan"] : [])];
  const out = await runScript("codex-review.py", args, CODEX_TIMEOUT_MS);
  if (out.code !== 0 && out.code !== SKIPPED) {
    throw new Error(`codex-review.py exited ${out.code}: ${out.stderr || out.stdout}`);
  }
  return out.stdout;
}
