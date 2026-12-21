import { github } from "./github.js";
import { type CollaboratorPermission, hasWriteAccess } from "./guards.js";

/** A GitHub login: letters, digits and hyphens, and `[bot]` for an App. Anything else is never looked up. */
const LOGIN = /^[A-Za-z0-9-]{1,39}(?:\[bot\])?$/;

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
