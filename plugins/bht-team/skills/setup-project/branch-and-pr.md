# The branch and the pull request

Read this when the last file of the setup is written and you reach section 8 of `SKILL.md`, before you create a branch or commit anything. Also read it when the owner asks where the repo stands on post-quantum transport.

- Each file already had its own yes before it was written, so this step asks nothing more.
- Every file setup wrote or changed, `package.json` included, goes on the list.
- If setup wrote nothing, say so in one line: no branch, no pull request.
- With no git, or a folder that is not a git repository, say that the files were written and nothing was committed, and stop.
- Otherwise, once the last file is written, in this order.
- Use plain git for the branch, commit and push; the code host's operations (the seams skill) do the rest.

1. Compare the list with the status recorded in section 1 of `SKILL.md`. A file that already had the person's own uncommitted edits is not committed silently: name it, leave it out of the commit, and say so, with the commands to commit it themselves. Show the rest of the list (path, and new or changed).
2. The base is `branches.base` from the profile; with none, use `read-default-branch`. Create a new branch from the base and switch to it: `bht/agent-team-setup`, and with `-2`, `-3` and so on when `find-branch` says that name is taken. If git refuses because a listed file conflicts, stop, change nothing more, and name each uncommitted file with the commands to commit it (`git switch -c <branch>`, `git add <paths>`, `git commit`, `git push -u origin <branch>`, then open the pull request).
3. Commit only the files on the list that are not left out (`git add -- <those paths>`, never `git add -A` or `.`), with the message `chore: set up the BEhive Tech agent team`. Other changes in the person's working tree stay untouched and uncommitted. If the commit fails (git has no name or email, see section 1 of `SKILL.md`), say what to fix and give the commands from step 2.
4. Push the branch. Then `list-pull-requests` for that head, and when none is open, `open-pull-request` into the base with a short description listing the files and saying what each is for. Never merge it.
5. Switch back to the branch the person started on (recorded in section 1 of `SKILL.md`). Tell the person the pull request's address and that merging it is their step.

With no code host or no sign-in (the repo has no `origin` on a host, `open-pull-request` is not supported, or the push fails), still make the commit on the branch and switch back, then say in plain words how to push the branch and open the pull request when they can (`git push -u origin <branch>`, then the code host's page for the branch).

**A post-quantum report is not part of setup.** Setup never runs it. When the owner asks where the repo stands on post-quantum transport, list the hosts the repo's base branch already names (`.env.example`, config, docs; never guess one, and never a host only a diff adds) and give them the extras plugin's `pq-handshake.sh host[:port]...` to run: it prints, per host, post-quantum or classical key exchange and whether the certificate verifies, and changes nothing (extras-scripts skill). Reading its output against the inventory in security-standards ("Post-quantum") is the next step.
