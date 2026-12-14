---
name: coding-standards
description: "The team's code rules that lint cannot fully judge, for any JavaScript or TypeScript in any BEhive Tech repo: control flow shape, function and file limits, naming, documentation, and how to handle a lint failure. Preloaded into frontend, backend and reviewer; load it when writing or reviewing code outside those agents."
user-invocable: false
---

# Coding standards

The code must read the same no matter which agent wrote it, and a human must be able to open any file and understand it in a minute. The base is Airbnb's style, converted for ESLint 10, in the repo's lint config and the shared config it extends (CLAUDE.md, Commands, `Lint config:`); these rules sit on top. Lint enforces what it can; this skill covers the judgement calls and explains the why so you apply them in new situations.

## Shape of the code

- **Lookup objects, not branches.** A `switch`, or a chain of `if`/`else if` on the same value, becomes an object keyed by that value (or a `Map` when keys are not strings). Reason: adding a case is adding a key, and the shape is testable as data.
- **Defaults first, conditions last.** Set the default value, then override under the condition. Never start with the exception.
- **One return per function.** Compute the result into a variable and return it at the end. Guard clauses that throw are fine; early `return` is not. (A custom lint rule enforces this.)
- **Braces always**, even for a one-line `if`.
- **Arrow functions** for everything except class methods. Named function declarations only where hoisting is needed and documented.
- **Classes only where they genuinely fit**: a stateful service, an error type, a backend repository. No inheritance except `extends Error`. Prefer plain functions and closures.
- **No magic numbers or strings.** Named constants in `SCREAMING_CASE` at module top or in a `constants` module; `0`, `1`, `-1` are allowed inline.
- **No mutation of inputs.** Return new objects; spread, `map`, `filter`, `reduce`. Local mutation inside a function is fine when it never escapes.
- **Crockford's bad and awful parts are errors**: `==`, `with`, `eval`, implied globals, `arguments`, fallthrough, `new` on a primitive wrapper, trailing commas in the wrong places are all caught by lint. Do not reach for them and then disable the rule.

## Generators first

A generator carries the conventions: the skeleton, the package config, the docs and the class names. Something written by hand misses the files the build, the docs site and the reviewer expect, and nothing warns about it.

- Before creating a component, package, app, page or doc, check the repo's generators: `generators` in `.claude/bht-profile.json` (detected from `gen:*` scripts, or from the plop config's generator names). Where the repo uses plop, read the generator names from its plopfile and generator folders. Never run the generator command with no generator named to list them: it opens an interactive menu and waits.
- Run the matching generator non-interactively, with its answers as arguments in order. Then edit what it wrote. Never rename or move a generated file.
- When no generator fits, stop and ask the owner. Never write a new generator, hand-build the skeleton or copy an existing package as a starting point unless the owner says to.
- A new repo starts from a public starter, not from scratch and not from a copy, and setup-project gives the command. The two BEhive starters, `create-bht-component-registry` for a component registry and `create-bht-app` for an app once it's published, go with the BEhive registry: name one only for a repo whose components come from it (`components: behivetech` in the profile; for a repo that does not exist yet, the person's yes to the BEhive registry). For any other repo the starter is the framework's own official one, such as the official Turborepo starter setup-project suggests. Reason: a BEhive starter builds a repo on that registry's conventions, and a team that chose another component source would start by taking them out.

## Don't repeat yourself, and build for the next change

- **One source of truth.** Before writing a helper, constant, type, schema, validation rule, query or style, search the repo for an existing one (`rg` the name and the behaviour) and use or extend it. A second copy of logic that must change together is a defect, not a style choice: the copies drift. The fix is to extract it to the lowest shared layer (a util package, a shared module, the schema the types are inferred from).
- **Derive, don't restate.** Types come from the schema (`z.infer`), constants from config, docs from the code (JSDoc, generated props tables), lists from one array. A value written in two places is written in one and read in the other.
- **But not too early.** Two similar-looking pieces that change for different reasons stay separate. Extract on the second real duplicate of the same rule, not on a resemblance. A shared abstraction with flags for each caller is worse than two plain functions.
- **Scale with the data, not the demo.** Every list from a store or API is paginated or bounded. No query inside a loop (N+1): batch it or `include` it. No whole-table reads, no unbounded `Promise.all` over user-sized input (use a concurrency limit). Indexes for every new filter and sort column. Work that can take seconds goes to a background job, not a request.
- **Built to be changed.** A new case is a new entry in a lookup or a registry, not an edit to five files. Configuration over hard-coding where a second repo or environment will need a different value. Public APIs (exported props, routes, package exports) change additively; a breaking change is versioned and noted.

## Limits (lint enforces them; design to stay well under)

| Limit | Value | When you hit it |
| --- | --- | --- |
| Cyclomatic complexity | 10 | extract a lookup object or a helper |
| Nesting depth | 3 | invert the condition, extract |
| Parameters | 3 | pass one options object |
| Function length | 40 lines | split by responsibility |
| File length | 300 lines | split by concern, one export group per file |
| Circular imports | 0 | move the shared thing down a layer |

## Naming and documentation

- Files: `kebab-case.ts`; React components `PascalCase.tsx` matching the export; tests beside the code as `<name>.spec.ts` (or the repo's existing convention, which wins).
- Variables and functions: `camelCase`, verbs for functions, nouns for values, booleans as `isX`/`hasX`/`canX`.
- **JSDoc on every export**: one sentence on what it does and why it exists, `@param` and `@returns` where types do not say enough. Internal helpers get a comment only when the why is not obvious.
- Comments say why, never what. A comment that restates the code is deleted.
- User-facing text never lives in code as a literal; it goes through the repo's i18n library (frontend-standards, "Text, styles and tokens"). A repo whose profile says `standards.i18n` is `none` is exempt.

## Lint and formatting

- The ESLint and Stylelint configs are the repo's own, or a shared config it extends, pinned by version. **Never edit a lint config** (a hook blocks it). An exception goes to the human as a request with a reason; they add it where the config lives.
- Builds fail on any warning. Fix the code, not the rule.
- `// eslint-disable-next-line <rule> -- <reason>` is allowed only with a reason on the same line, and only when the fix would make the code worse. The reviewer treats a disable without a reason as must-fix.
- Where Airbnb's 2021 choices are outdated, these rules override them with the reason written beside the override: `for...of` is allowed (iterables are standard now); `defaultProps` is not required (function components use default parameters).
- When the repo's lint and this skill disagree, lint wins: follow it, and take the rule to the human with the reason. The lint config is off limits to agents.
- Formatting is Prettier's business; never argue with it, never hand-align.

## Tests

- A test asserts behaviour through the public interface, never an implementation detail.
- Name tests as sentences: `it('rejects an expired token')`.
- One acceptance criterion from the issue becomes at least one test.
- No test depends on another test's side effects or on wall-clock time; fake the clock.

## Existing code

Code written before these rules will not pass. Do not fix unrelated files in a feature PR. Note what you saw under Open questions; the human plans clean-up issues per area.

What your own change replaced is not existing code: remove it, update everything that describes it and finish the outside setup it needs in the same PR. The reviewer's Leftovers check (reviewer, section 5, item 13) is the one list of what counts, and each item on it is a must-fix.
