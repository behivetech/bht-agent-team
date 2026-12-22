import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { prContext } from "./tools/pull-requests.js";
import { writeAccessLogins } from "./trust.js";

const saved = { token: process.env.GH_TOKEN, repos: process.env.BHT_CLI_ALLOWED_REPOS };

beforeEach(() => {
  process.env.GH_TOKEN = "t";
  process.env.BHT_CLI_ALLOWED_REPOS = "o/r";
});

afterEach(() => {
  vi.unstubAllGlobals();
  for (const [key, value] of [["GH_TOKEN", saved.token], ["BHT_CLI_ALLOWED_REPOS", saved.repos]] as const) {
    if (value === undefined) {
      delete process.env[key];
    } else {
      process.env[key] = value;
    }
  }
});

const json = (value: unknown, status = 200) => new Response(JSON.stringify(value), { status });

/** A GitHub that answers each collaborator permission from `permissions` and 404s anyone else. */
function permissions(answers: Record<string, unknown>) {
  const fetchMock = vi.fn(async (url: string) => {
    const login = /collaborators\/([^/]+)\/permission/.exec(url)?.[1];
    const answer = login === undefined ? undefined : answers[decodeURIComponent(login).toLowerCase()];
    return answer === undefined ? json({ message: "Not Found" }, 404) : json(answer);
  });
  vi.stubGlobal("fetch", fetchMock);
  return fetchMock;
}

describe("writeAccessLogins", () => {
  it("keeps the logins with admin, write or maintain, and drops triage, read, and a failed lookup", async () => {
    const fetchMock = permissions({
      ann: { permission: "admin", role_name: "admin" },
      bea: { permission: "write", role_name: "write" },
      cy: { permission: "write", role_name: "maintain" },
      dee: { permission: "read", role_name: "triage" },
      eli: { permission: "read", role_name: "read" },
    });
    const writers = await writeAccessLogins("o/r", ["Ann", "bea", "cy", "dee", "eli", "gone"]);
    expect([...writers].sort()).toEqual(["ann", "bea", "cy"]);
    expect(fetchMock.mock.calls.map((c) => c[0]).sort()[0]).toBe("https://api.github.com/repos/o/r/collaborators/Ann/permission");
  });

  it("does not trust a login when the lookup is refused or the network fails", async () => {
    vi.stubGlobal("fetch", vi.fn(async () => json({ message: "Resource not accessible" }, 403)));
    expect((await writeAccessLogins("o/r", ["ann"])).size).toBe(0);
    vi.stubGlobal("fetch", vi.fn(async () => Promise.reject(new Error("offline"))));
    expect((await writeAccessLogins("o/r", ["ann"])).size).toBe(0);
  });

  it("looks up no login that is not shaped like one", async () => {
    const fetchMock = permissions({});
    await writeAccessLogins("o/r", ["../../user", "a b", "ann/../x", ""]);
    expect(fetchMock).not.toHaveBeenCalled();
  });
});

describe("pr_context counts a marker only from a trusted author", () => {
  const head = "a".repeat(40);
  const marker = (sha: string) => `<!-- bht-reviewer head=${sha} codex=none -->`;
  const review = (login: string, association: string, sha: string, extra: object = {}) => ({
    user: { login },
    author_association: association,
    body: `verdict\n${marker(sha)}`,
    state: "COMMENTED",
    submitted_at: "2026-11-04T10:00:00Z",
    ...extra,
  });

  function api(reviews: object[], answers: Record<string, unknown>) {
    const fetchMock = vi.fn(async (url: string) => {
      const path = url.replace("https://api.github.com/", "");
      if (path.includes("/collaborators/")) {
        const login = /collaborators\/([^/]+)\/permission/.exec(path)?.[1] ?? "";
        const answer = answers[login];
        return answer === undefined ? json({ message: "Not Found" }, 404) : json(answer);
      }
      if (path.includes("/contents/.claude/bht-profile.json")) {
        return json({ message: "Not Found" }, 404);
      }
      if (path === "repos/o/r") {
        return json({ default_branch: "main" });
      }
      if (path.includes("/pulls/7/reviews")) {
        return json(reviews);
      }
      if (path.includes("/pulls/7/files")) {
        return json([]);
      }
      if (path.includes("/pulls/7")) {
        return json({ number: 7, title: "t", state: "open", draft: false, merged: false, changed_files: 0, body: "", user: { login: "x" }, base: { ref: "dev" }, head: { ref: "b", sha: head }, labels: [] });
      }
      if (path.includes("/check-runs")) {
        return json({ check_runs: [] });
      }
      return json({ state: "success", statuses: [] });
    });
    vi.stubGlobal("fetch", fetchMock);
    return fetchMock;
  }

  it("counts a collaborator with write access, and not one with read access or a failed lookup", async () => {
    api(
      [review("writer", "COLLABORATOR", "1".repeat(40)), review("reader", "COLLABORATOR", "2".repeat(40)), review("unknown", "MEMBER", "3".repeat(40)), review("boss", "OWNER", "4".repeat(40))],
      { writer: { permission: "write", role_name: "write" }, reader: { permission: "read", role_name: "read" } },
    );
    const context = await prContext(7, "o/r");
    expect(context.reviewerMarkers.map((m) => m.head).sort()).toEqual(["1".repeat(40), "4".repeat(40)]);
  });

  it("looks up no one for an owner, an outsider, a pending review or a body without a marker", async () => {
    const fetchMock = api(
      [
        review("boss", "OWNER", "4".repeat(40)),
        review("stranger", "CONTRIBUTOR", "5".repeat(40)),
        review("draftee", "MEMBER", "6".repeat(40), { state: "PENDING" }),
        review("quiet", "MEMBER", "7".repeat(40), { body: "no marker" }),
      ],
      {},
    );
    const context = await prContext(7, "o/r");
    expect(context.reviewerMarkers.map((m) => m.head)).toEqual(["4".repeat(40)]);
    expect(fetchMock.mock.calls.some((c) => String(c[0]).includes("/collaborators/"))).toBe(false);
  });
});
