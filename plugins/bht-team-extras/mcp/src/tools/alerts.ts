import { github, githubList } from "../github.js";
import { repoSlug } from "../repo.js";

/** The three kinds of alert a scanner can own a check with. */
export const ALERT_KINDS = ["dependency", "secret", "code"] as const;
export type AlertKind = (typeof ALERT_KINDS)[number];

/** No kind ever returns more than this many alerts; a longer list says so (`truncated`). */
const MAX_ALERTS = 100;
/**
 * Lists that decide whether an alert of this pull request could be missing. Each is asked for one
 * more than its cap; a list that reaches the cap makes the kind `unreadable`, never a short answer.
 */
const MAX_COMMITS = 250;
const MAX_OPEN_SECRET_ALERTS = 200;
const MAX_LOCATIONS = 50;
const MAX_FILES = 3000;
const MAX_CHECK_RUNS = 300;
const PARALLEL = 5;

interface Pull {
  base: { sha: string };
  head: { sha: string };
  merge_commit_sha?: string | null;
}

interface DependencyChange {
  change_type: string;
  manifest?: string;
  ecosystem?: string;
  name: string;
  version?: string;
  vulnerabilities?: { severity?: string; advisory_ghsa_id?: string; advisory_summary?: string; advisory_url?: string }[];
}

interface CodeAlert {
  number: number;
  state: string;
  html_url: string;
  rule?: { id?: string; severity?: string; security_severity_level?: string | null };
  tool?: { name?: string };
  most_recent_instance?: { location?: { path?: string; start_line?: number } };
}

interface Analysis {
  commit_sha?: string;
  ref?: string;
  category?: string;
  error?: string;
  tool?: { name?: string };
}

interface DefaultSetup {
  state?: string;
  languages?: string[];
}

interface CheckRun {
  name: string;
  status: string;
  app?: { slug?: string } | null;
}

/**
 * What GitHub answers for a secret-scanning alert. The list is asked with `hide_secret=true`, so
 * `secret` is absent, and no code below copies that field anyway: every alert is rebuilt from the
 * named fields only.
 */
interface SecretAlert {
  number: number;
  state: string;
  html_url: string;
  secret_type?: string;
  secret_type_display_name?: string;
  secret?: string;
}

interface SecretLocation {
  type: string;
  details?: {
    path?: string;
    start_line?: number;
    commit_sha?: string;
    pull_request_title_url?: string;
    pull_request_body_url?: string;
    pull_request_comment_url?: string;
    pull_request_review_comment_url?: string;
  };
}

export type KindResult =
  | { status: "read"; alerts: object[]; truncated: boolean }
  | { status: "unreadable"; reason: string };

/** The files whose changes the dependency graph must have an entry for. */
const MANIFEST =
  /(^|\/)(package\.json|package-lock\.json|npm-shrinkwrap\.json|pnpm-lock\.yaml|yarn\.lock|bun\.lockb?|requirements[^/]*\.txt|Pipfile(\.lock)?|poetry\.lock|pyproject\.toml|uv\.lock|go\.mod|go\.sum|Cargo\.(toml|lock)|Gemfile(\.lock)?|composer\.(json|lock)|pom\.xml|build\.gradle(\.kts)?|gradle\.lockfile|packages\.lock\.json|mix\.(exs|lock)|[^/]+\.csproj)$/;

class Unreadable extends Error {}

const unreadableBecause = (reason: string): KindResult => ({ status: "unreadable", reason });

/** A kind that could not be read, with a reason that holds no text from GitHub's answer beyond its status. */
function unreadable(error: unknown): KindResult {
  if (error instanceof Unreadable) {
    return unreadableBecause(error.message);
  }
  const status = /returned (\d{3})/.exec(String(error))?.[1];
  const reasons: Record<string, string> = {
    "401": "not signed in to GitHub",
    "403": "no permission to read these alerts",
    "404": "not turned on for this repository, or no access",
    "422": "GitHub refused the request",
  };
  return unreadableBecause((status && reasons[status]) || "GitHub could not be reached");
}

/** A list asked for one more than its cap: when it reaches the cap, the kind cannot be trusted to be whole. */
async function wholeList<T>(path: string, cap: number, what: string, capIsGitHubsMaximum = false): Promise<T[]> {
  const list = await githubList<T>(path, cap + 1);
  // GitHub never returns more than its own maximum, so for those lists reaching the cap is the cut.
  if (capIsGitHubsMaximum ? list.length >= cap : list.length > cap) {
    throw new Unreadable(`more than ${cap} ${what}, so a list of this pull request's alerts could be missing one`);
  }
  return list;
}

async function dependencyAlerts(slug: string, pr: number, pull: Pull): Promise<KindResult> {
  const [changes, files] = await Promise.all([
    github<DependencyChange[]>("GET", `repos/${slug}/dependency-graph/compare/${pull.base.sha}...${pull.head.sha}`),
    wholeList<{ filename: string }>(`repos/${slug}/pulls/${pr}/files`, MAX_FILES, "changed files", true),
  ]);
  // GitHub answers 200 and [] for a head its graph does not know: a changed manifest with no entry is not "no findings".
  const covered = new Set(changes.map((c) => c.manifest));
  const missing = files.map((f) => f.filename).filter((name) => MANIFEST.test(name) && !covered.has(name));
  if (missing.length > 0) {
    throw new Unreadable(`the dependency graph has no entry for the changed ${missing[0]}`);
  }
  const added = changes.filter((c) => c.change_type === "added" && (c.vulnerabilities?.length ?? 0) > 0);
  const alerts = added.flatMap((c) =>
    (c.vulnerabilities ?? []).map((v) => ({
      package: c.name,
      version: c.version ?? null,
      ecosystem: c.ecosystem ?? null,
      manifest: c.manifest ?? null,
      severity: v.severity ?? "unknown",
      advisory: v.advisory_ghsa_id ?? null,
      summary: v.advisory_summary ?? null,
      url: v.advisory_url ?? null,
    })),
  );
  return { status: "read", alerts: alerts.slice(0, MAX_ALERTS), truncated: alerts.length > MAX_ALERTS };
}

/** Without a security severity, the rule's own level: error is high, warning medium, note low. */
const RULE_LEVEL: Record<string, string> = { error: "high", warning: "medium", note: "low" };

const INCOMPLETE = "analysis of this head may be incomplete";

/** Languages that default setup lists one by one and CodeQL analyzes together, under one category. */
const COMBINED: Record<string, string> = {
  javascript: "javascript-typescript",
  typescript: "javascript-typescript",
  java: "java-kotlin",
  kotlin: "java-kotlin",
  c: "c-cpp",
  cpp: "c-cpp",
};

/** What default setup calls a language and what an analysis's category calls it: one name for each pair above. */
const categoryOf = (language: string): string => `/language:${COMBINED[language] ?? language}`;

/**
 * A check run that belongs to CodeQL or code scanning: by the GitHub Advanced Security app, by a name that says CodeQL or
 * code scanning, or by the job name the CodeQL workflow template uses (`Analyze`, `Analyze (<language>)`). A job such as
 * `analyze-bundle` is not one.
 */
const isCodeQlRun = (run: CheckRun): boolean =>
  run.app?.slug === "github-advanced-security" || /codeql|code.?scanning/i.test(run.name) || /^analy[sz]e(?: \(.*\))?$/i.test(run.name);

/**
 * Whether CodeQL has finished looking at this head. Default setup: one CodeQL analysis of the head
 * for each language it is configured for (read from `default-setup`, matched by category). Advanced
 * setup (default setup not configured): no check run of CodeQL or code scanning on the head is
 * still queued or running. Any lookup that fails leaves the answer `unreadable`, and so does a head with more than
 * MAX_CHECK_RUNS check runs. The one gap: with a language matrix, a job whose check run GitHub has not created yet
 * (just after a push) is not seen; counting analyses against check runs would not close it, because the missing job
 * adds to neither count (see `github-code-host.md`).
 */
async function covered(slug: string, head: string, ours: Analysis[]): Promise<boolean> {
  const setup = await github<DefaultSetup>("GET", `repos/${slug}/code-scanning/default-setup`).catch(() => null);
  if (setup === null) {
    return false;
  }
  const runs = await wholeList<CheckRun>(`repos/${slug}/commits/${head}/check-runs`, MAX_CHECK_RUNS, "check runs").catch(() => null);
  if (runs === null) {
    return false;
  }
  const pending = runs.some((r) => isCodeQlRun(r) && r.status !== "completed");
  if (pending) {
    return false;
  }
  if (setup.state !== "configured") {
    return ours.length > 0;
  }
  const present = new Set(ours.map((a) => a.category));
  return (setup.languages ?? []).every((l) => present.has(categoryOf(l)));
}

/**
 * CodeQL's default setup records a pull request's analysis under `refs/pull/N/head`; an advanced
 * setup can use `refs/pull/N/merge`. GitHub answers 200 and [] for a ref with no analysis, so the
 * alerts are read only from a ref that has an analysis of this very head (or of its merge commit).
 */
async function codeAlerts(slug: string, pr: number, pull: Pull): Promise<KindResult> {
  const candidates: [string, string | null | undefined][] = [
    [`refs/pull/${pr}/head`, pull.head.sha],
    [`refs/pull/${pr}/merge`, pull.merge_commit_sha],
  ];
  for (const [ref, sha] of candidates) {
    const analyses = await githubList<Analysis>(`repos/${slug}/code-scanning/analyses?ref=${ref}`, 100);
    // Only CodeQL's analyses of this very commit count: another tool's upload says nothing about CodeQL.
    const ours = analyses.filter((a) => a.commit_sha === sha && sha && a.tool?.name === "CodeQL");
    if (ours.length === 0) {
      continue;
    }
    if (ours.some((a) => a.error)) {
      return unreadableBecause("the analysis of this head failed");
    }
    if (!(await covered(slug, pull.head.sha, ours))) {
      return unreadableBecause(INCOMPLETE);
    }
    const list = await githubList<CodeAlert>(`repos/${slug}/code-scanning/alerts?state=open&ref=${ref}`, MAX_ALERTS + 1);
    const alerts = list.slice(0, MAX_ALERTS).map((a) => ({
      rule: a.rule?.id ?? null,
      severity: a.rule?.security_severity_level ?? RULE_LEVEL[a.rule?.severity ?? ""] ?? "unknown",
      tool: a.tool?.name ?? null,
      path: a.most_recent_instance?.location?.path ?? null,
      line: a.most_recent_instance?.location?.start_line ?? null,
      state: a.state,
      url: a.html_url,
    }));
    return { status: "read", alerts, truncated: list.length > MAX_ALERTS };
  }
  return unreadableBecause("no analysis of this head");
}

/** Run `work` over `items`, at most PARALLEL at a time, keeping the order. */
async function inBatches<T, R>(items: T[], work: (item: T) => Promise<R>): Promise<R[]> {
  const out: R[] = [];
  for (let i = 0; i < items.length; i += PARALLEL) {
    out.push(...(await Promise.all(items.slice(i, i + PARALLEL).map(work))));
  }
  return out;
}

const idAt = (url: string | undefined): string | null => /\/(\d+)$/.exec(url ?? "")?.[1] ?? null;

/**
 * Open secret alerts that have a location in this pull request: one of its commits, or its own
 * title, body, comments or review comments. Each is reported by type, location and link; the
 * value is never read out of the answer, and the finished list is checked once more for any value
 * GitHub sent (see `withoutValues`). A list that reaches its cap makes the kind unreadable.
 */
async function secretAlerts(slug: string, pr: number): Promise<KindResult> {
  const [commits, open] = await Promise.all([
    wholeList<{ sha: string }>(`repos/${slug}/pulls/${pr}/commits`, MAX_COMMITS, "commits", true),
    wholeList<SecretAlert>(`repos/${slug}/secret-scanning/alerts?state=open&hide_secret=true`, MAX_OPEN_SECRET_ALERTS, "open secret alerts"),
  ]);
  const shas = new Set(commits.map((c) => c.sha));
  const values = open.flatMap((a) => (a.secret ? [a.secret] : []));
  // The ids of this pull request's comments, read only when an alert is located in one.
  let comments: Set<string> | undefined;
  let reviewComments: Set<string> | undefined;
  const idsOf = async (path: string) => new Set((await wholeList<{ id: number }>(path, 2000, "comments")).map((c) => String(c.id)));
  const perAlert = await inBatches(open, async (alert) => {
    const locations = await wholeList<SecretLocation>(`repos/${slug}/secret-scanning/alerts/${alert.number}/locations`, MAX_LOCATIONS, "locations of one alert");
    const hits: object[] = [];
    for (const l of locations) {
      const d = l.details ?? {};
      let where: string | null = null;
      if (l.type === "commit" && d.commit_sha && shas.has(d.commit_sha)) {
        where = "commit";
      } else if ((l.type === "pull_request_title" && d.pull_request_title_url?.endsWith(`/pulls/${pr}`)) || (l.type === "pull_request_body" && d.pull_request_body_url?.endsWith(`/pulls/${pr}`))) {
        where = l.type;
      } else if (l.type === "pull_request_comment" && idAt(d.pull_request_comment_url)) {
        comments ??= await idsOf(`repos/${slug}/issues/${pr}/comments`);
        where = comments.has(idAt(d.pull_request_comment_url) ?? "") ? l.type : null;
      } else if (l.type === "pull_request_review_comment" && idAt(d.pull_request_review_comment_url)) {
        reviewComments ??= await idsOf(`repos/${slug}/pulls/${pr}/comments`);
        where = reviewComments.has(idAt(d.pull_request_review_comment_url) ?? "") ? l.type : null;
      }
      if (where) {
        hits.push({
          type: alert.secret_type_display_name ?? alert.secret_type ?? "unknown",
          location: where,
          path: where === "commit" ? (d.path ?? null) : null,
          line: where === "commit" ? (d.start_line ?? null) : null,
          commit: where === "commit" ? d.commit_sha : null,
          state: alert.state,
          url: alert.html_url,
        });
      }
    }
    return hits;
  });
  const found = perAlert.flat();
  const alerts = withoutValues(found.slice(0, MAX_ALERTS), values);
  return { status: "read", alerts, truncated: found.length > MAX_ALERTS };
}

/**
 * Belt and braces for the one kind that carries a secret: if any value GitHub sent shows up in the
 * finished list, the call fails and returns nothing. Only a value of 4 characters or more is
 * looked for, because a shorter string would match ordinary text.
 */
export function withoutValues<T extends object>(alerts: T[], values: string[]): T[] {
  const text = JSON.stringify(alerts);
  if (values.some((v) => v.length >= 4 && text.includes(v))) {
    throw new Error("A secret's value reached the result of pr_alerts, so nothing is returned. Report this as a bug in the server.");
  }
  return alerts;
}

/**
 * The scanners' alerts for one pull request: known-vulnerable dependencies the diff adds
 * (GitHub's dependency graph compared between the base and the head), open secret alerts located
 * in the pull request's commits, and open code-scanning alerts on the pull request's merge ref.
 * A kind that cannot be read (not turned on, no permission) is answered as `unreadable` with a
 * reason, never as an empty list: no alerts and not readable are different answers.
 */
export async function prAlerts(pr: number, kinds: readonly AlertKind[] = ALERT_KINDS, repo?: string) {
  const slug = repoSlug(repo);
  const pull = await github<Pull>("GET", `repos/${slug}/pulls/${pr}`);
  const readers: Record<AlertKind, () => Promise<KindResult>> = {
    dependency: () => dependencyAlerts(slug, pr, pull),
    secret: () => secretAlerts(slug, pr),
    code: () => codeAlerts(slug, pr, pull),
  };
  const result: Record<string, KindResult> = {};
  for (const kind of [...new Set(kinds)]) {
    result[kind] = await readers[kind]().catch((e: unknown) => {
      if (e instanceof Error && e.message.startsWith("A secret's value")) {
        throw e;
      }
      return unreadable(e);
    });
  }
  return { pr, head: pull.head.sha, kinds: result };
}
