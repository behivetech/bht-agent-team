import { spawnSync } from "node:child_process";
import { join } from "node:path";
import { describe, expect, it } from "vitest";
import { TEAM_ROOT } from "./repo.js";

/** The Python scripts the server runs have their own tests; `pnpm test` runs them too. */
describe("scripts/tests", () => {
  it("codex-review.py and repo-profile.py behaviour tests pass", () => {
    const run = spawnSync("python3", ["-I", "-B", "-m", "unittest", "discover", "-s", join(TEAM_ROOT, "scripts", "tests")], {
      encoding: "utf8",
      timeout: 120_000,
    });
    expect(run.stderr, run.stderr).toMatch(/\nOK\n?$/);
    expect(run.status).toBe(0);
    // The suite runs real subprocesses (codex-review kill timers, the vendor script), so it takes
    // longer than vitest's 5-second default; match the spawn timeout.
  }, 120_000);
});
