---
name: coding-standards
description: "The code rules that lint cannot fully judge, for any JavaScript or TypeScript: control flow shape, function and file limits, naming, documentation, generators first, one source of truth, and how to handle a lint failure. Each rule gives its reason and says what it belongs to: the shape, limit and naming rules are the house style group codeShape, which a repo can turn off in its profile (standards.off), and the rules that hold in every repo are marked. Preloaded into frontend, backend and reviewer; load it when writing or reviewing code outside those agents."
user-invocable: false
---

# Coding standards

The code must read the same no matter which agent wrote it, and a human must be able to open any file and understand it in a minute. The repo's lint config and the shared config it extends (CLAUDE.md, Commands, `Lint config:`) are the base; in the house style that base is Airbnb's style, converted for ESLint 10, and a repo with a lint config of its own keeps it. These rules sit on top. Lint enforces what it can; this skill covers the judgement calls and explains the why so you apply them in new situations.

This is a house style, and an opinionated one on purpose: one shape for the code is worth more than each author's favourite, because a reader learns it once and then reads every file. It is on by default. Every rule below gives its reason and says what it belongs to. `**Group:**` names the rule group a repo can turn off in `standards.off` in its profile, `.claude/bht-profile.json`; here that is `codeShape`. `**In every repo:**` marks a rule that is not a matter of style: it belongs to no group and has no switch. `**Belongs to:**` names the profile key a rule follows where that is not a group. How a group is read is in issue-spec, "Rule groups": with `codeShape` in the list its rules are not applied and not raised, in any form, and every other rule here stands.

## Shape of the code

**Group:** `codeShape`. **Reason:** code then reads the same whichever agent wrote it, and a person can open any file and follow it in a minute. Each rule adds what it prevents. The parts marked as holding in every repo are about what the code does, not how it is written, and belong to no group.

- **Lookup objects, not branches.** A `switch`, or a chain of `if`/`else if` on the same value, becomes an object keyed by that value (or a `Map` when keys are not strings). Reason: adding a case is adding a key, and the shape is testable as data.
- **Defaults first, conditions last.** Set the default value, then override under the condition. Never start with the exception. Reason: the normal case is the first thing a reader sees and the exception is the one line that departs from it; led by the exception, the normal case hides in an `else`.
- **One return per function.** Compute the result into a variable and return it at the end. Guard clauses that throw are fine; early `return` is not. (The house lint config has a custom rule for it; elsewhere the reviewer holds it while `codeShape` is on.) Reason: what a function returns is read in one place, at its end, and no line under an early `return` is skipped without the reader seeing why.
- **Braces always**, even for a one-line `if`. Reason: a second line added under an `if` without braces runs every time, and its indentation says it does not. **In every repo:** a line that runs outside the condition it was written for is a wrong result, and is raised as one whatever this group says (the reviewer's item 1), because the group covers how code is written and never what it does.
- **Arrow functions** for everything except class methods. Named function declarations only where hoisting is needed and documented. Reason: with one way to write a function nobody stops to ask why this one differs, and an arrow has no `this` of its own and cannot be called above the line that defines it, so two kinds of surprise are gone.
- **Classes only where they genuinely fit**: a stateful service, an error type, a backend repository. No inheritance except `extends Error`. Prefer plain functions and closures. Reason: a plain function shows everything it uses in its arguments, and inheritance hides where a behaviour comes from.
- **No magic numbers or strings.** Named constants in `SCREAMING_CASE` at module top or in a `constants` module; `0`, `1`, `-1` are allowed inline. Reason: a bare `86400` does not say what it is, and a value typed in three places is changed in two.
- **No mutation of inputs.** Return new objects; spread, `map`, `filter`, `reduce`. Local mutation inside a function is fine when it never escapes. Reason: a caller that passes an object and finds it changed has a bug far from its cause. **In every repo:** data a caller still uses, changed behind its back, is a wrong result, and is raised as one whatever this group says (the reviewer's item 1), because the group covers how code is written and never what it does.
- **Crockford's bad and awful parts are errors**: `==`, `with`, `eval`, implied globals, `arguments`, fallthrough, `new` on a primitive wrapper, trailing commas in the wrong places are all caught by lint. Do not reach for them and then disable the rule. Reason: each one is a known trap, such as a comparison that converts its operands or a case that falls through, and code without them has that many fewer ways to mean something other than it says. **In every repo:** `eval`, and any other way of running a string as code, is a security finding whatever this group says (security-standards, CWE-94), because a string that reaches it from outside is code an attacker wrote. A comparison that converts its operands, a case that falls through or an implied global that gives a wrong result is a correctness finding in the same way (the reviewer's item 1).

## Generators first

**Belongs to:** `generators` in the profile, and no group of `standards.off`. These rules hold wherever the repo has a generator for the thing being made, kind by kind: where the repo has no generator for that kind of thing, write it by hand, following the repo's existing files of that kind; where it has generators for that kind and none fits, tell the owner, then extend a generator or add one. **Reason:** a generator carries the conventions: the skeleton, the package config, the docs and the class names. Something written by hand misses the files the build, the docs site and the reviewer expect, and nothing warns about it.

- Before creating a component, package, app, page or doc, check the repo's generators: `generators` in `.claude/bht-profile.json` (detected from `gen:*` scripts, or from the plop config's generator names). Where the repo uses plop, read the generator names from its plopfile and generator folders. Never run the generator command with no generator named to list them: it opens an interactive menu and waits. Reason: a thing made without looking for its generator is made by hand by accident.
- Run the matching generator non-interactively, with its answers as arguments in order. Then edit what it wrote. Never rename or move a generated file. Reason: the build and the docs site find a generated file by its name and its place.
- Where the repo has generators for that kind and none fits, tell the owner in your handoff or report (what you were about to create and the generators the repo has), then extend a generator or add one and use it; do not stop and wait. Where it has no generator for that kind, write it by hand, following the repo's existing files of that kind. Never hand-build the skeleton or copy an existing package as a starting point unless the owner says to. Reason: a skeleton built by hand or copied from a neighbour carries the neighbour's leftovers and misses what the generator would have written, and a generator that gains the missing case carries it for the next one too.
- A new repo starts from a public starter, not from scratch and not from a copy, and setup-project gives the command. The two BEhive starters, `create-bht-component-registry` for a component registry and `create-bht-app` for an app (setup-project has the person check that it is on npm before naming it), go with the BEhive registry: name one only for a repo whose components come from it (`components: behivetech` in the profile; for a repo that does not exist yet, the person's yes to the BEhive registry). For any other repo the starter is the framework's own official one, such as the official Turborepo starter setup-project suggests. Reason: a BEhive starter builds a repo on that registry's conventions, and a team that chose another component source would start by taking them out.

## Don't repeat yourself, and build for the next change

**In every repo:** these are not style, but for the one rule that names `codeShape`. **Reason:** two copies of one rule drift apart the first time one of them is fixed, and a read with no bound works until the table is big enough to stop it. The reviewer holds them under design and code health (its section 5, item 8), with the severity it gives there.

- **One source of truth.** Before writing a helper, constant, type, schema, validation rule, query or style, search the repo for an existing one (`rg` the name and the behaviour) and use or extend it. A second copy of logic that must change together is a defect, not a style choice: the copies drift. The fix is to extract it to the lowest shared layer (a util package, a shared module, the schema the types are inferred from). Reason: a fix reaches one copy and not the other, and from then on the two disagree.
- **Derive, don't restate.** Types come from the schema (`z.infer`), constants from config, docs from the code (JSDoc, generated props tables), lists from one array. A value written in two places is written in one and read in the other. Reason: a value written twice has to be changed twice, and the second place is the one that is forgotten.
- **But not too early.** Two similar-looking pieces that change for different reasons stay separate. Extract on the second real duplicate of the same rule, not on a resemblance. A shared abstraction with flags for each caller is worse than two plain functions. Reason: a shared piece with a flag for each caller is harder to change than the two it replaced, because every change has to be right for all of them.
- **Scale with the data, not the demo.** Every list from a store or API is paginated or bounded. No query inside a loop (N+1): batch it or `include` it. No whole-table reads, no unbounded `Promise.all` over user-sized input (use a concurrency limit). Indexes for every new filter and sort column. Work that can take seconds goes to a background job, not a request. Reason: the demo has ten rows, and a query in a loop or a read with no bound is fine there and stops the service at ten thousand.
- **Built to be changed.** Configuration over hard-coding where a second repo or environment will need a different value. Public APIs (exported props, routes, package exports) change additively; a breaking change is versioned and noted. Reason: a value written into the code has to be found again in every place that needs another one, and a breaking change to a public API breaks callers nobody in this repo can see.
- A new case is a new entry in a lookup or a registry, not an edit to five files. **Group:** `codeShape`. Reason: a change that needs edits in five files gets four of them.

## Limits (the house lint config enforces them; design to stay well under)

**Group:** `codeShape`. **Reason:** past these sizes a function or a file no longer fits in a reader's head, and it is doing more than one job. The row marked as holding in every repo is not about size and belongs to no group.

| Limit | Value | When you hit it | Why |
| --- | --- | --- | --- |
| Cyclomatic complexity | 10 | extract a lookup object or a helper | Reason: each branch is a path to test, and past ten nobody tests them all. |
| Nesting depth | 3 | invert the condition, extract | Reason: to read the innermost line, the reader has to hold every condition around it. |
| Parameters | 3 | pass one options object | Reason: arguments by position get swapped, and a call with five of them cannot be read without its signature. |
| Function length | 40 lines | split by responsibility | Reason: a function that does not fit on a screen is doing more than one job. |
| File length | 300 lines | split by concern, one export group per file | Reason: a file that long holds several concerns, and a change to one risks the others. |
| Circular imports | 0 | move the shared thing down a layer | **In every repo:** no circular import, because a module in a cycle can be read before it has finished loading, so an import is `undefined` at run time depending on which file loaded first. |

## Naming and documentation

**Group:** `codeShape`. **Reason:** a name that follows the pattern says what a thing is before it is opened, and a reader does not have to learn each author's habits. The last rule is the text rule, which follows a key of its own.

- Files: `kebab-case.ts`, and React components `kebab-case.tsx` for new files (the component's export stays `PascalCase`, as in `status-chip.tsx` exporting `StatusChip`); tests beside the code as `<name>.spec.ts`. The repo's existing convention wins over both. Reason: a file is found by guessing its name, and a guess works only when every name is formed the same way.
- Variables and functions: `camelCase`, verbs for functions, nouns for values, booleans as `isX`/`hasX`/`canX`. Reason: `isReady` reads as a question and `save` as an action, so a line reads as a sentence without opening a definition.
- **JSDoc on every export**: one sentence on what it does and why it exists, `@param` and `@returns` where types do not say enough. Internal helpers get a comment only when the why is not obvious. Reason: an export is used by someone who has not read its body, and its types say what it takes but never why it exists.
- Comments say why, never what. A comment that restates the code is deleted. Reason: the code already says what it does, and a comment that repeats it is the first thing to go out of date.
- User-facing text never lives in code as a literal; it goes through the repo's i18n library (frontend-standards, "Text, styles and tokens"). A repo whose profile says `standards.i18n` is `none` is exempt. **Belongs to:** `standards.i18n`, the one switch of the text rule, and not `codeShape`: turning the code-shape group off does not turn this rule off. Reason: text written into the code cannot be translated or reworded without a code change.

## Lint and formatting

**In every repo:** the repo's lint and format configs are its own rule book, whatever style it keeps, and how an agent treats them is not style. **Reason:** a check an agent can relax for itself checks nothing. The two rules that name `codeShape` are house style: with that group off, the repo's own config decides them.

- The ESLint and Stylelint configs are the repo's own, or a shared config it extends, pinned by version. **Never edit a lint config** (a hook blocks it, including lint config held in `package.json` (`eslintConfig`, `prettier`, `stylelint`, `lint-staged`, `husky`, `simple-git-hooks`), the git-hook runners' files and the `.husky` folder; it covers the edit tools only and has the limits listed in `docs/hooks.md`, and the rule holds where the hook does not). An exception goes to the human as a request with a reason; they add it where the config lives. Reason: the config is the rule book the code is held to, and whoever can edit it can pass any check by removing it.
- Builds fail on any warning. Fix the code, not the rule. **Group:** `codeShape`. Reason: a warning nobody has to fix is soon one of two hundred, and the new one is not seen.
- `// eslint-disable-next-line <rule> -- <reason>` is allowed only with a reason on the same line, and only when the fix would make the code worse. The reviewer treats a disable without a reason as must-fix. Reason: a disable with no reason cannot be told from a mistake someone silenced, and nobody dares remove it.
- Where Airbnb's 2021 choices are outdated, these rules override them with the reason written beside the override: `for...of` is allowed (iterables are standard now); `defaultProps` is not required (function components use default parameters). **Group:** `codeShape`. Reason: a rule kept after its reason has gone teaches people to ignore the rules.
- When the repo's lint and this skill disagree (lint fails code this skill asks for), lint wins: follow it, and take the rule to the human with the reason. Where lint only allows what a rule here forbids, the rule still holds while its group is on. The lint config is off limits to agents. Reason: lint is what the repo's own checks run, and code that follows a skill and fails the check does not merge.
- Formatting is the business of the repo's formatter; never argue with it, never hand-align. Reason: a block aligned by hand is undone by the next format run and shows up as noise in a diff.

## Tests

**In every repo:** a test is there to fail when the behaviour breaks, and that is not style. **Reason:** a test that cannot fail for the right cause guards nothing, and it still shows green. The one rule that names `codeShape` is about naming.

- A test asserts behaviour through the public interface, never an implementation detail. Reason: a test tied to the internals fails when the code is tidied and passes when the behaviour breaks.
- Name tests as sentences: `it('rejects an expired token')`. **Group:** `codeShape`. Reason: the name of a failing test is then the bug report.
- One acceptance criterion from the issue becomes at least one test. Reason: the criteria are what the person approved, and one with no test is checked once, by hand, and never again.
- No test depends on another test's side effects or on wall-clock time; fake the clock. Reason: such a test passes or fails by the order and the hour it runs in, and a test that fails at random is soon ignored.

## Existing code

**In every repo:** these two rules say what a change may touch and what it must finish, whatever style the repo keeps. **Reason:** a diff that carries more than its issue, or less, cannot be reviewed against the issue.

- Code written before these rules will not pass. Do not fix unrelated files in a feature PR. Note what you saw under Open questions; the human plans clean-up issues per area. Reason: clean-up mixed into a feature hides the feature in its own diff.
- What your own change replaced is not existing code: remove it, update everything that describes it and finish the outside setup it needs in the same PR. The reviewer's Leftovers check (reviewer, section 5, item 13) is the one list of what counts, and each item on it is a must-fix. Reason: a leftover is what a diff does not show, so nobody finds it later.

## Workarounds

**In every repo:** a way around a blocker is not style, and no switch turns it off. **Reason:** a workaround nobody was told about stays in the code after its cause is forgotten, and the next change builds on it.

- When something blocks the task and you go around it, say so in the handoff or report: what you worked around and why. Then undo the workaround, and fix the cause in the same task, or raise the cause as one clear ask to the owner. Never leave the workaround in place as the finished work. This covers only a blocker that is no guard: a hook's refusal, a missing permission, a refused operation, a failing check or scanner and a firm rule are never gone around, not even for a while; stop and report (seams, rule 3). A cause in a file the task did not touch is raised as the one ask, and "Do not fix unrelated files" (Existing code, above) still holds. Reason: a workaround left in place hides the cause, so the same block comes back for the next task.
