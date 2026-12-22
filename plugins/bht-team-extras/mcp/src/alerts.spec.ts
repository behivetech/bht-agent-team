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

const MERGE = "e".repeat(40);
const codeql = (sha: string, language: string, ref = "refs/pull/7/head") => ({ commit_sha: sha, ref, category: `/language:${language}`, tool: { name: "CodeQL" } });
const SETUP = { state: "configured", languages: ["javascript", "typescript", "javascript-typescript", "python"] };
const BOTH = [codeql(HEAD, "javascript-typescript"), codeql(HEAD, "python")];
const DONE = { check_runs: [{ name: "Analyze (python)", status: "completed", app: { slug: "github-actions" } }] };
/** The routes a finished CodeQL default setup answers on the head. */
const SCANNED = { "repos/acme/widgets/code-scanning/default-setup": SETUP, [`repos/acme/widgets/commits/${HEAD}/check-runs`]: DONE };
const PULL = { base: { sha: BASE }, head: { sha: HEAD }, merge_commit_sha: MERGE };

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
      alerts: [{ type: "GitHub Personal Access Token", location: "commit", path: "src/config.ts", line: 12, commit: COMMIT, state: "open", url: "https://github.com/acme/widgets/security/secret-scanning/1" }],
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

  it("asks GitHub to hide the value, and is unreadable, not short, past a cap", async () => {
    const calls = api({
      ...routes,
      "repos/acme/widgets/secret-scanning/alerts": Array.from({ length: 501 }, (_, i) => ({ number: i + 1, state: "open", html_url: "u", secret_type: "t" })),
    });
    const result = await prAlerts(7, ["secret"]);
    expect(result.kinds.secret).toMatchObject({ status: "unreadable" });
    expect(calls.find((c) => c.includes("secret-scanning/alerts?"))).toContain("hide_secret=true");
    api({ ...routes, "repos/acme/widgets/pulls/7/commits": Array.from({ length: 250 }, (_, i) => ({ sha: String(i) })) });
    expect((await prAlerts(7, ["secret"])).kinds.secret).toMatchObject({ status: "unreadable", reason: expect.stringContaining("commits") });
    api({ ...routes, "repos/acme/widgets/secret-scanning/alerts/1/locations": Array.from({ length: 51 }, () => ({ type: "commit", details: { commit_sha: COMMIT } })) });
    expect((await prAlerts(7, ["secret"])).kinds.secret).toMatchObject({ status: "unreadable", reason: expect.stringContaining("locations") });
  });

  it("reports a secret in this pull request's own title, body and comments by type and location", async () => {
    api({
      ...routes,
      "repos/acme/widgets/issues/7/comments": [{ id: 55 }],
      "repos/acme/widgets/secret-scanning/alerts/1/locations": [
        { type: "pull_request_title", details: { pull_request_title_url: "https://api.github.com/repos/acme/widgets/pulls/7" } },
        { type: "pull_request_body", details: { pull_request_body_url: "https://api.github.com/repos/acme/widgets/pulls/8" } },
        { type: "pull_request_comment", details: { pull_request_comment_url: "https://api.github.com/repos/acme/widgets/issues/comments/55" } },
        { type: "pull_request_comment", details: { pull_request_comment_url: "https://api.github.com/repos/acme/widgets/issues/comments/99" } },
      ],
    });
    const secret = (await prAlerts(7, ["secret"])).kinds.secret as { alerts: { location: string }[] };
    expect(secret.alerts.map((a) => a.location)).toEqual(["pull_request_title", "pull_request_comment"]);
    expect(JSON.stringify(secret)).not.toContain(FAKE_SECRET);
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
      "repos/acme/widgets/pulls/7/files": [{ filename: "package-lock.json" }, { filename: "README.md" }],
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
      ...SCANNED,
      "repos/acme/widgets/code-scanning/analyses": BOTH,
      "repos/acme/widgets/code-scanning/alerts": [
        { number: 3, state: "open", html_url: "https://github.com/acme/widgets/security/code-scanning/3", rule: { id: "js/xss", severity: "error", security_severity_level: "high" }, tool: { name: "CodeQL" }, most_recent_instance: { location: { path: "src/a.ts", start_line: 9 } } },
      ],
    });
    const result = await prAlerts(7, ["code"]);
    expect(result.kinds.code).toEqual({ status: "read", truncated: false, alerts: [{ rule: "js/xss", severity: "high", tool: "CodeQL", path: "src/a.ts", line: 9, state: "open", url: "https://github.com/acme/widgets/security/code-scanning/3" }] });
    const alertCall = calls.find((c) => c.includes("code-scanning/alerts")) ?? "";
    expect(alertCall).toContain("ref=refs/pull/7/head");
    expect(alertCall).toContain("state=open");
  });

  it("falls back to the merge ref when only it has an analysis of the merge commit", async () => {
    const calls = api({
      "repos/acme/widgets/pulls/7": PULL,
      ...SCANNED,
      "repos/acme/widgets/code-scanning/analyses": [codeql(MERGE, "javascript-typescript", "refs/pull/7/merge"), codeql(MERGE, "python", "refs/pull/7/merge")],
      "repos/acme/widgets/code-scanning/alerts": [],
    });
    expect((await prAlerts(7, ["code"])).kinds.code).toEqual({ status: "read", truncated: false, alerts: [] });
    expect(calls.filter((c) => c.includes("code-scanning/analyses"))[0]).toContain("refs/pull/7/head");
  });

  it("is unreadable, not empty, when no analysis covers this head (GitHub answers [] for such a ref)", async () => {
    api({
      "repos/acme/widgets/pulls/7": PULL,
      ...SCANNED,
      "repos/acme/widgets/code-scanning/analyses": [codeql("f".repeat(40), "python")],
      "repos/acme/widgets/code-scanning/alerts": [],
    });
    expect((await prAlerts(7, ["code"])).kinds.code).toEqual({ status: "unreadable", reason: "no analysis of this head" });
  });

  it("is unreadable when the analysis of this head failed", async () => {
    api({ "repos/acme/widgets/pulls/7": PULL, ...SCANNED, "repos/acme/widgets/code-scanning/analyses": [{ ...codeql(HEAD, "python"), error: "boom" }] });
    expect((await prAlerts(7, ["code"])).kinds.code).toEqual({ status: "unreadable", reason: "the analysis of this head failed" });
  });

  const INCOMPLETE = { status: "unreadable", reason: "analysis of this head may be incomplete" };
  const withAnalyses = (analyses: object[], extra: Record<string, unknown> = {}) =>
    api({ "repos/acme/widgets/pulls/7": PULL, ...SCANNED, "repos/acme/widgets/code-scanning/analyses": analyses, "repos/acme/widgets/code-scanning/alerts": [], ...extra });

  it("is unreadable when only one of the two configured languages has an analysis of this head", async () => {
    withAnalyses([codeql(HEAD, "python")]);
    expect((await prAlerts(7, ["code"])).kinds.code).toEqual(INCOMPLETE);
  });

  it("does not count another tool's analysis, nor a CodeQL one of another commit", async () => {
    withAnalyses([{ commit_sha: HEAD, category: "/language:python", tool: { name: "Semgrep" } }, { commit_sha: HEAD, category: "/language:javascript-typescript", tool: { name: "Semgrep" } }]);
    expect((await prAlerts(7, ["code"])).kinds.code).toEqual({ status: "unreadable", reason: "no analysis of this head" });
  });

  it("is unreadable when the default setup or the check runs cannot be read", async () => {
    withAnalyses(BOTH, { "repos/acme/widgets/code-scanning/default-setup": 403 });
    expect((await prAlerts(7, ["code"])).kinds.code).toEqual(INCOMPLETE);
    withAnalyses(BOTH, { [`repos/acme/widgets/commits/${HEAD}/check-runs`]: 500 });
    expect((await prAlerts(7, ["code"])).kinds.code).toEqual(INCOMPLETE);
  });

  it("is unreadable while a CodeQL check run on the head is still running", async () => {
    withAnalyses(BOTH, { [`repos/acme/widgets/commits/${HEAD}/check-runs`]: { check_runs: [{ name: "Analyze (python)", status: "in_progress", app: { slug: "github-actions" } }] } });
    expect((await prAlerts(7, ["code"])).kinds.code).toEqual(INCOMPLETE);
  });

  it("reads each language pair that CodeQL analyses together as one category, the way it does JavaScript and TypeScript", async () => {
    const setup = (languages: string[]) => ({ "repos/acme/widgets/code-scanning/default-setup": { state: "configured", languages } });
    const read = { status: "read", truncated: false, alerts: [] };
    withAnalyses([codeql(HEAD, "java-kotlin")], setup(["java", "kotlin"]));
    expect((await prAlerts(7, ["code"])).kinds.code).toEqual(read);
    withAnalyses([codeql(HEAD, "java-kotlin")], setup(["java"]));
    expect((await prAlerts(7, ["code"])).kinds.code).toEqual(read);
    withAnalyses([codeql(HEAD, "c-cpp")], setup(["c", "cpp"]));
    expect((await prAlerts(7, ["code"])).kinds.code).toEqual(read);
    withAnalyses([codeql(HEAD, "c-cpp")], setup(["cpp"]));
    expect((await prAlerts(7, ["code"])).kinds.code).toEqual(read);
    // A pair is still one analysis: a second language with none is incomplete.
    withAnalyses([codeql(HEAD, "java-kotlin")], setup(["java", "kotlin", "c", "cpp"]));
    expect((await prAlerts(7, ["code"])).kinds.code).toEqual(INCOMPLETE);
    withAnalyses([codeql(HEAD, "kotlin")], setup(["kotlin"]));
    expect((await prAlerts(7, ["code"])).kinds.code).toEqual(INCOMPLETE);
  });

  it("is unreadable, not cut, when the head has more check runs than the list is read to", async () => {
    const runs = Array.from({ length: 300 }, (_, i) => ({ name: `job-${i}`, status: "completed", app: { slug: "github-actions" } }));
    // The 301st run is a pending CodeQL one: a list cut at 300 would never see it.
    withAnalyses(BOTH, { [`repos/acme/widgets/commits/${HEAD}/check-runs`]: { check_runs: [...runs, { name: "Analyze (python)", status: "queued", app: { slug: "github-actions" } }] } });
    expect((await prAlerts(7, ["code"])).kinds.code).toEqual(INCOMPLETE);
    withAnalyses(BOTH, { [`repos/acme/widgets/commits/${HEAD}/check-runs`]: { check_runs: [...runs, { name: "job-300", status: "completed", app: { slug: "github-actions" } }] } });
    expect((await prAlerts(7, ["code"])).kinds.code).toEqual(INCOMPLETE);
  });

  it("does not wait for a pending check that only has analyze in its name, and waits for the CodeQL job names", async () => {
    const pending = (name: string) => ({ [`repos/acme/widgets/commits/${HEAD}/check-runs`]: { check_runs: [{ name, status: "in_progress", app: { slug: "github-actions" } }] } });
    for (const name of ["analyze-bundle", "Analyze bundle size", "analyzer"]) {
      withAnalyses(BOTH, pending(name));
      expect((await prAlerts(7, ["code"])).kinds.code, name).toMatchObject({ status: "read" });
    }
    for (const name of ["Analyze", "Analyze (javascript-typescript)", "analyse (python)", "CodeQL", "Code scanning results", "Run CodeQL"]) {
      withAnalyses(BOTH, pending(name));
      expect((await prAlerts(7, ["code"])).kinds.code, name).toEqual(INCOMPLETE);
    }
  });

  it("with an advanced setup, reads once an analysis exists and no code scanning run is pending", async () => {
    withAnalyses([codeql(HEAD, "python")], { "repos/acme/widgets/code-scanning/default-setup": { state: "not-configured", languages: [] } });
    expect((await prAlerts(7, ["code"])).kinds.code).toEqual({ status: "read", truncated: false, alerts: [] });
    withAnalyses([codeql(HEAD, "python")], {
      "repos/acme/widgets/code-scanning/default-setup": { state: "not-configured" },
      [`repos/acme/widgets/commits/${HEAD}/check-runs`]: { check_runs: [{ name: "x", status: "queued", app: { slug: "github-advanced-security" } }] },
    });
    expect((await prAlerts(7, ["code"])).kinds.code).toEqual(INCOMPLETE);
  });

  it("maps a rule's own level when no security severity is given", async () => {
    api({
      "repos/acme/widgets/pulls/7": PULL,
      ...SCANNED,
      "repos/acme/widgets/code-scanning/analyses": BOTH,
      "repos/acme/widgets/code-scanning/alerts": [
        { number: 1, state: "open", html_url: "u", rule: { id: "a", severity: "error" } },
        { number: 2, state: "open", html_url: "u", rule: { id: "b", severity: "warning" } },
        { number: 3, state: "open", html_url: "u", rule: { id: "c", severity: "note" } },
      ],
    });
    const code = (await prAlerts(7, ["code"])).kinds.code as { alerts: { severity: string }[] };
    expect(code.alerts.map((a) => a.severity)).toEqual(["high", "medium", "low"]);
  });

  it("is unreadable when a changed manifest has no entry in the dependency graph's answer", async () => {
    api({
      "repos/acme/widgets/pulls/7": PULL,
      "repos/acme/widgets/pulls/7/files": [{ filename: "web/pnpm-lock.yaml" }],
      [`repos/acme/widgets/dependency-graph/compare/${BASE}...${HEAD}`]: [],
    });
    expect((await prAlerts(7, ["dependency"])).kinds.dependency).toEqual({
      status: "unreadable",
      reason: "the dependency graph has no entry for the changed web/pnpm-lock.yaml",
    });
  });

  it("is unreadable when the file list reaches GitHub's own maximum of 3000", async () => {
    api({
      "repos/acme/widgets/pulls/7": PULL,
      "repos/acme/widgets/pulls/7/files": Array.from({ length: 3000 }, (_, i) => ({ filename: `f${i}.ts` })),
      [`repos/acme/widgets/dependency-graph/compare/${BASE}...${HEAD}`]: [],
    });
    expect((await prAlerts(7, ["dependency"])).kinds.dependency).toMatchObject({ status: "unreadable", reason: expect.stringContaining("changed files") });
  });

  it("answers no alerts when the diff changes no manifest and the graph has nothing", async () => {
    api({ "repos/acme/widgets/pulls/7": PULL, "repos/acme/widgets/pulls/7/files": [{ filename: "src/a.ts" }], [`repos/acme/widgets/dependency-graph/compare/${BASE}...${HEAD}`]: [] });
    expect((await prAlerts(7, ["dependency"])).kinds.dependency).toEqual({ status: "read", truncated: false, alerts: [] });
  });

  it("answers `unreadable`, with a reason, for a kind that is off or refused, and never as no alerts", async () => {
    api({ "repos/acme/widgets/pulls/7": PULL, "repos/acme/widgets/code-scanning/analyses": 403, [`repos/acme/widgets/dependency-graph/compare/${BASE}...${HEAD}`]: 404, "repos/acme/widgets/pulls/7/files": [] });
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
