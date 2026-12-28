# Boards and the repo's project map

Read this when you plan, create or place issues in a repo, read the repo's CLAUDE.md `## Projects` section, meet the line `- Projects: none`, or decide which board an issue belongs on.

## Projects

A board is a view over issues, for people. On GitHub it is a Project, which can draw on any repo, so a monorepo's issues can be spread across several. A board is optional: no agent reads one, so planning never waits on one.

The repo's CLAUDE.md holds the map under `## Projects`: each project's name, its `owner/number` (from its address), which modules or paths it covers, and the milestone names in use. Read it first and place work only where it says.

- **`Projects: none` is a choice.** This is the one definition of the marker: a line under `## Projects` that is exactly `- Projects: none`, with nothing before or after it on the line; any other text (`- Projects: none-yet`) is not the choice. The repo then plans without a board: place nothing, say nothing about it, and never point to a guide as if something were missing. It is read like `Component registry: off`, as an answer.
- **No board named, plan anyway.** When the section is missing, or still holds the template's placeholder, the repo names no board. Say so once, in one line ("This repo names no board, so nothing is placed on one"), and go on: do not stop and do not ask. Never guess a board from the owner's list of Projects. The owner names one in `## Projects` whenever they want one (setup-project writes it), and planning places new issues from then on.
- **Placement is `place-on-board`**, an optional operation of the seams skill: one call per board per batch, at most 100 issues, with the board fields to set on every issue (such as `Status: Todo`). With the extras server it works in every session; without it, it runs through `gh` on a computer. Anywhere else it cannot be done, so it is skipped, and your report lists the issues, the board they belong on and how to place them later: from a session on a computer where `gh` is signed in with the `project` scope, with the extras plugin, or by hand on the board. It is never skipped silently, and a skipped placement never stops planning.

- A common shape is one project per module, a shared project for the platform work no single module owns (auth, roles and permissions, the app shell, shared data several modules use), and a repo project for the rest (tooling, docs, CI). If two modules need something, it is shared work and the modules depend on it. Follow the shape the section describes, not this one.
- Every issue in the tree goes in the same project as its Epic. A shared issue that a module waits on is linked from the module's issue with a `Blocked by` line; it is not moved.
- When the repo names boards and the work fits none of them (a new module, for instance), say so and ask the owner; a new project is created by the owner.
