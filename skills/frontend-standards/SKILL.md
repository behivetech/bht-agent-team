---
name: frontend-standards
description: "Frontend rules for every BEhive Tech UI repo: BEM class names only through getClassName, the BHT prefix on shared components, semantic HTML, strict accessibility, react-intl for all text, no inline styles, design tokens only, and how components are structured. Preloaded into frontend and reviewer; load it for any UI work elsewhere."
user-invocable: false
---

# Frontend standards

These rules keep every UI package interchangeable: a component from the registry drops into any site, and a page reads the same whoever built it. Lint enforces most of them, with Stylelint or a stylesheet check where the repo has one; this skill gives the rules and their reasons.

## Class names

- **Every class is BEM**: `Block`, `Block__element`, `Block--modifier`. Blocks are PascalCase and match the component's export name. Modifiers belong to the root only: a child element that needs a modifier of its own becomes its own component, with its own block and stylesheet.
- **Every class is built through `getClassName`**. Lint rejects string literals in `className`, template literals, concatenation, and `classnames`/`clsx`. Reason: one builder means one place to change the scheme, and modifiers cannot drift from the block name.
- **Shared components carry the `BHT` prefix on their root class**: `BHT__HeroBanner`. In the component registry every class carries the prefix. Project-local components do not use the prefix.

## Stylesheets

Two hard rules. Neither has an "unless it is simpler" case, and a diff that breaks one is a must-fix in review.

- **One stylesheet per component, and it styles only that component.** Every component has its own `.module.scss`; every class in it belongs to its own root block. Never style another component's classes, never add a second block to the file, never `@use` or `@import` another component's stylesheet. To make a child component look different, either give the child a prop (the child turns it into a modifier in its own stylesheet) or pass the child a `className` (one of the parent's own child classes) and style that class in the parent's file. Every component accepts `className` for this. Reason: cross-component selectors break the moment the other component changes, and nothing warns you. A repo may list a packaging exception by file (a package re-emitting the stylesheet of a component it renders); a new one is the human's decision.
- **A modifier is written one way.** Inside `&--modifier` there are exactly two kinds of block: `&.Root` for the root's own properties under the modifier (declarations, `&:hover`, `&::after`), and `.Root { &__child { … } }` for the children the modifier changes.

  ```scss
  .ComponentName {
    &__child {
      // child
    }

    &--md {
      &.ComponentName {
        // the root itself under the modifier
      }

      .ComponentName {
        &__child {
          // the child under the modifier
        }
      }
    }
  }
  ```

  Never `&--md &__child`, `&--md { .ComponentName__child {} }`, `&--md { &__child {} }`, a `.ComponentName--md …` rule outside the root block, or a declaration directly in `&--md`. One block per modifier: a new child goes into the block that is already there. Two modifiers together are a compound on the root (`&.ComponentName { &.ComponentName--other { … } }`). Pseudo-classes (`&:hover`) are states, not modifiers, and stay as they are; a state of the root under a modifier nests in the compound (`&--linked { &.ComponentName { &:hover { … } } }`, never `&--linked:hover`). A modifier named in a loop follows the same shape (`&--cols-#{$n} { &.ComponentName { … } }`). Reason: each modifier is one place listing everything it changes, a new child under it has an obvious home, and every modifier rule has the same specificity, so none wins by accident.
- **Fix what you open.** A stylesheet you open for any reason that is written another way is brought to this shape in the same change, with the same declarations on the same elements: compile it before and after and compare. Only the modifier's root rule changes, gaining a class from `&.Root`, so check that this did not change which rule wins, in the file and against any class a parent passes in.
- Where the repo has a check for these rules (such as a `pnpm check:scss` script), run it before handing off.

## Markup and accessibility

- Semantic HTML first: `nav`, `main`, `section` with a heading, `button` for actions, `a` for navigation. A `div` with an `onClick` is a bug.
- Accessibility rules run in strict mode (`jsx-a11y` strict). Every image has `alt`; every form control has a label; focus order follows reading order; keyboard works everywhere a mouse does; color never carries meaning alone.
- Headings form an outline; one `h1` per page.

## Text, styles and tokens

- **All user-facing text goes through react-intl** (`FormattedMessage` or `useIntl().formatMessage`) with an id and a default message. No literal strings in JSX, including `aria-label` and `title`.
- **No inline styles.** No `style={{}}`, no CSS-in-JS. Styles live in the component's `.module.scss`.
- **Colors only through design tokens**; a hex or rgba in a stylesheet is a lint error. Spacing and type use the token scale too.
- **Units**: `px` only for borders, outlines, shadows and radii; `rem` for everything that should scale with the user's font size.
- Dark scheme: components read the scheme from tokens; never a hardcoded dark override in a component.

## Components

- **A new component is generated, not hand-written.** Every registry repo ships plop generators (`pnpm gen component <scope> <category> <name>`, `pnpm gen hook`, `pnpm gen util`). The generator writes the spec, example, styles, README and build config the docs site and the build expect; the project's CLAUDE.md lists the exact commands. Start from the generated files and edit them, and never rename or move one. When no generator fits what you need, stop and ask the owner; never write a new generator or copy an existing package as a starting point (coding-standards, "Generators first").
- Every component has an atomic level and imports downward only (Atomic design, below).
- Prefer fewer, dumber components with clear props over clever ones. Look at how Ant Design and MUI shape an equivalent API before inventing one.
- Action callbacks are named `action` (singular) when there is one; `onX` for events that mirror DOM events.
- Props are documented with JSDoc inside the exported Props interface in the component file (react-docgen reads it); the README does not duplicate them.
- No ad-hoc buttons or inputs: use the published `@behivetech` component, or the repo's own registry one, for every button, field, dialog and so on (Published components first, below). If a needed variant is missing, add it to the registry component, or ask for it when the component is only published.
- Micro-frontend boundaries: a page composes registry components and project organisms; shared state crosses a boundary only through the documented contract (props, events, or the data layer), never through a global.

## Published components first

The public `@behivetech/*` packages on npmjs are the catalog: one package per component, named `@behivetech/<category>.<name>` (`@behivetech/atoms.button`, `@behivetech/organisms.site-header`). Before writing any component, check it (in the repo that publishes these packages, the catalog is its own registry):

```
curl -s -G https://registry.npmjs.org/-/v1/search --data-urlencode text=@behivetech --data-urlencode size=250 \
  | jq -r '.objects[].package | select(.name | startswith("@behivetech/")) | "\(.name)\t\(.description)"'
```

- npm returns at most 250 results per search. Once the catalog passes 250 packages, page with `--data-urlencode from=250` (then 500, …) until a page comes back short.
- Each package's `homepage` (`npm view @behivetech/<category>.<name> homepage`) is its page on the docs site, with its props and live examples; its README on npmjs says the same in short.
- Use a published component when it does the job, compose new pieces from published ones, and extend one through its props, its `className` and the design tokens. Never copy a published component into the app or rebuild one under another name.
- Name the published components a UI issue will reuse before writing code. A component the catalog lacks is proposed for it and built as a temporary version meanwhile (When no published component fits, below).
- A component brings its CSS through `@behivetech/styles` (`import "@behivetech/styles/index.css"` once, in the root layout) and reads the token sheet `@behivetech/tokens` (`@use "@behivetech/tokens/tokens.scss";` once, before any component stylesheet). `@behivetech/cms.base-styles` is the older package with the same token sheet: an app already on it keeps it until it's deprecated, and new work uses `@behivetech/tokens`. Install each component package with its peer dependencies (`react`, `react-dom`, and any the package lists).

## When no published component fits

Nobody waits on the catalog. When a screen needs a component that no published package provides and composing published ones isn't enough, do three things in this order: draft a proposal, build a temporary version, and swap it out when the package ships.

**1. Draft the proposal and file it only on a yes.** Show the person the draft in chat, with every field of the "Component proposal" form on `behivetech/bht-agent-team`:

- the proposed name, `@behivetech/<category>.<name>`
- the use case
- the atomic level, and which published components it composes
- the props API, modeled on the Ant Design or MUI equivalent, with `action` for a single callback
- variants and states
- accessibility notes
- the Figma frame, if there is one
- why composing existing components isn't enough

Ask whether to file it. Only on their yes: write the body to a file, with one `### <field label>` heading per field, and run `gh api -X POST repos/behivetech/bht-agent-team/issues -f title='Component proposal: <category>.<name>' -f 'labels[]=component-proposal' -F body=@<file>`. GitHub drops the label when the person has no triage rights on that repo, so the `Component proposal: ` title prefix is what marks it; keep it exact. Where that call can't reach the repo (a cloud session only reaches the repos attached to it), give them the form's address instead and the draft to paste: `https://github.com/behivetech/bht-agent-team/issues/new?template=component-proposal.yml`. On a no, file nothing and carry on with step 2. BEhive Tech triages proposals and builds the accepted ones.

**2. Build a temporary version, where CLAUDE.md `## Component registry` says.**

- **A registry is recorded there:** build the component in that registry repo as a real installable package, through its generator (`pnpm gen component <scope> <category> <name>`), and install it in the app like any other package once it is published. Never publish it yourself: publishing is the owner's step (npm-publishing), so return to the orchestrator that the package needs publishing before the app can install it.
- **`Component registry: off`:** build it app-local at its atomic level (Atomic design, below). Don't offer a registry; the person already said no, and setup-project mentions it again only when they re-run it with `--refresh`.
- **The section is missing, or still holds the placeholder:** build it app-local at its atomic level for now, and return the registry question to the orchestrator, which asks the person (a subagent can't). The orchestrator explains what a registry is in plain words before asking: a separate repo that turns components into installable npm packages, with a docs page for each. Packages are hard to make by hand (the build, the types, the styles, the docs and the versions all have to line up), and the template does that for you. Then it offers to set one up with `npx create-bht-component-registry <folder>`, which asks for their npm scope and builds a first registry. On a yes it walks them through it and records the registry's repo under `## Component registry`; on a no it records `- Component registry: off`.

Mark the temporary version the same way in both places, so it can be found again: `TEMPORARY(bht-agent-team#<proposal number>)` in a comment on the first line of the component file, and in a registry package also at the start of its `package.json` description. With no proposal filed, use `TEMPORARY(no proposal)`. Give it the props API from the draft, so the swap later is a change of import.

**3. Swap it when the package ships.** At the start of any UI work, `grep -rn "TEMPORARY(bht-agent-team#" --include="*.ts*" --include=package.json .` (it walks `node_modules` on purpose: with a registry, the installed package is the only place the marker shows up in the app) and check each hit's proposed name against the catalog. When the `@behivetech` package is published: install it, change the imports at every call site, adjust any prop that ended up different, delete the temporary component (in a registry, deprecate the temporary package instead of unpublishing it), and say so in the PR body. A `TEMPORARY(no proposal)` component isn't found by that search; it stays until someone files a proposal for it.

## Atomic design

Every component is one of five levels, and the level decides what it may use: higher levels compose lower ones, never the reverse. A component imports from its own level or below, never above. Decide the level before writing the first line, and name it in your return.

| Level | What it is | Catalog examples |
| --- | --- | --- |
| Atom | One element or control that can't be split further without losing its meaning | `atoms.button`, `atoms.text-field`, `atoms.badge`, `icons.*` |
| Molecule | A few atoms working as one unit | `molecules.empty-state`, `molecules.confirm-dialog`, `forms.form-field` |
| Organism | A section of a page with its own job, made of molecules and atoms | `organisms.site-header`, `organisms.hero-banner`, `organisms.gallery` |
| Template | A page's layout with slots and no real content | `templates.page`, `templates.sidebar-layout` |
| Page | A template filled with real content and data; a route in the app | none: pages live in the app (`app/` in Next.js, `src/pages/` in Astro) |

- **Downward only.** An atom imports no molecule, organism or template; a molecule imports no organism; an organism imports no template or page. A need to import upward means the level is wrong: move the component up, or pass the higher piece in as a child or a prop.
- **App-local components** go in level folders, `components/atoms`, `components/molecules`, `components/organisms`, `components/templates`, under the app's source folder (`src/components/...` when the app has `src/`). When the app already groups components another way, keep its layout, don't restructure it in a feature PR, and name each new component's level in the PR body.
- The catalog's other categories map onto the levels: `icons.*` are atoms and the `forms.*` components are molecules. `hooks.*`, `cms.*`, `env.*`, `blocks.core`, `tokens`, `styles` and `get-class-name` are not components, and neither is a provider such as `forms.form-provider`.

## Tests

- Unit tests with the project's runner, testing behaviour through the rendered output and user events, not through internals.
- Every user flow in an issue's acceptance criteria gets a Playwright spec; the e2e-runner runs them against the dev server or a preview the owner deployed (`pnpm deploy:preview`).
- Snapshot tests only for generated class name output, never for whole components.

## Checklist before handing off UI

- Frames' states all exist: empty, loading, error, success; breakpoints match.
- Component and variant names match the Figma frames.
- Published `@behivetech` components reused where they fit, none copied; each new component at its level, with no upward import.
- No literal text, no inline style, no raw color, no non-BEM class.
- Lint, Stylelint and type check are clean with zero warnings.
