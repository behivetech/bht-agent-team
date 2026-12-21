---
name: npm-publishing
description: "Publishing packages to npmjs, explained in plain words - scopes and packages, the account and two-factor, trusted publishing (one package at a time, a 2-day window for the first publish), provenance (public repo, matching package.json repository), changesets, locking the release workflow to a GitHub environment (optional), the batch pace (at most 9 packages per batch, 10m20s apart: a safe pace from experience, not a documented npm limit) and recovering from a half-finished publish or a locked account. Load it whenever CLAUDE.md says `Publishes to npm: yes`, and before any publish, release or trusted-publisher setup."
---

# Publishing to npm

## What it is

npm (npmjs.com) is the public library of JavaScript packages. Publishing puts a version of a package there so any app can install it with its package manager. A **scope** is the `@name/` in front of a package name (for example `@acme/button`); it belongs to one npm user or organization, and only its members can publish under it. A **package** is one folder with its own `package.json`, its own name and its own version. A monorepo usually holds many.

## Why you need it

npm has traps that cost a day each if you find them the hard way, and the agents run releases for you, so they follow these rules every time:

- **Publish in batches, at a safe pace.** At most 9 packages per batch, with 10 minutes 20 seconds between batches, for first publishes and updates alike. This is a pace learned from experience, not a limit npm documents: npm locked an account that published many packages fast, and npm does not say what the threshold is. The pace is kept because it costs minutes, and a locked account can't publish anything until npm support unlocks it, which costs days.
- **Trusted publishing is set up one package at a time,** and only on a package that already exists on npm. A new trusted publisher must complete its first successful publish within 2 days, or it expires and has to be deleted and made again.
- **Provenance** (the "built and signed by GitHub Actions" badge) only works from a public repo, and the package's `repository.url` must exactly match that repo.

Every step that touches the owner's npm account (signing in, two-factor, the account's settings) is an explicit ask: say what it is and why, and wait. Never type a password or a one-time code, and never ask for one in chat.

## Steps

**A. The account, two-factor and the scope**

1. The owner signs up at https://www.npmjs.com/signup, or signs in. They turn on two-factor authentication in their account settings (a security key or an authenticator app); npm's trust commands require it.
2. For a scope shared with others, they create an organization at https://www.npmjs.com/org/create. A personal scope (`@their-username`) needs nothing.
3. Each package that should be public has `"publishConfig": { "access": "public" }` in its `package.json` (scoped packages are private by default, and private packages need a paid plan), and a `repository` field whose `url` is exactly the GitHub repo, for example `"url": "git+https://github.com/<owner>/<repo>.git"`, with `"directory"` set to the package's folder in a monorepo.

**B. The first publish of a new package**

4. Trusted publishing can't do a package's very first publish, because the package must exist before it can be trusted. So the owner publishes each new package once from their own computer, signed in (`npm login`, then `npm whoami` to check): the publish command of the repo's own package manager (`packageManager` in the profile), in the package's folder. Use that manager and no other, because it is the one that turns the workspace's internal dependency ranges into real versions as it packs. When it refuses over the branch or uncommitted files, its own flag for skipping the git checks lets a first publish through. npm asks for two-factor and opens npmjs.com to approve it. **On that page, tell the owner to tick the box that allows more than this one publish (it skips two-factor for the next 5 minutes) before approving.** Without it, every package asks again, and a batch stalls on each one. Then set up its trusted publisher (part C) and let the next release publish it from GitHub Actions within 2 days.

**C. Trusted publishing on every package**

5. A trusted publisher tells npm "this package may be published by this GitHub repo's release workflow", so no token is stored anywhere. Offer both ways, and let the owner choose:
   - **The command line** (npm 11.15.0 or newer, the owner's computer, signed in, and the optional `bht-team-extras` plugin installed: its `bht-team-extras:extras-scripts` skill is listed in the session and gives the script's path; without it, use the website): run that plugin's script from the repo root. It lists the workspace's packages through the package manager the profile names (`packageManager`; the lockfile's when the profile names none), whichever it is. It sets the same publisher on every public package that already exists on npm, pausing 2 seconds between calls as npm asks, and lists the ones that need a first publish. npm asks for two-factor on the first package and opens npmjs.com to approve it. **Tell the owner to tick the box on that page that allows more than this one call (it skips two-factor for the next 5 minutes) before approving;** that covers about 80 packages. Without it, every package asks again.
     ```
     "<the extras plugin's scripts folder>/npm-trust-all.sh" <owner>/<repo> <release workflow file, e.g. release.yml>
     ```
     Add `--dry-run` first to see what it would do, and `--env <name>` when the workflow publishes from a GitHub environment.
   - **The npmjs website, with Claude in Chrome** (setup-guides `claude-in-chrome.md`): in the owner's signed-in Chrome, open each package's settings (`https://www.npmjs.com/package/<name>/access`), and in **Trusted Publisher** choose **GitHub Actions** and fill in the organization or user, the repository and the workflow filename (and the environment, if any). Ask before saving each one. The owner does the sign-in and any two-factor prompt; never type a password or a code.
6. After a release has published through it, the owner can turn token publishing off for that package: **Settings** → **Publishing access** → **Require two-factor authentication and disallow tokens**.

**D. Releases with changesets**

7. A changeset is a short note in `.changeset/` that says which packages change and whether it's a patch, minor or major change: release notes that also bump the version. Every PR that changes a published package adds one (`changeset`, run through the repo's package manager). On the release, the version workflow turns the changesets into new versions and changelog entries.
8. Publish only when the release reaches production (ci-cd-standards, "The release train"), and in batches. With the optional `bht-team-extras` plugin installed, its script (the path is in its `bht-team-extras:extras-scripts` skill) publishes every public package whose new version isn't on npm yet, at most 9 per batch with 10m20s between batches, and says up front how long that will take. It lists and publishes through the package manager the profile names (the lockfile's when it names none), and `--dry-run` lists the same public packages that manager does. A real run publishes nothing, and says why, unless your checkout is exactly the tip of the production branch: it reads the profile from the remote's default branch, takes `branches.production` from it (no fallback), fetches that branch and requires HEAD to be its tip with no uncommitted or untracked files, and it checks again before each package. The checkout is checked before any package manager runs, and a dry run of a checkout that fails the check lists nothing and says so in one line (listing runs the manager in that checkout, which executes the checkout's own hooks). It then shows each package's registry first (the one its `publishConfig.registry`, scope or manager config names, read as the manager reads it from the package's folder) and refuses any that is not https://registry.npmjs.org unless you pass `--registry-ok <host>` (a bare host means https; put `http://` in front of the host and port to allow plain http). It refuses a `publishConfig` key other than `access`, `tag`, `provenance` and `registry` (a `@scope:registry` key there sends a publish elsewhere, and `directory` publishes another folder's name and version, which nothing checked; publish such a package by hand), and a config file in a package's folder that names a registry. Each publish passes the registry both as the default and as the package's scope registry, and before it the manager's own dry run says where the package would go: a different answer stops the run, and so does a dry run that names another package or version than the one listed (bun's dry run prints no package line, so nothing is compared there; yarn 4 has no dry run, so its configuration is read again; yarn 1 takes the scope registry from the environment). An escaped key in a config file (such as `regi\u0073try`) is decoded before the check, and a `bunfig.toml` is refused on a Python older than 3.11. A workspace folder outside the repo is refused, and so is a `package.json` that is a link out of it. A dry run asks npm which versions are published, so it needs the registry to be reachable; offline, it says so in one line. `npm-trust-all.sh` has the same checks. Tried against a local throwaway registry with each manager the scripts support (a config that sends a package to another registry was refused, or sent to the checked one, every time); never against npmjs. Without that plugin, publish the same way by hand, with that repo's manager: 9 packages, a 620-second wait, the next 9.
   ```
   "<the extras plugin's scripts folder>/npm-publish-batches.sh" --dry-run
   "<the extras plugin's scripts folder>/npm-publish-batches.sh"
   ```
   A release workflow that publishes does the same (the same pace, for the same reason): split the packages into batches of 9, sleep 620 seconds between them, and give the job a `timeout-minutes` that covers every wait (11 minutes per extra batch, plus the publishing). Then create the release's git tags (`changeset tag`) as the release flow does. Publishing is a release step: run it only on the owner's yes for that release, never as a test.

**E. Lock the release workflow (optional)**

9. A trusted publisher names a repo and a workflow file, not a branch or a tag. So a branch that carries an edited copy of the release workflow gets a token npm accepts, and anyone who can push to the repo can publish. Offer this to the owner as a choice, with what it costs, and do nothing without a yes:
   - **A GitHub environment for the publish job** (for example `npm-release`; the repo's **Settings** → **Environments**): under **Deployment branches and tags** choose **Selected branches and tags** and add only what releases run from: the production branch as a **Branch** rule, or the release tag pattern (such as `v*`) as a **Tag** rule. A tag pattern added as a branch rule lets a branch of that name in. A required reviewer makes each publish wait for one approval; for a person working alone, leave **Prevent self-review** off. Turn **Allow administrators to bypass configured protection rules** off (it is on by default, and lets an admin skip the reviewer). In a private repo the branch and tag rules need a paid GitHub plan (Pro, Team or Enterprise) and required reviewers need Enterprise; without the tag or branch rule this lock does not hold, because a branch's copy of the workflow can name the environment too, so say so and stop there. The publish job names it with `environment: <name>`, and no other job does. GitHub creates an environment with no rules the first time a job names one, so check the rules even when it is already listed.
   - **The environment on each package's trusted publisher** (`--env <name>` on the script in step 5, or the **Environment** field on the website): npm then gives a token only to a run inside that environment. This is the part that closes the gap, and it is set per package: in a repo with many packages that is one change for each, so say the number before the owner decides. Change it after one release has published through the environment, and run no release in between.
   - **A tag ruleset**, when a pushed tag starts the release (the repo's **Settings** → **Rules** → **Rulesets**, target **Tag**, the release tag pattern): **Restrict creations**, **Restrict updates** and **Restrict deletions**, with only the people who release on the bypass list.

   What it does not stop, and the owner hears this before deciding: the agents work through the owner's GitHub sign-in, so when the owner is the admin, the reviewer and on the tag bypass list, a session can push the tag and approve the run. The approval is then a second, deliberate step, not a wall against a steered agent; a reviewer the agents cannot act as (a second account, with **Prevent self-review** on) is one. Someone with admin access can also change the settings back. The "commit is on the production branch" check lives in the tagged commit's own copy of the workflow, so the approver checks the run's commit before approving. The setup guide `release-train.md` has the branch rules that go with it.

## Check it worked

`npm view <name> version` prints the version you just released, for each package. On the package's npm page, the version shows a provenance badge when it came from a public repo through trusted publishing.

## Common errors

- **`E429` or `Too Many Requests` while publishing, or the account is locked:** too many packages went out too fast. Stop publishing. Wait and try again later in batches of 9 at the pace above; if the account stays locked, the owner contacts npm support at https://www.npmjs.com/support. Don't retry in a loop: every attempt makes it worse.
- **A release published some packages and then failed:** nothing is lost. Fix the cause and run the batch script again: it skips every version already on npm and publishes only the rest. Never bump versions again to "retry".
- **`E404` or `Not found` on the first publish from GitHub Actions:** the package doesn't exist on npm yet, so trusted publishing can't publish it. Do part B for it.
- **The trusted publisher stopped working, or can't be edited:** it never completed a publish within 2 days and expired. Delete it in the package's settings, add it again, and publish within 2 days.
- **A provenance error mentioning the repository:** `repository.url` in the package's `package.json` doesn't exactly match the GitHub repo, or the repo is private. Fix the field (step 3); provenance is not available from a private repo.
- **`E402` or `You must sign up for private packages`:** a scoped package without `"publishConfig": { "access": "public" }`. Add it (step 3).
- **`Unknown command: "trust"`:** npm is older than 11.15.0. Run `npm install -g npm@latest`, then try again.

*Stuck? BEhive Tech can help: https://www.behivetech.com/contact*
