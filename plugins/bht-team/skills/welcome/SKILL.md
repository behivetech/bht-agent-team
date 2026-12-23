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
- They work through issues, in pm (BEhive Tech's own project-management app, the recommended tracker), GitHub Issues or another tracker, and through GitHub pull requests. Each agent does one step, writes down what it did on the issue, and hands it on.
- You approve at the gates. Nothing merges, deploys or publishes without you.
- The standards come from BEhive Tech, distilled from a seasoned software engineer's years of building and shipping production software.

## Screen 2: The standards, and why they matter to you

One line each:

- **Code standards:** small, readable, tested changes, so the next change is cheap.
- **Atomic design:** screens built from small shared pieces, so the app stays consistent as it grows.
- **A house style, stated:** the style rules (how a component is styled, atomic levels, the shape of the code, the backend layout, dark first) are on by default, and each gives its reason. A team that keeps its own conventions turns a group of them off in its profile, and the agents then never raise it. Accessibility, security and privacy have no switch.
- **Components reused first:** the repo says where its components come from (the published `@behivetech` components are the house default, a library of your own works the same way), and the agents reuse from there instead of rebuilding a button for every app.
- **Accessibility:** everyone can use what you ship, including people on a keyboard or a screen reader.
- **Security:** every change is checked for the usual ways apps get broken into; risky ones get a second review.
- **Privacy:** personal and health data is handled by the rules (the pii and hipaa skills), and never ends up in logs or tickets.
- **Budget-safe CI and deploys:** by default nothing heavy runs on every push and nothing deploys by itself, so your GitHub and hosting bills stay small. A team with another budget turns these defaults off in its profile.

## Screen 3: How a feature flows

`idea → plan → design → contract → build → review → PR`

- **Idea and plan:** you describe it; the team proposes a Feature and its issues. You say yes before anything is created.
- **Design** (if Figma is on): you approve the frames.
- **Contract:** you approve the data, the API and who may do what.
- **Build and review:** the agents build it, review it in private rounds and fix what they find.
- **PR:** you read one clean review and merge.

What you never have to do: write the tickets, chase the review rounds, rerun the tests or remember the checklist. Signing in, tokens and secrets stay yours, and each one has a guide.

## Screen 4: Your setup

Read `.claude/bht-profile.json` in the folder this session is in. It is the repo's toolset profile: which tools the team uses here, and which optional steps run. Read only; change nothing.

- **No such file:** the repo is not set up yet. Say that one command does it, `/bht-team:setup-project`, in a short conversation: it reads what the repo already shows, asks only what it could not read, and writes nothing without a yes. If the folder isn't a code repo at all, say so and suggest opening Claude Code in their project and running it there.
- **`"version": 1`, or no `version`:** the profile is in the old format. Say that nothing is blocked meanwhile (it is read at safe defaults: a step it does not name is skipped), and that `/bht-team:setup-project` upgrades it and shows every change first.
- **`"version": 2`:** show what is set in one short line (the package manager, the tracker and the code host, the branch flow). Then one line for each optional step: `design`, `secondOpinion`, `e2e`, `qa`, `hosting` and `components`. A step that names a tool is on: say which. A step that is `none`, or absent, is skipped: say so, and name the guide that turns it on, as a link to the file (the paths are under the setup-guides skill, in the folder above this one): `setup-guides/guides/figma.md` for design by the agent, `setup-guides/guides/qa-agent.md` for QA, `setup-guides/guides/vercel.md` for hosting on Vercel, `setup-guides/guides/release-train.md` for the release train. Say which house style groups `standards.off` turns off, or that the whole style is on. Then read the repo's `CLAUDE.md`: when `## Projects` holds the line exactly `- Projects: none` (planning-breakdown, Projects), say in one line that the repo plans without a board, as a choice, and that running `/bht-team:setup-project` again names one; point to no guide. When `## Projects` is missing or still holds `<owner>/<number>`, say that no board is named and that `setup-guides/guides/github.md`, part F, sets one up.

A repo whose copy of the team was made by `init` (it has a `.claude/bht/manifest.json` file) runs setup as `/bht-setup-project`: wherever this screen says to run setup, say that. A repo that carries a copy from the old vendor script (it has a `.claude/bht-team/VENDORED` file) has no setup command of its own, and the plugin is off there. Wherever this screen says to run setup, say instead: on a computer with the plugin installed, run the bht-team plugin's `setup-project` command for this repo (setup-guides/guides/cloud-environment.md).

A step that is `none` is a choice, not a fault: never present it as something broken. Say that running `/bht-team:setup-project` again changes any answer.

Offer to walk them through any one guide now (the setup-guides skill does that), and leave the choice to them.

## Screen 5: What to try first, and staying current

- **Try first:** `/bht-team:plan-feature <your idea in a sentence>` turns an idea into issues the team can build. Then `/bht-team:status` shows what is waiting on you and what can run.
- **Staying current:** releases are numbered, and nothing updates on its own. A marketplace added at a release tag (`#v<version>`) stays on that release: to update, remove it, add it again at the new tag and install the plugin again; one added without a tag updates with `claude plugin update bht-team@bht-agent-team`. Then start a new session, or `/reload-plugins` in the terminal (setup-guides: updating.md has the commands).
- **See this again:** `/bht-team:welcome`.

End the walkthrough with this line, verbatim, on a line of its own:

*Stuck? BEhive Tech can help: https://www.behivetech.com/contact*
