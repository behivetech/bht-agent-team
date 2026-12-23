# Claude Code on your own computer

## What it is

Claude Code is the Claude that can read and change the code in a folder on your computer and run commands there. You can use it three ways, all signed in with the same Claude account: the **Claude desktop app** (its **Code** tab), the **VS Code extension**, or the **CLI** (a command you type in a terminal). They share the same settings and plugins on one computer, so you can pick whichever you like and switch later.

## Why you need it

The agent team runs inside Claude Code. A local session can do things a cloud session can't: use `gh` with your own sign-in (including GitHub Projects), open your browser, and work on files that aren't pushed yet. Planning and the first setup run best locally.

## Steps

**The desktop app (easiest, start here)**

1. Download the Claude app from https://claude.ai/download and install it like any other app.
2. Open it and sign in with your Claude account. Claude Code needs a paid Claude plan (or an Anthropic Console account); the sign-in page tells you if yours doesn't include it.
3. Click the **Code** tab, choose to work on a local folder, and pick your project's folder (the one with `package.json` in it).

**Or the VS Code extension**

4. In VS Code, open the **Extensions** view, search for **Claude Code**, and install the one published by **Anthropic**.
5. Click the Claude icon that appears, sign in when asked, and open your project's folder in VS Code.

**Or the CLI**

6. Install the Claude Code CLI by following Anthropic's own instructions for your system: <https://code.claude.com/docs/en/setup>.
7. Go to your project's folder (`cd path/to/your-project`) and run `claude`. Sign in when it asks.

**Then add the agent team (once per computer)**

Skip steps 8 to 10 in a repo that carries its own copy of the team (it has a `.claude/bht/manifest.json` file; a copy from the old vendor script, with `.claude/bht-team/VENDORED`, moves to `init` first: docs/updating.md has the steps). There the team is already in the repo, and its commands have no `bht-team:` prefix: `/bht-work-issue`, `/bht-plan-feature`, `/bht-status`.

8. In a Claude Code session (any of the three), type these two commands, one at a time. The `#v<version>` part pins the team to one release; replace `<version>` with the newest number in the changelog, such as `#v2.0.0`.
   ```
   /plugin marketplace add behivetech/bht-agent-team#v<version>
   ```
   ```
   /plugin install bht-team@bht-agent-team
   ```
9. Close and reopen the session. In the terminal, `/reload-plugins` does the same; the VS Code extension has no such command.
10. If this repo hasn't been set up for the team yet, run `/bht-team:setup-project <owner>/<repo>` (`/bht-setup-project` in a repo with its own copy from `init`).

## Check it worked

In a session in your project's folder, type `/bht-team:` and pause (in a repo with its own copy, type `/work` instead). A list of the team's commands should appear: `plan-feature`, `work-issue`, `status` and the rest. Then ask "which agents do you have?" and you should see `bht-team:pm`, `bht-team:ux`, `bht-team:frontend` and the others.

## Common errors

- **`command not found: claude`** after installing the CLI: open a new terminal window so it picks up the new command. If it still fails, run the install line again and read its last lines; they say which folder to add to your PATH.
- **The Code tab isn't there:** update the desktop app (it updates itself on restart), and check that your plan includes Claude Code.
- **`/bht-team:` shows nothing:** the plugin isn't installed or not loaded yet. Run `/plugin`, check that **bht-team** is listed and enabled, then start a new session (or `/reload-plugins` in the terminal).
- **`Failed to clone marketplace`** or a 404 when adding the marketplace: check the spelling `behivetech/bht-agent-team`, and that your computer can reach github.com.
- **It keeps asking permission for every command:** that's the safe default. Answer **Yes, and don't ask again** for commands you trust, such as your test and lint commands.

*Stuck? BEhive Tech can help: https://www.behivetech.com/contact*
