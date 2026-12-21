import { github, githubList } from "../github.js";
import { repoSlug } from "../repo.js";

/** The three kinds of alert a scanner can own a check with. */
export const ALERT_KINDS = ["dependency", "secret", "code"] as const;
export type AlertKind = (typeof ALERT_KINDS)[number];

/** No kind ever returns more than this many alerts; a longer list says so. */
const MAX_ALERTS = 100;

interface Pull {
  base: { sha: string };
  head: { sha: string };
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

/**
 * What GitHub answers for a secret-scanning alert. It carries `secret`, the value itself, and no
 * code below copies that field: every alert is rebuilt from the named fields only.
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
  details?: { path?: string; start_line?: number; commit_sha?: string };
}

export type KindResult =
  | { status: "read"; alerts: object[]; truncated: boolean }
  | { status: "unreadable"; reason: string };

/** A kind that could not be read, with a reason that holds no text from GitHub's answer beyond its status. */
function unreadable(error: unknown): KindResult {
  const status = /returned (\d{3})/.exec(String(error))?.[1];
  const reasons: Record<string, string> = {
    "401": "not signed in to GitHub",
    "403": "no permission to read these alerts",
    "404": "not turned on for this repository, or no access",
    "422": "GitHub refused the request",
  };
  return { status: "unreadable", reason: (status && reasons[status]) || "GitHub could not be reached" };
}

async function dependencyAlerts(slug: string, pull: Pull): Promise<KindResult> {
  const changes = await github<DependencyChange[]>("GET", `repos/${slug}/dependency-graph/compare/${pull.base.sha}...${pull.head.sha}`);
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

async function codeAlerts(slug: string, pr: number): Promise<KindResult> {
  const list = await githubList<CodeAlert>(`repos/${slug}/code-scanning/alerts?state=open&ref=refs/pull/${pr}/merge`, MAX_ALERTS + 1);
  const alerts = list.slice(0, MAX_ALERTS).map((a) => ({
    rule: a.rule?.id ?? null,
    severity: a.rule?.security_severity_level ?? a.rule?.severity ?? "unknown",
    tool: a.tool?.name ?? null,
    path: a.most_recent_instance?.location?.path ?? null,
    line: a.most_recent_instance?.location?.start_line ?? null,
    state: a.state,
    url: a.html_url,
  }));
  return { status: "read", alerts, truncated: list.length > MAX_ALERTS };
}

/**
 * Open secret alerts that have a location in one of the pull request's commits. Each is reported by
 * type, location and link; the value is never read out of the answer, and the finished list is
 * checked once more for any value GitHub sent (see `withoutValues`).
 */
async function secretAlerts(slug: string, pr: number): Promise<KindResult> {
  const [commits, open] = await Promise.all([
    githubList<{ sha: string }>(`repos/${slug}/pulls/${pr}/commits`, 250),
    githubList<SecretAlert>(`repos/${slug}/secret-scanning/alerts?state=open`, 500),
  ]);
  const shas = new Set(commits.map((c) => c.sha));
  const found: object[] = [];
  const values: string[] = [];
  for (const alert of open) {
    if (alert.secret) {
      values.push(alert.secret);
    }
    const locations = await githubList<SecretLocation>(`repos/${slug}/secret-scanning/alerts/${alert.number}/locations`, 50);
    for (const l of locations) {
      if (l.type === "commit" && l.details?.commit_sha && shas.has(l.details.commit_sha)) {
        found.push({
          type: alert.secret_type_display_name ?? alert.secret_type ?? "unknown",
          path: l.details.path ?? null,
          line: l.details.start_line ?? null,
          commit: l.details.commit_sha,
          state: alert.state,
          url: alert.html_url,
        });
      }
    }
  }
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
    dependency: () => dependencyAlerts(slug, pull),
    secret: () => secretAlerts(slug, pr),
    code: () => codeAlerts(slug, pr),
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
