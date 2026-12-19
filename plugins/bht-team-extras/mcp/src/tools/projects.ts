import { github } from "../github.js";
import { allowedProjectOwners, repoSlug } from "../repo.js";
import { runScript } from "../run.js";

// The script resolves every issue and field before its first write, then writes in batches of 25;
// in a cloud session it dispatches the workflow and waits up to 180 s for the run, all within the
// script's own 230 s budget (BUDGET in project-sync.py), so this limit never cuts off a dispatched run.
const PROJECT_TIMEOUT_MS = 300_000;
const MAX_FIELDS = 20;
/** OWNER/NUMBER: the zod schema in index.ts uses this same pattern. */
export const PROJECT = /^[A-Za-z0-9](?:[A-Za-z0-9-]{0,38})\/[1-9][0-9]{0,6}$/;

export interface ProjectRequest {
  /** OWNER/NUMBER, e.g. acme/3: the login that owns the Project and the number in its address. */
  project: string;
  issues: number[];
  fields?: Record<string, string>;
  repo?: string;
}

/**
 * The Project's owner must be the repo's owner, the signed-in user, or listed in
 * BHT_CLI_ALLOWED_PROJECT_OWNERS: the call writes with the person's token, so it may not reach a
 * Project of someone else. `viewer` is only asked when the first two do not match.
 */
export async function checkProjectOwner(project: string, slug: string, viewer: () => Promise<string>): Promise<void> {
  const owner = (project.split("/")[0] ?? "").toLowerCase();
  const sameAsRepo = owner === (slug.split("/")[0] ?? "").toLowerCase();
  if (!sameAsRepo && !allowedProjectOwners().includes(owner) && (await viewer().catch(() => "")).toLowerCase() !== owner) {
    throw new Error(
      `The Project's owner (${owner}) is neither the repo's owner nor the signed-in user. ` +
        "The owner can allow it by listing it in BHT_CLI_ALLOWED_PROJECT_OWNERS (see the extras README).",
    );
  }
}

const signedInLogin = async (): Promise<string> => (await github<{ login: string }>("GET", "user")).login;

/**
 * Add issues to a GitHub Project and set fields on them (scripts/project-sync.py). Locally this is
 * GraphQL with the session's `gh` sign-in; where the proxy refuses GraphQL (cloud sessions) the
 * script dispatches the repo's bht-project-sync.yml once for the batch, waits for the run and
 * reports how it ended (or that it is not yet confirmed).
 */
export async function projectSync({ project, issues, fields = {}, repo }: ProjectRequest): Promise<unknown> {
  if (!PROJECT.test(project)) {
    throw new Error(`project must be OWNER/NUMBER, e.g. acme/3, not "${project}"`);
  }
  if (Object.keys(fields).length > MAX_FIELDS) {
    throw new Error(`at most ${MAX_FIELDS} fields per call`);
  }
  const slug = repoSlug(repo);
  await checkProjectOwner(project, slug, signedInLogin);
  const args = ["--repo", slug, "--project", project];
  for (const issue of issues) {
    args.push("--issue", String(issue));
  }
  if (Object.keys(fields).length > 0) {
    // One JSON argument, so a field name or value holding "=" or a newline arrives as written.
    args.push("--fields-json", JSON.stringify(fields));
  }
  const out = await runScript("project-sync.py", args, PROJECT_TIMEOUT_MS);
  if (out.code !== 0) {
    throw new Error(out.stderr.trim() || `project-sync.py exited ${out.code}`);
  }
  return JSON.parse(out.stdout);
}
