# Updating the agent team

## What it is

The agent team is released in numbered versions, like 1.2.0. Each release comes with a short note, in plain words, on what changed and whether you need to do anything afterwards. An update replaces the team's agents, skills and hooks on your computer with the newer ones, and refreshes the setup in your repo without changing anything you chose.

## Why you need it

Releases fix mistakes the agents were making and add what people asked for. Nothing updates on its own: you stay on the release you have until you run the update, so a working setup never changes under you in the middle of a job. Once a day, the first session tells you in one line when a newer release exists, and that is all it does.

## Steps

1. Finish or pause what the agents are doing. An update is safe at any time, but the new version loads when Claude Code restarts.
2. Open a terminal and go to your project's folder:
   ```
   cd path/to/your-project
   ```
3. Run the update:
   ```
   npx @behivetech/agent-team@latest update
   ```
4. Read what it prints first: the notes for every release newer than yours. A line starting **After updating:** tells you if a release needs something from you.
5. Let it finish. It moves the plugin in Claude Code to the new release, refreshes this repo's labels, templates and workflows, and adds any new section to your `CLAUDE.md` with a placeholder. It never overwrites a value you set.
6. If this repo carries its own copy of the team (it has a `.claude/bht-team` folder, for cloud sessions), the update refreshes that copy and stages it. Look at it, then commit and push:
   ```
   git status
   ```
   ```
   git commit -m "chore: update the agent team"
   ```
7. Restart Claude Code, or type `/reload-plugins` in an open session.
8. If the update added sections to `CLAUDE.md`, run `/bht-team:setup-project <owner>/<repo> --refresh` in a session (`/bht-setup-project` in a repo with its own copy from `init`). It asks about each new one, with its guide.
9. Repeat steps 2 to 8 in each other repo that uses the team. The plugin itself is already updated; the later runs only refresh each repo.

**Why there's no auto-update:** the plugin is pinned to one release, so every computer and every repo runs the same agents until you choose to move. Turning on auto-update in `/plugin` does nothing for it. The update command is the one way to move.

**If you installed the team from a plugin directory** (not with `npx @behivetech/agent-team init`): don't run the update command. It would add a second copy of the plugin, and every hook would run twice. Update the plugin in `/plugin` like any other; the daily notice stays silent for that copy.

**To stop the daily notice:** set the environment variable `BHT_TEAM_NO_UPDATE_NOTICE=1` where you start Claude Code (the environment variables guide shows where).

## Check it worked

Run this in a terminal. The second number it prints is the release you now have, and it matches the newest heading in the notes the update showed:

```
npx @behivetech/agent-team@latest --version && cat ~/.claude/bht-team/installed-version
```

Then, in a new session, type `/bht-team:` and pause: the team's commands are listed as before.

## Common errors

- **`Claude Code could not update bht-team@bht-agent-team`**: the plugin isn't installed on this computer, or the computer can't reach github.com. If it was never installed, run `npx @behivetech/agent-team init` instead.
- **`You already have the newest release this command knows about`** right after a session said a newer one exists: `npx` reused an older copy of the installer. Run it with `@latest`, exactly as in step 3.
- **`setup-project stopped: gh is not signed in to GitHub`**: the plugin is updated, but the repo's setup wasn't refreshed. Sign in (the GitHub guide, part A) and run the update again.
- **The session still shows the old behaviour:** Claude Code loads plugins when it starts. Restart it, or run `/reload-plugins`.
- **A cloud session still runs the old team:** the repo's own copy wasn't committed and pushed (step 6), or the cloud environment hasn't picked up the push yet.
- **The daily notice never appears:** it's silent when you're offline, in cloud sessions, when the variable above is set, when it already checked today, and when the plugin came from a plugin directory.

*Stuck? BEhive Tech can help: https://www.behivetech.com/contact*
