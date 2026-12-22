import { github, githubList } from "../github.js";
import { type MarkerSource, markerAuthors, markerLast, reviewerMarkers, unresolvedRequest } from "../guards.js";
import { repoSlug } from "../repo.js";
import { reviewLoginOf, writeAccessLogins } from "../trust.js";

const CLOSES = /\b(?:close[sd]?|fix(?:e[sd])?|resolve[sd]?)\s+#(\d+)/gi;
const MAX_DIFF_CHARS = 500_000;

interface Pull {
  number: number;
  title: string;
  state: string;
  draft: boolean;
  merged: boolean;
  changed_files: number;
  body: string | null;
  user: { login: string } | null;
  base: { ref: string };
  head: { ref: string; sha: string };
  labels: { name: string }[];
}

interface PullFile {
  filename: string;
  status: string;
  additions: number;
  deletions: number;
}

interface CheckRun {
  name: string;
  status: string;
  conclusion: string | null;
}

interface CombinedStatus {
  state: string;
  statuses: { context: string; state: string }[];
}

async function checks(slug: string, sha: string) {
  const [runs, status] = await Promise.all([
    githubList<CheckRun>(`repos/${slug}/commits/${sha}/check-runs`, 200),
    github<CombinedStatus>("GET", `repos/${slug}/commits/${sha}/status`),
  ]);
  return {
    combinedStatus: status.state,
    runs: runs.map((r) => ({ name: r.name, status: r.status, conclusion: r.conclusion })),
    statuses: status.statuses.map((s) => ({ context: s.context, state: s.state })),
  };
}

/** Everything a review starts from, in one call. */
export async function prContext(pr: number, repo?: string) {
  const slug = repoSlug(repo);
  const p = await github<Pull>("GET", `repos/${slug}/pulls/${pr}`);
  // Markers count only from PR reviews, which is where the reviewer posts; an issue comment
  // that quotes one is not a review.
  const [files, reviews, ci] = await Promise.all([
    githubList<PullFile>(`repos/${slug}/pulls/${pr}/files`, 300),
    githubList<MarkerSource>(`repos/${slug}/pulls/${pr}/reviews`),
    checks(slug, p.head.sha),
  ]);
  // A marker counts from a trusted author (a member or collaborator only with write access, looked up per author) or,
  // when the profile on the base branch names a `reviewLogin`, from exactly that login and no other.
  const reviewLogin = await reviewLoginOf(slug);
  const markers = reviewerMarkers(reviews, await writeAccessLogins(slug, markerAuthors(reviews, reviewLogin)), reviewLogin);
  return {
    repo: slug,
    number: p.number,
    title: p.title,
    state: p.state,
    draft: p.draft,
    merged: p.merged,
    author: p.user?.login,
    base: p.base.ref,
    head: { ref: p.head.ref, sha: p.head.sha },
    labels: p.labels.map((l) => l.name),
    linkedIssues: [...(p.body ?? "").matchAll(CLOSES)].map((m) => Number(m[1])),
    body: p.body,
    files: files.map((f) => ({ path: f.filename, status: f.status, additions: f.additions, deletions: f.deletions })),
    filesTruncated: p.changed_files > files.length,
    checks: ci,
    reviewLogin,
    reviewerMarkers: markers,
    lastReviewedHead: markers.at(-1)?.head ?? null,
    codexRan: markers.some((m) => m.codex === "ran"),
    // The Codex GitHub App was asked (code + security review) at this head and no later review
    // has read its answer; the findings are the bot's review comments with that original_commit_id.
    codexRequestedHead: unresolvedRequest(markers),
  };
}

/** The PR's diff, or with `since` only what changed from that commit to the current head. */
export async function prDiff(pr: number, since?: string, repo?: string): Promise<string> {
  const slug = repoSlug(repo);
  const accept = "application/vnd.github.diff";
  let diff: string;
  if (since) {
    const p = await github<Pull>("GET", `repos/${slug}/pulls/${pr}`);
    diff = await github<string>("GET", `repos/${slug}/compare/${since}...${p.head.sha}`, { accept });
  } else {
    diff = await github<string>("GET", `repos/${slug}/pulls/${pr}`, { accept });
  }
  return diff.length > MAX_DIFF_CHARS
    ? `${diff.slice(0, MAX_DIFF_CHARS)}\n\n[truncated: ${diff.length} characters; read the rest per file with git]`
    : diff || "(empty diff)";
}

/**
 * A COMMENT review only: approving or requesting changes is the human's call. The reviewer marker
 * stays the body's last line, so `pr_context` finds it: a footer written after it is moved above.
 */
export async function postReview(pr: number, body: string, repo?: string) {
  const slug = repoSlug(repo);
  const review = await github<{ html_url: string }>("POST", `repos/${slug}/pulls/${pr}/reviews`, {
    body: { event: "COMMENT", body: markerLast(body) },
  });
  return { posted: true, url: review.html_url };
}
