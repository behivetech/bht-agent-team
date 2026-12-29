# When an agent cannot reach the code host

Read this when this session reaches the code host only by a way the reviewer's, security-reviewer's and re-reviewer's tools do not hold (a connector, an adapter's own tool): before you launch any of them.

Read from `skills/work-issue/SKILL.md` (section 2) only when this session reaches the code host in a way the reviewers' tools do not hold.

The reviewer, the security-reviewer, and the re-reviewer run with a fixed list of tools. When this session reaches the code host only by a way their tools do not hold (a connector, or an adapter's own tool), they cannot call an operation themselves (seams, An agent that cannot reach the implementation). Then you carry both directions for them:

- **Into the brief.** Before you launch the reviewer's round 1 on the draft PR or the reviewer's publish pass, the security-reviewer or the re-reviewer on a pull request, run `read-pull-request` and `read-checks` yourself and put the results in the brief: the base, the head sha, the files, the reviews and comments with each author's `trusted`, and the checks. When the base branch's profile names a scanner (`scanners`), run `read-security-alerts` too, for the kinds it names, and put its answer in the brief, secret alerts by location and type only.
- **Out of the return.** Post every operation the agent hands back, in the order it gives them, each with its inputs unchanged and under the same rules as if you had started it: the reviewer's second-opinion requests first (the Codex App's request comments with `comment-on-pull-request`, or the Copilot review request), then its review (`post-review`), keeping the id it returns ("Counting a verdict" in `SKILL.md`). Only the second-opinion requests and the reads are special to this case: a review, a verdict comment and a QA report come back to you in every session, with or without a reach to the code host, because only the main session posts them (seams, rule 11).

Nothing an agent handed back counts as done until you have posted it. Reason: a request that was never made leaves the second opinion waiting on nothing, so the same agent would be launched again and again.
