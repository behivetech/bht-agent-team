import { execFileSync } from "node:child_process";
import { mkdtempSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { checkGetPath } from "./guards.js";
import { prAlerts, withoutValues } from "./tools/alerts.js";

const saved = { dir: process.env.CLAUDE_PROJECT_DIR, token: process.env.GH_TOKEN };
// A made-up value in the shape of a token, built in pieces so no secret scanner reads it as one. None was ever issued.
const FAKE_SECRET = ["ghp", "_", "FAKEFAKEFAKEFAKEFAKE", "FAKEFAKEFAKE0000"].join("");
const HEAD = "a".repeat(40);
const BASE = "b".repeat(40);
const COMMIT = "c".repeat(40);

beforeEach(() => {
  const dir = mkdtempSync(join(tmpdir(), "bht-alerts-"));
  execFileSync("git", ["init", "-q", dir]);
  execFileSync("git", ["remote", "add", "origin", "https://github.com/acme/widgets.git"], { cwd: dir });
  process.env.CLAUDE_PROJECT_DIR = dir;
  process.env.GH_TOKEN = "t";
});
afterEach(() => {
  process.env.CLAUDE_PROJECT_DIR = saved.dir;
  if (saved.token === undefined) delete process.env.GH_TOKEN;
  else process.env.GH_TOKEN = saved.token;
  vi.unstubAllGlobals();
});

/** A fake GitHub: each path (without its query) maps to a body, or to a status number for an error. */
function api(routes: Record<string, unknown>) {
  const calls: string[] = [];
  vi.stubGlobal(
    "fetch",
    vi.fn(async (url: string) => {
      const path = url.replace("https://api.github.com/", "");
      calls.push(path);
      const hit = Object.keys(routes).find((route) => path.split("?")[0] === route);
      const answer = hit === undefined ? 404 : routes[hit];
      return typeof answer === "number" ? new Response(JSON.stringify({ message: "x" }), { status: answer }) : new Response(JSON.stringify(answer), { status: 200 });
    }),
  );
  return calls;
}

const PULL = { base: { sha: BASE }, head: { sha: HEAD } };

describe("prAlerts: secret alerts", () => {
  const routes = {
    "repos/acme/widgets/pulls/7": PULL,
    "repos/acme/widgets/pulls/7/commits": [{ sha: COMMIT }],
    "repos/acme/widgets/secret-scanning/alerts": [
      { number: 1, state: "open", html_url: "https://github.com/acme/widgets/security/secret-scanning/1", secret_type: "github_personal_access_token", secret_type_display_name: "GitHub Personal Access Token", secret: FAKE_SECRET },
      { number: 2, state: "open", html_url: "https://github.com/acme/widgets/security/secret-scanning/2", secret_type: "stripe_api_key", secret: "elsewhere-value-1234" },
    ],
    "repos/acme/widgets/secret-scanning/alerts/1/locations": [{ type: "commit", details: { path: "src/config.ts", start_line: 12, commit_sha: COMMIT } }],
    "repos/acme/widgets/secret-scanning/alerts/2/locations": [{ type: "commit", details: { path: "old.txt", start_line: 3, commit_sha: "d".repeat(40) } }],
  };

  it("reports an alert by type and location, and never carries the value", async () => {
    api(routes);
    const result = await prAlerts(7, ["secret"]);
    expect(result.kinds.secret).toEqual({
      status: "read",
      truncated: false,
      alerts: [{ type: "GitHub Personal Access Token", path: "src/config.ts", line: 12, commit: COMMIT, state: "open", url: "https://github.com/acme/widgets/security/secret-scanning/1" }],
    });
    expect(JSON.stringify(result)).not.toContain(FAKE_SECRET);
    expect(JSON.stringify(result)).not.toContain("elsewhere-value");
  });

  it("leaves out an alert whose only location is in a commit outside the pull request", async () => {
    api(routes);
    const alerts = (await prAlerts(7, ["secret"])).kinds.secret;
    expect(alerts).toMatchObject({ status: "read" });
    expect(JSON.stringify(alerts)).not.toContain("old.txt");
  });

  it("fails and returns nothing if a value ever reaches the list", () => {
    expect(() => withoutValues([{ type: "x", path: `leaked ${FAKE_SECRET}` }], [FAKE_SECRET])).toThrow(/value reached the result/);
    expect(withoutValues([{ type: "x" }], [FAKE_SECRET, "ab"])).toEqual([{ type: "x" }]);
  });

  it("is closed to a generic read, which would return the value", () => {
    expect(() => checkGetPath("acme/widgets", "repos/acme/widgets/secret-scanning/alerts")).toThrow(/Use pr_alerts/);
    expect(() => checkGetPath("acme/widgets", "repos/acme/widgets/secret-scanning/alerts/1/locations")).toThrow(/Use pr_alerts/);
    expect(() => checkGetPath("acme/widgets", "/repos/acme/widgets/Secret-Scanning/alerts?state=open")).toThrow(/Use pr_alerts/);
    expect(checkGetPath("acme/widgets", "repos/acme/widgets/code-scanning/alerts")).toBe("repos/acme/widgets/code-scanning/alerts");
  });
});

describe("prAlerts: dependency and code alerts", () => {
  it("reports only the vulnerable packages the diff adds", async () => {
    const calls = api({
      "repos/acme/widgets/pulls/7": PULL,
      [`repos/acme/widgets/dependency-graph/compare/${BASE}...${HEAD}`]: [
        { change_type: "added", manifest: "package-lock.json", ecosystem: "npm", name: "left-pad", version: "1.0.0", vulnerabilities: [{ severity: "high", advisory_ghsa_id: "GHSA-aaaa-bbbb-cccc", advisory_summary: "Bad", advisory_url: "https://github.com/advisories/GHSA-aaaa-bbbb-cccc" }] },
        { change_type: "added", manifest: "package-lock.json", ecosystem: "npm", name: "fine", version: "2.0.0", vulnerabilities: [] },
        { change_type: "removed", manifest: "package-lock.json", ecosystem: "npm", name: "left-pad", version: "0.9.0", vulnerabilities: [{ severity: "low" }] },
      ],
    });
    const result = await prAlerts(7, ["dependency"]);
    expect(result.head).toBe(HEAD);
    expect(result.kinds.dependency).toEqual({
      status: "read",
      truncated: false,
      alerts: [{ package: "left-pad", version: "1.0.0", ecosystem: "npm", manifest: "package-lock.json", severity: "high", advisory: "GHSA-aaaa-bbbb-cccc", summary: "Bad", url: "https://github.com/advisories/GHSA-aaaa-bbbb-cccc" }],
    });
    expect(calls.some((c) => c.includes("secret-scanning"))).toBe(false);
  });

  it("reads open code alerts on the pull request's merge ref", async () => {
    const calls = api({
      "repos/acme/widgets/pulls/7": PULL,
      "repos/acme/widgets/code-scanning/alerts": [
        { number: 3, state: "open", html_url: "https://github.com/acme/widgets/security/code-scanning/3", rule: { id: "js/xss", severity: "error", security_severity_level: "high" }, tool: { name: "CodeQL" }, most_recent_instance: { location: { path: "src/a.ts", start_line: 9 } } },
      ],
    });
    const result = await prAlerts(7, ["code"]);
    expect(result.kinds.code).toEqual({ status: "read", truncated: false, alerts: [{ rule: "js/xss", severity: "high", tool: "CodeQL", path: "src/a.ts", line: 9, state: "open", url: "https://github.com/acme/widgets/security/code-scanning/3" }] });
    expect(calls.find((c) => c.includes("code-scanning"))).toContain("ref=refs/pull/7/merge");
    expect(calls.find((c) => c.includes("code-scanning"))).toContain("state=open");
  });

  it("answers `unreadable`, with a reason, for a kind that is off or refused, and never as no alerts", async () => {
    api({ "repos/acme/widgets/pulls/7": PULL, "repos/acme/widgets/code-scanning/alerts": 403, [`repos/acme/widgets/dependency-graph/compare/${BASE}...${HEAD}`]: 404 });
    const result = await prAlerts(7, ["code", "dependency"]);
    expect(result.kinds.code).toEqual({ status: "unreadable", reason: "no permission to read these alerts" });
    expect(result.kinds.dependency).toEqual({ status: "unreadable", reason: "not turned on for this repository, or no access" });
  });

  it("reads every kind when none is named, and each once", async () => {
    api({ "repos/acme/widgets/pulls/7": PULL });
    const result = await prAlerts(7);
    expect(Object.keys(result.kinds)).toEqual(["dependency", "secret", "code"]);
    expect(Object.keys((await prAlerts(7, ["code", "code"])).kinds)).toEqual(["code"]);
  });

  it("fails when the pull request does not exist", async () => {
    api({});
    await expect(prAlerts(7)).rejects.toThrow(/returned 404/);
  });
});
