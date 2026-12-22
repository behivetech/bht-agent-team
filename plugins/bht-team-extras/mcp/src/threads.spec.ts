import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { bodyHash, threadRead } from "./tools/threads.js";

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
const who = (login: string, association: string) => ({ user: { login }, author_association: association });

interface World {
  issue?: object;
  comments?: object[];
  events?: object[];
  pull?: object;
  reviews?: object[];
  reviewComments?: object[];
  permissions?: Record<string, unknown>;
}

/** A GitHub that serves one thread. A list is cut into pages of 100 the way GitHub does. */
function github(world: World) {
  const page = (url: string, items: object[]) => {
    const n = Number(/[?&]page=(\d+)/.exec(url)?.[1] ?? 1);
    return json(items.slice((n - 1) * 100, n * 100));
  };
  const fetchMock = vi.fn(async (url: string) => {
    const path = url.replace("https://api.github.com/", "");
    if (path.includes("/collaborators/")) {
      const login = /collaborators\/([^/]+)\/permission/.exec(path)?.[1] ?? "";
      const answer = world.permissions?.[login];
      return answer === undefined ? json({ message: "Not Found" }, 404) : json(answer);
    }
    if (/\/issues\/7\/comments/.test(path)) return page(path, world.comments ?? []);
    if (/\/issues\/7\/events/.test(path)) return page(path, world.events ?? []);
    if (/\/pulls\/7\/reviews/.test(path)) return page(path, world.reviews ?? []);
    if (/\/pulls\/7\/comments/.test(path)) return page(path, world.reviewComments ?? []);
    if (/\/pulls\/7(\?|$)/.test(path)) return json(world.pull);
    if (/\/issues\/7(\?|$)/.test(path)) return json(world.issue);
    return json({ message: `unexpected ${path}` }, 500);
  });
  vi.stubGlobal("fetch", fetchMock);
  return fetchMock;
}

const issue = (extra: object = {}) => ({ number: 7, title: "t", state: "open", labels: [{ name: "ready" }], body: "the body", created_at: "2026-12-01T00:00:00Z", updated_at: "2026-12-02T00:00:00Z", ...who("boss", "OWNER"), ...extra });

describe("thread_read", () => {
  it("hashes a body as the SHA-256 of its UTF-8 bytes", () => {
    expect(bodyHash("abc")).toBe("ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad");
    expect(bodyHash(null)).toBe(bodyHash(""));
    expect(bodyHash("é")).not.toBe(bodyHash("e"));
  });

  it("resolves trusted for the issue and each comment: the owner, a writer, and not a reader, a stranger or a failed lookup", async () => {
    const fetchMock = github({
      issue: issue({ ...who("lead", "MEMBER") }),
      comments: [
        { id: 1, ...who("boss", "OWNER"), body: "a", created_at: "2026-12-01T01:00:00Z", updated_at: "2026-12-01T01:00:00Z" },
        { id: 2, ...who("writer", "COLLABORATOR"), body: "b", created_at: "2026-12-01T02:00:00Z", updated_at: "2026-12-01T03:00:00Z" },
        { id: 3, ...who("reader", "COLLABORATOR"), body: "c", created_at: "2026-12-01T04:00:00Z", updated_at: "2026-12-01T04:00:00Z" },
        { id: 4, ...who("stranger", "NONE"), body: "d", created_at: "2026-12-01T05:00:00Z", updated_at: "2026-12-01T05:00:00Z" },
        { id: 5, ...who("ghost", "MEMBER"), body: "e", created_at: "2026-12-01T06:00:00Z", updated_at: "2026-12-01T06:00:00Z" },
        { id: 6, user: { login: "x" }, body: "f", created_at: "2026-12-01T07:00:00Z", updated_at: "2026-12-01T07:00:00Z" },
      ],
      permissions: { lead: { permission: "admin", role_name: "admin" }, writer: { permission: "write", role_name: "write" }, reader: { permission: "read", role_name: "read" } },
    });
    const thread = await threadRead(7, "o/r");
    expect(thread.isPullRequest).toBe(false);
    expect(thread.trusted).toBe(true);
    expect(thread.comments.map((c) => [c.id, c.trusted])).toEqual([[1, true], [2, true], [3, false], [4, false], [5, false], [6, false]]);
    expect(thread.comments[1]).toMatchObject({ at: "2026-12-01T02:00:00Z", updatedAt: "2026-12-01T03:00:00Z", bodyHash: bodyHash("b"), body: "b", author: "writer", association: "COLLABORATOR" });
    expect(thread.bodyHash).toBe(bodyHash("the body"));
    expect(thread.pull).toBeNull();
    expect(thread.reviews).toEqual([]);
    // Each login is looked up once, and an owner, a stranger and a missing association are not looked up at all.
    const looked = fetchMock.mock.calls.map((c) => String(c[0])).filter((u) => u.includes("/collaborators/")).map((u) => /collaborators\/([^/]+)\//.exec(u)?.[1]).sort();
    expect(looked).toEqual(["ghost", "lead", "reader", "writer"]);
    expect(fetchMock.mock.calls.some((c) => String(c[0]).includes("/pulls/"))).toBe(false);
  });

  it("does not trust anyone when every lookup is refused", async () => {
    github({ issue: issue({ ...who("lead", "MEMBER") }), comments: [{ id: 1, ...who("writer", "COLLABORATOR"), body: "b" }] });
    vi.stubGlobal("fetch", vi.fn(async (url: string) => (String(url).includes("/collaborators/") ? json({ message: "no" }, 403) : json(String(url).includes("/comments") ? [{ id: 1, ...who("writer", "COLLABORATOR"), body: "b" }] : String(url).includes("/events") ? [] : issue({ ...who("lead", "MEMBER") })))));
    const thread = await threadRead(7, "o/r");
    expect([thread.trusted, thread.comments[0]?.trusted]).toEqual([false, false]);
  });

  it("reads the whole list, not its first page, so the newest comment is never dropped", async () => {
    const many = Array.from({ length: 230 }, (_, i) => ({ id: i + 1, ...who("boss", "OWNER"), body: `c${i + 1}`, created_at: "2026-12-01T00:00:00Z", updated_at: "2026-12-01T00:00:00Z" }));
    github({ issue: issue(), comments: many });
    const thread = await threadRead(7, "o/r");
    expect(thread.comments).toHaveLength(230);
    expect(thread.comments.at(-1)?.body).toBe("c230");
  });

  it("returns the label events with GitHub's ids and times, and leaves out every other event", async () => {
    github({
      issue: issue(),
      events: [
        { id: 11, event: "labeled", created_at: "2026-12-01T01:00:00Z", actor: { login: "boss" }, label: { name: "design-approved" } },
        { id: 12, event: "assigned", created_at: "2026-12-01T01:30:00Z", actor: { login: "boss" } },
        { id: 13, event: "unlabeled", created_at: "2026-12-01T02:00:00Z", actor: { login: "bot[bot]" }, label: { name: "in-progress" } },
        { id: 14, event: "labeled", created_at: "2026-12-01T03:00:00Z", actor: null, label: { name: "ready" } },
      ],
    });
    const thread = await threadRead(7, "o/r");
    expect(thread.labelEvents).toEqual([
      { id: 11, event: "added", label: "design-approved", by: "boss", at: "2026-12-01T01:00:00Z" },
      { id: 13, event: "removed", label: "in-progress", by: "bot[bot]", at: "2026-12-01T02:00:00Z" },
      { id: 14, event: "added", label: "ready", by: null, at: "2026-12-01T03:00:00Z" },
    ]);
  });

  it("for a pull request adds the head, the posted reviews with their commit, and the inline comments, and never a pending review", async () => {
    github({
      issue: issue({ pull_request: {} }),
      pull: { draft: true, merged: false, base: { ref: "dev" }, head: { ref: "feat/x", sha: "a".repeat(40) } },
      reviews: [
        { id: 21, ...who("boss", "OWNER"), body: "verdict", state: "COMMENTED", submitted_at: "2026-12-03T00:00:00Z", commit_id: "a".repeat(40) },
        { id: 22, ...who("boss", "OWNER"), body: "draft", state: "PENDING", submitted_at: null, commit_id: "a".repeat(40) },
        { id: 23, ...who("boss", "OWNER"), body: "never submitted", state: "COMMENTED", submitted_at: null },
      ],
      reviewComments: [{ id: 31, ...who("writer", "COLLABORATOR"), body: "nit", path: "a.ts", original_commit_id: "b".repeat(40), created_at: "2026-12-03T01:00:00Z", updated_at: "2026-12-03T02:00:00Z" }],
      permissions: { writer: { permission: "write", role_name: "write" } },
    });
    const thread = await threadRead(7, "o/r");
    expect(thread.isPullRequest).toBe(true);
    expect(thread.pull).toEqual({ draft: true, merged: false, base: "dev", head: { ref: "feat/x", sha: "a".repeat(40) } });
    expect(thread.reviews.map((r) => r.id)).toEqual([21]);
    expect(thread.reviews[0]).toMatchObject({ trusted: true, state: "COMMENTED", sha: "a".repeat(40), at: "2026-12-03T00:00:00Z", bodyHash: bodyHash("verdict") });
    expect(thread.reviewComments[0]).toMatchObject({ id: 31, trusted: true, path: "a.ts", sha: "b".repeat(40), updatedAt: "2026-12-03T02:00:00Z" });
  });

  it("says which list it cut short, and none when nothing was", async () => {
    github({ issue: issue(), comments: Array.from({ length: 10_000 }, (_, i) => ({ id: i + 1, ...who("boss", "OWNER"), body: "x" })) });
    expect((await threadRead(7, "o/r")).truncated).toEqual(["comments"]);
    github({ issue: issue(), comments: [{ id: 1, ...who("boss", "OWNER"), body: "x" }] });
    expect((await threadRead(7, "o/r")).truncated).toEqual([]);
  });

  it("refuses a repo the owner did not list", async () => {
    github({ issue: issue() });
    await expect(threadRead(7, "someone/else")).rejects.toThrow(/only on the checkout's own repo/);
  });
});
