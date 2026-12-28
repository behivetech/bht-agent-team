# Running setup again

Read this when the profile is already version 2, or the person runs setup again or with `--refresh`: what to read, compare, ask and write the second time.

## Running it again

On a version 2 profile, read the repo as in section 1 of `SKILL.md` and compare:

- **Missing keys:** propose what the repo shows, and ask the question of section 3 of `SKILL.md` for a key that cannot be read. A step that says `none` was answered: do not ask it again unless the person brings it up. Two exceptions, because nobody was asked: when the flow is now the release train and `qa` is `none`, ask the QA question; when `secondOpinion` is `none` and the extras plugin is now installed, ask that one: Codex and a command are choices now.
- **Drift:** a stored value that no longer matches the repo (a renamed script, a new lockfile, a new host). Show each with both values and change only the ones the person confirms. The person's answers win.
- **A key the schema no longer accepts:** `e2e.label` (plugin 3.1 removed the label path). Drop it and say so in one line; it is not asked about.
- **The Node pin:** the same check as section 1 of `SKILL.md` gives no pin, or one below the team's Node, in a repo with a `package.json`. It is not a key, so it is not drift: offer it as its own bullet of the proposal, as section 6 of `SKILL.md` says, and write it only on a yes.
- **A missing tool:** git, Node or the package manager that did not answer in section 1 of `SKILL.md`. Name it and offer its walkthrough, as section 2 of `SKILL.md` says.
- **Nothing to do:** say so in one line, only when the Node pin is also in order.

Show the profile that would result and write it on a yes, as in section 6 of `SKILL.md`. Then walk `repo-setup.md` again for what is missing there, and finish with section 8 of `SKILL.md` for every file this run wrote.

A profile in the old format never blocks any agent meanwhile: it is read at safe defaults with a one-line notice, as the guide says ("A profile in the old format").
