# Code-host operations, one by one

Read this when you call, plan around or check a code-host operation, when a step needs the list of code-host operations and which are required, and before a merge, a push or a pull request's base is in question.

What each code-host operation takes, gives back and does when it cannot be done. The rules cited by number are the numbered rules of this skill's main file, `SKILL.md`. The branches no agent merges or pushes to are listed there too (Branches no agent writes to).

## Code-host operations

Each one in full: `code-host.md`.

| Operation | Required or optional | Meaning |
| --- | --- | --- |
| `read-default-branch` | Required | Read the name of the repository's default branch. |
| `find-branch` | Required | Find pushed branches by name or pattern, with the commit each one is at and whether the host protects it. |
| `compare-branches` | Required | Say how two branches or commits relate, and which files differ. |
| `list-pull-requests` | Required | List pull requests by state, head branch, base branch or label. |
| `open-pull-request` | Required | Open a pull request, draft or ready, from a head branch against a base branch. |
| `read-pull-request` | Required | Read one pull request with its files, commits, reviews and comments. |
| `read-diff` | Required | Read the diff of a pull request, whole or since a commit. |
| `read-checks` | Required | Read the state of every check on a pull request's head commit. |
| `read-security-alerts` | Optional | Read what the repo's scanners found for a pull request: known-vulnerable packages it adds, open secret alerts by location, open code alerts. |
| `post-review` | Required | Post one review that comments and never approves. |
| `comment-on-pull-request` | Required | Post one comment on a pull request. |
| `update-pull-request` | Required | Replace the title, the body or the base branch of a pull request. |
| `label-pull-request` | Optional | Add and remove labels on a pull request. |
| `mark-ready` | Optional | Turn a draft pull request into one that is ready for review. |
| `merge-pull-request` | Optional | Merge a pull request into a feature branch, only where the owner allowed it. |

## What git does is not in the seam

Fetching, pushing a working branch, diffing a pushed branch that has no pull request yet, and checking that a branch still merges are plain git. They work the same on every host, so no operation covers them. Three operations below (`read-default-branch`, `find-branch`, `compare-branches`) can be answered in part with git alone, and an adapter may do so.

## `read-default-branch`

**Required.** A branch starts from the base branch and a pull request targets it, and when the profile names no base branch the default branch is the base. It is never assumed to be `main`.

- **Inputs:** none.
- **Result:** `branch`, a name.
- **Fails when:** the remote cannot be reached.
- **Not supported:** the caller stops and asks for `branches.base` in the profile, which makes this operation unnecessary.

## `find-branch`

**Required.** A new run finds the branch an earlier run pushed for an issue, the reviewer confirms the head it was told to review, and nothing is merged or pushed to a branch the host protects.

- **Inputs:** `name`, a branch name or a pattern with `*`.
- **Result:** a list, each entry with `branch`, `sha` and `protected` (`true`, `false` or `unknown`). An empty list is a result. `unknown` means the host's answer could not be read, and a caller treats it as protected.
- **Fails when:** the remote cannot be reached.
- **Not supported:** the caller stops and names the operation. An implementation that finds branches but has no way to read protection is not missing the operation: it answers `unknown` for every branch.

## `compare-branches`

**Required.** It says whether a branch is behind its base, and whether a reviewed commit is still part of the head.

- **Inputs:** `base`, `head` (each a branch name or a commit).
- **Result:** `ahead` and `behind` (the number of commits `head` has that `base` lacks, and the reverse), and `files`, the paths that differ. When the host caps the file list the result says so.
- **Fails when:** either side does not exist.
- **Not supported:** the caller stops and names the operation.

## `list-pull-requests`

**Required.** Before a pull request is opened the caller looks for one that already exists for the branch, and the status report lists what is open.

- **Inputs:** all optional. `state` (`open`, `closed` or `all`; `open` when left out), `head` (a branch), `base` (a branch), `label`.
- **Result:** a list, each entry with `ref`, `url`, `title`, `state`, `draft`, `base`, `head` (`branch` and `sha`), `labels` and `updatedAt`.
- **Fails when:** the list was cut short.
- **Not supported:** the caller stops and names the operation. Reason: without it a second pull request is opened for a branch that already has one.

## `open-pull-request`

**Required.** Every build ends in a pull request, and a contract is approved on a draft one.

- **Inputs:** `title`, `body`, `head` (the pushed branch), `base`, `draft` (true or false). The caller always passes `base`: the profile's base branch, or the feature branch the issue names.
- **Result:** `ref` and `url`.
- **Fails when:** the head branch is not pushed, the base does not exist, there are no commits between them, or a pull request for that head and base is already open. In the last case the failure names it, and the caller uses `update-pull-request`.
- **Not supported:** the caller stops and names the operation. When only `draft` is missing, the host has no drafts: the implementation opens a ready pull request whose title starts with `Draft:` and says so.

## `read-pull-request`

**Required.** A review starts from the pull request's base, its head commit and what it changes.

- **Inputs:** `pullRequest` (the reference).
- **Result:** `ref`, `url`, `title`, `body`, `state` (`open`, `closed` or `merged`), `draft`, `author`, `base` (a branch), `head` (`branch` and `sha`), `labels`, `files` (each with `path`, `status`, `additions` and `deletions`), `commits` (each with `sha` and `message`), `reviews` and `comments`. When the host caps the list of files or of commits, the result says which. Each review and each comment has `id`, `author`, `trusted`, `at`, `bodyHash` and `body` (a comment also `updatedAt`), and a review also has the `sha` it was posted on; the pull request itself carries `updatedAt` and `bodyHash`. `bodyHash` is the SHA-256 of the body's UTF-8 bytes in lower-case hex: the audit after a builder (work-issue) compares it, and `updatedAt`, with the ids, to find a body, a comment or a review that was edited or deleted. `reviews` holds posted reviews only: a review its author has not submitted (pending) is left out, and is never a verdict. `trusted` is true only when the host says the author may write to the repository (write access or higher; being a member of an organization is not enough); an implementation that cannot tell answers false. Reason: a verdict counts only as the review the main session posted (its id, held in context), and the author's `trusted` and `reviewLogin` are two of the checks on it, so an outside author cannot forge "already reviewed". On a host that has no review object, a comment whose last line is a reviewer marker is returned under `reviews`.
- **Fails when:** the pull request does not exist, or the reviews or comments were cut short. The head `sha` is always the one read in this call, never one remembered from an earlier call. Reason: every statement of a review is about one commit.
- **Not supported:** the caller stops and names the operation.

## `read-diff`

**Required.** The reviewer reads what changed, and on a later round only what changed since the commit it reviewed.

- **Inputs:** `pullRequest`, optional `since` (a commit).
- **Result:** the diff as text. An empty diff is a result. When the host cuts a long diff short the result says where, and the caller reads the rest per file with git.
- **Fails when:** `since` is not an ancestor of the head. The implementation checks that before it diffs. Reason: after a force-push a host compares from the merge base without saying so, and the reviewer would read a diff that is not "what changed since".
- **Not supported:** the caller stops and names the operation. An implementation without `since` is not missing the operation: the caller takes that part with `git diff "<since>..<head>"`, after the same ancestor check.

## `read-checks`

**Required.** The last gate says the checks are green, and the workflow must not say that about checks it could not read.

- **Inputs:** `pullRequest`.
- **Result:** `sha` (the head the checks ran on) and `checks`, each with `name`, `state` (`queued`, `running`, `passed`, `failed`, `skipped` or `cancelled`), `required` (`true`, `false` or `unknown`), `source` (`run` for a check a workflow job or an app reports, `status` for a commit status, `unknown` where the host cannot say) and `url`. A repository with no checks gives an empty list, which is a result and is reported as "no checks", never as green. A state the implementation does not recognise is returned as `failed`, never as `passed`. When `required` is `unknown` the caller treats the check as required. Reason: a red check nobody could classify must hold the gate, not slip through it.
- **Fails when:** the pull request does not exist, or the list was cut short.
- **Not supported:** the caller stops and names the operation.

## `read-security-alerts`

**Optional.** Where the profile names a scanner for a check (the profile's `scanners` key), the reviewers read what the scanner found for this pull request in place of doing that check by hand. A tool changes who does a check, never whether it is done: a kind that cannot be read is done by hand.

- **Inputs:** `pullRequest`, and optional `kinds`: any of `dependency`, `secret` and `code`, all three when left out.
- **Result:** the `sha` of the head the alerts were read for, and one answer per kind asked for. Each answer is `read`, with a list of alerts (an empty list is a result: the scanner found nothing, which is not the same as "could not be read") and `truncated` (true when the list of alerts was cut at its cap), or `unreadable`, with a `reason` in a few words (not turned on, no permission, not supported by the host, no analysis of this head, a list too long to read whole). **A kind is `read` only when the answer covers this head.** The host answers an empty list for a commit its scanner never looked at, so the implementation checks that first, and a list it had to cut anywhere an alert of this pull request could hide makes the kind `unreadable`, never a short answer. Reason: "no alerts" that means "not looked at" would let the check fall between the tool and the reviewer. An alert is:
  - `dependency`: a known-vulnerable package the pull request adds or bumps, as `package`, `version`, `ecosystem`, `manifest`, `severity`, `advisory` (the advisory's id), `summary` and `url`. It is read from the host's comparison of the base with the head, so it covers what this diff adds and not every open alert of the repository. When the diff changes a manifest or a lockfile and the comparison has no entry for it, the kind is `unreadable`: that is also what a changed file of an ecosystem the dependency graph does not parse (such as `bun.lockb`, `build.gradle` or `mix.exs`) reads as, and the check is then done by hand.
  - `secret`: an open secret alert that has a location in one of the pull request's commits, or in its own title, body, comments or review comments, as `type` (what kind of secret), `location` (`commit`, or which part of the pull request's text), `path`, `line`, `commit` (the last three only for a commit), `state` and `url`. **Never the secret's value, and no field that holds part of it.** Reason: the result is read by a session, quoted in a review and copied to an issue, and a value that reaches any of them has to be rotated.
  - `code`: an open code-scanning alert on the ref whose analysis covers this head (the pull request's head ref, else its merge ref), as `rule`, `severity` (the tool's security severity, else the rule's level: error is high, warning medium, note low), `tool`, `path`, `line`, `state` and `url`. With no CodeQL analysis of this head the kind is `unreadable`: "no analysis of this head". Only CodeQL's own analyses of this commit count (another tool's upload does not), and the head must be fully covered, or the kind is `unreadable`: "analysis of this head may be incomplete". Covered means one analysis for each language default setup is configured for; with an advanced setup, at least one analysis and no CodeQL or code scanning check run on the head still queued or running. A lookup that fails leaves it `unreadable`.
- **Fails when:** the pull request does not exist. A kind the scanner or the host does not give is never a failure of the operation: it is that kind's `unreadable` answer. Reason: one scanner turned off must not hide what another one found.
- **Not supported:** the caller goes on, says in one line that no scanner's result could be read in this session, and does each scanner-owned check by hand. A scanner that reports as a CI check (a tool the profile names that is not one of the host's own alert kinds) is read with `read-checks`, not here.

## `post-review`

**Required.** A pull request gets one review with the final verdict, not one comment per fix round.

- **Inputs:** `pullRequest`, `body`.
- **Result:** `id` and `url`. The caller keeps the `id` in its context: within one session a verdict counts only as the review whose id the main session holds (work-issue, "Counting a verdict").
- **Who calls it:** the main session only (rule 11). A subagent returns the review's text; a hook refuses a subagent that posts one. When the profile's `reviewLogin` names an account, the person has arranged for the review to be posted as that account (the plugin does not switch sign-ins), and the caller checks that the author of the posted review is exactly that login (`docs/review-and-compliance.md`, "A separate identity for the closing review").
- **Fails when:** the pull request is closed. The review is always of the kind that only comments. A call that would approve or ask for changes is refused. Reason: approving is a person's step. The implementation adds nothing after the body's last line, because the reviewer's marker must stay the last line to be found again. How many reviews a pull request gets is the caller's rule; the operation posts exactly one per call.
- **Not supported:** the caller stops and names the operation. A host with no review object does support it: the review is posted as one comment (see `read-pull-request`).

## `comment-on-pull-request`

**Required.** The QA report and the answer to an owner's review comment are comments on the pull request.

- **Inputs:** `pullRequest`, `body`.
- **Result:** `id` and `url`.
- **Fails when:** the pull request does not exist or is locked.
- **Not supported:** the caller stops and names the operation.

## `update-pull-request`

**Required.** When a build lands on the branch of a contract's draft, that pull request gets the build's body. A second one is never opened.

- **Inputs:** `pullRequest`, and at least one of `title`, `body`, `base`.
- **Result:** `ref` and `url`.
- **Fails when:** the pull request is closed or merged, or the new base does not exist. It never changes draft into ready and never merges.
- **Not supported:** the caller stops and names the operation. Reason: a pull request whose body still describes the contract is reviewed against the wrong text.

## `label-pull-request`

**Optional.** A label carries the QA verdict (`qa-review`, `qa-passed`, `qa-failed`) and meets the repo's own pull request rules.

- **Inputs:** `pullRequest`, `add` (names), `remove` (names).
- **Result:** `labels`, as the pull request carries them after the change.
- **Fails when:** the pull request does not exist, or a name is one the host does not know. Removing a known label it does not carry is not a failure. The gate statuses are refused here too, with no exception (rule 5).
- **Not supported:** the caller goes on and says in one line what the label would have done: the QA verdict is read from the QA report comment, which is the record in any case.

## `mark-ready`

**Optional.** Every build's pull request opens as a draft (a contract's draft becomes the build's) and is marked ready once the review is clean (work-issue, "The closing review").

- **Inputs:** `pullRequest`.
- **Result:** `draft`, now false.
- **Fails when:** the pull request is closed. Marking one that is already ready is not a failure.
- **Not supported:** the caller leaves the pull request as a draft, and the handoff asks the owner in one line to mark it ready.

## `merge-pull-request`

**Optional.** A reviewed Story merges into its feature branch without waiting, where the owner said so, so that the owner reviews one pull request into the base.

- **Inputs:** `pullRequest`, `expectedHead` (the commit the clean review covers), optional `method` (`squash` when left out).
- **Result:** `merged`, and the `sha` of the merge.
- **Fails when:** the head is no longer `expectedHead`, a required check is not `passed` or `skipped`, or the branches conflict.
- **Refused unless all of these hold.** Reason: merging is a person's step (`humanGates`), and this is the one case the owner hands over. The caller reads each fact fresh for this call: `find-branch` on the base, `read-pull-request`, and `read-issue` on the Feature or Epic.
  1. The base is the feature branch that the Feature or Epic names in its one plain `Feature branch:` line, and it is not a closed branch: not the profile's `branches.base`, `branches.staging` or `branches.production`, not a release branch (`branches.releasePrefix`), not the default branch, and not any branch the host reports protected. When protection cannot be read (`protected` is `unknown`), the merge is refused.
  2. The body of the Feature or Epic that owns the feature branch gives the permission: exactly one plain `Merge Story PRs into it:` line whose value is `yes`, read as `tracker.md` (The guarded lines) reads it, in an issue whose author `read-issue` reports as `trusted`. No other spelling of the line counts, and the same words in a comment do not count. The line is guarded, so no agent wrote it on its own (rule 5). A Feature or Epic opened by someone who is not trusted cannot grant it, and the owner opens a new one: GitHub does not say who last edited a body, so a later edit by the owner does not make the old issue count.
  3. The pull request touches neither `.claude/bht-profile.json` nor anything under `.claude/bht-adapters/`. When the list of files was capped, the merge is refused. Reason: a change to the seam settings is the owner's to merge at every step, so it never rides into a branch unseen.
  4. The posted review covers `expectedHead` and has no must-fix. That means: among the reviews from a trusted author or, when `reviewLogin` names an account, from exactly that login and then from no other, a trusted one included, whose last line is the reviewer's marker (`<!-- bht-reviewer head=<full 40-character sha> ... -->`), the newest one has `head` equal, in full, to `expectedHead` (a short sha never matches), and its verdict line reads `ready to merge`, and it is the review this session itself posted (its id is the one `post-review` gave the main session, held in its context) (the author rule above holds), as work-issue's "Counting a verdict" checks: a review the session did not post, whoever wrote it, is not a verdict here. No such review, a newest marker for another commit, a verdict line that counts must-fix items, or a review this session did not post: refused.
- **Not supported:** the pull request stops at the gate like any other, and the caller says in one line that the owner merges it.
