---
name: performance-standards
description: Performance rules for a UI and the service behind it, as a default a repo can turn off on request (the rule group performance in standards.off) - a page loads only what it renders, no barrel or registry imported whole into a client bundle, every iframe/worker/embed counted as a whole app with a budget, mobile WebKit (iPhone Safari and Chrome) as the bar, budgets enforced in CI, numbers stated in the PR. Each rule gives its reason. Preloaded into frontend; reviewer loads it for a UI diff; load it for any change to bundling, imports, routes, live examples, iframes or heavy dependencies.
user-invocable: false
---

# Performance standards

The pages are the product. A page that is slow or dies on a phone is a broken page, whatever the desktop shows. These rules exist because one release shipped a docs page that loaded the whole component library into every live-example iframe: Chrome held it at 250 MB, iPhone Safari killed it at about 2 GB ("A problem repeatedly occurred"), and every check passed because every check ran in desktop Chromium. The repo's CLAUDE.md and `.claude/bht-profile.json` name its own budgets and commands; where they say more, they win.

These rules are a default: on in every repo, and turned off only when the repo's owner asks, by listing `performance` under `standards.off` in the profile. Every rule below gives its reason. `**Group:**` under a heading puts that section's rules in the group, and `**In every repo:**` marks the one rule that is not about speed or memory and has no switch. How a group is read is in issue-spec, "Rule groups": with `performance` in the list these rules are not applied and not raised, in any form, and no number is asked for.

## A page loads only what it renders

**Group:** `performance`. **Reason:** every byte a page loads and does not render is downloaded, parsed and held in memory for nothing, and a phone has little of each to spare. The rule marked as holding in every repo is about what must not be public and belongs to no group.

- Import the thing you use, never the collection it lives in. `import { CheckIcon } from "@scope/atoms.icon"` from a package whose glyphs are pure-annotated modules is fine; `import * as everything`, an object that spreads every package, or a generated "registry" module imported eagerly into client code is a must-fix. Reason: a bundler keeps everything an eager import can reach, so one import of a collection ships the whole collection to every page.
- Code the page does not need for its first view is loaded on demand: `import()` behind the interaction, the route or the viewport that needs it. A generated loader map (`{ pkg: () => import(pkg) }`) is the pattern for "any of N things"; a static import of all N is not. Reason: the first view is what a visitor waits for, and code for a dialog they may never open delays it.
- Content that never changes after build (catalog tiles, thumbnails, previews of static examples) is rendered at build time to static HTML. It ships no component JavaScript. Reason: HTML that is already rendered costs the phone nothing to run.
- Server-only data (catalogs, histories, JSON indexes) never reaches a client bundle. A client component that imports one is a must-fix. Reason: an index of the whole catalog in a bundle is downloaded and parsed by every visitor to read one entry. **In every repo:** anything not meant to be public never reaches a client bundle, a secret or a personal field least of all, whatever this group says (security-standards, pii-compliance), because everything in a bundle is public.
- A package's published entry point keeps per-export modules tree-shakable: `sideEffects` lists only stylesheets, factory calls carry `/*#__PURE__*/`, and a name-keyed convenience API that pulls in every member lives on its own entry point, not the main one. Reason: one export with a side effect makes the bundler keep the whole package in every app that installs it.

## Every instance is a whole app

**Group:** `performance`. **Reason:** an iframe, a worker or an embed loads its own copy of everything it uses, so its cost is multiplied by how many of them are on the page.

- An iframe, a worker, a web component with its own runtime, or an embed boots a full copy of everything it loads. Count it per instance: ten iframes are ten apps. Reason: a cost measured once and shipped ten times is ten times the cost.
- Anything that repeats per instance has a budget, states it in code (a constant with a comment), and unmounts when it is off screen. Mount near the viewport, unmount with a wider margin, so layout shifts cannot flap it. Reason: an instance mounted off screen takes memory for something nobody sees, and a limit that is not written down is passed without anyone deciding to.
- The same large script must not run in a page and in its own same-origin frames. Give the frame only the modules its program needs. Reason: WebKit runs them in one process and pays for both realms; with a ~1 MB shared chunk the cost reached ~950 MB per frame.

## Mobile WebKit is the bar

**Group:** `performance`. **Reason:** a page can pass every desktop check and still be closed by a phone for the memory it takes.

- iPhone Safari and every iPhone browser (Chrome included: Apple requires WebKit) kill a page at roughly 1 to 1.5 GB, far below desktop. Desktop Chromium numbers do not prove a page is safe. Reason: the limit that closes the page is the phone's, and a desktop never reaches it.
- A UI change that adds a dependency, a route, a repeated element or an iframe is checked in Playwright WebKit with an iPhone device profile, not only in Chromium. Memory is the WebContent process RSS; script cost is the transferred and parsed JS. Reason: the engine that will run the page is the only one whose numbers count.
- A bug that shows only on iPhone is reproduced in WebKit before it is "fixed": measure, bisect between known-good and known-bad builds, change one thing, measure again. A fix without a before and after number is not done. Reason: a fix nobody measured is a guess, and the next release finds out.

## Budgets live in CI

**Group:** `performance`. **Reason:** a budget nobody checks is passed one small pull request at a time.

- Each app keeps a budget per page type: JS for the main document, JS per repeated instance (per iframe), and frames or instances mounted at once. A test fails the PR when a page exceeds it. Raise a budget only in the PR that explains why, with the numbers. Reason: a limit a test enforces is noticed in the pull request that crosses it, and not by a visitor.
- The e2e suite of a UI app has a WebKit project for its heaviest pages. Reason: without one, a failure that shows only in WebKit passes CI.
- A regression test names the defect it guards: "a Button example frame never fetches the rich-text editor chunk" is a test; "the page loads" is not. Reason: a test that only loads the page still passes when the defect comes back.

## The PR states the numbers

**Group:** `performance`. **Reason:** "should be fine" cannot be checked, and a number can.

- A PR that touches bundling, imports of shared packages, routes or repeated elements states the before and after: JS per page and per instance, and WebKit memory for the heaviest page it touches. "Should be fine" is not a number. Reason: the reviewer cannot weigh a cost nobody measured, and the next change has nothing to compare with.
- The reviewer treats a missing number on such a PR as should-fix, and a page that loads what it does not render as must-fix. Reason: a page that loads what it does not render is the defect itself, and a missing number only leaves it unproven.
