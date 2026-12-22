import { execFileSync } from "node:child_process";
import { mkdtempSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { reviewerMarkers } from "./guards.js";
import { prContext } from "./tools/pull-requests.js";

const saved = { dir: process.env.CLAUDE_PROJECT_DIR, token: process.env.GH_TOKEN };
const HEAD = "a".repeat(40);
const marker = `<!-- bht-reviewer head=${HEAD} codex=none -->`;

beforeEach(() => {
  const dir = mkdtempSync(join(tmpdir(), "bht-reviewlogin-"));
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

const review = (login: string, association: string, id: number) => ({
  id,
  body: `Review.\n\n${marker}`,
  state: "COMMENT",
  submitted_at: `2026-01-0${id}T00:00:00Z`,
  author_association: association,
  user: { login },
  html_url: `https://github.com/acme/widgets/pull/7#pullrequestreview-${id}`,
});

/** A fake GitHub. A route maps to a body, or to a status number for an error; the profile of each branch is its own route. */
function api(routes: Record<string, unknown>) {
  const calls: string[] = [];
  vi.stubGlobal(
    "fetch",
    vi.fn(async (url: string) => {
      const path = url.replace("https://api.github.com/", "");
      calls.push(path);
      const answer = routes[path.split("?")[0] ?? ""] ?? 404;
      return typeof answer === "number" ? new Response(JSON.stringify({ message: "x" }), { status: answer }) : new Response(JSON.stringify(answer), { status: 200 });
    }),
  );
  return calls;
}

const PULL = { number: 7, title: "t", state: "open", draft: false, merged: false, changed_files: 0, body: "", user: { login: "owner" }, base: { ref: "main" }, head: { ref: "x", sha: HEAD }, labels: [] };
const PROFILE = "repos/acme/widgets/contents/.claude/bht-profile.json";
const routes = (reviews: object[], profile: unknown, extra: Record<string, unknown> = {}) => ({
  "repos/acme/widgets": { default_branch: "main" },
  "repos/acme/widgets/pulls/7": PULL,
  "repos/acme/widgets/pulls/7/files": [],
  "repos/acme/widgets/pulls/7/reviews": reviews,
  [`repos/acme/widgets/commits/${HEAD}/check-runs`]: { check_runs: [] },
  [`repos/acme/widgets/commits/${HEAD}/status`]: { state: "success", statuses: [] },
  "repos/acme/widgets/collaborators/writer/permission": { permission: "write" },
  [PROFILE]: profile,
  ...extra,
});
const seen = async () => (await prContext(7)).reviewerMarkers.map((m) => m.url?.split("-").at(-1));

describe("pr_context: whose marker counts", () => {
  const all = [review("writer", "COLLABORATOR", 1), review("owner", "OWNER", 2), review("my-app[bot]", "NONE", 3), review("My-App[bot]", "NONE", 4), review("my-app-evil[bot]", "NONE", 5), review("my-app", "COLLABORATOR", 6)];

  it("with no reviewLogin, counts a trusted author and not a bot", async () => {
    api(routes(all, { version: 2 }));
    const result = await prContext(7);
    expect(result.reviewLogin).toBeNull();
    expect(await seen()).toEqual(["1", "2"]);
  });

  it("counts the same with no profile on the base branch at all", async () => {
    api(routes(all, 404));
    expect(await seen()).toEqual(["1", "2"]);
  });

  it("with a reviewLogin, counts only that login, a trusted author and a look-alike not, and compares as GitHub does, without case", async () => {
    const calls = api(routes(all, { version: 2, reviewLogin: "my-app[bot]" }));
    const result = await prContext(7);
    expect(result.reviewLogin).toBe("my-app[bot]");
    expect(await seen()).toEqual(["3", "4"]);
    expect(result.lastReviewedHead).toBe(HEAD);
    // No collaborator lookup decides anything then.
    expect(calls.some((c) => c.includes("/collaborators/"))).toBe(false);
  });

  it("with a reviewLogin, a trusted author's marker alone is no verdict", async () => {
    api(routes([review("writer", "COLLABORATOR", 1), review("owner", "OWNER", 2)], { reviewLogin: "my-app[bot]" }));
    const result = await prContext(7);
    expect(result.reviewerMarkers).toEqual([]);
    expect(result.lastReviewedHead).toBeNull();
  });

  it("reads reviewLogin from the base branch, never from the pull request's own copy", async () => {
    const calls = api(routes([review("my-app[bot]", "NONE", 3)], { version: 2 }, { "repos/acme/widgets/contents/.claude/bht-profile.json": { version: 2 } }));
    expect(await seen()).toEqual([]);
    const profileCalls = calls.filter((c) => c.startsWith(PROFILE));
    expect(profileCalls).toEqual([`${PROFILE}?ref=refs/heads/main`]);
    expect(calls.some((c) => c.includes("pull/7/head") || c.includes("ref=x"))).toBe(false);
  });

  it("follows branches.base to the profile it names, and refuses a name that is not plain", async () => {
    const calls = api(routes([review("my-app[bot]", "NONE", 3)], { branches: { base: "develop" }, reviewLogin: "other[bot]" }));
    expect(await seen()).toEqual([]);
    expect(calls.filter((c) => c.startsWith(PROFILE)).length).toBe(2);
    api(routes([], { branches: { base: "a/../b" } }));
    await expect(prContext(7)).rejects.toThrow(/plain branch name/);
  });

  it("reads each profile by refs/heads/<branch>, so a tag of the same name cannot stand in", async () => {
    const calls = api(routes([], { branches: { base: "release/v2" } }));
    await prContext(7);
    const refs = calls.filter((c) => c.startsWith(PROFILE)).map((c) => c.split("?ref=")[1]);
    expect(refs).toEqual(["refs/heads/main", "refs/heads/release/v2"]);
  });

  it("fails closed on the second read: a named base branch with no profile, or a body that is no object, when the default branch names a login", async () => {
    const withLogin = { branches: { base: "develop" }, reviewLogin: "my-app[bot]" };
    /** Each branch answers its own profile: a status number is an error, anything else is the body. */
    const byBranch = (develop: unknown, main: unknown = withLogin) => {
      api(routes([], main));
      vi.mocked(fetch).mockImplementation(async (url) => {
        const path = String(url).replace("https://api.github.com/", "");
        const answer = path.includes("ref=refs/heads/develop") ? develop : path.includes("ref=refs/heads/main") ? main : undefined;
        if (answer === undefined) return new Response(JSON.stringify(path === "repos/acme/widgets" ? { default_branch: "main" } : path.includes("/pulls/7/reviews") || path.includes("/files") ? [] : path.includes("/status") ? { state: "success", statuses: [] } : path.includes("check-runs") ? { check_runs: [] } : PULL));
        return typeof answer === "number" ? new Response("{}", { status: answer }) : new Response(JSON.stringify(answer));
      });
    };
    byBranch(404);
    await expect(prContext(7)).rejects.toThrow(/missing, so reviewLogin could not be read/);
    for (const body of [[1, 2], "text", true]) {
      byBranch(body);
      await expect(prContext(7)).rejects.toThrow(/invalid, so reviewLogin could not be read/);
    }
    // Neither profile sets one: the key is not set, as before.
    byBranch(404, { branches: { base: "develop" } });
    expect((await prContext(7)).reviewLogin).toBeNull();
    byBranch([1], { branches: { base: "develop" } });
    expect((await prContext(7)).reviewLogin).toBeNull();
    // The named branch's own profile is the one that counts.
    byBranch({ reviewLogin: "other[bot]" });
    expect((await prContext(7)).reviewLogin).toBe("other[bot]");
  });

  it("fails when the default branch's profile body is no JSON object", async () => {
    api(routes([], [1, 2]));
    await expect(prContext(7)).rejects.toThrow(/not a JSON object/);
  });

  it("fails, rather than counting more authors, when the profile cannot be read or the login is no login", async () => {
    api(routes(all, 500));
    await expect(prContext(7)).rejects.toThrow(/returned 500/);
    api(routes(all, { reviewLogin: "not a login" }));
    await expect(prContext(7)).rejects.toThrow(/not a GitHub login/);
  });

  it("reviewerMarkers: a reviewLogin names the only author, whatever the association", () => {
    const items = [review("owner", "OWNER", 1), review("App[bot]", "NONE", 2)];
    expect(reviewerMarkers(items, new Set(), "app[bot]").length).toBe(1);
    expect(reviewerMarkers(items, new Set(), null).length).toBe(1);
    expect(reviewerMarkers(items, new Set(), "").length).toBe(1);
  });
});
