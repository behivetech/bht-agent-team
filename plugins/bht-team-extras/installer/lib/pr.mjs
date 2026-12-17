// The git and GitHub steps init and update share: the base branch from the profile, and pushing a
// committed branch and opening its pull request (or saying how, when GitHub is out of reach).
import { join } from "node:path";

export const git = (system, root, args) => system.capture("git", ["-C", root, ...args]);

/** branches.base from the repo's .claude/bht-profile.json: { profile: whether the file is there, base: the branch or null }. */
export const profileBase = (system, root) => {
  const path = join(root, ".claude", "bht-profile.json");
  if (!system.exists(path)) {
    return { profile: false, base: null };
  }
  try {
    const base = JSON.parse(system.read(path))?.branches?.base;
    return { profile: true, base: typeof base === "string" && base.trim() ? base.trim() : null };
  } catch {
    return { profile: true, base: null };
  }
};

/**
 * Push `found.branch` and open its pull request into `found.base`, or say how to when the repo isn't on
 * GitHub or gh isn't signed in. The body is written beside the git folder. Returns { code, url }.
 */
export const openPullRequest = (system, found, { title, body }) => {
  const bodyPath = join(found.gitDir, "BHT_PR_BODY.md");
  system.write(bodyPath, `${body}\n`);
  if (!found.github) {
    system.log(`Committed on ${found.branch}. When the repo is on GitHub, push the branch and open a pull request with the description in ${bodyPath}.`);
    return { code: 0, url: null };
  }
  const pushed = system.passthrough("git", ["-C", found.root, "push", "-u", "origin", found.branch]).status === 0;
  if (!pushed) {
    system.error(`The commit is on ${found.branch}, but the push failed (its message is above). Push it with \`git push -u origin ${found.branch}\`, then open the PR with \`gh pr create --body-file ${bodyPath}\`.`);
    return { code: 1, url: null };
  }
  const pr = system.capture("gh", ["pr", "create", "--repo", found.repo, "--base", found.base, "--head", found.branch, "--title", title, "--body-file", bodyPath]);
  if (pr.status !== 0) {
    system.error(`The branch is pushed, but the pull request didn't open: ${(pr.stderr || pr.stdout).trim()}\nOpen it with \`gh pr create --base ${found.base} --head ${found.branch} --body-file ${bodyPath}\`.`);
    return { code: 1, url: null };
  }
  const url = pr.stdout.trim();
  system.log(`Opened the pull request: ${url}`);
  return { code: 0, url };
};
