import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { describe, it } from "node:test";
import { fileURLToPath } from "node:url";
import {
  ACTIVITY_CAP,
  COMMENT_CAP,
  GITHUB_BASE,
  markDelivered,
  PM_BASE,
} from "./pm-delivered.mjs";

const SHA = "a".repeat(40);
const REPO = "behivetech/bht-agent-team";
const TOKEN = "tok-made-up-value";
const PR_URL = `https://github.com/${REPO}/pull/7`;
const LINE = `Merged into main: ${PR_URL}`;

const MERGED_AT = "2026-12-24T10:00:00Z";
/** The pull request as GraphQL answers the one query: the body and what decides on it. */
const pull = (extra = {}) => ({
  number: 7,
  merged: true,
  mergedAt: MERGED_AT,
  lastEditedAt: null,
  body: "Delivers ATEAM-9\n",
  baseRefName: "main",
  baseRepository: { nameWithOwner: REPO },
  mergeCommit: { oid: SHA },
  ...extra,
});
const gql = (extra = {}) => ({
  data: { repository: { pullRequest: pull(extra) } },
});
const item = (extra = {}) => ({
  key: "ATEAM-9",
  level: 3,
  status_category: "review",
  label_ids: ["l1", "l2", "l3"],
  comments: [],
  ...extra,
});
const COMMENT_AT = "2026-12-24T10:00:05Z";
/** This pull request's comment as pm lists it, with its time. */
const posted = (extra = {}) => ({
  body_md: `${LINE}\n\nPull request #7`,
  authored_at: COMMENT_AT,
  ...extra,
});
const commentRow = {
  action: "comment.added",
  occurred_at: COMMENT_AT,
  before: null,
  after: null,
};
/** An activity row that changed the item's status, at the given time. */
const statusRow = (at) => ({
  action: "item.updated",
  occurred_at: at,
  before: { status_id: "s-old" },
  after: { status_id: "s-new" },
});
/** An item that already has this pull request's comment, with activity that shows no status change since. */
const commented = (extra = {}) =>
  item({
    comments: [posted()],
    activity: [commentRow, statusRow("2026-12-24T09:00:00Z")],
    ...extra,
  });
const project = () => ({
  statuses: [
    { id: "s-review", name: "In review", category: "review" },
    { id: "s-release", name: "Ready to release", category: "release" },
    { id: "s-done", name: "Done", category: "done" },
  ],
  labels: [
    { id: "l1", name: "in-progress" },
    { id: "l2", name: "design-approved" },
    { id: "l3", name: "in-review" },
    { id: "l4", name: "contract-approved" },
  ],
});

/** A fake fetch and everything it saw; `routes` maps "METHOD /path" to an answer or a function of the call. */
const harness = (routes = {}) => {
  const defaults = {
    [`GET /repos/${REPO}/commits/${SHA}/pulls`]: [{ number: 7 }],
    "POST /graphql": gql(),
    [`GET /repos/${REPO}/commits/${SHA}`]: {
      commit: { message: "Merge pull request #7 from o/chore/x" },
    },
    "GET /items/ATEAM-9": { data: item() },
    "GET /projects/ATEAM": { data: project() },
    "POST /items/ATEAM-9/comments": { data: { id: "c1" } },
    "POST /items/bulk-update": { data: { items: [] } },
  };
  const table = { ...defaults, ...routes };
  const calls = [];
  const printed = [];
  const sleeps = [];
  const fetchFn = async (url, options) => {
    const target = new URL(url);
    const base = url.startsWith(GITHUB_BASE) ? GITHUB_BASE : PM_BASE;
    const path = url.slice(base.length).split("?")[0];
    const call = {
      url,
      host: target.host,
      method: options.method,
      path,
      headers: options.headers,
      redirect: options.redirect,
      body: options.body === undefined ? undefined : JSON.parse(options.body),
      timeout: options.signal instanceof AbortSignal,
    };
    calls.push(call);
    const handler = table[`${call.method} ${path}`];
    const raw = typeof handler === "function" ? handler(call) : handler;
    const reply =
      raw && typeof raw === "object" && "status" in raw && "json" in raw
        ? raw
        : { status: raw === undefined ? 404 : 200, json: raw };
    return new Response(JSON.stringify(reply.json ?? {}), {
      status: reply.status,
      headers: reply.headers,
    });
  };
  const run = (env = {}) =>
    markDelivered(
      {
        PUSHED_SHA: SHA,
        REPOSITORY: REPO,
        GH_TOKEN: "gh",
        PM_TOKEN_ATEAM: TOKEN,
        ...env,
      },
      {
        fetchFn,
        sleep: async (ms) => sleeps.push(ms),
        print: (line) => printed.push(line),
      },
    );
  // The writes to pm: every POST but GitHub's read-only GraphQL query.
  const writes = () =>
    calls.filter((call) => call.method === "POST" && call.path !== "/graphql");
  return { run, calls, printed, sleeps, writes };
};

const commentCalls = (h) =>
  h.writes().filter((call) => call.path.endsWith("/comments"));
const bulkCalls = (h) =>
  h.writes().filter((call) => call.path === "/items/bulk-update");
const pmCalls = (h) =>
  h.calls.filter((call) => call.host === new URL(PM_BASE).host);

describe("with no token", () => {
  it("fails, names the secret and the Environment, and makes no request", async () => {
    for (const PM_TOKEN_ATEAM of ["", "   ", undefined]) {
      const h = harness();
      assert.equal(await h.run({ PM_TOKEN_ATEAM }), 1);
      assert.equal(h.printed.length, 1);
      assert.match(h.printed[0], /no-token/u);
      assert.match(h.printed[0], /PM_TOKEN_ATEAM/u);
      assert.match(h.printed[0], /Environment pm-ateam/u);
      assert.equal(h.calls.length, 0);
    }
  });
});

describe("redirects", () => {
  it("are an error on every request, to pm and to GitHub", async () => {
    const h = harness();
    await h.run();
    assert.ok(h.calls.some((call) => call.host === new URL(PM_BASE).host));
    assert.ok(h.calls.some((call) => call.host === new URL(GITHUB_BASE).host));
    assert.ok(h.calls.every((call) => call.redirect === "error"));
  });
});

describe("finding the pull request", () => {
  it("a merge commit: writes the comment and moves the item, with a deadline on every request", async () => {
    const h = harness();
    assert.equal(await h.run(), 0);
    assert.equal(commentCalls(h).length, 1);
    assert.equal(bulkCalls(h).length, 1);
    assert.ok(h.calls.every((call) => call.timeout));
    assert.ok(
      pmCalls(h).every((call) => call.headers.Authorization === `Bearer ${TOKEN}`),
    );
    assert.ok(
      h.calls
        .filter((call) => call.host === new URL(GITHUB_BASE).host)
        .every((call) => call.headers.Authorization === "Bearer gh"),
    );
  });

  it("a merge commit whose pull request the list lags on: found by the message, confirmed the same way", async () => {
    const h = harness({ [`GET /repos/${REPO}/commits/${SHA}/pulls`]: [] });
    assert.equal(await h.run(), 0);
    assert.equal(commentCalls(h).length, 1);
    assert.equal(bulkCalls(h).length, 1);
  });

  it("a squash commit: found by the list, and by its (#N) when the list is empty", async () => {
    const squash = {
      [`GET /repos/${REPO}/commits/${SHA}`]: {
        commit: { message: "feat: x (#7)" },
      },
    };
    const listed = harness(squash);
    assert.equal(await listed.run(), 0);
    assert.equal(commentCalls(listed).length, 1);
    const fallback = harness({
      ...squash,
      [`GET /repos/${REPO}/commits/${SHA}/pulls`]: [],
    });
    assert.equal(await fallback.run(), 0);
    assert.equal(commentCalls(fallback).length, 1);
    assert.equal(bulkCalls(fallback).length, 1);
  });

  it("a direct push with no pull request writes nothing and ends clean", async () => {
    const h = harness({
      [`GET /repos/${REPO}/commits/${SHA}/pulls`]: [],
      [`GET /repos/${REPO}/commits/${SHA}`]: {
        commit: { message: "fix: direct" },
      },
    });
    assert.equal(await h.run(), 0);
    assert.match(h.printed.join("\n"), /direct-push/u);
    assert.equal(h.writes().length, 0);
    assert.equal(pmCalls(h).length, 0);
  });

  for (const [name, extra] of Object.entries({
    "not merged": { merged: false },
    "merged into another branch": { baseRefName: "dev" },
    "merged by another commit": { mergeCommit: { oid: "b".repeat(40) } },
    "from another repository's base": {
      baseRepository: { nameWithOwner: "other/repo" },
    },
  })) {
    it(`writes nothing for a pull request ${name}`, async () => {
      const h = harness({ "POST /graphql": gql(extra) });
      assert.equal(await h.run(), 1);
      assert.equal(h.writes().length, 0);
      assert.match(h.printed.join("\n"), /pull-request-not-confirmed/u);
    });
  }

  it("asks again while the list is empty, then uses the later answer", async () => {
    let asked = 0;
    const h = harness({
      [`GET /repos/${REPO}/commits/${SHA}/pulls`]: () =>
        asked++ < 2 ? [] : [{ number: 7 }],
    });
    assert.equal(await h.run(), 0);
    assert.equal(asked, 3);
    assert.deepEqual(h.sleeps, [2000, 5000]);
    assert.equal(commentCalls(h).length, 1);
  });

  it("fails when the number in the message cannot be confirmed", async () => {
    const h = harness({
      [`GET /repos/${REPO}/commits/${SHA}/pulls`]: [],
      "POST /graphql": gql({ merged: false }),
    });
    assert.equal(await h.run(), 1);
    assert.equal(h.writes().length, 0);
  });

  it("writes nothing for a repository that is not listed", async () => {
    const h = harness();
    assert.equal(await h.run({ REPOSITORY: "other/repo" }), 0);
    assert.equal(h.calls.length, 0);
  });

  it("stops on a pushed commit id that is not a full hash", async () => {
    const h = harness();
    assert.equal(await h.run({ PUSHED_SHA: "main" }), 1);
    assert.equal(h.calls.length, 0);
  });
});

describe("the key", () => {
  for (const [name, body, reason] of [
    ["none", "no line here", /no-delivers-line/u],
    ["several", "Delivers ATEAM-9\nDelivers ATEAM-8", /several-keys/u],
    ["another project's", "Delivers HOME-3", /project-not-listed/u],
  ]) {
    it(`${name}: nothing is written and the exit is clean`, async () => {
      const h = harness({ "POST /graphql": gql({ body }) });
      assert.equal(await h.run(), 0);
      assert.match(h.printed.join("\n"), reason);
      assert.equal(pmCalls(h).length, 0);
    });
  }

  it("writes nothing for a pull request with no body", async () => {
    const h = harness({ "POST /graphql": gql({ body: null }) });
    assert.equal(await h.run(), 0);
    assert.equal(h.writes().length, 0);
  });
});

describe("writing to pm", () => {
  it("comments with the link first, then moves to Ready to release with only in-progress and in-review removed", async () => {
    const h = harness();
    await h.run();
    const [comment] = commentCalls(h);
    assert.equal(comment.body.body_md, `${LINE}\n\nPull request #7`);
    assert.deepEqual(bulkCalls(h)[0].body, {
      keys: ["ATEAM-9"],
      patch: { status_id: "s-release" },
      remove_labels: ["in-progress", "in-review"],
    });
    const order = h.writes().map((call) => call.path);
    assert.ok(order.indexOf(comment.path) < order.indexOf("/items/bulk-update"));
  });

  it("uses the pm host and the ATEAM project only", async () => {
    const h = harness();
    await h.run();
    assert.ok(pmCalls(h).length >= 4);
    assert.ok(pmCalls(h).every((call) => call.url.startsWith(PM_BASE)));
    assert.ok(pmCalls(h).some((call) => call.path === "/projects/ATEAM"));
  });

  it("never names a gate label, and removes only labels the item carries", async () => {
    const h = harness({
      "GET /items/ATEAM-9": { data: item({ label_ids: ["l1", "l2", "l4"] }) },
    });
    await h.run();
    const text = JSON.stringify(h.writes().map((call) => call.body));
    assert.doesNotMatch(text, /approved|add_labels/u);
    assert.deepEqual(bulkCalls(h)[0].body.remove_labels, ["in-progress"]);
  });

  it("sends no label list when the item carries none of the two", async () => {
    const h = harness({
      "GET /items/ATEAM-9": { data: item({ label_ids: ["l2"] }) },
    });
    await h.run();
    assert.deepEqual(bulkCalls(h)[0].body, {
      keys: ["ATEAM-9"],
      patch: { status_id: "s-release" },
    });
  });

  for (const category of ["release", "done"]) {
    it(`leaves an item in the ${category} category alone, status and labels, and writes its comment once`, async () => {
      const h = harness({
        "GET /items/ATEAM-9": { data: item({ status_category: category }) },
      });
      assert.equal(await h.run(), 0);
      assert.equal(bulkCalls(h).length, 0);
      assert.equal(commentCalls(h).length, 1);
    });
  }

  it("writes no second comment when the first line is there, and still moves the item", async () => {
    const h = harness({
      "GET /items/ATEAM-9": {
        data: commented({
          comments: [posted({ body_md: `${LINE}\n\nPull request #7: x` })],
        }),
      },
    });
    await h.run();
    assert.equal(commentCalls(h).length, 0);
    assert.equal(bulkCalls(h).length, 1);
  });

  it("a second run after a failed move writes the move and no second comment", async () => {
    const first = harness({
      "POST /items/bulk-update": { status: 500, json: {} },
    });
    assert.equal(await first.run(), 1);
    assert.equal(commentCalls(first).length, 1);
    const second = harness({
      "GET /items/ATEAM-9": {
        data: commented({
          comments: [
            posted({ body_md: commentCalls(first)[0].body.body_md }),
          ],
        }),
      },
    });
    assert.equal(await second.run(), 0);
    assert.equal(commentCalls(second).length, 0);
    assert.equal(bulkCalls(second).length, 1);
  });

  describe("an item that already has this pull request's comment", () => {
    const left = (data) => harness({ "GET /items/ATEAM-9": { data } });

    it("is left alone, with a fixed reason, when its status changed after the comment (reopened on purpose)", async () => {
      for (const at of ["2026-12-24T10:30:00Z", COMMENT_AT]) {
        const h = left(
          commented({
            activity: [statusRow(at), commentRow],
            status_category: "active",
          }),
        );
        assert.equal(await h.run(), 0, at);
        assert.equal(h.writes().length, 0, at);
        assert.match(h.printed.join("\n"), /pm-reopened-since-comment/u, at);
      }
    });

    it("is left alone when the change row has an unreadable time or the camel-case key", async () => {
      for (const row of [
        { ...statusRow("x"), occurred_at: "not a time" },
        { ...statusRow(COMMENT_AT), before: {}, after: { statusId: "s" } },
      ]) {
        const h = left(commented({ activity: [row, commentRow] }));
        assert.equal(await h.run(), 0);
        assert.equal(h.writes().length, 0);
        assert.match(h.printed.join("\n"), /pm-reopened-since-comment/u);
      }
    });

    it("moves when only labels or other fields changed since the comment", async () => {
      const h = left(
        commented({
          activity: [
            {
              action: "labels.set",
              occurred_at: "2026-12-24T11:00:00Z",
              after: { added: ["l1"] },
              before: { removed: [] },
            },
            {
              action: "item.updated",
              occurred_at: "2026-12-24T11:00:00Z",
              before: { title: "a" },
              after: { title: "b" },
            },
            commentRow,
          ],
        }),
      );
      assert.equal(await h.run(), 0);
      assert.equal(bulkCalls(h).length, 1);
    });

    it("is left alone, with a fixed reason, when its activity cannot settle it", async () => {
      const full = Array.from({ length: ACTIVITY_CAP }, () => ({
        action: "comment.added",
        occurred_at: "2026-12-24T12:00:00Z",
      }));
      for (const [name, data] of Object.entries({
        "a list cut short": commented({ activity: full }),
        "no activity list": commented({ activity: undefined }),
        "a comment with no time": commented({
          comments: [posted({ authored_at: undefined })],
        }),
        "a comment with an unreadable time": commented({
          comments: [posted({ authored_at: "soon" })],
        }),
      })) {
        const h = left(data);
        assert.equal(await h.run(), 0, name);
        assert.equal(h.writes().length, 0, name);
        assert.match(h.printed.join("\n"), /pm-activity-unclear/u, name);
      }
    });

    it("moves when a full activity list still reaches back before the comment", async () => {
      const full = Array.from({ length: ACTIVITY_CAP }, (_, index) => ({
        action: "comment.added",
        occurred_at: index === ACTIVITY_CAP - 1 ? "2026-12-24T09:00:00Z" : "2026-12-24T12:00:00Z",
      }));
      const h = left(commented({ activity: full }));
      assert.equal(await h.run(), 0);
      assert.equal(bulkCalls(h).length, 1);
    });

    it("reads the earliest of two copies of the comment", async () => {
      const h = left(
        commented({
          comments: [posted({ authored_at: "2026-12-24T11:00:00Z" }), posted()],
          activity: [statusRow("2026-12-24T10:30:00Z"), commentRow],
        }),
      );
      assert.equal(await h.run(), 0);
      assert.equal(h.writes().length, 0);
    });
  });

  it("a second run on a Done item with its comment changes nothing", async () => {
    const h = harness({
      "GET /items/ATEAM-9": {
        data: item({
          status_category: "done",
          comments: [{ body_md: LINE }],
        }),
      },
    });
    assert.equal(await h.run(), 0);
    assert.equal(h.writes().length, 0);
  });

  describe("a list of exactly 200 comments", () => {
    const filler = Array.from({ length: COMMENT_CAP - 1 }, () => ({
      body_md: "x",
    }));
    const withLine = [...filler, posted({ body_md: LINE })];

    it("with the line and a Done item does nothing and exits 0", async () => {
      const h = harness({
        "GET /items/ATEAM-9": {
          data: item({ status_category: "done", comments: withLine }),
        },
      });
      assert.equal(await h.run(), 0);
      assert.equal(h.writes().length, 0);
    });

    it("with the line and an item not yet moved moves it without a second comment", async () => {
      const h = harness({
        "GET /items/ATEAM-9": { data: commented({ comments: withLine }) },
      });
      assert.equal(await h.run(), 0);
      assert.equal(commentCalls(h).length, 0);
      assert.equal(bulkCalls(h).length, 1);
    });

    it("without the line stops before any write", async () => {
      const h = harness({
        "GET /items/ATEAM-9": {
          data: item({ comments: [...filler, { body_md: "y" }] }),
        },
      });
      assert.equal(await h.run(), 1);
      assert.equal(h.writes().length, 0);
      assert.match(h.printed.join("\n"), /pm-comments-cut-short/u);
    });
  });

  it("gives a Feature or an Epic the comment only", async () => {
    for (const level of [1, 2]) {
      const h = harness({ "GET /items/ATEAM-9": { data: item({ level }) } });
      assert.equal(await h.run(), 0);
      assert.equal(commentCalls(h).length, 1);
      assert.equal(bulkCalls(h).length, 0);
    }
  });

  it("moves a Task too", async () => {
    const h = harness({ "GET /items/ATEAM-9": { data: item({ level: 4 }) } });
    await h.run();
    assert.equal(bulkCalls(h).length, 1);
  });

  for (const [name, statuses] of Object.entries({
    "the name in another category": [
      { id: "s1", name: "Ready to release", category: "review" },
    ],
    "another name in the release category": [
      { id: "s1", name: "Waiting to ship", category: "release" },
    ],
    "only Done": [{ id: "s1", name: "Done", category: "done" }],
  })) {
    it(`stops with nothing written on a project with ${name}`, async () => {
      const h = harness({
        "GET /projects/ATEAM": { data: { ...project(), statuses } },
      });
      assert.equal(await h.run(), 1);
      assert.equal(h.writes().length, 0);
      assert.match(h.printed.join("\n"), /pm-no-release-status/u);
    });
  }

  it("stops when pm answers with another item than the key", async () => {
    const h = harness({
      "GET /items/ATEAM-9": { data: item({ key: "ATEAM-1" }) },
    });
    assert.equal(await h.run(), 1);
    assert.equal(h.writes().length, 0);
  });

  it("waits for Retry-After once on a 429 and goes on", async () => {
    let tries = 0;
    const h = harness({
      "POST /items/ATEAM-9/comments": () =>
        tries++ === 0
          ? { status: 429, json: {}, headers: { "Retry-After": "3" } }
          : { status: 201, json: { data: {} } },
    });
    assert.equal(await h.run(), 0);
    assert.deepEqual(h.sleeps, [3000]);
    assert.equal(commentCalls(h).length, 2);
  });

  it("fails on a second 429", async () => {
    const h = harness({
      "POST /items/ATEAM-9/comments": { status: 429, json: {} },
    });
    assert.equal(await h.run(), 1);
    assert.match(h.printed.join("\n"), /pm-comment \(HTTP 429\)/u);
  });

  it("fails with the status on a 401, and the log holds no token", async () => {
    const h = harness({
      "GET /items/ATEAM-9": {
        status: 401,
        json: { error: { message: TOKEN } },
      },
    });
    assert.equal(await h.run(), 1);
    assert.match(h.printed.join("\n"), /pm-item \(HTTP 401\)/u);
    assert.doesNotMatch(h.printed.join("\n"), new RegExp(TOKEN, "u"));
  });

  it("fails when the network throws, with a fixed reason", async () => {
    const printed = [];
    const code = await markDelivered(
      {
        PUSHED_SHA: SHA,
        REPOSITORY: REPO,
        GH_TOKEN: "gh",
        PM_TOKEN_ATEAM: TOKEN,
      },
      {
        fetchFn: async () => {
          throw new Error(`boom ${TOKEN}`);
        },
        sleep: async () => {},
        print: (line) => printed.push(line),
      },
    );
    assert.equal(code, 1);
    assert.deepEqual(printed, ["pm-delivered: stopped: request-failed"]);
  });
});

describe("a body edited after the merge", () => {
  it("makes no pm call and says why, whatever the new body names", async () => {
    const h = harness({
      "POST /graphql": gql({ lastEditedAt: "2026-12-24T10:00:01Z" }),
    });
    assert.equal(await h.run(), 0);
    assert.equal(pmCalls(h).length, 0);
    assert.match(
      h.printed.join("\n"),
      /edited-after-merge \(pull request 7\)/u,
    );
  });

  it("acts as before on an edit made before the merge, or none", async () => {
    for (const lastEditedAt of ["2026-12-24T09:59:59Z", null]) {
      const h = harness({ "POST /graphql": gql({ lastEditedAt }) });
      assert.equal(await h.run(), 0, String(lastEditedAt));
      assert.equal(commentCalls(h).length, 1, String(lastEditedAt));
    }
  });

  it("counts an edit in the same second as the merge as edited (fails closed)", async () => {
    const h = harness({ "POST /graphql": gql({ lastEditedAt: MERGED_AT }) });
    assert.equal(await h.run(), 0);
    assert.equal(pmCalls(h).length, 0);
    assert.match(h.printed.join("\n"), /edited-after-merge/u);
  });

  it("fails closed, with no pm call, on a time it cannot read", async () => {
    const bad = [
      { lastEditedAt: "not a time" },
      { lastEditedAt: 12 },
      { mergedAt: null },
      { mergedAt: "soon" },
    ];
    for (const extra of bad) {
      const h = harness({ "POST /graphql": gql(extra) });
      assert.equal(await h.run(), 1, JSON.stringify(extra));
      assert.equal(pmCalls(h).length, 0);
      assert.match(h.printed.join("\n"), /github-time-unreadable/u);
    }
    const missing = pull();
    delete missing.lastEditedAt;
    const h = harness({
      "POST /graphql": { data: { repository: { pullRequest: missing } } },
    });
    assert.equal(await h.run(), 1);
    assert.equal(pmCalls(h).length, 0);
  });

  it("fails closed on an answer with errors or without the pull request", async () => {
    for (const json of [
      { ...gql(), errors: [{ message: "partial" }] },
      { data: { repository: { pullRequest: null } } },
      { data: null },
    ]) {
      const h = harness({ "POST /graphql": json });
      assert.equal(await h.run(), 1);
      assert.equal(pmCalls(h).length, 0);
    }
  });
});

describe("the one GraphQL query", () => {
  it("is a fixed string with owner, name and number as variables, through GH_TOKEN", async () => {
    const h = harness();
    await h.run();
    const [call] = h.calls.filter((entry) => entry.path === "/graphql");
    assert.equal(call.method, "POST");
    assert.equal(call.headers.Authorization, "Bearer gh");
    assert.ok(call.timeout);
    assert.deepEqual(call.body.variables, {
      owner: "behivetech",
      name: "bht-agent-team",
      number: 7,
    });
    assert.ok(!/behivetech|bht-agent-team|\b7\b/u.test(call.body.query));
    assert.doesNotMatch(call.body.query, /\btitle\b/u);
  });
});

describe("hostile text", () => {
  const BODY =
    "x`; $(touch /tmp/pwn) \"q\" 's'\nline two [click](javascript:alert(1)) ::stop-commands::abc <img src=x>\n\n```\n$(rm -rf /)\n```\n\nDelivers ATEAM-9\n";

  it("never reaches the log, a URL, a header or the comment: the comment is only what the script built", async () => {
    const h = harness({ "POST /graphql": gql({ body: BODY }) });
    assert.equal(await h.run(), 0);
    const seen = [
      h.printed.join("\n"),
      ...h.calls.map((call) => call.url),
      ...h.calls.map((call) => JSON.stringify(call.headers)),
      ...h.writes().map((call) => JSON.stringify(call.body)),
    ].join("\n");
    for (const piece of [
      "stop-commands",
      "javascript",
      "$(",
      "touch",
      "<img",
      "line two",
    ]) {
      assert.ok(!seen.includes(piece), piece);
    }
    assert.ok(h.printed.every((line) => !line.startsWith("::")));
    assert.equal(
      commentCalls(h)[0].body.body_md,
      `${LINE}\n\nPull request #7`,
    );
  });

  it("is never given to a shell: the scripts spawn no process", () => {
    const here = dirname(fileURLToPath(import.meta.url));
    for (const file of [
      "pm-delivered.mjs",
      "pm-delivered-text.mjs",
      "../pm-mark-delivered.mjs",
    ]) {
      const text = readFileSync(join(here, file), "utf8");
      assert.doesNotMatch(text, /child_process|execSync|execFile|spawn/u, file);
    }
  });
});
