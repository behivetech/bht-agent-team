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

  Removing a marketplace can uninstall its plugins, which is why the last command installs again; install `bht-team-extras@bht-agent-team` again too if you had it. Restart Claude Code or run `/reload-plugins`, then run `/bht-team:setup-project <owner>/<repo> --refresh` in each repo when the release added settings. The setup guide `updating.md` (`/bht-team:setup-guides`) walks an owner through it with checks.
- **With the extras plugin's installer**, an optional shortcut that needs Node:

  ```
  npx @behivetech/agent-team@latest update
  ```

  Run it in a repo that uses the team. It shows the changelog entries newer than the release you have, then moves the marketplace to the new release's tag (it removes the `bht-agent-team` marketplace and adds it back at `v<version>`) and installs `bht-team` from it. It installs `bht-team-extras` again only when that plugin was installed before the move; on a computer with the core plugin alone it leaves the extras out and says so. An extras plugin that was installed but turned off is installed again and then turned off again with `claude plugin disable`, since installing turns a plugin on; if that fails, update says so and gives the command. When Claude Code's plugin list cannot be read, update cannot tell whether you had the extras: it leaves them out and says to install them yourself if you did. Last it refreshes the repo's setup: where the repo carries a copy made by the old vendor script it says so and leaves that copy alone (see below), then labels, templates, the GitHub Project sync workflow only where the repo already has it, and missing CLAUDE.md sections, never a value you set. The repo's changes go on a new branch (`bht/agent-team-setup-<version>`, or `--branch <name>`) as one commit and one pull request into the base branch (`--base <name>`, else `branches.base`, else GitHub's default branch, with init's dev-branch question; you must be on it), the way `init` does. It asks once, naming the branch and the pull request (`--yes` skips the question), and then opens the pull request without a second question, stops before writing anything if tracked files in `.claude/`, `.github/` or `CLAUDE.md` have uncommitted changes, leaves no branch behind when nothing changes, and returns you to the base branch (when a step fails partway it leaves you on the new branch and says what to do). It commits only the files the refresh changed. The refresh needs a signed-in `gh`, so without one update stops before changing anything and tells you how to sign in.
- **A repo with its own copy** (from `init`, which installs no plugin: it copies the files of both plugins, core and extras, into the repo's `.claude/` folder) updates with `npx @behivetech/agent-team@latest init --update` instead: it shows every change, replaces the team's own files with the new release's (files of yours stay as they are), removes the ones the release dropped, and opens a pull request; `update` points such a repo there and changes nothing.

A marketplace install is pinned to a release tag on purpose, so Claude Code's marketplace auto-update has nothing to pull and every computer stays on the release you chose. Moving the tag is the one way to move.

## A copy made by the old vendor script

Before 3.1.0 a second tool, `vendor-into-repo.sh` (in the extras plugin's `scripts` folder), also made a repo's own copy (a `.claude/bht-team/` folder with a `VENDORED` file, agents and skills under bare names such as `reviewer` and `/work-issue`). It is gone: `npx @behivetech/agent-team init` is the one way, and its copy includes everything the script's did. A repo with the old copy moves to `init` once:

1. Run `npx @behivetech/agent-team@latest init` in the repo (the old copy already turned the plugins off there, so init does not stop). Merge its pull request.
2. In a second pull request, delete the old copy: the `.claude/bht-team/` folder, the agents and skills it put in `.claude/agents/` and `.claude/skills/` under bare names (not the repo's own), its hook entries in `.claude/settings.json` (the ones that run `.claude/bht-team/scripts/...`) and the `.claude/bht-team/mcp/bundle/` line in `.prettierignore`. Until then the agents and hooks load twice. init's copy points `.mcp.json` at its own server; it replaces the old entry.

Anything that still names a bare agent or skill (a routine, a note in `CLAUDE.md`) now uses the `bht-` name: `bht-reviewer`, `/bht-work-issue`.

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
- **A repo's own copy** (from `init`): nothing. It changes only when you run `init --update`.

## Releasing (the owner)

1. Set the new version in `plugins/bht-team/.claude-plugin/plugin.json`, `plugins/bht-team-extras/.claude-plugin/plugin.json` and `package.json` (a test keeps them equal), and add its entry at the top of `CHANGELOG.md`, ending with an **After updating:** line.
2. Merge. To try the real runner before the merge or any tag, open **Actions** → **Release the installer** → **Run workflow**, pick the branch and leave **Only run the tests** ticked: a run started by hand only runs the tests and never publishes.
3. Before you tag, run `npm run test:release` on the merge commit. It runs `npm run test:all` the way the release runner will, with `CI=true`, `GITHUB_ACTIONS=true` and the temp folder at `/tmp` (the first release failed twice on things only those showed). Neither this nor the manual run starts by itself.
4. Tag the merge commit `v<version>` and push the tag.
5. The tag starts `.github/workflows/release-installer.yml`, which publishes `@behivetech/agent-team` to npmjs with trusted publishing. The npm-publishing skill has the rules, and the one-time first publish.

A fix for version 2 goes to `release/2.x`, not `main`, with a patch version (2.0.1, 2.0.2; the branch starts at v2.0.0, since 2.1.0 was never tagged or published): Claude Code gives an install a new copy only when the version changes. Nothing else lands on that branch.

Once the plugin is listed in Anthropic's directory, the directory follows the branch or tag the submission names and scans each new version; with auto-publish off, as proposed, a version that passes goes live only when the owner selects **Publish**; `docs/directory-submission.md` has the details.
