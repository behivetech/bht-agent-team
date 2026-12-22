import { createHash } from "node:crypto";
import { LIST_MAX, githubList, github } from "../github.js";
import { isTrusted } from "../guards.js";
import { repoSlug } from "../repo.js";
import { writeAccessLogins } from "../trust.js";

interface Person {
  login?: string | null;
}

interface Item {
  id: number;
  user?: Person | null;
  author_association?: string | null;
  body?: string | null;
  created_at?: string | null;
  updated_at?: string | null;
}

interface IssueItem extends Item {
  number: number;
  title: string;
  state: string;
  labels: { name: string }[];
  pull_request?: unknown;
}

interface ReviewItem extends Item {
  state?: string | null;
  submitted_at?: string | null;
  commit_id?: string | null;
}

interface ReviewCommentItem extends Item {
  path?: string;
  original_commit_id?: string | null;
}

interface PullItem {
  draft: boolean;
  merged: boolean;
  base: { ref: string };
  head: { ref: string; sha: string };
}

interface EventItem {
  id: number;
  event: string;
  created_at: string;
  actor?: Person | null;
  label?: { name: string } | null;
}

/** The SHA-256 of a body's UTF-8 bytes, lower-case hex: how an audit tells an edit from no edit. */
export const bodyHash = (body: string | null | undefined): string => createHash("sha256").update(body ?? "", "utf8").digest("hex");

/** A review its author has started and not submitted is private to the author and is never a verdict. */
const isPosted = (review: ReviewItem): boolean => review.state?.toUpperCase() !== "PENDING" && Boolean(review.submitted_at);

/**
 * One issue or pull request, read to its end, with every author's `trusted` already worked out here:
 * the owner is trusted with no lookup, a member or collaborator only when the collaborator permission
 * says write access or higher, and anyone else, or a lookup that failed, is not. Each item carries its
 * GitHub id, its GitHub timestamps and the hash of its body, and the label events carry GitHub's own
 * ids and times, so a caller can tell what changed between two reads without a clock of its own.
 */
export async function threadRead(number: number, repo?: string) {
  const slug = repoSlug(repo);
  const issue = await github<IssueItem>("GET", `repos/${slug}/issues/${number}`);
  const isPullRequest = Boolean(issue.pull_request);
  const [comments, events, pull, reviews, reviewComments] = await Promise.all([
    githubList<Item>(`repos/${slug}/issues/${number}/comments`),
    githubList<EventItem>(`repos/${slug}/issues/${number}/events`),
    isPullRequest ? github<PullItem>("GET", `repos/${slug}/pulls/${number}`) : Promise.resolve(null),
    isPullRequest ? githubList<ReviewItem>(`repos/${slug}/pulls/${number}/reviews`) : Promise.resolve([] as ReviewItem[]),
    isPullRequest ? githubList<ReviewCommentItem>(`repos/${slug}/pulls/${number}/comments`) : Promise.resolve([] as ReviewCommentItem[]),
  ]);
  const posted = reviews.filter(isPosted);
  const everyone = [issue, ...comments, ...posted, ...reviewComments] as Item[];
  const needLookup = [
    ...new Set(
      everyone
        .filter((item) => item.author_association === "MEMBER" || item.author_association === "COLLABORATOR")
        .map((item) => item.user?.login ?? "")
        .filter((login) => login !== ""),
    ),
  ];
  const writers = await writeAccessLogins(slug, needLookup);
  const person = (item: Item) => ({
    author: item.user?.login ?? null,
    association: item.author_association ?? null,
    trusted: isTrusted(item, writers),
  });
  const kept = (item: Item) => ({ id: item.id, ...person(item), at: item.created_at ?? null, updatedAt: item.updated_at ?? null, bodyHash: bodyHash(item.body), body: item.body ?? "" });
  // A list that reached the cap may be longer than what was read: say so, so the audit never reads a cut list as a whole one.
  const truncated = Object.entries({ comments, events, reviews, reviewComments })
    .filter(([, list]) => list.length >= LIST_MAX)
    .map(([name]) => name);
  return {
    repo: slug,
    number: issue.number,
    isPullRequest,
    title: issue.title,
    state: issue.state,
    labels: issue.labels.map((l) => l.name),
    ...person(issue as Item),
    at: issue.created_at ?? null,
    updatedAt: issue.updated_at ?? null,
    bodyHash: bodyHash(issue.body),
    body: issue.body ?? "",
    pull: pull ? { draft: pull.draft, merged: pull.merged, base: pull.base.ref, head: pull.head } : null,
    comments: comments.map(kept),
    reviews: posted.map((review) => ({ ...kept({ ...review, created_at: review.submitted_at }), state: review.state ?? null, sha: review.commit_id ?? null })),
    reviewComments: reviewComments.map((c) => ({ ...kept(c), path: c.path ?? null, sha: c.original_commit_id ?? null })),
    truncated,
    labelEvents: events
      .filter((e) => (e.event === "labeled" || e.event === "unlabeled") && e.label)
      .map((e) => ({ id: e.id, event: e.event === "labeled" ? "added" : "removed", label: e.label?.name ?? "", by: e.actor?.login ?? null, at: e.created_at })),
  };
}
