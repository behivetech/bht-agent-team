import { github } from "./github.js";
import { type CollaboratorPermission, hasWriteAccess } from "./guards.js";

/** A GitHub login: letters, digits and hyphens, and `[bot]` for an App. Anything else is never looked up. */
const LOGIN = /^[A-Za-z0-9-]{1,39}(?:\[bot\])?$/;

/** A branch name that is plain text: used in a URL, so nothing else is looked up. */
const PLAIN_BRANCH = /^[A-Za-z0-9_][A-Za-z0-9._/-]*$/;

type Profile = Record<string, unknown>;

/**
 * Reads `.claude/bht-profile.json` as it stands on one branch, by the full name `refs/heads/<branch>` (a tag of the
 * same name cannot stand in for it). `"missing"` is a 404; a body that is not a JSON object is `"invalid"`; any other
 * failure throws.
 */
async function profileOn(slug: string, branch: string): Promise<Profile | "missing" | "invalid"> {
  const ref = `refs/heads/${branch.split("/").map(encodeURIComponent).join("/")}`;
  try {
    const profile = await github<unknown>("GET", `repos/${slug}/contents/.claude/bht-profile.json?ref=${ref}`, { accept: "application/vnd.github.raw+json" });
    return profile && typeof profile === "object" && !Array.isArray(profile) ? (profile as Profile) : "invalid";
  } catch (error) {
    if (/returned 404/.test(String(error))) {
      return "missing";
    }
    throw error;
  }
}

/**
 * The profile's `reviewLogin`, read from the base branch and never from the pull request's own copy: the repo's default
 * branch, or the branch its profile names in `branches.base`. `null` when no profile on the way sets it. Anything that
 * could hide a set value throws instead of reading as "not set": a profile that cannot be read, a body that is no JSON
 * object, a named base branch whose profile is missing while the default branch's names a login, or a value that is no
 * login. Guessing "not set" would count more authors than the owner allowed.
 */
export async function reviewLoginOf(slug: string): Promise<string | null> {
  const repo = await github<{ default_branch?: string }>("GET", `repos/${slug}`);
  const base = repo.default_branch;
  if (!base) {
    throw new Error("GitHub gave no default branch, so the profile's reviewLogin could not be read.");
  }
  const first = await profileOn(slug, base);
  if (first === "invalid") {
    throw new Error("The profile on the default branch is not a JSON object, so reviewLogin could not be read.");
  }
  let profile: Profile | null = first === "missing" ? null : first;
  const named = (profile?.branches as { base?: unknown } | undefined)?.base;
  if (typeof named === "string" && named !== base) {
    if (!PLAIN_BRANCH.test(named) || named.includes("..") || named.includes("/.")) {
      throw new Error("branches.base in the profile is not a plain branch name, so reviewLogin could not be read.");
    }
    const second = await profileOn(slug, named);
    if (second === "missing" || second === "invalid") {
      if (profile?.reviewLogin !== undefined && profile.reviewLogin !== null) {
        throw new Error(`The profile on ${named}, the base branch the default branch's profile names, is ${second}, so reviewLogin could not be read.`);
      }
      return null;
    }
    profile = second;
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
