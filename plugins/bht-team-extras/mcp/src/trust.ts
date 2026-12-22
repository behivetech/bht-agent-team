import { github } from "./github.js";
import { type CollaboratorPermission, hasWriteAccess } from "./guards.js";

/** A GitHub login: letters, digits and hyphens, and `[bot]` for an App. Anything else is never looked up. */
const LOGIN = /^[A-Za-z0-9-]{1,39}(?:\[bot\])?$/;

/** A branch name that is plain text: used in a URL, so nothing else is looked up. */
const PLAIN_BRANCH = /^[A-Za-z0-9_][A-Za-z0-9._/-]*$/;

/** Reads `.claude/bht-profile.json` as it stands on one branch. A missing file is `null`; any other failure throws. */
async function profileOn(slug: string, branch: string): Promise<Record<string, unknown> | null> {
  try {
    const profile = await github<unknown>("GET", `repos/${slug}/contents/.claude/bht-profile.json?ref=${encodeURIComponent(branch)}`, { accept: "application/vnd.github.raw+json" });
    return profile && typeof profile === "object" ? (profile as Record<string, unknown>) : null;
  } catch (error) {
    if (/returned 404/.test(String(error))) {
      return null;
    }
    throw error;
  }
}

/**
 * The profile's `reviewLogin`, read from the base branch and never from the pull request's own copy: the repo's default
 * branch, or the branch its profile names in `branches.base`. `null` when the profile or the key is missing. A profile
 * that cannot be read, or a value that is no login, throws: guessing "not set" would count more authors than the owner
 * allowed.
 */
export async function reviewLoginOf(slug: string): Promise<string | null> {
  const repo = await github<{ default_branch?: string }>("GET", `repos/${slug}`);
  const base = repo.default_branch;
  if (!base) {
    throw new Error("GitHub gave no default branch, so the profile's reviewLogin could not be read.");
  }
  let profile = await profileOn(slug, base);
  const named = (profile?.branches as { base?: unknown } | undefined)?.base;
  if (typeof named === "string" && named !== base) {
    if (!PLAIN_BRANCH.test(named) || named.includes("..") || named.includes("/.")) {
      throw new Error("branches.base in the profile is not a plain branch name, so reviewLogin could not be read.");
    }
    profile = await profileOn(slug, named);
  }
  const login = profile?.reviewLogin;
  if (login === undefined || login === null) {
    return null;
  }
  if (typeof login !== "string" || !LOGIN.test(login)) {
    throw new Error("reviewLogin in the profile on the base branch is not a GitHub login, so the reviewer's markers could not be counted.");
  }
  return login;
}

/**
 * The logins, lower case, that have write access or higher on the repo, from the collaborator
 * permission GitHub reports for each. A lookup that fails (no access to ask, a login that is no
 * collaborator, a network error) leaves the login out: a failed lookup is not trusted.
 */
export async function writeAccessLogins(slug: string, logins: string[]): Promise<Set<string>> {
  const writers = new Set<string>();
  await Promise.all(
    logins
      .filter((login) => LOGIN.test(login))
      .map(async (login) => {
        try {
          const answer = await github<CollaboratorPermission>("GET", `repos/${slug}/collaborators/${encodeURIComponent(login)}/permission`);
          if (hasWriteAccess(answer)) {
            writers.add(login.toLowerCase());
          }
        } catch {
          // Not trusted: the lookup could not say.
        }
      }),
  );
  return writers;
}
