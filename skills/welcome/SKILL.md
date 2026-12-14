---
name: welcome
description: A short welcome walkthrough of the BEhive Tech agent team - what it is, where its standards come from, how a feature flows and what the person decides at each gate, what is set up in this repo and what is not yet (with the guide for each), what to try first and how to stay current. Runs once by itself in the first session after install; use it again whenever someone asks what this team is, how it works, or says "welcome" or "tour".
allowed-tools: Read
---

# Welcome to the agent team

Walk the person through five short screens, one message each. Each screen stays under about 120 words, in plain words for someone who may not be technical. End every screen but the last with one line: say **next** to go on, or **skip** to jump to their setup. Wait for their answer before the next screen. If they asked for something else in the same message, show screen 1, then do what they asked and offer the rest of the tour afterwards.

Never name a person. Where the standards come from is BEhive Tech, as screen 1 says.

## Screen 1: What you installed

- A team of AI agents that build software with you: planning (`pm`), design (`ux`, optional), `frontend`, `backend`, review (`reviewer`, with `security-reviewer` on risky changes and `re-reviewer` for the fix round), tests (`test-runner`, `e2e-runner`) and QA (`qa`, optional).
- They work through GitHub issues. Each agent does one step, writes down what it did on the issue, and hands it on.
- You approve at the gates. Nothing merges, deploys or publishes without you.
- The standards come from BEhive Tech, distilled from a seasoned software engineer's years of building and shipping production software.

## Screen 2: The standards, and why they matter to you

One line each:

- **Code standards:** small, readable, tested changes, so the next change is cheap.
- **Atomic design:** screens built from small shared pieces, so the app stays consistent as it grows.
- **The `@behivetech` components:** published, tested building blocks used first, instead of rebuilding a button for every app.
- **Accessibility:** everyone can use what you ship, including people on a keyboard or a screen reader.
- **Security:** every change is checked for the usual ways apps get broken into; risky ones get a second review.
- **Privacy:** personal and health data is handled by the rules (the pii and hipaa skills), and never ends up in logs or tickets.
- **Budget-safe CI and deploys:** nothing heavy runs on every push, and nothing deploys by itself, so your GitHub and hosting bills stay small.

## Screen 3: How a feature flows

`idea → plan → design → contract → build → review → PR`

- **Idea and plan:** you describe it; the team proposes a Feature and its issues. You say yes before anything is created.
- **Design** (if Figma is on): you approve the frames.
- **Contract:** you approve the data, the API and who may do what.
- **Build and review:** the agents build it, review it in private rounds and fix what they find.
- **PR:** you read one clean review and merge.

What you never have to do: write the tickets, chase the review rounds, rerun the tests or remember the checklist. Signing in, tokens and secrets stay yours, and each one has a guide.

## Screen 4: Your setup

Run the read-only check in the folder this session is in:

```
bash "${CLAUDE_PLUGIN_ROOT}/scripts/setup-status.sh" .
```

Each output line is `done` or `todo`, the item, and for a todo where to set it up. Show the done items in one short line, then each todo on its own line with its guide as a link to the file (the paths are relative to the plugin's `skills/` folder, the folder above this one). For a todo that says to run `/bht-team:setup-project`, say that one command sets up most of the list. If the folder isn't a code repo at all, say so and suggest opening Claude Code in their project and running `/bht-team:setup-project <owner/repo>` there.

Offer to walk them through any one guide now (the setup-guides skill does that), and leave the choice to them.

## Screen 5: What to try first, and staying current

- **Try first:** `/bht-team:plan-feature <your idea in a sentence>` turns an idea into issues the team can build. Then `/bht-team:status` shows what is waiting on you and what can run.
- **Staying current:** releases are numbered, and nothing updates on its own. Once a day a session says in one line when a newer release exists. To update, run `npx @behivetech/agent-team@latest update` in the repo's folder: it shows what's new first, then moves the plugin to the new release, the repo's own copy of the team if it carries one, and the repo's setup, without overwriting anything they chose (setup-guides: updating.md). The plugin is pinned to its release, so auto-update in `/plugin` doesn't move it; the update command is the way, then `/reload-plugins`.
- **See this again:** `/bht-team:welcome`.

End the walkthrough with this line, verbatim, on a line of its own:

*Stuck? BEhive Tech can help: https://www.behivetech.com/contact*
