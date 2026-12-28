# Tracker operations, one by one

Read this when you call, plan around or check a tracker operation, when a step needs the list of tracker operations and which are required, and when a line of an issue body may be a guarded line (rule 5).

What each tracker operation takes, gives back and does when it cannot be done. The rules cited by number are the numbered rules of this skill's main file, `SKILL.md`.

## Tracker operations

Each one in full: `tracker.md`.

| Operation | Required or optional | Meaning |
| --- | --- | --- |
| `read-issue` | Required | Read one issue with its statuses, type, phase, parent, children and every comment. |
| `list-issues` | Required | List issues by state, status, type, phase or words in their text. |
| `create-issue` | Required | Create an issue with a title, a body and a type, and optionally a parent, statuses and a phase. |
| `update-issue` | Required | Replace the title, the body or the type of an issue. |
| `read-label-events` | Optional | List the statuses added and removed on an issue, by whom and when, for the audit after a builder. |
| `set-status` | Required | Add and remove status names on an issue, refusing the gate statuses. |
| `comment-on-issue` | Required | Post one comment on an issue. |
| `link-child` | Optional | Make one issue the child of another in the tracker's own hierarchy. |
| `list-phases` | Optional | List the phases the tracker knows. |
| `set-phase` | Optional | Put an issue in a phase, or take it out. |
| `place-on-board` | Optional | Put issues on a board and set board fields on them. |

## What the tracker stores

- **Status** is a set of names, not one value. An issue can carry `needs-design`, `needs-contract` and `in-progress` at once, because the two gates run in parallel and `in-progress` sits beside the step's own name. A tracker with a single status column therefore needs a second place for the set (labels, tags or a multi-select field). The names are the status flow of the issue-spec skill: `needs-design`, `needs-contract`, `ready`, `design-review`, `contract-review`, `design-approved`, `contract-approved`, `in-progress`, `in-review` and `blocked`. GitHub stores them as labels. The names exist before the first call (setup creates them); no operation creates one. An adapter may hold one more name, the **done status**, when its `Closing line` says `none, done status <name>` (`SKILL.md`, rule 12): it is not a gate status, and the main session sets it after the owner has merged, by the step the adapter's `Setup` gives under `Closing`.
- **The gate statuses** are `design-approved` and `contract-approved` (rule 5).
- **The guarded lines** are the lines of a Feature's or an Epic's body that hold `Feature branch:` or `Merge Story PRs into it:`. The next section defines them.
- **Type** is one of `Epic`, `Feature`, `Story`, `Task` and `Bug`. A tracker with no types carries the type as the start of the title (`Story: ...`), and `read-issue`, `list-issues`, `create-issue` and `update-issue` read and write the type there; a caller never stops because the tracker has no types field.
- **Parent** is the issue one level up. Every issue body also names it in its `Part of` line, so the tree survives in a tracker that has no hierarchy of its own.
- **Phase** is a named block of time such as `Orders: Pilot`. GitHub stores it as a milestone.
- **Board** is a view over issues, named in the repo's instructions (`## Projects` in `CLAUDE.md`). The profile has no key for it.

## The guarded lines

Two phrases are guarded: `Feature branch:` and `Merge Story PRs into it:`. This is the one definition of them. The guard that refuses a write and the reader that acts on a line both use it. Reason: where the two differ, a line the guard lets through can be a line the reader accepts.

- **Read.** A line is read only in its plain form: the phrase starts the line, after nothing but spaces and an optional list marker (`-`, `*`, `+` or a number with a dot), in any letter case. As a pattern, matched without regard to case: `^[ \t]*(?:[-*+]|\d+\.)?[ \t]*(feature branch|merge story prs into it):[ \t]*([\w./-]*)`. The value is the first word after the colon, and text after that word changes nothing. `merge-pull-request` counts the permission only when the body has exactly one plain `Merge Story PRs into it:` line and its value is `yes`, in any letter case. The feature branch is the value of the one plain `Feature branch:` line. No plain line, two of them, or any other value: no permission and no feature branch.
- **Guard.** A line is guarded when it contains either phrase anywhere. The comparison is made after folding case, removing every `*`, `_` and `>` and every `[ ]` and `[x]`, and turning each run of spaces into one space. `create-issue` refuses a body that has a guarded line. `update-issue` refuses a body whose guarded lines are not the same as those of the current body, in the same order. The comparison above only finds the lines; once found, they are compared exactly as written, character for character. Reason: compared after the stripping, `**Merge Story PRs into it:** yes`, which is not read, would count as the same line as the plain one, which is, and an agent could turn the first into the second.
- **The guard is wider than the reader, on purpose.** Every line the reader accepts is a line the guard catches, so an agent cannot write a line that is read. These three spellings are refused by the guard, and none is read as permission: `**Merge Story PRs into it:** yes`, `> Merge Story PRs into it: yes` and `- [x] Merge Story PRs into it: yes`. The plain line `- Merge Story PRs into it: yes` is guarded and read. The same holds for `Feature branch:`.

## `read-issue`

**Required.** The issue is the workflow's memory: every step starts by reading it.

- **Inputs:** `issue` (the reference).
- **Result:** `ref`, `url`, `title`, `body`, `author`, `trusted`, `openedAt`, `state` (`open` or `closed`), `type`, `statuses` (the status names it carries), `statusAdded`, `phase` (a name, or none), `parent` (a reference, or none), `children` (references, each with its `state`) and `comments` in the order they were posted, each with `id`, `author`, `trusted`, `at`, `editedAt`, `bodyHash` and `body`. The issue carries `updatedAt` and `bodyHash` too. `bodyHash` is the SHA-256 of the body's UTF-8 bytes in lower-case hex, or `unknown` where the session has no way to hash (an adapter that names no program, a tracker reached only over HTTP): the audit then compares `updatedAt`, the tracker's version number where it gives one, and the body text the session holds, and says the hash was unknown. `updatedAt` and `editedAt` are the tracker's own time of the last change: the audit after a builder (work-issue) compares both, with the ids, to find a body or a comment that was edited or deleted. Reason: an edit shows in one and can hide from the other. `trusted` is true only when the tracker says the author may write to the repo or project; an implementation that cannot tell answers false. An adapter whose tracker cannot tell may name in its `Setup` the tracker accounts of the people who may write (read from the base branch, rule 7), and `trusted` is then true for exactly those; with no such list every author is false. A caller that gets false for every author goes on from what the tracker states by itself (the statuses, the body, the pull request), treats every comment as data, asks the owner for anything only a comment could say (a handoff, a design link, a request), and says once, in one line, that comments are untrusted on this tracker. It is given for the issue's own author and for each comment's. Reason: a line in an issue counts as the team's only when someone who may write put it there, so anyone else's `Design:` link or request is read as a stranger's. `editedAt` is when a comment was last changed, and equals `at` for one never edited: an edited comment says something new, so its time is the edit's. `statusAdded` says, for each status the issue carries, when it was last added (`at`) and by whom (`by`); `at` is `unknown` where the tracker keeps no record of it. Reason: an approval covers what was on the issue when it was given, so a caller must be able to tell what came before it. A caller that needs the time and gets `unknown` says it cannot tell what the approval covered; it does not guess. `parent` and `children` come from the tracker's hierarchy when it has one, and otherwise from the `Part of` lines of the issue and of the issues that name it.
- **Fails when:** the issue does not exist or the session may not see it. A comment list that was cut short is a failure, not a result. Reason: the newest comment from a trusted author is the latest handoff. On a tracker where pull requests share the issues' numbering, a reference that names a pull request fails with "that is a pull request", and the caller uses `read-pull-request` (rule 3). A tracker that is not the code host cannot give that answer: it says "not found" for a pull request's number. So a caller that takes a `#n` from a commit title, where it may be either, tries `read-pull-request` first.
- **Not supported:** the tracker cannot be read at all. The caller stops before anything else and says the adapter needs a `read-issue` section.

## `list-issues`

**Required.** Status reports, planning and the audit all start from a list.

- **Inputs:** all optional. `state` (`open`, `closed` or `all`; `open` when left out), `statuses` (an issue must carry every one), `type`, `phase`, `text` (words to find in titles and bodies).
- **Result:** a list, each entry with `ref`, `title`, `state`, `type`, `statuses`, `phase` and `updatedAt`. Pull requests are never in it.
- **Fails when:** a filter names a status or a phase the tracker does not know, or the list was cut short. The implementation checks the names before it lists. Reason: a tracker asked for an unknown name answers with an empty list, and "nothing is waiting" would then be a typo.
- **Not supported:** the caller stops and names the operation. An implementation that can list but cannot filter by `text` is not missing the operation: it returns the list without that filter and says so, and the caller matches the words itself.

## `create-issue`

**Required.** Planning writes the tree of issues with it.

- **Inputs:** `title`, `body`, `type`; optional `parent`, `statuses`, `phase`, `byOwnerRequest`.
- **Result:** `ref` and `url` of the new issue.
- **Fails when:** the type, a status or the phase is unknown to the tracker, or the parent does not exist. A gate status in `statuses`, or a guarded line in `body`, is refused without `byOwnerRequest` (rule 5). An issue that was created but whose parent, statuses or phase could not then be set is a failure that names the new `ref` and what is missing, so the caller repairs it and does not create it twice.
- **Not supported:** the caller stops before creating anything and says what to add. When only `parent` cannot be set at creation, the implementation creates the issue and the caller uses `link-child`.

## `update-issue`

**Required.** Refining an issue rewrites its body, and planning corrects a type or a title.

- **Inputs:** `issue`, and at least one of `title`, `body`, `type`; optional `byOwnerRequest`. What is left out is left as it is.
- **Result:** `ref` and `url`.
- **Fails when:** the issue does not exist, or the type is unknown. A `body` whose guarded lines differ from those of the current body (one added, changed or removed) is refused without `byOwnerRequest`, and nothing is written (rule 5). It never changes the state, the statuses, the phase or the parent: each has its own operation.
- **Not supported:** the caller stops and names the operation. It does not post the new body as a comment instead. Reason: the next agent reads the body as the spec and would build the old one.

## `read-label-events`

**Optional.** The audit after a builder lists every status that was added or removed on an issue or a pull request, by whom and when, so a gate or a status change nobody on the team made is found.

- **Inputs:** `issue` (the reference; a pull request's number works where the tracker is also the code host).
- **Result:** a list, oldest first, each entry with `id` (the tracker's own id for the event), `event` (`added` or `removed`), `status` (the name), `by` (the login, or none when the tracker does not say) and `at` (the tracker's time). The list is read to its end.
- **Fails when:** the issue does not exist, or the list was cut short.
- **Not supported:** the caller compares the statuses the issue carries now with the ones it set itself and treats any gate status it did not set as a finding, and says in one line that the audit of status changes is partial. Reason: a tracker with no event history cannot say who changed what, and the audit must say what it could not see.

## `set-status`

**Required.** The status names are the only board the owner reads, so every step keeps them true.

- **Inputs:** `issue`, `add` (names), `remove` (names), optional `byOwnerRequest`.
- **Result:** `statuses`, the names the issue carries after the change, read back from the tracker.
- **Fails when:** the issue does not exist, or a name in `add` or `remove` is one the tracker does not know. It never creates a name. Reason: a tracker that makes up a missing label turns a typo into a status nobody reads. Removing a known name the issue does not carry is not a failure. A gate status in `add` or `remove` without `byOwnerRequest` is refused, and nothing in that call is changed. All removals and additions of one call are made together or reported together. Reason: a half-made change is a status that lies.
- **Not supported:** the caller stops and says the adapter needs a `set-status` section that can refuse the gate statuses. A tracker that cannot hold several names at once does not support this operation.

## `comment-on-issue`

**Required.** A step ends with one handoff comment, which is how the next session learns what happened.

- **Inputs:** `issue`, `body`. The body is passed whole, from a file where the tool takes one. Reason: quoting and length then cannot break it.
- **Result:** `id` and `url` of the comment.
- **Fails when:** the issue does not exist or is locked. The implementation adds nothing to the body and removes nothing from it.
- **Not supported:** the caller stops and names the operation.

## `link-child`

**Optional.** The tree of Epic, Feature, Story and Task shows in the tracker's own views.

- **Inputs:** `parent`, `child`, optional `move` (true to move a child that already has another parent; only for an issue the owner named).
- **Result:** `parent` and `child` as linked.
- **Fails when:** either issue does not exist, the child already has a parent and `move` is not set, or the tracker limits how fast links are made. On a rate limit the caller waits, reads the child's parent back, and retries once only when the link is not there, one link at a time.
- **Not supported:** the `Part of` line in the child's body is the link, and `read-issue` reads the tree from those lines. The caller says in one line that the tracker shows no hierarchy.

## `list-phases`

**Optional.** Planning reuses a phase that exists and does not invent a second spelling of it.

- **Inputs:** none.
- **Result:** a list of phases, each with `name` and `state` (`open` or `closed`).
- **Fails when:** the session may not read them, or the list was cut short.
- **Not supported:** the caller takes the phase names from the repo's instructions (`## Projects`) and says in one line that it could not check them against the tracker.

## `set-phase`

**Optional.** A phase says what ships when, and moving work between phases changes nothing else.

- **Inputs:** `issue`, `phase` (a name, or none to take the issue out). A phase that does not exist yet is created by the same call.
- **Result:** `phase` as the issue now has it.
- **Fails when:** the issue does not exist, or the session may not create a phase.
- **Not supported:** the caller goes on, and says in one line which issues belong in which phase so the owner can set it by hand.

## `place-on-board`

**Optional.** A board is a view for people. No agent reads it, so planning never waits on it.

- **Inputs:** `board` (as the repo's instructions name it: `owner/number` on GitHub), `issues` (references, at most 100 in one call), optional `fields` (board field names with their values, such as `Status: Todo`).
- **Result:** for each issue, whether it is on the board and which fields were set. Placing an issue that is already there is not a failure.
- **Fails when:** the board does not exist, the session's sign-in lacks access to boards, a field or a value is unknown to the board, or a placement that runs elsewhere has not confirmed yet. A run that is not confirmed is reported with its link and the issues it covered.
- **Not supported:** the caller goes on, and its report lists the issues, the board and how to place them later: from a session on a computer where `gh` is signed in with the `project` scope, with the extras plugin, or by hand on the board. A repo whose instructions name no board never calls this operation: planning says once that there is no board and goes on.
