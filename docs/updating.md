# Updating, staying on version 2, and releasing

## Updating

Releases are versioned (`version` in each plugin's `plugins/<plugin>/.claude-plugin/plugin.json`, a `v<version>` tag, and an entry in `CHANGELOG.md` that says in plain words what changed and whether anything is needed afterwards). Nothing updates on its own. Before you move to a new major release (3.0.0 after 2.x), read its changelog entry: it says what to do after updating.

How you update depends on how you installed:

- **From Anthropic's plugin directory** (once the plugin is listed there): the directory serves each new version once it is published, and Claude Code loads it as a synced plugin. There is nothing to run; the changelog still says what to do after a major.
- **From this marketplace, pinned to a release tag** (`#v3.0.1`, as the README's Install section adds it): move the marketplace to the new tag by hand. Claude Code can't move a pinned marketplace in place, and `claude plugin update` reads the same tag again:

  ```
  claude plugin marketplace remove bht-agent-team
  claude plugin marketplace add behivetech/bht-agent-team#v<version>
  claude plugin install bht-team@bht-agent-team
  ```

  Removing a marketplace can uninstall its plugins, which is why the last command installs again; install `bht-team-extras@bht-agent-team` again too if you had it. Start a new Claude Code session (in the terminal, `/reload-plugins` does the same; the VS Code extension has no such command), then run `/bht-team:setup-project <owner>/<repo> --refresh` in each repo when the release added settings. The setup guide `updating.md` (`/bht-team:setup-guides`) walks an owner through it with checks.
- **With the extras plugin's installer**, an optional shortcut that needs Node:

  ```
  npx @behivetech/agent-team@<version> update
  ```

  Name the exact version, after the checks in "Run the installer pinned, after checking where it came from" below. Run it in a repo that uses the team. It shows the changelog entries newer than the release you have, then moves the marketplace to the new release's tag (it removes the `bht-agent-team` marketplace and adds it back at `v<version>`) and installs `bht-team` from it. It installs `bht-team-extras` again only when that plugin was installed before the move; on a computer with the core plugin alone it leaves the extras out and says so. An extras plugin that was installed but turned off is installed again and then turned off again with `claude plugin disable`, since installing turns a plugin on; if that fails, update says so and gives the command. When Claude Code's plugin list cannot be read, update cannot tell whether you had the extras: it leaves them out and says to install them yourself if you did. Last it refreshes the repo's setup: then labels, templates, the GitHub Project sync workflow only where the repo already has it, and missing CLAUDE.md sections, never a value you set. The repo's changes go on a new branch (`bht/agent-team-setup-<version>`, or `--branch <name>`) as one commit and one pull request into the base branch (`--base <name>`, else `branches.base`, else GitHub's default branch, with init's dev-branch question; you must be on it), the way `init` does. It asks once, naming the branch and the pull request (`--yes` skips the question), and then opens the pull request without a second question, stops before writing anything if tracked files in `.claude/`, `.github/`, `CLAUDE.md`, `.mcp.json` or `.prettierignore` have uncommitted changes (a new, uncommitted `.mcp.json` or `.prettierignore` counts too), leaves no branch behind when nothing changes, and returns you to the base branch (when a step fails partway it leaves you on the new branch and says what to do). It commits only the files the refresh changed. A repo with a copy made by the old vendor script is not refreshed: `update` stops, changes nothing and points to `init` (see below). The refresh needs a signed-in `gh`, so without one update stops before changing anything and tells you how to sign in.
- **A repo with its own copy** (from `init`, which installs no plugin: it copies the files of both plugins, core and extras, into the repo's `.claude/` folder) updates with `npx @behivetech/agent-team@<version> init --update` instead: it shows every change, replaces the team's own files with the new release's (files of yours stay as they are), removes the ones the release dropped, and opens a pull request; `update` points such a repo there and changes nothing.

### Run the installer pinned, after checking where it came from

`npx` runs whatever npm serves at that moment, and `--dry-run` runs the downloaded code too (it only tells the installer not to write). So no command in this repository names `@latest`, or no version at all: `@latest` can even be older than the copy you are updating, and it trusts the registry's answer of the moment. Pick an exact version, check it, and run it pinned:

1. **Pick `<version>`:** the newest tag `v<version>` on `main` of this repository (`git ls-remote --tags https://github.com/behivetech/bht-agent-team`, or the releases page), at or above the version you have (`.claude/bht/manifest.json` in a repo's own copy, or the plugin's version).
2. **Check the tag is on `main`.** In a checkout of this repository: `git fetch --no-tags origin +refs/heads/main:refs/remotes/origin/main +refs/tags/v<version>:refs/tags/v<version>`, then `git merge-base --is-ancestor refs/tags/v<version>^{commit} refs/remotes/origin/main` must succeed (anyone who can push can make a tag; only a merge puts a commit on `main`).
3. **Check the package.** First `npm config get @behivetech:registry`: it must print `undefined` or `https://registry.npmjs.org/`. A scope registry set in your user or global npm config, or in a repo's `.npmrc`, sends every `@behivetech` install elsewhere, and the plain `--registry` flag does not override it. Then, in a scratch folder that is not your repo: `npm init -y`, then `npm install --ignore-scripts --@behivetech:registry=https://registry.npmjs.org/ @behivetech/agent-team@<version>`, then `npm audit signatures`, which must report a verified registry signature and provenance attestation for it. `npm view --@behivetech:registry=https://registry.npmjs.org/ @behivetech/agent-team@<version> gitHead` must print the commit that `git rev-parse v<version>^{commit}` prints (the release workflow writes `gitHead` into `package.json` just before it publishes; a release from before that step prints nothing, and is checked by its tag alone).
4. **Run the one you checked, not a fresh download.** From your repo, run the binary step 3 installed, by its path in the scratch folder: `node <scratch folder>/node_modules/@behivetech/agent-team/plugins/bht-team-extras/installer/bin/agent-team.mjs update` (or `init --update` in a repo with its own copy). That is the very package whose signature you checked. The alternative is `npx --@behivetech:registry=https://registry.npmjs.org/ @behivetech/agent-team@<version> update`, after the `npm config get @behivetech:registry` check of step 3 has printed nothing or the npm registry for that repo.

A copy made by `init` records where its files came from in `.claude/bht/manifest.json`: `source.commit` (the plugin commit the installer was built from: the `gitHead` the release workflow wrote into the package, or, for a clean checkout of this repository, its HEAD) and `source.tag` when that commit carries the release tag. The reviewer holds a changed copied file to that record: with a tag `v<version>` on `main` the file must match the tag; with none, because the version in the plugin's manifest is ahead of the newest tag (a release is cut when the owner says, not when a version number changes), it must match the recorded `source.commit`, which must be on `main`. A manifest with no `source.commit` fails that check.

A marketplace install is pinned to a release tag on purpose, so Claude Code's marketplace auto-update has nothing to pull and every computer stays on the release you chose. Moving the tag is the one way to move.

## A copy made by the old vendor script

Before 3.1.0 a second tool, `vendor-into-repo.sh` (in the extras plugin's `scripts` folder), also made a repo's own copy: a `.claude/bht-team/` folder with a `VENDORED` file, agents and skills under bare names such as `reviewer` and `/work-issue`, and hook entries that run `.claude/bht-team/scripts/...`. It is gone: `npx @behivetech/agent-team@<version> init` is the one way, and its copy includes everything the script's did. A repo with the old copy moves in one pull request:

1. Run `npx @behivetech/agent-team@<version> init` in the repo (pinned, after the checks in "Run the installer pinned, after checking where it came from" above). The old copy turned the plugins off there, and init keeps those `enabledPlugins: false` entries, so it does not stop. Commit or stash uncommitted changes to `.claude/`, `.github/`, `.mcp.json` and `.prettierignore` first.
2. Read the plan. Next to the new copy it lists what it removes, in the same commit: the `.claude/bht-team/` folder, the old script's hook entries in `.claude/settings.json`, the `.claude/bht-team/mcp/bundle/` line in `.prettierignore`, and the bare-named agents and skill files the old script wrote. It removes a bare-named file only when its name is a team agent or skill and most of its lines (80% or more; the plan shows the percentage when it is not an exact match, since an older release's copy differs) are the old script's. Anything else with a team name, any other file in a team skill's folder, an entry of yours in `settings.json` that runs a script from the old folder, and `.claude/bht-profile.md` stay, listed as "Left for you to check". The server entry in `.mcp.json` is updated in place and its other keys stay, but its `env` is removed, and the plan names `BHT_CLI_ALLOWED_REPOS` and `BHT_CLI_ALLOWED_PROJECT_OWNERS` if they were set there: set them in the environment Claude Code starts from.
3. Say yes and merge the pull request. The agents and hooks load once again.

Until you do, `update` refuses such a repo and points to `init`. Anything that still names a bare agent or skill (a routine, a note in `CLAUDE.md`, a hook of yours) now uses the `bht-` name: `bht-reviewer`, `/bht-work-issue`.

## Staying on version 2

Version 2.1.0 was merged to `main` but never tagged or published, so there is no `v2.1.0` to add. Staying on version 2 means v2.0.0: the `v2.0.0` tag, or the `release/2.x` branch, which starts at v2.0.0 and gets its fixes.

Version 3.0.0 changes how a repo is set up for the team and moves the tools the plugin bundled (the installer, the MCP server and the Codex second opinion) into the optional extras plugin. Version 2 stays available on the `release/2.x` branch, which only gets security and breakage fixes. What to do depends on how you installed:

- **The plugin, added at a version 2 release tag** (`#v<version>` with a 2.x version): nothing. It stays on that tag. Don't run `update`, because it moves the plugin to the newest release.
- **The plugin, to get version 2's fixes as well:** add the marketplace at the branch instead. Removing a marketplace can uninstall its plugins, so install again afterwards:

  ```
  claude plugin marketplace remove bht-agent-team
  claude plugin marketplace add behivetech/bht-agent-team#release/2.x
  claude plugin install bht-team@bht-agent-team
  ```

  A marketplace added at a branch follows that branch, never `main`. A fix reaches you with `claude plugin marketplace update bht-agent-team`, then `claude plugin update bht-team@bht-agent-team`.
- **The update says it is already at the latest version, but the plugin is behind the repository:** Claude Code gives an install a new copy only when the version number changes, so commits made after a release do not arrive with an update. To take them, run `claude plugin marketplace update bht-agent-team`, then `claude plugin uninstall bht-team@bht-agent-team --keep-data` and `claude plugin install bht-team@bht-agent-team`; `--keep-data` keeps what the plugin saved. Give `--scope` the scope it was installed at when that is not `user`.
- **A repo's own copy** (from `init`): nothing. It changes only when you run `init --update`.

## Releasing (the owner)

1. Set the new version in `plugins/bht-team/.claude-plugin/plugin.json`, `plugins/bht-team-extras/.claude-plugin/plugin.json` and `package.json` (a test keeps them equal), and add its entry at the top of `CHANGELOG.md`, ending with an **After updating:** line.
2. Before you merge, try the real runner: open **Actions** → **Release the installer** → **Run workflow** and pick the release branch. A run started by hand only runs the tests and never publishes, whatever you pick: the publish job runs only for a pushed tag. There is nothing to tick.
3. Read OpenSSF Scorecard's result for the repository (`scorecard --repo=github.com/behivetech/bht-agent-team`, with a GitHub token in `GITHUB_AUTH_TOKEN`) and add the score, and what was left, to this version's entry in `CHANGELOG.md`, in the release's pull request. `docs/security-checks.md`, "OpenSSF Scorecard", has the command and what to record.
4. Merge.
5. Run `npm run test:release` on the merge commit. It runs `npm run test:all` the way the release runner will, with `CI=true`, `GITHUB_ACTIONS=true` and the temp folder at `/tmp` (the first release failed twice on things only those showed). Neither this nor the manual run starts by itself.
6. Tag the merge commit `v<version>` and push the tag.
7. The tag starts `.github/workflows/release-installer.yml`. Its tests run first; then the publish job waits for your approval, because it runs in the `npm-release` environment: open the run under **Actions**, select **Review deployments**, select the `npm-release` box and select **Approve and deploy**. Before you approve, check that the run's commit is on `main`: the check inside the workflow is the tagged commit's own copy, so your look is the one a branch cannot edit. A run left waiting holds the release queue, so reject a waiting run you do not want before you push a corrected tag. It then publishes `@behivetech/agent-team` to npmjs with trusted publishing. The workflow itself fails a tag whose commit is not on `main`. The npm-publishing skill has the rules, and the one-time first publish.

A fix for version 2 goes to `release/2.x`, not `main`, with a patch version (2.0.1, 2.0.2; the branch starts at v2.0.0, since 2.1.0 was never tagged or published): Claude Code gives an install a new copy only when the version changes. Nothing else lands on that branch. A `v2` tag on that branch does not publish the installer to npm once the settings below are in place: that branch's copy of the release workflow does not run in the `npm-release` environment, so npm gives it no token. The branch serves installs of the plugin from the marketplace; the installer on npm is published from `main` only.

Once the plugin is listed in Anthropic's directory, the directory follows the branch or tag the submission names and scans each new version; with auto-publish off, as proposed, a version that passes goes live only when the owner selects **Publish**; `docs/directory-submission.md` has the details.

### Who can publish (repository settings)

Only a commit on `main`, tagged by someone allowed to release, and approved, can publish. The line `environment: npm-release` in the workflow does nothing alone: a branch could carry an edited copy of the workflow. Three settings together close that, and none of them lives in a file a branch can change:

1. **A tag ruleset for `v*`** (GitHub, **Settings** → **Rules** → **Rulesets**, target **Tag**, pattern `v*`): **Restrict creations**, **Restrict updates** and **Restrict deletions**, with only the repository admin role on the bypass list. Nobody else can start a release, and a released tag cannot be moved or deleted by accident.
2. **The `npm-release` environment** (**Settings** → **Environments**): under **Deployment branches and tags** choose **Selected branches and tags** and add `v*` as a **Tag** rule. A `v*` added as a branch rule would let a branch named `v-anything` in, and **Protected branches only** would let no tag in. Add the owner as **Required reviewer** and leave **Prevent self-review** off, since the owner pushes the tag and approves the publish. Turn **Allow administrators to bypass configured protection rules** off: it is on by default, and with it an admin can skip the reviewer. An environment that GitHub created by itself (it creates one, with no rules, the first time a job names it) still needs these rules: check them even when `npm-release` is already listed.
3. **The environment on npm's trusted publisher** (npmjs.com, the package's **Settings** → **Trusted Publisher**): add the environment name `npm-release`. npm then gives a token only to a run inside that environment, which only a `v*` tag can enter and only after the approval (with the administrators' bypass off, as in step 2). Do this after one release has published through the environment, and push no tag between changing it and checking it: a run outside the environment gets no token from then on.

Also set on this repository: a ruleset on `main` that requires a pull request and blocks force pushes and deletion, with 0 required approvals (a person working alone cannot approve their own pull request). Without it, "the tagged commit is on `main`" says only that the commit was pushed there.

Once a release has published this way, turn token publishing off for the package on npmjs.com (**Settings** → **Publishing access** → **Require two-factor authentication and disallow tokens**): an npm token that can publish the package goes around every setting above.

What these settings do not stop:

- **An agent session, or anything else, that acts through the owner's GitHub sign-in.** A session that works through the owner's GitHub sign-in is the admin and the reviewer: it can push the tag and approve the run through GitHub's API. For such a session the approval is a second, deliberate step, not a wall. A reviewer the agents cannot act as (a second account, with **Prevent self-review** on) would be one; which way this repository goes is issue #99.
- **A stolen sign-in with admin access,** which can change the settings back.

They do stop a tag pushed by mistake from publishing unseen, a branch's edited copy of the workflow, and anyone with less than admin access.
