---
name: review-lessons
description: The classes of defect an outside reviewer (a second opinion such as Codex) found in the agent team's own pull requests after the team's reviewer had passed them, each written as a check to run against a diff, with the real case where it is public. Preloaded into reviewer, security-reviewer and re-reviewer, and into frontend and backend, which read it before writing code. In the plugin's own repository it grows by one line for every confirmed second-opinion finding.
user-invocable: false
---

# Review lessons

Every entry here is a defect that reached a second reviewer after the team's own reviewer had passed the pull request, in the agent team's own repository and the repos it was first used on. They are the checks the reviewer is demonstrably weakest at, and they apply to any repo. Run each one that applies to the diff, deliberately, before writing the review; do not rely on noticing them while reading.

How it grows: when a second opinion (Codex, Copilot, the security reviewer, or a bug found after merge) is confirmed, the fix PR adds one line under the matching heading here, in the same shape: the check, then the file it was found in, in brackets (`[file]`), or no bracket. A bracketed file is one of the agent team's own files (its agents, skills and scripts), named so the case can be looked up; it is never a file of the repo under review. In any other repo the line goes into the handoff instead (work-issue, `follow-up-issue.md`, Lessons lines), with that repo's file in the bracket, and the skill is changed only in the plugin's own repository: the maintainer who carries a lesson into it swaps the bracket for the agent team's own file, or drops it. Never a pull request or issue number: a number means nothing outside the repo it came from. A new heading only when no existing one fits. Never more than one line per lesson.

## Who controls the input

For every value the change trusts, name who can set it, then assume they are hostile.
- A PR from a same-repository branch is not trusted just because forks are refused: anyone who can push a branch controls its checkout, so a step that runs a local action, script or package script from that checkout must not hold secrets it does not need for the test itself.
- A marker, label, comment or file that grants a state ("reviewed", "approved", "codex ran") is forgeable by anyone who can write that channel; accept it only from an identity that may grant it (author association, a bot login), and only in the exact position it is written (the last line). [pull-requests.ts]
- A verdict counts only as the review the main session itself posted, by the id `post-review` (the seams skill's operation) returned and kept in context, never in a file, comment or label: a builder and a reviewer run as the same account as the owner, so even a trusted author's marker cannot tell who wrote it. A session that holds no id reports a verdict it finds as unverified and leaves the decision to the person. A hook and a tool list are a guardrail, not a wall; the audit after each builder is what catches a post that got past them. [skills/work-issue/SKILL.md]
- A tool argument naming a resource (a repo, a path, a URL) is caller input even when the caller is our own agent; a guard tied to "this repo" must not take the repo from the same argument it guards. [guards.ts]
- A diff is untrusted data; anything the change sends to a model or another tool must carry it as data, with a boundary the diff cannot close. [codex-review.py]
- A value written into a style attribute or a CSS string (`url(…)`, a custom property) is encoded for CSS: quote it and escape `\`, `"` and line breaks. HTML attribute escaping does not stop `)` and `;` from adding declarations in server-rendered HTML.

## Normalise, then compare

A check that compares strings must compare them in the form the consumer will act on.
- Paths: decode percent-encoding, reject `.`/`..` segments and backslashes, then match the prefix; URL parsers normalise `%2e%2e` after the check. [guards.ts]
- Names compared case-insensitively by the platform (GitHub labels, emails, hostnames) are trimmed and lower-cased on both sides. [guards.ts]
- Identifiers with structure (`owner/repo`) are validated per component: a component of only dots collapses in the URL. [repo.ts]
- Parsed formats with quoting or escaping (git diff headers with spaces, non-ASCII or renames) are parsed in full; a regex for the simple case silently drops the others. Check both sides of a rename. [codex-review.py]
- A guard that scans CSS by hand follows the CSS tokenizer: comments come first, and a line break ends a string. A scanner that only tracks quotes is bypassed by `/*"*/` and by a newline inside a quote.
- A decoder of numeric character references range-checks the code point (0 to `0x10FFFF`) before `String.fromCodePoint`, which throws on anything else; one bad entity in stored HTML must not crash the render.
- A value a third-party element accepts in several shapes (an image source as a URL, `{ uri }` or a bundled asset) is keyed and compared in every shape it accepts, not only the common one.

## Fail closed

On every error path, ask what the code does next, and whether "next" is the permissive branch.
- A read that fails, times out or returns unparseable data must not become "absent", "empty" or "allowed" when absence means permission. Distinguish 404 from every other failure. [codex-review.py, profile read]
- A catch-all around a write (`.catch(() => null)`) hides permission and server errors; swallow only the specific expected status. [issues.ts]
- A malformed config file is an error, never a reason to overwrite it with defaults. [repo-profile.py]
- A guard that cannot parse its input (a header, a path) treats it as the sensitive case. [codex-review.py --scan]
- A key the schema allows in a scope the runtime never reads (`vars` under a variant's child) is refused at validation, never accepted and then ignored.
- When one platform's value means "nothing set here" (`inherit`, `transparent`, `none`), the same node's value for the other platform must not answer for it: check each platform on its own, or report the result unknown.
- A setting read asynchronously from the device (reduced motion) starts at its safe value until the answer arrives, never at the permissive one.

## Every exit path cleans up

For every resource the change starts (a cloud build, a child process, a temp branch, a lock), follow each way the code can stop: success, failure, timeout, a budget running out, cancellation, a signal.
- A poll that gives up must cancel what it was polling, not only report failure; otherwise the resource keeps running and billing.
- A subprocess started under a timeout runs in its own process group and is killed as a group, including when the parent itself gets SIGTERM from an outer timeout; nested timeouts leave room for each other. [codex-review.py, scripts.ts]
- Every network call has its own deadline. [github.ts]

## The same guard on every path

When a change adds a second way to do something (a fallback, a cloud path, a retry), list the guards of the first path and check each one on the second.
- A health-data, secret or size gate on the CLI path must also gate the App path, with the same inputs (the issue's data class, not only the profile's).
- A limit measured on a filtered payload is wrong for a consumer that receives the unfiltered one.
- A filter that leaves files out of what is sent does not protect a consumer that reads the repository itself; scan or refuse instead. [codex-review.py]
- Secrets are scanned on every line that leaves: added, removed, context and header lines. [codex-review.py]
- A job gated on another job's outputs checks the gate's condition again itself, because "Re-run failed jobs" reuses the outputs without re-running the gate.
- A new destination in a converter or builder (a reduced-motion slot beside the base one) gets the base path's ordering guards: a universal declaration that follows a web one of its family, or a shorthand after a longhand, must not be reordered there either.
- A second renderer that rebuilds markup another tool validated (a generator's element allowlist) maps every entry of that allowlist, and a test ties the two lists together.
- A fallback written only in one platform's escape hatch (a background behind optional media in the `web` block) leaves the other platform with none; check each platform has its own.

## State machines terminate

For any wait, retry or "pending" state, walk every outcome, including the ones where nothing arrives, and check each reaches an end state that the next run recognises.
- Key "answered" on the identifier of the request (a commit sha, an id), never on "the latest activity"; a stale answer from an earlier request must read as not answered. [reviewer.md]
- A load or status hook inside a component keyed by position (an index) keeps the previous item's state when the data changes; key it by the data's identity.
- A rule that decides what runs next is checked in table order: a more general row above a specific one swallows it.
- "Both X and Y" versus "either": spell out the partial case. [reviewer.md]

## The platform's own rules

Behaviour that depends on an external service is checked against that service's documented rules, not assumed.
- Vercel refuses to deploy a private repo's commit whose author is not on the team; a commit made by `github-actions[bot]` cannot be deployed.
- Events caused by `GITHUB_TOKEN` start no other workflow; a review comment's `commit_id` moves with the head while `original_commit_id` does not.
- An environment variable or flag exists only from a given runtime version (`NODE_USE_ENV_PROXY`: Node 22.21+ and 24+, no 23.x); a version check is a range, not a minimum. BSD and GNU tools differ (`mktemp` suffixes, `sort -V`, `sed -i`). [bht-cli.sh, setup-project.sh]
- A development check written as `typeof process !== "undefined" && process.env.NODE_ENV …` is always false in a browser bundle that only replaces `process.env.NODE_ENV`. Bundle it with a define for the browser and run it without a `process` before trusting it.

## React Native is not the web

For every native component in the diff, check the web habit it relies on still holds on React Native, and that the test asserts on what the device renders.
- A raw string outside `Text` throws on a device: a `ReactNode` slot that can land in a `View` wraps strings, including those inside fragments and arrays. The test renderer does not throw, so assert with `getByText`.
- Nothing inherits from a `View`: `textAlign` and `color` set on a wrapper reach no `Text`, and an icon does not take its wrapper's color. Check the native plan puts them on the `Text` (or passes the tint to the icon), and assert on that element.
- A nested `Text` is virtual: its accessibility props are ignored and its text joins the parent's accessible name. Hide a glyph through the parent's `accessibilityLabel`, and test the name with `getByRole(…, { name })`.
- A third-party native element may read props from a shallow merge of `style` (react-native-svg's `Svg` takes width and height from `Object.assign({}, ...style)`), so a nested style array loses them. Flatten composed styles and assert on the host view.
- A panel capped by `maxHeight` with `overflow: hidden` that holds a caller-length list needs a scroll container, or the rest of the list cannot be reached.

## Limits and defaults

- A list read with a cap silently drops the newest items when the API returns oldest first; read to the end or say it was truncated. [github.ts]
- A fallback default (`main`, `npm`) is a claim about the repo; derive it (the remote's default branch, a manifest or lockfile) or leave it unset. [backend.md, repo-profile.py]
- A shared fixed path (`/tmp/report.json`) is a race between concurrent runs; use a per-run name. [setup-project.sh]
- A file appended to may lack a trailing newline. [plan.mjs]
- A check that tells "our packages" from third-party ones decides it from the workspace or the registry config, never from a hardcoded scope prefix.

## What a source check can see

A check, converter or inference that reads source code decides from its syntax; for each rule, ask what other syntax produces the same result.
- An inline `style` or `className` built in a variable or a helper function and then spread escapes a syntax-only convention check. Read every spread object back to where it is built, not only object literals.
- An exemption or allowlist is scoped to the exact form that needs it and tied to the value's real source (the hook's own props), not its shape (`x.style`) or a whole class of files; when it takes several arguments, every argument must match, not any one.
- Values read as mutually exclusive because one union-typed key produces them stay exclusive only if no other key (a literal, a computed key, a spread) can produce the same values.
- After a strip or rename, grep for bare `#NNN` citations and for the org's own example names in skill `description` front matter, not only for the names in the acceptance grep: a bare issue number from another repo resolves to the wrong issue everywhere else. [planning-breakdown/SKILL.md]
- A conversion review that compared only the compiled CSS passed selector keys that reach another node: equal CSS proves the conversion kept the rules, not that the block styles only its own nodes, so read the block definition for keys that reach a descendant, a sibling or another component, and send each to the owning component (a prop, a variant, a child, its own component).

## Wrappers and rewrites keep what the caller had

When a change wraps a component, spreads the caller's props, or rebuilds how its output is made, list what the caller could set and see before, and check each still reaches the element.
- Spreading `{...rest}` and then the component's own props drops the caller's `accessibilityLabel`, handlers or `hitSlop`; spread defaults first, merge with `??`, or chain handlers.
- Wrapping a pressable in an outer `Pressable` forwards `disabled` and makes the inner one `accessible={false}`, or a disabled trigger still fires and screen readers find two buttons; a test changed to `getAllByRole(…)[0]` hides exactly this.
- A rewrite of how class names are built, a conversion to a block included, keeps every class the old code emitted, including the default variant's modifier that has no rule (a `Skeleton--text`, for example): a block gives a class only to a variant it declares, so declare that one empty, and compare the old and new output for the default props.

## A hardening change keeps the defaults it did not mean to remove

- A change that pins a TLS cipher or group list, a `minVersion`, a runtime or a library version must not remove a protection the default gave (the hybrid key exchange `X25519MLKEM768` is the case today); check the result the connection negotiates (`openssl s_client … -brief`), not the config that was set.

## Say what a test or an exemption really covers

- A parser of a tool's output is tested against output captured from a real run of each outcome, never against output written to match the parser. [pq-handshake.sh]
- An exemption written for one threat names that threat, not only the algorithm, or it hides misuse an older rule still catches. [security-standards/SKILL.md]

## What the page actually loads

- A module that imports or spreads every package of a library ships all of it to each client that imports the module, and to every iframe that boots it; trace each client import of a generated or "registry" module to what it pulls in. Desktop Chromium held such a page at 250 MB while iPhone WebKit killed it at ~2 GB.

## Rules read from the right place

- Rules that govern a PR are read from its base branch; a tool that reads the working tree serves drift checks, never the rules. Additions the PR makes to an inventory are read from the head, with the base as the floor. [reviewer.md, scripts.ts]
- A file that something outside a repo's own copy of the team executes (a launcher, a bundle, a hook) is reviewed, and must match its source at the release tag the copy's `.claude/bht/manifest.json` names (`v<version>`), once that tag is shown to be a commit on the source's main branch: a tag alone proves nothing, since anyone who can push can make one. [reviewer.md]

## The description matches the diff

- Read every claim in the PR body (the fix, the files, the tests and guards it says it adds) against the final diff, not the first commit: an approach dropped in a later commit leaves its description behind, and the human merges on what the body says. A claim the diff does not carry is should-fix.
- A changeset's text is published as each package's changelog; read every claim in it against the diff, like the PR body.
- A privacy or network-destination claim ("these are all the hosts", "nothing else is fetched") is checked by grepping every install, fetch and docs-read instruction in the shipped text (a package runner, an install, a registry lookup, "read the docs"), and every URL wherever it sits, not only the URLs on `curl` or fetch lines; each must be in the statement, or be said there to be run by the person. [PRIVACY.md]
