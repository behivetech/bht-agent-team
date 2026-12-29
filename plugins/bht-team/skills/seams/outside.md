# What the seams leave to other steps

Read this when a step touches GitHub and you are not sure whether it is an operation: setup's labels and board, the owner's kind and the issue types, the second opinion, a component proposal, plain git, or the sync workflow.

## What is outside the seams

These touch GitHub today and are not operations. Each stays where it is.

- **Setup.** Creating the labels and listing or creating a board happen once, in the setup conversation, and its commands stay there.
- **The owner's kind and the issue types.** Both are read inside the GitHub implementation on each planning run (`github-tracker.md`).
- **The second opinion.** Asking a second reviewer and reading its findings from a pull request belong to the second-opinion step, which exists only where its tool does. Its GitHub calls are at the end of `github-code-host.md`. The one file about it that sits in this skill's folder, `codex-app.md`, is the reviewer's own procedure for the Codex GitHub App, kept here only so the reviewer can load it by name; it is not an operation of the seams.
- **Component proposals.** A proposal is filed on the plugin's own repository, which is on GitHub whatever the team's tracker is. The call is at the end of `github-tracker.md`.
- **Git.** See `code-host.md` (What git does is not in the seam).
- **The sync workflow.** `place-on-board` through the server may start a workflow in the repo. That is inside the server's implementation of the operation and not an operation of its own.
