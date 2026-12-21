# GitHub, built in

How a session reaches GitHub, which needs no adapter for either seam. Read this before the first operation on GitHub, then the table the step needs: `github-tracker.md` or `github-code-host.md`. The rules cited by number are the numbered rules of this skill's main file, `SKILL.md`.

## The three forms

GitHub is reached in one of three forms. The profile's `github` key names the one a session tries first.

| Form | What it is | How a session knows it has it |
| --- | --- | --- |
| `gh` | The GitHub command-line tool, signed in | `gh api repos/{owner}/{repo} --jq .full_name` answers with the repository's name. Setup, which runs before it knows the repository, asks `gh auth status` instead |
| `connector` | A GitHub connector in the session | The session's tools include a GitHub connector's `issue_read` and `create_pull_request` |
| `server` | The server of the optional extras plugin | The session's tools include that server's `issue_labels` and `github_get` |

Where a form can do an operation, it gives the same result as the other two: the same fields, and the whole list. A cell that could not give a field the result promises, or could not read a list to its end, reads "Cannot".

## How to read the two tables

The tables are `github-tracker.md` and `github-code-host.md`.

- `{owner}/{repo}` is filled in by `gh` from the current repository. For another repository, set `GH_REPO=owner/name`, and in a `git` cell put that repository's address (`https://github.com/<owner>/<repo>.git`) where the cell says `origin`: `origin` is this checkout's remote, which is the wrong place to look for another repository's branches. The server's `github_get` takes the path written out (`repos/<owner>/<repo>/...`) and reads only inside that repository, and the server acts only on this checkout's own repository: another one only when the owner lists it in `BHT_CLI_ALLOWED_REPOS`; otherwise use the `gh` form with `GH_REPO`.
- `N` is the number of an issue or a pull request. A body is passed from a file (`-F body=@file`), except a review's, which `post-review` reads from standard input (`-F body=@-`) so no body file exists. **A body or a file any agent writes through the shell** (a review, a handoff or other comment, an issue or pull request body, a report: every agent, not only the reviewer) never goes through it as bare text. The server's `post_review`, or another form that takes the body as a parameter, is preferred whenever the session has it: the body goes as a parameter and no shell sees it, and so does the Write tool for a file. Otherwise the body is given as a quoted here-document: `<<'BODY_<16 hex>'`. This is the random-delimiter rule, in these steps: (1) the 16 hex characters come from `openssl rand -hex 8` in an earlier, separate shell call, before the body is composed into the command, and are written out literally in the delimiter (a shell variable in a delimiter word is never expanded, so `<<"BODY_$D"` is a fixed string); (2) the operator is `<<`, never `<<-`; (3) the delimiter is checked not to appear as a line of the body on the text the agent holds, never by passing the body to a command; (4) never an unquoted delimiter (the shell would expand `$(...)` in text that quotes the diff) and never a fixed word such as `EOF` (a quoted line with that word would end the body early and run the rest). An agent that writes a body this way, its handoff comment included, follows these steps.
- **Every list is read to its end.** In the `gh` column `--paginate` does it. The server's `github_get` makes one request and never pages by itself, so its list paths end in `per_page=100&page=<page>`: the caller starts at page 1 and goes on until a page comes back with fewer than 100 entries. A connector tool takes `perPage` 100 and `page` the same way, or `after` with the cursor of the page before. Reason: GitHub answers a list with its first 30 entries, and on a long issue the entry that is lost is the newest comment.
- The `gh` column uses the REST interface (`gh api`) wherever REST can do the operation. Reason: a cloud session reaches GitHub through a proxy that rejects GraphQL with a 403 ("GitHub GraphQL is not available"), and `gh issue`, `gh pr` and `gh project` use GraphQL. A cell marked **On a computer only** needs GraphQL, so in a cloud session that cell reads "cannot".
- GitHub access is known to fail in two ways, and neither means the operation cannot be done. In a cloud session `gh issue` and `gh pr` answer a 403 "GitHub GraphQL is not available": the tables already use REST for that reason. On a computer a sandbox can make `gh` fail TLS: make the same REST call with curl, the token on stdin and never on the command line: `printf 'Authorization: Bearer %s\n' "$(gh auth token)" | curl -fsSL -H @- https://api.github.com/repos/<owner>/<repo>/...`.
- A cloud session reaches only the repositories attached to it. An issue or a pull request in another repository is out of reach from there, whatever the form.
- A cell that starts with `git` is plain git against the remote. It needs the checkout and no GitHub tool, so it works beside any form.
- The connector tools are those of GitHub's own MCP server, read from its version 2.3.0. A connector that names its tools otherwise is matched by what each tool does, and when no tool does it the cell reads "cannot". The connector and the extras server both have a tool called `issue_read`; in a session the tool's prefix says which server it belongs to.
- The server column uses `github_get` for most reads, and `thread_read` for the two thread reads (`read-issue`'s comments and `read-pull-request`'s reviews and comments), because it gives each item its id, its GitHub times, the hash of its body and its author's `trusted`, worked out in code. Its other typed tools are left out where they give less than the result promises: `issue_list` stops at 300 issues and returns no state, type or phase; `issue_read` returns comments without their id or their author's standing; `pr_context` reads at most 200 check runs and gives no link for a check.
- **Cannot.** at the start of a cell means the form has no way to do the operation. "When a session lacks the form the profile names", below, says what the session does then.

## What each form cannot do

The same facts as the two tables, read by form.

| Form | Operations it cannot do |
| --- | --- |
| `gh` | None on a computer. In a cloud session: `place-on-board`, `mark-ready`. |
| `connector` | `list-phases`, `place-on-board`, `read-label-events`. |
| `server` | `create-issue`, `update-issue`, `link-child`, `set-phase`, `open-pull-request`, `update-pull-request`, `mark-ready`, `merge-pull-request`. |

`gh` can do every required operation of both seams, in a cloud session too. Reason for holding it to that: it is the default form, and a repo with nothing installed beyond a GitHub sign-in must be able to take an issue from `ready` to an open pull request.

## When a session lacks the form the profile names

The profile is written once per repo. The access belongs to the session: a computer has `gh`, a cloud session may have only a connector. The session works out what it has at its first operation and keeps that for the run.

1. The session uses the form the profile's `github` key names, when it has it.
2. **The session does not have the named form.** It uses another form it has, tried in this order: `server`, `gh`, `connector`. Reason for falling back at all: the three forms give the same result, so nothing depends on which one did the work. Reason for the order: the server refuses the gate statuses itself and works where GraphQL is blocked; `gh` can do every required operation; a connector's tools differ from one connector to the next. It says so once per run, in one line that names the form used and the account behind it: `The profile names gh. This session has no gh, so GitHub is reached through the connector, as <account>.` Reason: two forms can be signed in as two accounts, and the owner must be able to see who posted.
3. **The session has the named form, and that form cannot do the operation at hand.** That one operation goes through another form the session has, in the same order, and the caller says so in one line that names the operation, the form used and its account: `mark-ready went through the connector, as <account>: gh cannot do it in a cloud session.` Everything else stays on the named form.
4. The account is read from the form: `gh api user --jq .login` for `gh`, `get_me` for a connector. The server has no tool that names its account, so its line says "the server's token". The session never changes the profile. Reason: the next session, on a computer, has `gh` again.
5. When no form the session has can do the operation, the operation is not supported in this session, and rule 2 applies: an optional one is skipped with its line, a required one stops the run. The line names the forms that can do it. Reason: a missing operation is handled one way wherever the gap comes from, so a caller has a single case to get right.
6. When the session has none of the three forms, it stops before its first operation and says: this session cannot reach GitHub, the profile names `<form>`, and any one of these is enough: sign in with `gh auth login`, add a GitHub connector to the session, or install the extras plugin. It installs nothing itself. Reason: no step of the plugin asks the user to install anything; it may suggest a tool with the reason.
7. Signed in but not allowed is not a missing form. A 401 from a form means the session does not have it. A 403 or a missing scope on one operation is the outcome Failed (rule 3), and the session does not try another form to get past it. Reason: another form may be signed in as someone else, and using it to get past a refusal would act under an account the owner did not choose for that step.
