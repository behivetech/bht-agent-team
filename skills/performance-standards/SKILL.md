---
name: performance-standards
description: Performance rules for every BEhive Tech UI and service - a page loads only what it renders, no barrel or registry imported whole into a client bundle, every iframe/worker/embed counted as a whole app with a budget, mobile WebKit (iPhone Safari and Chrome) as the bar, budgets enforced in CI, numbers stated in the PR. Preloaded into reviewer and frontend; load it for any change to bundling, imports, routes, live examples, iframes or heavy dependencies.
user-invocable: false
---

# Performance standards

The pages are the product. A page that is slow or dies on a phone is a broken page, whatever the desktop shows. These rules exist because one release shipped a docs page that loaded the whole component library into every live-example iframe: Chrome held it at 250 MB, iPhone Safari killed it at about 2 GB ("A problem repeatedly occurred"), and every check passed because every check ran in desktop Chromium. The repo's CLAUDE.md and `.claude/bht-profile.json` name its own budgets and commands; where they say more, they win.

## A page loads only what it renders

- Import the thing you use, never the collection it lives in. `import { CheckIcon } from "@scope/atoms.icon"` from a package whose glyphs are pure-annotated modules is fine; `import * as everything`, an object that spreads every package, or a generated "registry" module imported eagerly into client code is a must-fix.
- Code the page does not need for its first view is loaded on demand: `import()` behind the interaction, the route or the viewport that needs it. A generated loader map (`{ pkg: () => import(pkg) }`) is the pattern for "any of N things"; a static import of all N is not.
- Content that never changes after build (catalog tiles, thumbnails, previews of static examples) is rendered at build time to static HTML. It ships no component JavaScript.
- Server-only data (catalogs, histories, JSON indexes) never reaches a client bundle. A client component that imports one is a must-fix.
- A package's published entry point keeps per-export modules tree-shakable: `sideEffects` lists only stylesheets, factory calls carry `/*#__PURE__*/`, and a name-keyed convenience API that pulls in every member lives on its own entry point, not the main one.

## Every instance is a whole app

- An iframe, a worker, a web component with its own runtime, or an embed boots a full copy of everything it loads. Count it per instance: ten iframes are ten apps.
- Anything that repeats per instance has a budget, states it in code (a constant with a comment), and unmounts when it is off screen. Mount near the viewport, unmount with a wider margin, so layout shifts cannot flap it.
- The same large script must not run in a page and in its own same-origin frames. WebKit runs them in one process and pays for both realms; with a ~1 MB shared chunk the cost reached ~950 MB per frame. Give the frame only the modules its program needs.

## Mobile WebKit is the bar

- iPhone Safari and every iPhone browser (Chrome included: Apple requires WebKit) kill a page at roughly 1 to 1.5 GB, far below desktop. Desktop Chromium numbers do not prove a page is safe.
- A UI change that adds a dependency, a route, a repeated element or an iframe is checked in Playwright WebKit with an iPhone device profile, not only in Chromium. Memory is the WebContent process RSS; script cost is the transferred and parsed JS.
- A bug that shows only on iPhone is reproduced in WebKit before it is "fixed": measure, bisect between known-good and known-bad builds, change one thing, measure again. A fix without a before and after number is not done.

## Budgets live in CI

- Each app keeps a budget per page type: JS for the main document, JS per repeated instance (per iframe), and frames or instances mounted at once. A test fails the PR when a page exceeds it. Raise a budget only in the PR that explains why, with the numbers.
- The e2e suite of a UI app has a WebKit project for its heaviest pages, so a WebKit-only failure cannot pass CI.
- A regression test names the defect it guards: "a Button example frame never fetches the rich-text editor chunk" is a test; "the page loads" is not.

## The PR states the numbers

- A PR that touches bundling, imports of shared packages, routes or repeated elements states the before and after: JS per page and per instance, and WebKit memory for the heaviest page it touches. "Should be fine" is not a number.
- The reviewer treats a missing number on such a PR as should-fix, and a page that loads what it does not render as must-fix.
