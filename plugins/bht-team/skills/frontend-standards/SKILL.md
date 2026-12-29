---
name: frontend-standards
description: "Frontend rules for UI work: a component's styles as a block (defineBlock and useBlock from @behivetech/blocks.core, which give its BEM class names), reuse from the repo's component source first (the profile's components key; the published @behivetech components are the house default), semantic HTML, strict accessibility, all text through the repo's i18n library (Lingui by default), no inline styles, design tokens only, and how components are structured. Each rule gives its reason and says what it belongs to: styling, atomicLevels, codeShape and darkFirst are house style groups a repo can turn off in its profile (standards.off), and accessibility holds in every repo, to the level the profile names. Preloaded into frontend; reviewer loads it for a UI diff; load it for any UI work elsewhere."
user-invocable: false
---

# Frontend standards

These rules keep every UI package interchangeable: a component from the registry drops into any site, and a page reads the same whoever built it. Lint enforces most of them, with the block builder's check for blocks and Stylelint or a stylesheet check where the repo has one; this skill gives the rules and their reasons.

This is a house style, and an opinionated one on purpose: one way to style a component, one place for every class name and one direction for imports are worth more than each author's favourite, because the next person reads any component without learning its author first. It is on by default.

Every rule below gives its reason and says what it belongs to.

- `**Group:**` names the rule group a repo can turn off in `standards.off` in its profile, `.claude/bht-profile.json`: `styling`, `atomicLevels`, `codeShape` or `darkFirst`.
- `**In every repo:**` marks a rule that is not a matter of style: it belongs to no group and has no switch.
- `**Belongs to:**` names the profile key a rule follows where that is not a group, such as `standards.i18n` for the text rule and `components` for reuse.

How a group is read is in issue-spec, "Rule groups": a rule whose group is in the list is not applied and not raised, in any form, and every other rule here stands.

## Subject files

The rules for every UI change are in this file. The rest sit in the files below, with their group marks and reasons. Other files cite a section by its name: find the name here. A rule in a file you did not open is still a rule.

- `component-source.md` holds "The repo's component source first", the third rule of "Class names" (the `BHT` prefix), "Published components first" and "When no published component fits". Read it before any UI work that adds a component or a piece of UI, and when you design, plan or review one. With `components` set to `behivetech`, read all of it.
- `components.md` holds "Components" and "Atomic design". Read it when you add or change a component, its props, its level or its folder, and when you review a diff that does.
- `blocks.md` holds "Blocks". Read it when you write, change or review a component's styles as a block (a `<name>.block.ts` file), when a diff holds a file the block builder wrote, or when the app is React Native. A new component's styles are a block, so a change that adds one needs it.
- `legacy-styles.md` holds "Components written before blocks" and "Stylesheets". Read it when a change opens or edits a component that is not a block (a `getClassName` call, a `.module.scss`, or its own way of styling), and when you review one.
- `lingui.md` holds "Text with Lingui". Read it when the repo uses Lingui and you set it up, add or change text, or extract or compile the catalogs.

## Class names

**Group:** `styling`. **Reason:** one definition per component keeps a class name from drifting away from the component's name, and a token is how one change of theme reaches every page.

- **Every class is BEM**: `Block`, `Block__element`, `Block--modifier`. Blocks are PascalCase and match the component's export name. Modifiers belong to the root only: a child element that needs a modifier of its own becomes its own component, with its own block. Reason: a BEM name says which component a class belongs to and which part of it, so a rule never lands on another component by accident; a child with a modifier of its own is a second component hiding in the first.
- **A component's styles are a block, and every class comes from it.** A block is one typed definition, `defineBlock` in `<name>.block.ts`: the root's styles, its `children` (the BEM elements) and its `variants` (the BEM modifiers). The component calls `useBlock`, or `resolveBlock` inside an async server component or a callback, where lint rejects a `use*` call, and spreads the props it returns on each element. Never write a class string by hand: no string literal or template literal in `className`, no concatenation, no `classnames`/`clsx`. Reason: one typed definition gives BEM class names that cannot drift from the block's name, the compiler rejects a variant or child the block does not declare, and the same definition styles the web and React Native.

## Markup and accessibility

**In every repo:** accessibility is not house style, and no group and no profile key turns it off. The target is the level `standards.a11y` names in the profile, `WCAG 2.2 AA` when it names none: the level is a setting, and having a target is not. **Reason:** an interface some people cannot use is broken for them. The two rules that name `codeShape` (one `h1` per page, and its native form) are conventions, and go with that group.

- Semantic HTML first: `nav`, `main`, `section` with a heading, `button` for actions, `a` for navigation. A `div` with an `onClick` is a bug. Reason: a browser gives a `button` its keyboard handling, its focus and its role, and a `div` has none of them, so whoever does not use a mouse cannot press it.
- Accessibility rules run in strict mode (`jsx-a11y` strict). Every image has `alt`; every form control has a label; focus order follows reading order; keyboard works everywhere a mouse does; color never carries meaning alone. Reason: each of these is a way a person is locked out: with no `alt` a screen reader says nothing, with no label a field cannot be told from the next, and with no keyboard path the control does not exist.
- Headings form an outline. On React Native the section titles carry the heading role (`a11y: { role: "heading" }` on the title's child in the block, `accessibilityRole="header"` outside one), and React Native has no heading levels. Reason: a screen reader user moves through a page by its headings, and a level that is skipped is a section they cannot find.
- **In every repo:** contrast, a visible focus style, target size and the state of a control (disabled, loading, selected) exposed to assistive technology are held to the repo's accessibility target whether or not a builder measures them, because an interface some people cannot use is broken for them.
- One `h1` per page. **Group:** `codeShape`. Reason: every page then opens the same way, with the one heading that names it, and nobody has to decide which of two titles is the page's.
- On React Native a press target is a `Pressable` with its role and a name, never a `View` or `Text` made pressable by hand. Declare the role in the block (`a11y: { role: "button" }`), which `useBlock` hands back as `role`; outside a block, set `accessibilityRole="button"` (`link` for a link). There is no HTML there, so nobody asks for a `button` or an `a` element. Reason: it is the native form of `button` over a `div`: the role and the focus are what a screen reader and a switch user act on, and a hand-made press target has neither.
- On React Native a screen has one title, the one with the heading role, and nobody asks for an `h1` there. **Group:** `codeShape`. Reason: it is the native form of the one `h1`: every screen opens with the one title that names it, and nobody has to decide which of two titles is the screen's.

## Text, styles and tokens

**Each rule below names what it belongs to**, because this section holds three kinds: the text rule, which follows `standards.i18n`; the styling rules; and the dark scheme rule.

- **All user-facing text goes through the repo's i18n library.** **Belongs to:** `standards.i18n`, which is this rule's one switch, and no group of `standards.off`: turning the style groups off does not turn it off. No literal strings in JSX, including `aria-label` and `title`. The library is the one `standards.i18n` names in the repo's profile: `lingui` is the house default (`lingui.md`, Text with Lingui), another library is named by its package and used the way its own docs say, and `none` turns this rule off, so literal strings are then fine and nobody raises them. When the profile has no `standards.i18n`, it is the i18n library the app already depends on, else Lingui. Reason: text written into the code cannot be translated or reworded without a code change, and a sentence glued together from pieces cannot be translated at all.
- **No inline styles.** **Group:** `styling`. No `style={{}}`, no CSS-in-JS. Styles live in the component's block, or in its `.module.scss` until it is converted. A value known only at run time (an image an editor chose) goes through the block's `vars`, which the guide's "Writing blocks" page describes, never through a `style` you write. Reason: an inline style skips the tokens and the builder's checks, and a caller cannot override it.
- **Colors only through design tokens**, in a block as in a stylesheet; a hex or rgba in a stylesheet is a lint error in the house lint config. The stylesheet of a component that never had a `getClassName` call keeps the values it already uses, and a value a change adds to it uses a token where the repo has tokens (Components written before blocks). Spacing and type use the token scale too. **Group:** `styling`. Reason: a token is how one change of theme reaches every page, and a raw color is the one place that change does not reach.
- **Units**: `px` only for borders, outlines, shadows and radii; `rem` for everything that should scale with the user's font size. **Group:** `styling`. Reason: with one rule for units nobody chooses per property, and a border that scaled with the text would only get thicker. **In every repo:** text follows the font size a person set in their browser, to the repo's accessibility target, whatever this group says, because text that cannot be made larger cannot be read by someone who needs it larger.
- Dark scheme: components read the scheme from tokens; never a hardcoded dark override in a component. **Group:** `darkFirst`. Reason: one version of each screen is drawn and built, and the others follow from the theme; an override in a component is a second version to keep in step by hand.

## Swapping a temporary component

Only a repo whose `components` is `behivetech` runs this check: a repo on another component source, or on none, writes no `TEMPORARY(...)` marker, so there is nothing to search for. **Belongs to:** `components`, like the steps of "When no published component fits" in `component-source.md`, and no group of `standards.off`. **Reason:** a component built while the catalog lacked one has to be found again and swapped out, and this is the step that finds it. It is here because it runs at the start of any UI work.

**3. Swap it when the package ships.** At the start of any UI work, `grep -rn "TEMPORARY(bht-agent-team#" --include="*.ts*" --include=package.json .` (it walks `node_modules` on purpose: with a registry, the installed package is the only place the marker shows up in the app) and check each hit's proposed name against the catalog. When the `@behivetech` package is published: install it, change the imports at every call site, adjust any prop that ended up different, delete the temporary component (in a registry, deprecate the temporary package instead of unpublishing it), and say so in the PR body. A `TEMPORARY(no proposal)` component isn't found by that search; it stays until someone files a proposal for it.

## Tests

**In every repo:** a test is there to fail when the behaviour breaks, and that is not style. **Reason:** a test that cannot fail for the right cause guards nothing, and it still shows green. The end-to-end rule follows a key of its own, and the snapshot rule is a convention that names `codeShape`.

- Unit tests with the project's runner, testing behaviour through the rendered output and user events, not through internals. Reason: a test tied to the internals fails when the code is tidied and passes when the behaviour breaks.
- When the profile has an `e2e` step, every user flow in an issue's acceptance criteria gets an end-to-end spec, written for the tool `e2e.tool` names (Playwright when the key is missing); the e2e-runner runs them against the dev server or a preview the owner deployed (`hosting.previewCommand` in the profile). With `e2e: none`, or no `e2e` key, no spec is written and none is asked for: say `e2e skipped: the profile names no end-to-end tool` once. **Belongs to:** `e2e` in the profile (issue-spec, "Optional steps"), and no group of `standards.off`. Reason: a flow is proven only by running it the way a person does, and a spec nothing runs is dead code.
- Snapshot tests only for generated class name output, never for whole components. **Group:** `codeShape`. Reason: a snapshot of a whole component fails on every change to its markup, so it is updated without being read and guards nothing.

## Checklist before handing off UI

This list holds no rule of its own: each line is a rule stated in `SKILL.md` or the files beside it, with that rule's reason, and follows what that rule belongs to. A line whose group is in `standards.off` is skipped, and nothing is said about it.

- With a design step (`design` in the profile is not `none`): the approved design's states all exist (empty, loading, error, success) and its breakpoints match. Without one, the issue's acceptance criteria name the states.
- With a design step, component and variant names match the approved design.
- Components of the repo's component source reused where they fit, none copied (the published `@behivetech` ones when `components` is `behivetech`; with `none` there is nothing to reuse and the line is skipped); each new component at its level, with no upward import (`atomicLevels`).
- A block styles only its own nodes: no selector key reaches another node or another component, and a special case is a prop, a variant, a child or its own component (`styling`).
- Each new component's styles are a block and the generated files are committed beside it (`styling`); `block check` passes on every block the change touches (in every repo where the repo uses blocks).
- No literal text (unless `standards.i18n` in the profile is `none`). With Lingui, new or changed text is extracted and the catalogs are committed.
- No inline style, no raw color, no class written by hand (`styling`).
- Keyboard, focus, labels and contrast meet the repo's accessibility target, `standards.a11y` (in every repo).
- Lint, Stylelint and type check are clean (in every repo), with zero warnings (`codeShape`).
