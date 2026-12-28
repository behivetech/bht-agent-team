# How the smoke pass is sized and rerun

Read this when you check a report's `**Scope:**` line or its rows against the QA notes, when the QA agent's smoke pass looks too small or too large, and when a failed report's fix lands and `/qa-release` runs again on the new head.

The agent sizes the smoke pass itself. When the app's QA notes have the section "Which steps a release needs", it always runs the core steps, runs an area's steps only when the shipped issues or the release diff touch that area, runs everything when something shared changed or when in doubt, trims the setup to what the chosen steps need, and gives a release that does not change the app only the core steps. After a fix lands on the head branch it re-checks only the rows that failed and the areas the fix touched, and carries the other rows over from the report of the earlier head. The shipped issues' acceptance criteria are all verified regardless. When the notes have no such section, it runs the whole checklist, as before.

A failed report names the shipped issue; the fix goes on the head branch and the release PR runs again, then `/qa-release` runs again on the new head. That run is still one complete report for the new head; with the scope section in the notes it re-checks only what failed and what the fix touched and says which rows it carried, and without it the whole pass runs again.
