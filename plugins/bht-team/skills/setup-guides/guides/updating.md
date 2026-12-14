# Updating the agent team

## What it is

The agent team is released in numbered versions, like 1.2.0. Each release comes with a short note, in plain words, on what changed and whether you need to do anything afterwards. An update replaces the team's agents, skills and hooks on your computer with the newer ones; setup then refreshes your repo without changing anything you chose.

## Why you need it

Releases fix mistakes the agents were making and add what people asked for. Nothing updates on its own unless you turn on auto-update for the marketplace in `/plugin`, so a working setup never changes under you in the middle of a job.

## Steps

1. Finish or pause what the agents are doing. An update is safe at any time, but the new version loads when Claude Code restarts.
2. In a Claude Code session, type `/plugin`, open the installed plugins, choose **bht-team** and update it. Or, in a terminal:
   ```
   claude plugin update bht-team@bht-agent-team
   ```
3. Read the release notes in the changelog (https://github.com/behivetech/bht-agent-team/blob/main/CHANGELOG.md) for every release newer than yours. A line starting **After updating:** tells you if a release needs something from you.
4. Restart Claude Code, or type `/reload-plugins` in an open session.
5. If a release added sections to `CLAUDE.md` or keys to the profile, run `/bht-team:setup-project <owner>/<repo> --refresh` in a session (`/bht-setup-project` in a repo with its own copy of the team). It asks about each new one, with its guide.
6. Repeat step 5 in each other repo that uses the team. The plugin itself is already updated; the later runs only refresh each repo.

**If you set the team up with the optional extras plugin** (`bht-team-extras`, which also makes a repo's own copy of the team for cloud sessions): its README says how to update that setup and the copy.

## Check it worked

In a terminal, this lists the plugin with the version you now have; it matches the newest heading in the changelog:

```
claude plugin list
```

Then, in a new session, type `/bht-team:` and pause: the team's commands are listed as before.

## Common errors

- **`Plugin "bht-team" not found`**: the plugin isn't installed on this computer, or it came from another marketplace. Install it as in the local Claude Code guide (`local-claude.md`), steps 8 to 10.
- **The update says it is already at the newest version** right after a release: Claude Code reads the marketplace again first. Run `claude plugin marketplace update bht-agent-team`, then update again.
- **The session still shows the old behaviour:** Claude Code loads plugins when it starts. Restart it, or run `/reload-plugins`.
- **A cloud session still runs the old team:** the repo's own copy wasn't made again, committed and pushed, or the cloud environment hasn't picked up the push yet.

*Stuck? BEhive Tech can help: https://www.behivetech.com/contact*
