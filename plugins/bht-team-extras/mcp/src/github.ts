import { execFileSync } from "node:child_process";

const API = "https://api.github.com/";
const JSON_ACCEPT = "application/vnd.github+json";
/** One REST call never waits longer than this, so a slow GitHub cannot eat the Codex budget. */
const CALL_TIMEOUT_MS = 60_000;
let cachedToken: string | undefined;

export interface GithubOptions {
  body?: unknown;
  accept?: string;
}

/**
 * The GitHub token: GH_TOKEN, else GITHUB_TOKEN, else `gh auth token`. Read once, never returned
 * by any tool or written to a log.
 */
export function githubToken(): string {
  if (cachedToken === undefined) {
    cachedToken = process.env.GH_TOKEN || process.env.GITHUB_TOKEN || ghAuthToken();
  }
  return cachedToken;
}

function ghAuthToken(): string {
  let token = "";
  try {
    token = execFileSync("gh", ["auth", "token"], {
      encoding: "utf8",
      stdio: ["ignore", "pipe", "ignore"],
      timeout: 10_000,
    }).trim();
  } catch {
    token = "";
  }
  return token;
}

/**
 * One GitHub REST call. REST only, so it works through proxies that reject GraphQL.
 * Returns parsed JSON, or text for non-JSON media types such as the diff format.
 */
export async function github<T = unknown>(
  method: string,
  path: string,
  { body, accept = JSON_ACCEPT }: GithubOptions = {},
): Promise<T> {
  const token = githubToken();
  if (!token) {
    throw new Error("No GitHub token: set GH_TOKEN, or sign in with `gh auth login`.");
  }
  const headers: Record<string, string> = {
    Authorization: `Bearer ${token}`,
    Accept: accept,
    "X-GitHub-Api-Version": "2022-11-28",
    "User-Agent": "bht-cli-mcp",
  };
  if (body !== undefined) {
    headers["Content-Type"] = "application/json";
  }
  const res = await fetch(API + path, {
    method,
    headers,
    body: body === undefined ? undefined : JSON.stringify(body),
    signal: AbortSignal.timeout(CALL_TIMEOUT_MS),
    // A redirect would send the call (and the token) to a path no guard checked, so it is an error.
    redirect: "manual",
  });
  if (res.status >= 300 && res.status < 400) {
    throw new Error(
      `GitHub ${method} ${path} was redirected (${res.status}), usually because the repo was renamed or moved; the server does not follow redirects. Use the repo's current owner/name.`,
    );
  }
  const text = await res.text();
  if (!res.ok) {
    throw new Error(`GitHub ${method} ${path} returned ${res.status}: ${text.slice(0, 300)}`);
  }
  return (accept.includes("json") && text ? JSON.parse(text) : text) as T;
}

/** The default page budget: a conversation is read to its end, so the newest comment is never dropped. */
export const LIST_MAX = 10_000;

/** GET every page of a list endpoint, up to `max` items. Unwraps `check_runs` envelopes. */
export async function githubList<T>(path: string, max = LIST_MAX): Promise<T[]> {
  const items: T[] = [];
  const joiner = path.includes("?") ? "&" : "?";
  let page = 1;
  let done = false;
  while (!done) {
    const batch = await github<T[] | { check_runs?: T[] }>("GET", `${path}${joiner}per_page=100&page=${page}`);
    const list = Array.isArray(batch) ? batch : (batch.check_runs ?? []);
    items.push(...list);
    page += 1;
    done = list.length < 100 || items.length >= max;
  }
  return items.slice(0, max);
}
