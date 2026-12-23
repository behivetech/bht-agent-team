# Updating the agent team

## What it is

The agent team is released in numbered versions, like 1.2.0. Each release comes with a short note, in plain words, on what changed and whether you need to do anything afterwards. An update replaces the team's agents, skills and hooks on your computer with the newer ones; setup then refreshes your repo without changing anything you chose.

## Why you need it

Releases fix mistakes the agents were making and add what people asked for. Nothing updates on its own, so a working setup never changes under you in the middle of a job.

## Steps

1. Finish or pause what the agents are doing. An update is safe at any time, but the new version loads when Claude Code restarts.
2. In a terminal, see how the team's marketplace was added:
   ```
   claude plugin marketplace list
   ```
   Find `bht-agent-team`. If its source ends in `#v` and a number, such as `#v2.0.0`, it is pinned to that release (the local Claude Code guide adds it that way). Otherwise it follows the repository.
3. **Pinned to a release:** an update reads the same release again, so move the marketplace to the new one. Replace `<new>` with the newest number in the changelog. Removing the marketplace can uninstall its plugins, which is why the last command installs again:
   ```
   claude plugin marketplace remove bht-agent-team
   ```
   ```
   claude plugin marketplace add behivetech/bht-agent-team#v<new>
   ```
   ```
   claude plugin install bht-team@bht-agent-team
   ```
   If you also had the optional extras plugin, install it again too:
   ```
   claude plugin install bht-team-extras@bht-agent-team
   ```
   **Not pinned:** refresh the marketplace, then update in place (and `bht-team-extras@bht-agent-team` the same way when you have it):
   ```
   claude plugin marketplace update bht-agent-team
   ```
   ```
   claude plugin update bht-team@bht-agent-team
   ```
4. Read the release notes in the changelog (https://github.com/behivetech/bht-agent-team/blob/main/CHANGELOG.md) for every release newer than yours. A line starting **After updating:** tells you if a release needs something from you.
5. Restart Claude Code: close the session and start a new one. In the terminal, `/reload-plugins` in an open session does the same; the VS Code extension has no such command.
6. If a release added sections to `CLAUDE.md` or keys to the profile, run `/bht-team:setup-project <owner>/<repo> --refresh` in a session (`/bht-setup-project` in a repo with its own copy of the team). It asks about each new one, with its guide.
7. Repeat step 6 in each other repo that uses the team. The plugin itself is already updated; the later runs only refresh each repo.

**If you set the team up with the optional extras plugin** (`bht-team-extras`, which also makes a repo's own copy of the team for cloud sessions): its README says how to update that setup and the copy.

## Check it worked

In a terminal, this lists the plugin with the version you now have; it matches the newest heading in the changelog:

```
claude plugin list
```

Then, in a new session, type `/bht-team:` and pause: the team's commands are listed as before.

## Common errors

- **`Plugin "bht-team" not found`**: the plugin isn't installed on this computer, or it came from another marketplace. Install it as in the local Claude Code guide (`local-claude.md`), steps 8 to 10.
- **The update says it is already at the newest version** right after a release: the marketplace is pinned to a release, and an update reads that release again. Move it as in step 3.
- **The session still shows the old behavior:** Claude Code loads plugins when it starts. Start a new session, or run `/reload-plugins` in the terminal.
- **The update says it is already at the latest version, but the plugin is behind the repository:** Claude Code gives an install a new copy only when the version number changes, so commits made after a release do not arrive with an update. To take them, run `claude plugin marketplace update bht-agent-team`, then `claude plugin uninstall bht-team@bht-agent-team --keep-data` and `claude plugin install bht-team@bht-agent-team`; `--keep-data` keeps what the plugin saved. Give `--scope` the scope it was installed at when that is not `user`.
- **A cloud session still runs the old team:** the repo's own copy wasn't made again, committed and pushed, or the cloud environment hasn't picked up the push yet.

*Stuck? BEhive Tech can help: https://www.behivetech.com/contact*
