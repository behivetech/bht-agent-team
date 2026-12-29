# Changes after the pull request exists

Read this when the head moves, or a change is asked, after the pull request is open and its verdict is posted.

## After the pull request exists

The same pattern whatever moved the head or asked for a change: the owner's comments or review, a red CI check, an e2e failure, a must-fix confirmed from the second opinion.

1. The builder that owns the files fixes everything asked in one batch, verifies locally, pushes once and returns. It posts nothing, and you run the audit after it ("The audit after a builder").
2. **Is a second review worth it?** The verdict posted at ready stands unless one holds:
   - **CI failed and the fix is more than trivial.** A trivial fix changes no behaviour: formatting, a lint autofix, a typo, a snapshot or lockfile refresh, a test-only correction of a few lines. Read `git diff "<reviewed head>..<head>"`, decide, and say which in your report. The same test applies to an e2e fix.
   - **The owner asked for changes** in a PR comment or review from a trusted author, and the builder has pushed them.
   - **The PR is high-risk** (the tier list in "The review step"): one pass on the final head however small the change, once, after CI is green and fixes are in, not after every push.
   - A must-fix confirmed from the second opinion is a review finding, so its fix is reviewed.

   When none holds, stop: no reviewer runs, nothing is posted, and your report names the reviewed and current heads and why the verdict stands.
3. Otherwise re-check privately: `bht-team:re-reviewer` with the report you hold when the change fixes its findings, else `bht-team:reviewer` told report only, scoped to `<last posted verdict head>..<head>`. The two-round cap holds here, counted per cycle of changes.
4. When clean, run `bht-team:reviewer` told **publish** once and post what it returns, as the closing review does: one updated verdict for however many rounds it took, with its new id kept.
5. Post a handoff comment only when the cycle changed a Decision or left an Open question for the owner; a cycle that only fixed what was asked needs none. Reply to the owner's review threads only where a requested change was not made, saying why.
