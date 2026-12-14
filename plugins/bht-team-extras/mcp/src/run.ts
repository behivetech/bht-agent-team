import { execFile } from "node:child_process";
import { join } from "node:path";
import { SCRIPTS_DIR, repoRoot } from "./repo.js";

export interface ScriptOutcome {
  code: number;
  stdout: string;
  stderr: string;
}

/**
 * Run one of the team's Python scripts from the repo root, with shell:false. The scripts hold the
 * logic (repo detection, the Codex guards) so the shell scripts and the tools share one copy.
 */
export function runScript(script: string, args: string[], timeoutMs: number): Promise<ScriptOutcome> {
  return new Promise((resolve) => {
    execFile(
      "python3",
      ["-I", "-B", join(SCRIPTS_DIR, script), ...args],
      { cwd: repoRoot(), timeout: timeoutMs, maxBuffer: 10 * 1024 * 1024 },
      (error, stdout, stderr) => {
        // A timeout or signal leaves error.code non-numeric: count it as a failure, not a pass.
        const code = typeof error?.code === "number" ? error.code : error ? 1 : 0;
        const killed = error?.killed ? ` (killed after ${timeoutMs / 1000}s)` : "";
        resolve({ code, stdout, stderr: `${stderr.slice(-2000)}${killed}` });
      },
    );
  });
}
