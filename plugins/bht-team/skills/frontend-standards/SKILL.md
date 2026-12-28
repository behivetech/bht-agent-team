---
name: frontend-standards
description: "Frontend rules for UI work: a component's styles as a block (defineBlock and useBlock from @behivetech/blocks.core, which give its BEM class names), reuse from the repo's component source first (the profile's components key; the published @behivetech components are the house default), semantic HTML, strict accessibility, all text through the repo's i18n library (Lingui by default), no inline styles, design tokens only, and how components are structured. Each rule gives its reason and says what it belongs to: styling, atomicLevels, codeShape and darkFirst are house style groups a repo can turn off in its profile (standards.off), and accessibility holds in every repo, to the level the profile names. Preloaded into frontend and reviewer; load it for any UI work elsewhere."
user-invocable: false
---

# Frontend standards

These rules keep every UI package interchangeable: a component from the registry drops into any site, and a page reads the same whoever built it. Lint enforces most of them, with the block builder's check for blocks and Stylelint or a stylesheet check where the repo has one; this skill gives the rules and their reasons.

This is a house style, and an opinionated one on purpose: one way to style a component, one place for every class name and one direction for imports are worth more than each author's favourite, because the next person reads any component without learning its author first. It is on by default. Every rule below gives its reason and says what it belongs to. `**Group:**` names the rule group a repo can turn off in `standards.off` in its profile, `.claude/bht-profile.json`: `styling`, `atomicLevels`, `codeShape` or `darkFirst`. `**In every repo:**` marks a rule that is not a matter of style: it belongs to no group and has no switch. `**Belongs to:**` names the profile key a rule follows where that is not a group, such as `standards.i18n` for the text rule and `components` for reuse. How a group is read is in issue-spec, "Rule groups": a rule whose group is in the list is not applied and not raised, in any form, and every other rule here stands.

## Class names

**Group:** `styling`. **Reason:** one definition per component keeps a class name from drifting away from the component's name, and a token is how one change of theme reaches every page.

- **Every class is BEM**: `Block`, `Block__element`, `Block--modifier`. Blocks are PascalCase and match the component's export name. Modifiers belong to the root only: a child element that needs a modifier of its own becomes its own component, with its own block. Reason: a BEM name says which component a class belongs to and which part of it, so a rule never lands on another component by accident; a child with a modifier of its own is a second component hiding in the first.
- **A component's styles are a block, and every class comes from it.** A block is one typed definition, `defineBlock` in `<name>.block.ts`: the root's styles, its `children` (the BEM elements) and its `variants` (the BEM modifiers). The component calls `useBlock`, or `resolveBlock` inside an async server component or a callback, where lint rejects a `use*` call, and spreads the props it returns on each element. Never write a class string by hand: no string literal or template literal in `className`, no concatenation, no `classnames`/`clsx`. Reason: one typed definition gives BEM class names that cannot drift from the block's name, the compiler rejects a variant or child the block does not declare, and the same definition styles the web and React Native.
- **Shared components carry the `BHT` prefix on their root class, in a repo whose `components` is `behivetech`**: `defineBlock("BHT__HeroBanner", …)`. In the component registry every class carries the prefix. Project-local components do not use the prefix. With any other value of `components` (The repo's component source first, below) no prefix is asked for and its absence is never raised. Reason: the prefix is the BEhive registry's own namespace, there so that a class from a published component never collides with a class of the app that installs it; a repo on another library has that library's names to follow.

## Blocks

**Group:** `styling`. **Reason:** the block is where the class names and the tokens of the house style come from, so these are the rules for writing one. The parts marked as holding in every repo are about accessibility and about what ships, and belong to no group.

`@behivetech/blocks.core` holds `defineBlock`, `useBlock` and `resolveBlock`. `@behivetech/blocks.builder` is the `block` command, which turns each definition into the files each platform reads.

**Both packages are before 1.0** (core 0.4 and builder 0.5 on npm when this was written, December 2026), so their API can still change. Before you write or review a block, read the README of the version the repo has installed (`node_modules/@behivetech/blocks.core/README.md` and `node_modules/@behivetech/blocks.builder/README.md`, in the package that depends on them) and follow it wherever it differs from this skill. The example below shows the shape; the installed README has the last word. The guide at https://platform.behivetech.com/docs/guide/blocks covers the same ground step by step. It is written for the registry's own repo and names commands other repos do not have (its `check:blocks` script, its generators), so in another repo follow the installed README.

```ts
// status-chip.block.ts
import { defineBlock } from "@behivetech/blocks.core";
import { tokens } from "@behivetech/blocks.core/tokens";

const { color, spacing } = tokens;

export const statusChip = defineBlock("StatusChip", {
  display: "inline-flex",
  padding: [spacing[1], spacing[3]],
  backgroundColor: color.surfaceContainerHigh,
  color: color.onSurface,

  children: {
    label: { fontWeight: "600" },
  },

  variants: {
    active: {
      backgroundColor: color.primaryContainer,
      color: color.onPrimaryContainer,
    },
  },
});
```

```tsx
// status-chip.tsx
import { useBlock, type StylesFor } from "@behivetech/blocks.core";
import { type HTMLAttributes } from "react";
import "./status-chip.block.css";
import { statusChip } from "./status-chip.block.web";

export interface StatusChipProps extends HTMLAttributes<HTMLSpanElement> {
  /** Shows the chip in its highlighted colors */
  active?: boolean;
  /** An override block made with `defineBlock`, typed to this component's children and variants */
  styles?: StylesFor<typeof statusChip>;
}

/** A small rounded label that marks a status. */
export const StatusChip = ({ active = false, className, styles, children, ...rest }: StatusChipProps) => {
  const [rootProps, childProps] = useBlock(statusChip, { active }, { className, styles });

  return (
    <span {...rest} {...rootProps}>
      <span {...childProps("label")}>{children}</span>
    </span>
  );
};
```

`rootProps` carries the class string, `StatusChip--active StatusChip` with the caller's `className` in front, and `childProps("label")` carries `StatusChip__label`. `styles` is the caller's override block: take it out of the props and pass it to `useBlock`, so it never reaches the DOM through `...rest`.

**On React Native** the same block styles the native component. Beside a web `status-chip.tsx` the native one is its twin, `status-chip.native.tsx`: Metro takes `<name>.native.tsx` before `<name>.tsx`, so one import name serves both platforms. TypeScript knows nothing of that suffix (Expo's `tsconfig` sets no `moduleSuffixes`), so `import ... from "./status-chip"` type-checks only while a `status-chip.tsx` exists too, and fails with TS2307 where only the `.native.tsx` does (checked with `tsc`). An app that ships native only therefore writes `status-chip.tsx` and imports `useBlock` from `@behivetech/blocks.core/native`; the block import `./status-chip.block.native` type-checks either way, because the builder writes that file and it is named in full. What differs from the web example above, written from the README of the installed `@behivetech/blocks.core`, which wins over this one:

```tsx
import { useBlock, type StylesFor } from "@behivetech/blocks.core/native";
import { Text, View, type ViewProps } from "react-native";
import { statusChip } from "./status-chip.block.native";

export interface StatusChipProps extends ViewProps {
  active?: boolean;
  styles?: StylesFor<typeof statusChip>;
}

export const StatusChip = ({ active = false, style, styles, children, ...rest }: StatusChipProps) => {
  const [rootProps, childProps] = useBlock(statusChip, { active }, { style, styles });

  return (
    <View {...rest} {...rootProps}>
      <Text {...childProps("label")}>{children}</Text>
    </View>
  );
};
```

`useBlock` comes from `@behivetech/blocks.core/native`, and the call is the web's: `(block, variants, options)`. The options take `{ style, styles }` where the web takes `{ className, styles }`, and the component takes React Native's `style` prop where the web takes `className`; `styles` is the same override block on both. The root import is the web's, and the web `useBlock` refuses `style`, so a native renderer never imports from it. `rootProps` and `childProps("label")` hold `style`, an array of the StyleSheet entries the builder wrote (the caller's `style` last), plus the accessibility props and the press, hover and focus handlers the block declares, never a class string: spread them on the host element (`View`, `Text`, `Pressable`). It is a real hook that reads the color scheme, so call it on every render.

`block build` writes `<name>.block.native.ts` as it writes the CSS, and the native renderer imports it by that full name (`./status-chip.block.native`), never the block itself; the rules for generated files below hold for it too. Text on native sits inside a `Text`: a string put straight in a `View` throws on a device. Metro must resolve package `exports` subpaths, which it does by default from React Native 0.79.

- **Install the two packages together.** `@behivetech/blocks.core` is a dependency of the package that holds the component, and `@behivetech/blocks.builder` a development dependency. The builder depends on the exact version of the core it was built against, so update both in one change. It is built and tested on Node 26, and it loads each `<name>.block.ts` as an ES module, so the folder that holds the blocks must sit in a package with `"type": "module"`; without it `block build` fails with "could not run the file". A stock Expo app (checked on SDK 58, from Expo's blank TypeScript template) has no `"type"`, and no `metro.config.js` or `babel.config.js` either. Two ways to meet the requirement. First, put the blocks in a folder with its own `package.json` of `{ "type": "module" }` and point the two scripts at that folder; the app's own files stay as they are. It was checked in a stock SDK 58 app: `block build`, `tsc --noEmit` and `expo export --platform ios` all passed. Still run the app once after adding the folder. Second, set `"type": "module"` in the app's own `package.json`: then every CommonJS config file needs the `.cjs` name (Babel, Metro, Jest, the app config and any other). A `babel.config.js` fails there with "module is not defined in ES module scope" and a `babel.config.cjs` works (checked); Metro still loaded a `.js` config in that app, but rename it too. A lint config is among them, and an agent never edits lint config: renaming it is the owner's step, so name it in the handoff. Give the commands a script each, over the folder that holds the blocks: `"block:build": "block build src"` and `"block:check": "block check src"`. Keep those names: the generated files and the builder's messages say `block:build`. Reason: with two versions installed, the builder writes files for one core and the app runs another.
- **The builder writes the styles, and you commit them.** `block build` writes `<name>.block.css`, `<name>.block.web.ts` and `<name>.block.native.ts` beside every `<name>.block.ts`. A renderer imports the module the builder wrote for its platform by its full name (`./<name>.block.web` on the web, `./<name>.block.native` on React Native) and never the block itself: `block lint` fails one that does (`definition-in-renderer`), because the browser bundle would then carry every style value and token the CSS already holds. A package that never ships React Native (a Next.js app's own components) says so in its `package.json`, `"blocks": { "native": false }`, and gets the CSS and the web module only. Commit the block, the component and every generated file in the same commit, and never edit a generated file: change the block and build again. Reason: the builder is a command, not a bundler plugin, so whoever installs or builds the code needs no build step of their own, and the diff shows the CSS that ships.
- **`block check` is the gate.** It writes nothing, and it fails when a generated file is missing or is not what `block build` would write now. Run it before handing off, and put it in front of the package's build (`"build": "block check && …"`). Never put `block build` in the build script: it would rewrite a stale file, and the check could never fail. Reason: a generated file that is stale ships yesterday's styles, and only a check that writes nothing can find one. **In every repo:** where a repo uses blocks, a generated file that does not match its block is a wrong result, and is raised as one whatever this group says (the reviewer's item 1), because what ships is then not what the diff shows.
- **The build checks accessibility.** `block build` measures contrast, the focus style and the target size from the tokens, and an error fails it. So does a variant named like a state (`disabled`, `loading`, `selected`) that does not set the matching `a11y` key. Fix the block, never the check. Reason: the build is the one place where every block is measured the same way, before anyone sees it. **In every repo:** contrast, a visible focus style, target size and the state of a control (disabled, loading, selected) exposed to assistive technology are held to the repo's accessibility target whether or not a builder measures them (Markup and accessibility, below), because an interface some people cannot use is broken for them.
- **Values come from the tokens** (`tokens` from `@behivetech/blocks.core/tokens`), and what only one platform can say goes under the block's `web` or `native` key. The builder refuses a value both platforms cannot read (a px padding, `calc()`, an unknown property) and names the file and the key. Reason: a token is how one change of theme reaches every page, and a value only one platform can read breaks the other.
- **A block styles only its own component.** To make a child component look different, give the child a prop (a variant in its own block), spread one of your own children on it (`childProps("name")`, which carries a class of yours), or pass it a block of your own as `styles`. Never write a rule for another component's classes. Reason: a rule that reaches into another component breaks the moment that component changes, and nothing warns you.
  - **The same holds inside the definition: no selector key reaches another node.** A key in a block's styles (for example one starting with `&`, or one with a combinator, a type, a class or an attribute) that styles a descendant, a sibling or any node the block does not own is the same reach, written in the block. A special case is met by growing the owning component: a prop, a modifier (a variant), a child, its own component, a provider, or its own `media` or `print` entry. For what a node says about itself, use the named keys the repo's blocks version offers (`states`, `pseudo`, `nth`, `children`, `unless`, `inside`) and not a selector string; read the repo's own blocks contract or guide for the keys it has. Reason: a selector key makes a definition hard to read and ties it to markup it does not own, so the owning component's next change breaks it with nothing to warn you; a prop or a variant is typed and visible where the component is used.

## Components written before blocks

**Group:** `styling`. **Reason:** a repo moves to blocks one component at a time, and these rules keep that move out of every other change.

A component written before blocks builds its classes with `getClassName` and keeps its styles in a BEM `.module.scss`, or, in a repo that took up the house style after it had components, its own way (a CSS module, plain class names, a utility framework). A repo is not failed for having them.

**What "its own way" covers for a component that never had a `getClassName` call** (a CSS module that is not BEM, plain class names, a utility framework): everything about how it is styled, kept whole while a change edits it. That is how it builds its classes, the shape of its stylesheet, and the values that stylesheet already uses. Stylesheets and its "Fix what you open", below, and the token rule under Text, styles and tokens are written for the BEM `.module.scss` of a `getClassName` component and the blocks: they do not apply to such a component, and nobody raises them on it. A value a change adds to it uses the repo's design tokens where the repo has them, else the values the stylesheet already uses. Accessibility holds whatever its way, contrast included, in every repo. A component the change adds is still a block while `styling` is on.

- **New components are blocks; an old one stays as it is until it is converted.** A change that edits an old component keeps the way that component already builds its classes: they still come from its `getClassName` call, never from a string written by hand, and its stylesheet keeps the rules under Stylesheets, below. One that never had a `getClassName` call keeps the way it builds its classes now, and what the change adds to it is written that same way. That covers only the components a file already had. A component a change adds is a block, even when it goes into a file that holds old ones: never start a new component the old way. Reason: a new component written the old way is one more to convert later, and an old one rewritten in passing puts a restyle inside a feature's diff.
- **Converting is its own change, made with the converter.** `block convert <name>.module.scss` writes `<name>.block.ts` from the stylesheet, rewrites the component to `useBlock`, and deletes the stylesheet when all of it converted and nothing else still names it. Run it with `--dry-run` first, which prints the block and its report and writes nothing, because the converter was written for a pnpm workspace with one package per component, and the installed README lists where it still assumes that. Then deal with every line of the report: a rule it left in the stylesheet, a value it wrote under `web`, the `a11y` role it never sets. Convert when the issue asks for it, never in passing. Reason: the class names and selectors stay the same, so the page looks the same, but a conversion rewrites the component and its styles, and inside a feature's diff it hides the feature.
- **Nobody is asked to convert in passing.** An old component a change does not touch is never raised in review, and one a change does touch is not failed for being old. Name the ones you saw under Open questions; the human plans the conversions. Reason: a finding about code the change did not write cannot be fixed inside that change without widening it.

## Stylesheets

**Group:** `styling`. **Reason:** written one way, a stylesheet can be read and changed by someone who did not write it, and no rule wins by accident.

These are for the BEM `.module.scss` of a component that builds its classes with `getClassName`; a component that never had a `getClassName` call keeps its own stylesheet's shape (Components written before blocks). A new component has none: the builder writes its CSS, in the same selector shapes. Two hard rules. Neither has an "unless it is simpler" case, and a diff that breaks one is a must-fix in review.

- **One stylesheet per component, and it styles only that component.** The stylesheet is the component's own `.module.scss`; every class in it belongs to its own root block. Never style another component's classes, never add a second block to the file, never `@use` or `@import` another component's stylesheet. To make a child component look different, either give the child a prop (the child turns it into a modifier in its own stylesheet) or pass the child a `className` (one of the parent's own child classes) and style that class in the parent's file. Every component accepts `className` for this. Reason: cross-component selectors break the moment the other component changes, and nothing warns you. A repo may list a packaging exception by file (a package re-emitting the stylesheet of a component it renders); a new one is the human's decision.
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
- **Fix what you open.** A BEM `.module.scss` of a `getClassName` component that you open for any reason and that is written another way is brought to this shape in the same change (the stylesheet of a component that never had a `getClassName` call is left in its own shape), with the same declarations on the same elements: compile it before and after and compare. Only the modifier's root rule changes, gaining a class from `&.Root`, so check that this did not change which rule wins, in the file and against any class a parent passes in. Reason: a file left half in the old shape teaches the next reader both, and the next change copies the wrong one.
- Where the repo has a check for these rules (such as a `check:scss` script), run it before handing off. Reason: a check finds the modifier a reader skims past.

## Markup and accessibility

**In every repo:** accessibility is not house style, and no group and no profile key turns it off. The target is the level `standards.a11y` names in the profile, `WCAG 2.2 AA` when it names none: the level is a setting, and having a target is not. **Reason:** an interface some people cannot use is broken for them. The two rules that name `codeShape` (one `h1` per page, and its native form) are conventions, and go with that group.

- Semantic HTML first: `nav`, `main`, `section` with a heading, `button` for actions, `a` for navigation. A `div` with an `onClick` is a bug. Reason: a browser gives a `button` its keyboard handling, its focus and its role, and a `div` has none of them, so whoever does not use a mouse cannot press it.
- Accessibility rules run in strict mode (`jsx-a11y` strict). Every image has `alt`; every form control has a label; focus order follows reading order; keyboard works everywhere a mouse does; color never carries meaning alone. Reason: each of these is a way a person is locked out: with no `alt` a screen reader says nothing, with no label a field cannot be told from the next, and with no keyboard path the control does not exist.
- Headings form an outline. On React Native the section titles carry the heading role (`a11y: { role: "heading" }` on the title's child in the block, `accessibilityRole="header"` outside one), and React Native has no heading levels. Reason: a screen reader user moves through a page by its headings, and a level that is skipped is a section they cannot find.
- One `h1` per page. **Group:** `codeShape`. Reason: every page then opens the same way, with the one heading that names it, and nobody has to decide which of two titles is the page's.
- On React Native a press target is a `Pressable` with its role and a name, never a `View` or `Text` made pressable by hand. Declare the role in the block (`a11y: { role: "button" }`), which `useBlock` hands back as `role`; outside a block, set `accessibilityRole="button"` (`link` for a link). There is no HTML there, so nobody asks for a `button` or an `a` element. Reason: it is the native form of `button` over a `div`: the role and the focus are what a screen reader and a switch user act on, and a hand-made press target has neither.
- On React Native a screen has one title, the one with the heading role, and nobody asks for an `h1` there. **Group:** `codeShape`. Reason: it is the native form of the one `h1`: every screen opens with the one title that names it, and nobody has to decide which of two titles is the screen's.

## Text, styles and tokens

**Each rule below names what it belongs to**, because this section holds three kinds: the text rule, which follows `standards.i18n`; the styling rules; and the dark scheme rule.

- **All user-facing text goes through the repo's i18n library.** **Belongs to:** `standards.i18n`, which is this rule's one switch, and no group of `standards.off`: turning the style groups off does not turn it off. No literal strings in JSX, including `aria-label` and `title`. The library is the one `standards.i18n` names in the repo's profile: `lingui` is the house default (Text with Lingui, below), another library is named by its package and used the way its own docs say, and `none` turns this rule off, so literal strings are then fine and nobody raises them. When the profile has no `standards.i18n`, it is the i18n library the app already depends on, else Lingui. Reason: text written into the code cannot be translated or reworded without a code change, and a sentence glued together from pieces cannot be translated at all.
- **No inline styles.** **Group:** `styling`. No `style={{}}`, no CSS-in-JS. Styles live in the component's block, or in its `.module.scss` until it is converted. A value known only at run time (an image an editor chose) goes through the block's `vars`, which the guide's "Writing blocks" page describes, never through a `style` you write. Reason: an inline style skips the tokens and the builder's checks, and a caller cannot override it.
- **Colors only through design tokens**, in a block as in a stylesheet; a hex or rgba in a stylesheet is a lint error in the house lint config. The stylesheet of a component that never had a `getClassName` call keeps the values it already uses, and a value a change adds to it uses a token where the repo has tokens (Components written before blocks). Spacing and type use the token scale too. **Group:** `styling`. Reason: a token is how one change of theme reaches every page, and a raw color is the one place that change does not reach.
- **Units**: `px` only for borders, outlines, shadows and radii; `rem` for everything that should scale with the user's font size. **Group:** `styling`. Reason: with one rule for units nobody chooses per property, and a border that scaled with the text would only get thicker. **In every repo:** text follows the font size a person set in their browser, to the repo's accessibility target, whatever this group says, because text that cannot be made larger cannot be read by someone who needs it larger.
- Dark scheme: components read the scheme from tokens; never a hardcoded dark override in a component. **Group:** `darkFirst`. Reason: one version of each screen is drawn and built, and the others follow from the theme; an override in a component is a second version to keep in step by hand.

## Text with Lingui

**Belongs to:** `standards.i18n`, like the text rule these steps carry out, and no group of `standards.off`: they apply when the key names `lingui`, or names nothing and the app has no i18n library. **Reason:** the text rule's own, above; this section is how to follow it with Lingui and holds no rule of its own.

Written from Lingui's documentation (https://lingui.dev: Installation and Setup, the React and the Next.js App Router tutorials, the Macros and the CLI reference) for Lingui 6.13, checked December 2026. Read the app's `@lingui/core` version first; on another major version, read those pages before relying on a step here. Lingui 6 needs Node 22.19 or newer.

**Set it up, once, in an app that has no i18n library yet:**

1. Install `@lingui/core` and `@lingui/react` as dependencies and `@lingui/cli` as a development dependency.
2. Add the macro plugin for the tool that compiles the app. Text is written with macros that the plugin rewrites at compile time. With the plugin missing the build can still pass, and the app then throws when it loads a file that imports a macro.
   - **Vite:** `@lingui/vite-plugin`, added as `lingui({ macroTransform: true })` in `vite.config.ts`. It transforms the macros itself, so no Babel or SWC plugin is needed.
   - **Next.js** (SWC, its default): `@lingui/swc-plugin`, added in the Next config as `experimental: { swcPlugins: [linguiMacroSwcPlugin()] }`, with `linguiMacroSwcPlugin` imported from `@lingui/swc-plugin/options`. Pick the plugin version that is compatible with the app's SWC (https://lingui.dev/ref/swc-plugin). Lingui's docs warn that it may not work in a Next.js app with the React Compiler turned on.
   - **Babel** (React Native, or an app with a Babel config of its own): `@lingui/babel-plugin-lingui-macro`, at the top of the `plugins` list.
3. Write `lingui.config.ts` beside `package.json`: `defineConfig` from `@lingui/cli` with `sourceLocale`, `locales` and `catalogs` (`path: "<rootDir>/src/locales/{locale}/messages"`, `include: ["src"]`). Catalogs are PO files unless the config says otherwise.
4. Add the scripts `"extract": "lingui extract"` and `"compile": "lingui compile --typescript"` (without the flag in a JavaScript app).
5. Give the components the catalog. In a client-rendered app, load and activate the locale on `i18n` from `@lingui/core` (`i18n.load(locale, messages)`, `i18n.activate(locale)`) and wrap the app in `<I18nProvider i18n={i18n}>` from `@lingui/react`. In a Next.js App Router app, follow https://lingui.dev/tutorials/react-rsc: the routes move under `app/[lang]`, every layout and every page sets the request's `i18n` with `setI18n` from `@lingui/react/server` before it renders, and a client component wraps the children in `I18nProvider`. An app that shows the source text in another locale has a catalog that was not compiled, loaded or activated.

**Write text with the macros:**

- In JSX, `Trans` from `@lingui/react/macro`: `<Trans>Message Inbox</Trans>`. Variables and inline elements go inside it (`<Trans>See all <a href="/unread">unread messages</a></Trans>`), so the sentence reaches the translator whole.
- In attributes and outside JSX, `t` from the `useLingui` macro, also from `@lingui/react/macro`: `const { t } = useLingui()`, then ``aria-label={t`Close`}``.
- A count uses `Plural`, `<Plural value={count} one="# message" other="# messages" />`, never a condition on the number.
- Never call `t` at module level: it returns the string for the locale that is active at that moment. Define the message there with `msg` from `@lingui/core/macro` and translate it where it is used, with `i18n._(message)`. `generateMetadata` in Next.js translates its strings the same way, from the request's `i18n`.

**Extract and compile:**

- After adding or changing text, run `lingui extract` (the `extract` script). It updates the catalog of every locale; commit the catalogs with the change. `lingui extract --clean` also drops the messages the code no longer has.
- `lingui compile` turns the catalogs into the files the app loads, and it runs before the app is built. The compiled files are build output: Lingui's docs suggest keeping them out of git and compiling in the build, so follow what the repo already does. With `@lingui/vite-plugin` the app imports the `.po` file and the plugin compiles it on the fly.
- Before handing off, run `lingui check sync`: it fails when the catalogs no longer match the code.
- The setup works when a string translated in a catalog other than the source locale's shows translated in the running app. A passing build does not prove it.

## Components

**Each rule below names what it belongs to**, because this section holds rules of two style groups and two that follow a profile key.

- **A new component is generated, not hand-written, where the repo has a generator for it.** **Belongs to:** `generators` in the profile (coding-standards, "Generators first"), and no group of `standards.off`. Where the repo has a generator for components, `generators` in its profile names it and holds its command in full; it writes the files the build and the docs expect (for example, a registry made from the house starter `create-bht-component-registry` ships plop generators, `gen component <scope> <category> <name>`, `gen hook` and `gen util`, which write the spec, example, styles, README and build config). A repo whose profile lists no generator for components is asked for none: write the component by hand, following the repo's existing components. Start from the generated files and edit them, and never rename or move one. Where the repo has generators for components and none fits what you need, tell the owner in your handoff, then extend a generator or add one and use it; never copy an existing package as a starting point (coding-standards, "Generators first"). Reason: a component written by hand misses a file the build or the docs site expects, and nothing warns about it.
- Every component has an atomic level and imports downward only (Atomic design, below). **Group:** `atomicLevels`. Reason: an upward import makes a small component drag a large one into every page that uses it.
- Prefer fewer, dumber components with clear props over clever ones. Look at how Ant Design and MUI shape an equivalent API before inventing one. **Group:** `codeShape`. Reason: a component with a few plain props is used right without reading its source, and an API shaped like the libraries people already know needs no learning.
- Action callbacks are named `action` (singular) when there is one; `onX` for events that mirror DOM events. **Group:** `codeShape`. Reason: the same name for the same thing on every component, so a caller does not have to look it up.
- Props are documented with JSDoc inside the exported Props interface in the component file (react-docgen reads it); the README does not duplicate them. **Group:** `codeShape`. Reason: the props table is generated from the comment, so the docs cannot disagree with the code, and a second copy in the README would.
- No ad-hoc buttons or inputs in a repo that names a component source: use that source's component for every button, field, dialog and so on that it has (The repo's component source first, below). With `behivetech` that is the published `@behivetech` component, or the repo's own registry one. If a needed variant is missing, add it to the component when the component lives in the repo or in its own registry, or ask for it when the component is only published. With `components: none` there is no source to hold a button to, and this line raises nothing. **Belongs to:** `components` in the profile, and no group of `standards.off`. Reason: a second button is a second set of states, focus styles and bugs to keep in step.
- Micro-frontend boundaries: a page composes registry components and project organisms; shared state crosses a boundary only through the documented contract (props, events, or the data layer), never through a global. **Group:** `atomicLevels`. Reason: state shared through a global ties two parts of a page together where no import and no prop shows it, so neither can be moved or tested alone.

## The repo's component source first

**Belongs to:** `components` in the profile, which is this rule's one switch, and no group of `standards.off`. **Reason:** a rebuilt component is a second copy to keep in step.

`components` in the repo's profile, `.claude/bht-profile.json`, says where the repo's components come from, and design, planning, build and review all read that one key. Reuse from the source it names before building anything new. Reason: a rebuilt component is a second copy to keep in step, and two copies drift apart the first time one of them is fixed.

Read the key before any UI work. The reviewer reads it from the base branch, like every rule, so a pull request cannot change the source it is reviewed against. The key has four kinds of value. A profile that names the scope `@behivetech`, or a package under it (`@behivetech/…`), reads as `behivetech`: it is the same source written another way, and setup records it as `behivetech`.

- **`behivetech`:** the published `@behivetech` packages. This is the house default: the source BEhive Tech's own repos use, and the one setup recommends to a repo that adopts the house style and has no UI library. Reason: those components already follow the house style, so the agents reuse them and build less. It is recommended and never assumed: a profile that does not name it reads as `none`, below. Follow "Published components first" and "When no published component fits", below, in full.
- **A package scope or name** (`@acme`, `@acme/ui`, `antd`): the repo's own library, or another one. That library is the catalog: the workspace packages whose `name` is that name or sits under that scope, and for a package the repo only installs, what it exports (its type declarations in `node_modules`, its docs, its Storybook). Read what it has before writing a component.
- **A path with a slash** (`packages/ui`, `./components`): a library that lives in the repo. The components under that path are the catalog: list them and read their exports and props before writing a component.
- **`none`:** the repo names no component source. A missing key, a repo with no profile and a profile in the old format read the same way, because `none` is the key's default. Search no catalog, the `@behivetech` one included; raise no reuse finding; draft no component proposal. Build from the components the app already has, and build what is missing at its atomic level. Say once, in your return, `component reuse skipped: the profile names no component source`. Reason: with no source named, nobody has said which components are the shared ones, and a finding that points at a library the repo never chose is noise.

With a scope, a name or a path, the same three rules hold as for the published components: use the source's component when it does the job, compose new pieces from its components, and extend one through its props, its `className` and the design tokens. Never copy one into the app or rebuild one under another name. Name the components an issue will reuse before writing code. A component the source lacks is built new: in the library itself when the library lives in this repo and other screens could use the component (through the library's generator when it has one), else app-local at its atomic level. Name each one in your return.

**What belongs to the BEhive registry applies with `behivetech` only:** the npm catalog search, the base packages (`@behivetech/styles`, `@behivetech/tokens`), the `BHT` class prefix, the component proposal and its temporary version, `## Component registry` in `CLAUDE.md`, and the BEhive starters. With any other value none of them is run, asked for or raised, and no agent installs an `@behivetech` component package or base package. Reason: the profile is where the repo chooses its component source, and an agent that adds a package from a source the repo did not choose has made that choice for it.

The two blocks packages (`@behivetech/blocks.core`, `@behivetech/blocks.builder`) are the styling tool of "Blocks", above, not a component source. This key neither asks for them nor rules them out.

## Published components first

This section applies when `components` is `behivetech` (The repo's component source first, above). **Belongs to:** `components`, like the rule these steps carry out, and no group of `standards.off`. **Reason:** that rule's own; this section is how to follow it with the published components and holds no rule of its own.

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

This section applies when `components` is `behivetech`: the proposal goes to the BEhive registry, so a repo on another component source, or on none, files none and writes no `TEMPORARY(...)` marker (The repo's component source first, above, says where its new component goes). **Belongs to:** `components`, like the rule these steps carry out, and no group of `standards.off`. **Reason:** nobody waits on the catalog, and a component built meanwhile is found again and swapped out; this section is how, and holds no rule of its own.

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

Ask whether to file it. Only on their yes: write the body to a file, with one `### <field label>` heading per field, and file it on the plugin's own repository with the title `Component proposal: <category>.<name>`. That repository is on GitHub whatever the team's tracker is, so this is not a tracker operation: the one call is in the seams skill's `github-tracker.md` (Not an operation: a component proposal). The `Component proposal: ` title prefix is what marks it; keep it exact. Where that call can't reach the repo (a cloud session only reaches the repos attached to it), give them the form's address instead and the draft to paste: `https://github.com/behivetech/bht-agent-team/issues/new?template=component-proposal.yml`. On a no, file nothing and carry on with step 2. BEhive Tech triages proposals and builds the accepted ones.

**2. Build a temporary version, where CLAUDE.md `## Component registry` says.**

- **A registry is recorded there:** build the component in that registry repo as a real installable package, through its generator (`gen component <scope> <category> <name>`, as `generators` in that repo's profile writes it), and install it in the app like any other package after the owner publishes it. Never publish it yourself: publishing is the owner's step (npm-publishing), so return to the orchestrator that the package needs publishing before the app can install it.
- **`Component registry: off`:** build it app-local at its atomic level (Atomic design, below). Don't offer a registry; the person already said no, and setup-project mentions it again only when they re-run it with `--refresh`.
- **The section is missing, or still holds the placeholder:** build it app-local at its atomic level for now, and return the registry question to the orchestrator, which asks the person (a subagent can't). The orchestrator explains what a registry is in plain words before asking: a separate repo that turns components into installable npm packages, with a docs page for each. Packages are hard to make by hand (the build, the types, the styles, the docs and the versions all have to line up), and the template does that for you. Then it offers to set one up with `npx create-bht-component-registry <folder>`, which asks for their npm scope and builds a first registry, which the person runs (`npx` because it comes with Node, and a registry that does not exist yet has no package manager of its own). On a yes it walks them through it and records the registry's repo under `## Component registry`; on a no it records `- Component registry: off`.

Mark the temporary version the same way in both places, so it can be found again: `TEMPORARY(bht-agent-team#<proposal number>)` in a comment on the first line of the component file, and in a registry package also at the start of its `package.json` description. With no proposal filed, use `TEMPORARY(no proposal)`. Give it the props API from the draft, so the swap later is a change of import.

**3. Swap it when the package ships.** At the start of any UI work, `grep -rn "TEMPORARY(bht-agent-team#" --include="*.ts*" --include=package.json .` (it walks `node_modules` on purpose: with a registry, the installed package is the only place the marker shows up in the app) and check each hit's proposed name against the catalog. When the `@behivetech` package is published: install it, change the imports at every call site, adjust any prop that ended up different, delete the temporary component (in a registry, deprecate the temporary package instead of unpublishing it), and say so in the PR body. A `TEMPORARY(no proposal)` component isn't found by that search; it stays until someone files a proposal for it.

## Atomic design

**Group:** `atomicLevels`. **Reason:** an upward import makes a small component drag a large one into every page that uses it. With levels, a reader also knows what a component may contain before opening it.

Every component is one of five levels, and the level decides what it may use: higher levels compose lower ones, never the reverse. A component imports from its own level or below, never above. Decide the level before writing the first line, and name it in your return.

| Level | What it is | Catalog examples |
| --- | --- | --- |
| Atom | One element or control that can't be split further without losing its meaning | `atoms.button`, `atoms.text-field`, `atoms.badge`, `icons.*` |
| Molecule | A few atoms working as one unit | `molecules.empty-state`, `molecules.confirm-dialog`, `forms.form-field` |
| Organism | A section of a page with its own job, made of molecules and atoms | `organisms.site-header`, `organisms.hero-banner`, `organisms.gallery` |
| Template | A page's layout with slots and no real content | `templates.page`, `templates.sidebar-layout` |
| Page | A template filled with real content and data; a route in the app | none: pages live in the app (`app/` in Next.js, `src/pages/` in Astro) |

- **Downward only.** An atom imports no molecule, organism or template; a molecule imports no organism; an organism imports no template or page. A need to import upward means the level is wrong: move the component up, or pass the higher piece in as a child or a prop. Reason: an atom that imports an organism brings the organism, and everything the organism imports, into every page that uses the atom.
- **App-local components** go in level folders, `components/atoms`, `components/molecules`, `components/organisms`, `components/templates`, under the app's source folder (`src/components/...` when the app has `src/`). When the app already groups components another way, keep its layout, don't restructure it in a feature PR, and name each new component's level in the PR body. Reason: the folder then says the level, and an upward import shows in its path.
- The catalog's other categories map onto the levels: `icons.*` are atoms and the `forms.*` components are molecules. `hooks.*`, `cms.*`, `env.*`, `blocks.core`, `blocks.builder`, `tokens`, `styles` and `get-class-name` are not components, and neither is a provider such as `forms.form-provider`. Reason: a hook or a token sheet composes nothing, so a level would say nothing about it.

## Tests

**In every repo:** a test is there to fail when the behaviour breaks, and that is not style. **Reason:** a test that cannot fail for the right cause guards nothing, and it still shows green. The end-to-end rule follows a key of its own, and the snapshot rule is a convention that names `codeShape`.

- Unit tests with the project's runner, testing behaviour through the rendered output and user events, not through internals. Reason: a test tied to the internals fails when the code is tidied and passes when the behaviour breaks.
- When the profile has an `e2e` step, every user flow in an issue's acceptance criteria gets an end-to-end spec, written for the tool `e2e.tool` names (Playwright when the key is missing); the e2e-runner runs them against the dev server or a preview the owner deployed (`hosting.previewCommand` in the profile). With `e2e: none`, or no `e2e` key, no spec is written and none is asked for: say `e2e skipped: the profile names no end-to-end tool` once. **Belongs to:** `e2e` in the profile (issue-spec, "Optional steps"), and no group of `standards.off`. Reason: a flow is proven only by running it the way a person does, and a spec nothing runs is dead code.
- Snapshot tests only for generated class name output, never for whole components. **Group:** `codeShape`. Reason: a snapshot of a whole component fails on every change to its markup, so it is updated without being read and guards nothing.

## Checklist before handing off UI

This list holds no rule of its own: each line is a rule stated above, with that rule's reason, and follows what that rule belongs to. A line whose group is in `standards.off` is skipped, and nothing is said about it.

- With a design step (`design` in the profile is not `none`): the approved design's states all exist (empty, loading, error, success) and its breakpoints match. Without one, the issue's acceptance criteria name the states.
- With a design step, component and variant names match the approved design.
- Components of the repo's component source reused where they fit, none copied (the published `@behivetech` ones when `components` is `behivetech`; with `none` there is nothing to reuse and the line is skipped); each new component at its level, with no upward import (`atomicLevels`).
- A block styles only its own nodes: no selector key reaches another node or another component, and a special case is a prop, a variant, a child or its own component (`styling`).
- Each new component's styles are a block and the generated files are committed beside it (`styling`); `block check` passes on every block the change touches (in every repo where the repo uses blocks).
- No literal text (unless `standards.i18n` in the profile is `none`). With Lingui, new or changed text is extracted and the catalogs are committed.
- No inline style, no raw color, no class written by hand (`styling`).
- Keyboard, focus, labels and contrast meet the repo's accessibility target, `standards.a11y` (in every repo).
- Lint, Stylelint and type check are clean (in every repo), with zero warnings (`codeShape`).
