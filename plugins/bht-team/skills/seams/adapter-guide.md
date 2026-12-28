# Writing an adapter, one operation at a time

Read this when the owner asks for an adapter to be written, and only then.

For a session whose repo's profile names a tracker or a code host that is not `github` (`tracker: jira`, `codeHost: gitlab`). It walks the owner through writing the adapter file. Read `adapters.md` first: it says how an adapter is named, found and read, what the file holds, how "not supported" is told, and the refusals the file repeats. This guide does not say them again. The rules cited by number are the numbered rules of `SKILL.md`.

Reason it goes one operation at a time: each operation has its own failures and its own refusals, and an adapter written all at once is one where the tenth section was guessed.

## Before you start

1. Read the name from the profile and check it against `^[a-z0-9][a-z0-9-]*$` before it becomes a path (`adapters.md`). One file per seam: a tool that is both makes two files.
2. Ask the owner which command-line tool, connector or API the team uses, and where its sign-in lives (the environment variable or the connector). Never ask for the value and never write one (rule 8).
3. Copy the template to the adapter's path, and change nothing in it but the placeholders:

   | Seam | Template | The adapter file, in the team's repo |
   | --- | --- | --- |
   | Tracker | `${CLAUDE_PLUGIN_ROOT}/templates/adapter-tracker.md.template` | `.claude/bht-adapters/tracker-<name>.md` |
   | Code host | `${CLAUDE_PLUGIN_ROOT}/templates/adapter-code-host.md.template` | `.claude/bht-adapters/code-host-<name>.md` |

4. Fill the opening facts, then `Setup`. Ask the owner two things the callers use: how an issue is written in text (`Reference`), and whether a pull request body can close an issue on merge (`Closing line`: the line with `{ref}` where the reference goes, `none`, or `none, done status <name>` to have the session set that status after the owner merges). Where the tracker cannot say who may write, ask for the accounts of the people who may and list them in `Setup`; otherwise every author counts as not trusted (`tracker.md`, `read-issue`). `Contract` stays as the template has it. `Tested` is filled last.
5. Write every line of the file by the one line rule in `adapters.md` (What a command may run): a program is named only alone in backticks (`glab`), never followed by a space and words, in `Setup`, `Result:` and `Failures:` as much as anywhere, and a sign-in is told in words ("sign in to the GitLab host"). Never write the word command before a colon anywhere on a line, a URL's colon included: say "client" or "CLI". The exact command to run goes on the `N. Command:` line only. An HTTP adapter puts its headers and its JSON bodies in `Setup` as the one-line items `adapters.md` defines (never as an unnumbered line under a numbered item), and each `Command` names the method and the URL only. A connector or an API adapter writes each `Command` as a tool call (`jira_get_issue({"key": "{ref}"})` or `jira_get_issue key={ref}`) or as an HTTP method and an `https://` URL (`GET https://{host}/rest/{ref}`), with none of `;` `&` `|` `$` `<` `>`, a backtick or a backslash in a tool call, even inside a quoted string; its first word is never a program on the owner's `PATH`.

## The operations, in the order of the file

The template has one section per operation, in the order of this table, which is the order of `SKILL.md`, of `tracker.md` and `code-host.md`, and of the built-in reference. For each one:

1. Read its entry in the contract file (its inputs, result, failures and what "not supported" means).
2. Read the same operation's row in the GitHub reference. It shows the level of detail a section needs: the exact call, the field of the answer, the end of a list.
3. Write the section's items for the owner's tool. A command runs only a program installed outside the repo that the `Access` line names (`adapters.md`, What a command may run). Where the tool has no way to do it, make `Not supported.` the first line and give the reason. Do not invent a call that nearly does it.
4. Keep a title or other free text out of the command line (a file the tool reads, or its own parameter), and say in the section that a branch name read from the host is checked against a plain pattern first, on the text the author holds and never by passing the value to a command, and a value that holds a line break fails (`adapters.md`, What a command may run).
5. Try a read at once with the real tool. Do not try a write on a real issue or pull request: the self-test does that on scratch ones (for a connector or an API adapter it calls nothing, and its result covers the written text only).

The last column is the one thing a tool other than GitHub most often does differently. Settle it in the section.

### Tracker

Contract file `tracker.md`, GitHub's row in `github-tracker.md`.

| Operation | Settle |
| --- | --- |
| `read-issue` | Every comment, to the last page. Whether the author may write (`trusted`). What the tool answers for a pull request's number. |
| `list-issues` | How a status, a type, a phase and words are filtered, and how the list is read to its end. |
| `create-issue` | Where the type and the statuses go, and the refusal of a gate status and of a guarded line. |
| `update-issue` | How the current body is read first, and the refusal when a guarded line would change. |
| `read-label-events` | Optional. How the events that added or removed a status are listed, with who made each and when, read to the end. Where the tool keeps no such record, say `Not supported.` |
| `set-status` | Where a set of status names is held (a tool with one status column needs labels or tags too), that an unknown name fails, and the refusal of `design-approved` and `contract-approved`. |
| `comment-on-issue` | How the whole body is passed, from a file where the tool takes one. |
| `link-child` | The tool's own hierarchy, or `Not supported.` |
| `list-phases` | What the tool calls a phase (a milestone, a version, a sprint). |
| `set-phase` | That an unknown phase is created by the same call, and how an issue is taken out. |
| `place-on-board` | The board's name as the repo's instructions give it, and the limit per call. |

### Code host

Contract file `code-host.md`, GitHub's row in `github-code-host.md`.

| Operation | Settle |
| --- | --- |
| `read-default-branch` | Where the host says it, never `main` by assumption. |
| `find-branch` | The commit of each branch, and how a protected branch is told. When it cannot be, every branch is `unknown`. |
| `compare-branches` | Ahead, behind and the files that differ, for a branch or a commit. |
| `list-pull-requests` | The filters by state, head, base and label, and the end of the list. |
| `open-pull-request` | Draft or ready, and that the caller always passes the base. |
| `read-pull-request` | Files, commits, reviews and comments, each to the last page. |
| `read-diff` | The whole diff and the diff since a commit. |
| `read-checks` | Each check's state mapped to the contract's words; never a combined state. |
| `read-security-alerts` | Where the host keeps each kind of alert, and that the command asks for named fields only, so a secret's value is never in the answer. Or `Not supported.` |
| `post-review` | A review that only comments. The refusal of an approving one. |
| `comment-on-pull-request` | The whole body, from a file where the tool takes one. |
| `update-pull-request` | Title, body and base. |
| `label-pull-request` | The refusal of the gate statuses, or `Not supported.` |
| `mark-ready` | How a draft becomes ready, or `Not supported.` |
| `merge-pull-request` | The four conditions and the refusals, written out. Often best left `Not supported.`: then the owner merges. |

## When the file is written

1. Search the file for a `<`: a placeholder left in is a section nobody finished.
2. Fill `Tested` with today's date and the tool's version.
3. Put the file on a branch and open a pull request. The adapter takes effect only when it is on the repo's base branch (rule 7), and a pull request that touches it is the owner's to merge, never a Story's (`merge-pull-request`, condition 3).
4. Commit the file on its branch, so that the self-test has a commit to pin: it reads the file from that commit with git, never from the working tree. Tell the owner that the adapter can be tried before it is merged: they ask, in their own message, for the adapter self-test (`adapter-self-test.md`), and it shows them the commit and the adapter's commands before it runs anything. The guide never starts it, and a session never offers to run it on its own. For a connector or an API adapter (an `Access` line that names no program in backticks) it calls nothing, and its result covers the written text only.
