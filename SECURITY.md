# Security policy

This plugin runs hooks and scripts on your computer and acts on GitHub with your own sign-in, so we take reports about it seriously.

## Reporting a vulnerability

Please report it privately, not in a public issue:

1. Open the **Security** tab of this repository.
2. Choose **Report a vulnerability**.
3. Say what you found, how to reproduce it, and which release you were on (`version` in `plugins/bht-team/.claude-plugin/plugin.json`).

Only the maintainers can read the report. We aim to reply within 5 working days, and we'll tell you when a fix is released. Please give us the chance to release it before you share the details anywhere else.

If you can't use that form, write to us through https://www.behivetech.com/contact and say only that you have a security report; we'll arrange a private channel.

## What to report

- A hook, script, the installer or the `bht-cli` MCP server doing something on a user's computer or GitHub account that it shouldn't: running a command it was handed, writing outside the repo, getting past one of the guards the README and `docs/hooks.md` describe.
- A way for the content of an issue, a pull request or a diff to make an agent leak a secret or act outside its job.
- A secret or personal data sent somewhere the documentation doesn't name.

A problem in Claude Code itself goes to Anthropic, and one in GitHub, npm, Docker, Copilot or Codex goes to its own maintainers.

## Supported versions

| Version | Security fixes |
| --- | --- |
| 3.x | Yes: fixes go into the latest release |
| 2.x | Security and breakage fixes only, on the `release/2.x` branch |
| 1.x and older | No |

How to move to the latest release, or to stay on version 2, is in `docs/updating.md`.

## What the plugins send, and where

`PRIVACY.md` lists every network call the plugins make. Behaviour that sends data anywhere it does not name is a vulnerability: please report it as above.
