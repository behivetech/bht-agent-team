# The tracker and code-host seams: where the contract went

Contract for issue #18. It was written and reviewed as this document. Once the build began it moved, whole, to where the agents read it: the `seams` skill. This page keeps what a skill has no place for: the map, and the decisions the owner may still overrule.

## Where each part is now

| Part of the contract | Where it is |
| --- | --- |
| The words, the profile keys, the rules for every operation | `plugins/bht-team/skills/seams/SKILL.md` |
| The two operation lists | `plugins/bht-team/skills/seams/SKILL.md` |
| Each tracker operation, what the tracker stores, the guarded lines | `plugins/bht-team/skills/seams/tracker.md` |
| Each code-host operation, and what plain git does | `plugins/bht-team/skills/seams/code-host.md` |
| The branches no agent writes to | `plugins/bht-team/skills/seams/SKILL.md` |
| GitHub's three forms, how to read the tables, what a session does without the named form | `plugins/bht-team/skills/seams/github.md` |
| The GitHub table of each seam | `plugins/bht-team/skills/seams/github-tracker.md`, `plugins/bht-team/skills/seams/github-code-host.md` |
| Adapters, and the firm rules they cannot weaken | `plugins/bht-team/skills/seams/adapters.md` |

The tests that held this document hold those files now: `tests/test_seams_contract.py`.

## Decisions the owner may overrule

The issues did not settle these. Each is built as written here, and an overruled one changes the file it names.

1. **A session without the named form uses another one** (`github.md`, step 2 of "When a session lacks the form the profile names"). Overruled: it stops and names the form the profile asks for.
2. **A named form that cannot do one operation hands that operation to another form** (`github.md`, step 3 of the same). Overruled: the operation is not supported in that session, so an optional one is skipped and a required one stops the run.
3. **The server keeps the tools it has.** The nine operations it cannot do go through another form (`github.md`, What each form cannot do). Overruled: the extras plugin grows a tool for each.
4. **The seam settings are read from the default branch's profile, then from its `branches.base`** (`SKILL.md`, rule 7). Overruled: the working tree is read outside a review, as the rest of the profile is today.
5. **A branch whose protection cannot be read counts as protected** (`SKILL.md`, Branches no agent writes to). Overruled: only the profile's branches and the default branch are closed.
6. **A tracker that cannot close an issue from a pull request can name a done status** that the main session sets after the owner merges (`SKILL.md`, rule 12, "After the merge"). Overruled: the owner closes the issue, as rule 10 first said, and the adapter's `Closing line` is `none`.
7. **A tracker that cannot say who may write lists the accounts that may in the adapter's `Setup`** (`tracker.md`, `read-issue`). Overruled: every author is untrusted, and a handoff, a design link or a request in a comment is asked of the owner.
