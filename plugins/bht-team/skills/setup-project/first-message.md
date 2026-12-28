# The message that shows what was read

Read this when you write the message of section 2 of `SKILL.md`: its example, and what to add when git, Node or the package manager did not answer.

```text
I read this from the repo:
  packageManager     npm                  package-lock.json
  commands.test      npm test             package.json scripts
  commands.lint      npm run lint         package.json scripts
  commands.build     npm run build        package.json scripts
  codeHost, tracker  github               the origin remote
  branches.base      main                 the default branch
  github             gh                   the gh command answers
  e2e                none                 no end-to-end tool in the dependencies
Not found, so skipped unless you name one: commands.typecheck, commands.format.
Is this right?
```

When no GitHub access answered, add one line and ask it with the same message: "I found no access to GitHub in this session: the `gh` command, a GitHub connector, or the extras plugin's server. Which does the team use?" Leave `github` out of the profile when they do not know.

- When git, Node or the package manager did not answer, or git has no email, add one line for each to the same message, saying what stops without it: without git, no branch or commit; without git's name and email, no commit; without Node or the package manager, the agents cannot install the repo's dependencies or run its tests, lint and build, and a new repo's starter cannot run.
- When the repo has a `package.json` and no Node pin, or a pin below the team's Node, add one line: the team sets repos up for the Node named in `ci-cd-standards`, and the proposal in section 6 of `SKILL.md` will include pinning it.
- When `node --version` prints below that major, say that too, and that `guides/dev-tools.md` has the steps to move.
- Say it with its consequence when the house style's `styling` group is on, which it is until section 4 of `SKILL.md` says otherwise: the blocks builder (`frontend-standards`, "Blocks") needs that Node, so a computer on an older one passes setup, and the builder is not supported there.
- Then offer to walk them through installing it now, with the setup-guides skill's `guides/dev-tools.md`.
- On a yes, walk them through it and run the version check again; on a no, go on, and name what is still missing when setup ends.
- Setup itself never waits on them.
- Reason: the plugin runs without these tools, but the work does not, and the person should hear it now rather than from the first issue that fails.
