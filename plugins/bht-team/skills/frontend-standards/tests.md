# Tests for UI

Read this when you write, change or review a unit test, a snapshot or an end-to-end spec for UI, and before you hand off any UI change that adds or changes behavior.

## Tests

**In every repo:** a test is there to fail when the behaviour breaks, and that is not style. **Reason:** a test that cannot fail for the right cause guards nothing, and it still shows green. The end-to-end rule follows a key of its own, and the snapshot rule is a convention that names `codeShape`.

- Unit tests with the project's runner, testing behaviour through the rendered output and user events, not through internals. Reason: a test tied to the internals fails when the code is tidied and passes when the behaviour breaks.
- When the profile has an `e2e` step, every user flow in an issue's acceptance criteria gets an end-to-end spec, written for the tool `e2e.tool` names (Playwright when the key is missing); the e2e-runner runs them against the dev server or a preview the owner deployed (`hosting.previewCommand` in the profile). With `e2e: none`, or no `e2e` key, no spec is written and none is asked for: say `e2e skipped: the profile names no end-to-end tool` once. **Belongs to:** `e2e` in the profile (issue-spec, "Optional steps"), and no group of `standards.off`. Reason: a flow is proven only by running it the way a person does, and a spec nothing runs is dead code.
- Snapshot tests only for generated class name output, never for whole components. **Group:** `codeShape`. Reason: a snapshot of a whole component fails on every change to its markup, so it is updated without being read and guards nothing.
