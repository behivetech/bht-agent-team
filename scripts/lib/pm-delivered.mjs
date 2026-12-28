import {
  commentBody,
  deliveredKey,
  firstLine,
  mergedNumber,
  repeatLine,
} from "./pm-delivered-text.mjs";

/**
 * When a pull request merges into `main`, the pm item it delivers gets a comment that links the
 * pull request and moves to Ready to release: merged is not released. Pure decisions and the calls
 * they need, with `fetch`, the clock and the output injected; `scripts/pm-mark-delivered.mjs` is the
 * one entry point. The behavior is written once in docs/pm-delivered.md.
 *
 * What the log may hold: fixed reason codes, a pull request number, a key that passed the key
 * pattern and an HTTP status. Never a title, a body, an answer body or a token (the runner reads
 * `::...::` lines on stdout as commands).
 *
 * The pull request's body is text anyone with write access can change after the merge, so it
 * decides only while it was not edited after `mergedAt` (one GraphQL answer holds both), and the
 * comment written to pm holds only what this script builds: the pull request's URL and number.
 */

/** The one repository, base branch and pm project this workflow serves; a run for any other writes nothing. */
export const ALLOWED_REPOSITORIES = ["behivetech/bht-agent-team"];
export const ALLOWED_PROJECTS = ["ATEAM"];
export const BASE_BRANCH = "main";
export const PM_BASE = "https://pm.owlvana.com/api/v1";
export const GITHUB_BASE = "https://api.github.com";
/** The name of the environment variable that holds the pm token (the Environment secret of the same name). */
export const PM_TOKEN_NAME = "PM_TOKEN_ATEAM";
/** Labels the move may take off: exactly these two, and no gate label is ever named. */
export const REMOVABLE_LABELS = ["in-progress", "in-review"];
/** pm lists at most this many comments on an item; a list this long may be cut short. */
export const COMMENT_CAP = 200;
/** pm lists at most this many activity rows (the newest) on an item; a list this long may be cut short. */
export const ACTIVITY_CAP = 50;
const TIMEOUT_MS = 15_000;
const LIST_WAITS_MS = [2000, 5000, 10_000];
const CANDIDATE_LIMIT = 5;
const DEFAULT_RETRY_MS = 5000;
const MAX_RETRY_MS = 60_000;
const STORY = 3;
const TASK = 4;
const SHA = /^[0-9a-f]{40}$/u;

/** A run that stops with a fixed reason; the status is the HTTP status when there was one. */
export class Stop extends Error {
  constructor(reason, status) {
    super(reason);
    this.reason = reason;
    this.status = status;
  }
}

/** One request with its own deadline; a 429 from pm waits for Retry-After and asks once more. */
const send = async (
  ctx,
  { url, method = "GET", headers, payload, limited },
) => {
  const once = () =>
    ctx.fetchFn(url, {
      method,
      headers:
        payload === undefined
          ? headers
          : { ...headers, "Content-Type": "application/json" },
      body: payload === undefined ? undefined : JSON.stringify(payload),
      // A redirect is an error: it would carry the token header to a host nobody named.
      redirect: "error",
      signal: AbortSignal.timeout(TIMEOUT_MS),
    });
  let response = await once();
  if (limited && response.status === 429) {
    const seconds = Number(response.headers?.get?.("retry-after"));
    const wait =
      Number.isFinite(seconds) && seconds > 0
        ? Math.min(seconds * 1000, MAX_RETRY_MS)
        : DEFAULT_RETRY_MS;
    await ctx.sleep(wait);
    response = await once();
  }
  return response;
};

/** The JSON of an answer, or a Stop that names the call and the status; the body is never kept. */
const answer = async (response, reason) => {
  if (!response.ok) {
    throw new Stop(reason, response.status);
  }
  try {
    return await response.json();
  } catch {
    throw new Stop(`${reason}-unreadable`, response.status);
  }
};

const github = async (ctx, path, reason) =>
  answer(
    await send(ctx, {
      url: `${GITHUB_BASE}${path}`,
      headers: ctx.githubHeaders,
    }),
    reason,
  );

const pm = async (ctx, request, reason) =>
  answer(
    await send(ctx, {
      ...request,
      url: `${PM_BASE}${request.path}`,
      headers: ctx.pmHeaders,
      limited: true,
    }),
    reason,
  );

/** The one query: the body and everything that decides on it, in one answer (one snapshot). */
const PULL_QUERY = `query($owner: String!, $name: String!, $number: Int!) {
  repository(owner: $owner, name: $name) {
    pullRequest(number: $number) {
      number
      merged
      mergedAt
      lastEditedAt
      body
      baseRefName
      baseRepository { nameWithOwner }
      mergeCommit { oid }
    }
  }
}`;

/** A time GitHub gave as text, in milliseconds, or a Stop: an unreadable time is never taken as "not edited". */
const timeOf = (value) => {
  const time = typeof value === "string" ? Date.parse(value) : Number.NaN;
  if (Number.isNaN(time)) {
    throw new Stop("github-time-unreadable");
  }
  return time;
};

/** The pull request's snapshot from GraphQL; an answer with errors, or without the fields, is a Stop. */
const snapshot = async (ctx, number) => {
  const [owner, name] = ctx.repository.split("/");
  const answered = await answer(
    await send(ctx, {
      url: `${GITHUB_BASE}/graphql`,
      method: "POST",
      headers: ctx.githubHeaders,
      payload: { query: PULL_QUERY, variables: { owner, name, number } },
    }),
    "github-pull-request",
  );
  const pull = answered?.data?.repository?.pullRequest;
  if (answered?.errors !== undefined || !pull || typeof pull !== "object") {
    throw new Stop("github-pull-request-unreadable");
  }
  return pull;
};

/**
 * The pull request when it is merged into the base branch of this repository by exactly the pushed
 * commit (for a merge commit and a squash alike, GitHub's `mergeCommit` is the commit that landed),
 * with `edited`: its body was last edited at or after the merge, so its text is not what was reviewed
 * and merged and must not decide anything (an unreadable edit time is a Stop).
 */
const confirmed = async (ctx, number) => {
  const pull = await snapshot(ctx, number);
  const same = (left, right) =>
    typeof left === "string" && left.toLowerCase() === right.toLowerCase();
  const ok =
    pull.merged === true &&
    pull.number === number &&
    pull.baseRefName === BASE_BRANCH &&
    same(pull.baseRepository?.nameWithOwner, ctx.repository) &&
    pull.mergeCommit?.oid === ctx.sha;
  let result = null;
  if (ok) {
    const mergedAt = timeOf(pull.mergedAt);
    if (!("lastEditedAt" in pull)) {
      throw new Stop("github-time-unreadable");
    }
    // At or after the merge counts as edited: a tie is never read as "not edited".
    const edited =
      pull.lastEditedAt !== null && timeOf(pull.lastEditedAt) >= mergedAt;
    result = { number, body: String(pull.body ?? ""), edited };
  }
  return result;
};

/** The numbers GitHub lists for the commit; an empty list is asked again a few times (it lags a merge). */
const candidates = async (ctx) => {
  let numbers = [];
  for (let attempt = 0; attempt <= LIST_WAITS_MS.length; attempt += 1) {
    const list = await github(
      ctx,
      `/repos/${ctx.repository}/commits/${ctx.sha}/pulls?per_page=100`,
      "github-commit-pulls",
    );
    numbers = [
      ...new Set(
        (Array.isArray(list) ? list : [])
          .map((item) => item?.number)
          .filter((number) => Number.isSafeInteger(number) && number > 0),
      ),
    ].slice(0, CANDIDATE_LIMIT);
    if (numbers.length > 0 || attempt === LIST_WAITS_MS.length) {
      break;
    }
    await ctx.sleep(LIST_WAITS_MS[attempt]);
  }
  return numbers;
};

/**
 * The merged pull request of the pushed commit, read fresh from GitHub, or `{ skip }` for a direct
 * push (no pull request listed, and no `Merge pull request #N` or `(#N)` in the message). A commit
 * that names a pull request which cannot be confirmed is a failure, never a skip.
 */
const findPullRequest = async (ctx) => {
  const tried = [];
  let found = null;
  for (const number of await candidates(ctx)) {
    tried.push(number);
    found = found ?? (await confirmed(ctx, number));
  }
  let result = found ? { pull: found } : null;
  if (!result) {
    const commit = await github(
      ctx,
      `/repos/${ctx.repository}/commits/${ctx.sha}`,
      "github-commit",
    );
    const number = mergedNumber(commit?.commit?.message);
    if (number === null) {
      result = { skip: "direct-push" };
    } else {
      const pull = tried.includes(number) ? null : await confirmed(ctx, number);
      if (!pull) {
        throw new Stop("pull-request-not-confirmed");
      }
      result = { pull };
    }
  }
  return result;
};

/** The labels this item carries among the two the move may take off, by the project's own spelling. */
const removableLabels = (item, project) => {
  const carried = new Set(Array.isArray(item.label_ids) ? item.label_ids : []);
  return (Array.isArray(project.labels) ? project.labels : [])
    .filter(
      (label) =>
        carried.has(label.id) &&
        REMOVABLE_LABELS.includes(String(label.name).toLowerCase()),
    )
    .map((label) => label.name);
};

/** The id of the status named Ready to release in the release category; no other status stands in for it. */
const releaseStatusId = (project) =>
  (Array.isArray(project.statuses) ? project.statuses : []).find(
    (status) =>
      status.name === "Ready to release" && status.category === "release",
  )?.id;

/** Whether the item moves: a Story or a Task that is in neither the release nor the done category. */
const needsMove = (item) =>
  (item.level === STORY || item.level === TASK) &&
  item.status_category !== "release" &&
  item.status_category !== "done";

/** Whether an activity row changed the item's status (`status_id` on the wire, in `after` or `before`). */
const changedStatus = (entry) =>
  entry?.action === "item.updated" &&
  [entry.after, entry.before].some(
    (side) =>
      side !== null &&
      typeof side === "object" &&
      ("status_id" in side || "statusId" in side),
  );

/**
 * Whether an item that already has this pull request's comment may still be moved: only when its
 * activity shows no status change at or after that comment (a first run whose move failed). A
 * status change after the comment means the owner moved it on purpose (`reopened`); an activity
 * list that cannot show the whole time since the comment, or a time it cannot read, settles
 * nothing (`unclear`). Both leave the item alone.
 * @returns {"clear" | "reopened" | "unclear"}
 */
const settledSince = (item, matching) => {
  const times = matching.map((comment) => Date.parse(comment.authored_at));
  const activity = item.activity;
  let verdict = "clear";
  if (
    times.length === 0 ||
    times.some(Number.isNaN) ||
    !Array.isArray(activity)
  ) {
    verdict = "unclear";
  } else {
    const since = Math.min(...times);
    const at = (entry) => Date.parse(entry?.occurred_at);
    if (
      activity
        .filter(changedStatus)
        .some((entry) => Number.isNaN(at(entry)) || at(entry) >= since)
    ) {
      verdict = "reopened";
    } else if (
      activity.length >= ACTIVITY_CAP &&
      !activity.some((entry) => at(entry) < since)
    ) {
      verdict = "unclear";
    }
  }
  return verdict;
};

/** The comment, once, then the move; each one decided from what pm holds now. */
const writeToPm = async (ctx, key, pull) => {
  const { data: item } = await pm(ctx, { path: `/items/${key}` }, "pm-item");
  const { data: project } = await pm(
    ctx,
    { path: `/projects/${key.slice(0, key.lastIndexOf("-"))}` },
    "pm-project",
  );
  const comments = Array.isArray(item?.comments) ? item.comments : [];
  if (item?.key !== key) {
    throw new Stop("pm-item-mismatch");
  }
  const line = repeatLine(BASE_BRANCH, pull.url);
  const matching = comments.filter(
    (comment) => firstLine(comment.body_md) === line,
  );
  const present = matching.length > 0;
  if (!present && comments.length >= COMMENT_CAP) {
    throw new Stop("pm-comments-cut-short");
  }
  const wanted = needsMove(item);
  const statusId = wanted ? releaseStatusId(project) : undefined;
  if (wanted && statusId === undefined) {
    throw new Stop("pm-no-release-status");
  }
  // This pull request's comment is already there: a first run wrote it. The item moves only if its
  // activity shows no status change since; a change since means it was reopened on purpose.
  const settled = wanted && present ? settledSince(item, matching) : "clear";
  const move = wanted && settled === "clear";
  if (!present) {
    await pm(
      ctx,
      {
        path: `/items/${key}/comments`,
        method: "POST",
        payload: { body_md: commentBody(BASE_BRANCH, pull) },
      },
      "pm-comment",
    );
  }
  if (move) {
    const remove = removableLabels(item, project);
    await pm(
      ctx,
      {
        path: "/items/bulk-update",
        method: "POST",
        payload: {
          keys: [key],
          patch: { status_id: statusId },
          ...(remove.length > 0 ? { remove_labels: remove } : {}),
        },
      },
      "pm-move",
    );
  }
  const left = {
    reopened: "left-alone pm-reopened-since-comment",
    unclear: "left-alone pm-activity-unclear",
  };
  return {
    comment: present ? "present" : "written",
    status: move ? "moved" : (left[settled] ?? "unchanged"),
  };
};

const contextOf = (env, io) => {
  const sha = String(env.PUSHED_SHA ?? "");
  const repository = String(env.REPOSITORY ?? "");
  if (!SHA.test(sha)) {
    throw new Stop("bad-sha");
  }
  return {
    ...io,
    sha,
    repository,
    githubHeaders: {
      Authorization: `Bearer ${env.GH_TOKEN ?? ""}`,
      Accept: "application/vnd.github+json",
      "X-GitHub-Api-Version": "2022-11-28",
    },
    pmHeaders: {
      Authorization: `Bearer ${env[PM_TOKEN_NAME]}`,
      Accept: "application/json",
    },
  };
};

/** The steps after the token check; returns the exit code and prints one fixed line. */
const deliver = async (env, io) => {
  const ctx = contextOf(env, io);
  const found = ALLOWED_REPOSITORIES.includes(ctx.repository)
    ? await findPullRequest(ctx)
    : { skip: "repository-not-listed" };
  if (found.skip) {
    io.print(`pm-delivered: nothing done: ${found.skip}`);
  } else if (found.pull.edited) {
    io.print(
      `pm-delivered: nothing done: edited-after-merge (pull request ${found.pull.number})`,
    );
  } else {
    const { number, body } = found.pull;
    const picked = deliveredKey(body, ALLOWED_PROJECTS);
    if (picked.reason) {
      io.print(
        `pm-delivered: nothing done: ${picked.reason} (pull request ${number})`,
      );
    } else {
      const url = `https://github.com/${ctx.repository}/pull/${number}`;
      const done = await writeToPm(ctx, picked.key, { url, number });
      io.print(
        `pm-delivered: pull request ${number}, item ${picked.key}: comment ${done.comment}, status ${done.status}`,
      );
    }
  }
  return 0;
};

/**
 * Marks the item of the pull request merged by the pushed commit, or says why nothing was done.
 * @param {Record<string, string | undefined>} env PUSHED_SHA, REPOSITORY, GH_TOKEN, PM_TOKEN_ATEAM.
 * @param {{ fetchFn: typeof fetch, sleep: (ms: number) => Promise<void>, print: (line: string) => void }} io
 * @returns {Promise<number>} The exit code: 0 for done or deliberately nothing, 1 for a failure (a missing token too).
 */
export const markDelivered = async (env, io) => {
  let code = 0;
  if (String(env[PM_TOKEN_NAME] ?? "").trim() === "") {
    // The workflow runs only while the owner has turned it on, so a missing secret is a setup
    // failure the owner must see, never a green run.
    code = 1;
    io.print(
      `pm-delivered: stopped: no-token (the secret ${PM_TOKEN_NAME} is missing from the Environment pm-ateam)`,
    );
  } else {
    try {
      code = await deliver(env, io);
    } catch (error) {
      code = 1;
      const reason = error instanceof Stop ? error.reason : "request-failed";
      const status =
        error instanceof Stop && error.status ? ` (HTTP ${error.status})` : "";
      io.print(`pm-delivered: stopped: ${reason}${status}`);
    }
  }
  return code;
};
