import { github, githubList } from "../github.js";
import { checkGetPath, checkLabels } from "../guards.js";
import { repoSlug } from "../repo.js";

interface Issue {
  number: number;
  title: string;
  state: string;
  body: string | null;
  updated_at: string;
  pull_request?: unknown;
  labels: { name: string }[];
}

interface Comment {
  user: { login: string } | null;
  created_at: string;
  body: string;
  html_url: string;
}

/** An issue (or PR conversation) with its labels, body and every comment. */
export async function issueRead(issue: number, repo?: string) {
  const slug = repoSlug(repo);
  const [i, comments] = await Promise.all([
    github<Issue>("GET", `repos/${slug}/issues/${issue}`),
    githubList<Comment>(`repos/${slug}/issues/${issue}/comments`),
  ]);
  return {
    number: i.number,
    title: i.title,
    state: i.state,
    isPullRequest: Boolean(i.pull_request),
    labels: i.labels.map((l) => l.name),
    body: i.body,
    comments: comments.map((c) => ({ author: c.user?.login, at: c.created_at, body: c.body })),
  };
}

/** Issues (not PRs) carrying every given label, in the given state. */
export async function issueList(labels: string[] = [], state = "open", repo?: string) {
  const slug = repoSlug(repo);
  const labelQuery = labels.length > 0 ? `&labels=${encodeURIComponent(labels.join(","))}` : "";
  const items = await githubList<Issue>(`repos/${slug}/issues?state=${state}${labelQuery}`, 300);
  return items
    .filter((i) => !i.pull_request)
    .map((i) => ({ number: i.number, title: i.title, labels: i.labels.map((l) => l.name), updatedAt: i.updated_at }));
}

/** A comment on an issue or PR conversation, e.g. the four-heading handoff. */
export async function issueComment(issue: number, body: string, repo?: string) {
  const slug = repoSlug(repo);
  const comment = await github<Comment>("POST", `repos/${slug}/issues/${issue}/comments`, { body: { body } });
  return { posted: true, url: comment.html_url };
}

/** Add and remove labels, refusing the human gates; returns the labels now on the issue. */
export async function issueLabels(issue: number, add: string[] = [], remove: string[] = [], repo?: string) {
  checkLabels(add, remove);
  const slug = repoSlug(repo);
  for (const label of remove) {
    // Removing a label the issue lacks is not an error; any other failure is, a 404 for a missing
    // issue or repo included.
    await github("DELETE", `repos/${slug}/issues/${issue}/labels/${encodeURIComponent(label)}`).catch((e: unknown) => {
      if (!/returned 404:.*Label does not exist/s.test(String(e))) {
        throw e;
      }
      return null;
    });
  }
  if (add.length > 0) {
    await github("POST", `repos/${slug}/issues/${issue}/labels`, { body: { labels: add } });
  }
  const i = await github<Issue>("GET", `repos/${slug}/issues/${issue}`);
  return { issue, labels: i.labels.map((l) => l.name) };
}

/** Any read-only GET inside this repo's API. */
export async function githubGet(path: string, repo?: string) {
  return github("GET", checkGetPath(repoSlug(repo), path));
}
