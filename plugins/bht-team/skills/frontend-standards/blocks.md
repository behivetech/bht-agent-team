# Blocks

Read this when you write, change, convert or review a component's styles as a block (a `<name>.block.ts` file), or when a diff holds a block or a file the block builder wrote.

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
- **The build checks accessibility.** `block build` measures contrast, the focus style and the target size from the tokens, and an error fails it. So does a variant named like a state (`disabled`, `loading`, `selected`) that does not set the matching `a11y` key. Fix the block, never the check. Reason: the build is the one place where every block is measured the same way, before anyone sees it. **In every repo:** contrast, a visible focus style, target size and the state of a control (disabled, loading, selected) exposed to assistive technology are held to the repo's accessibility target whether or not a builder measures them (`SKILL.md`, Markup and accessibility), because an interface some people cannot use is broken for them.
- **Values come from the tokens** (`tokens` from `@behivetech/blocks.core/tokens`), and what only one platform can say goes under the block's `web` or `native` key. The builder refuses a value both platforms cannot read (a px padding, `calc()`, an unknown property) and names the file and the key. Reason: a token is how one change of theme reaches every page, and a value only one platform can read breaks the other.
- **A block styles only its own component.** To make a child component look different, give the child a prop (a variant in its own block), spread one of your own children on it (`childProps("name")`, which carries a class of yours), or pass it a block of your own as `styles`. Never write a rule for another component's classes. Reason: a rule that reaches into another component breaks the moment that component changes, and nothing warns you.
  - **The same holds inside the definition: no selector key reaches another node.** A key in a block's styles (for example one starting with `&`, or one with a combinator, a type, a class or an attribute) that styles a descendant, a sibling or any node the block does not own is the same reach, written in the block. A special case is met by growing the owning component: a prop, a modifier (a variant), a child, its own component, a provider, or its own `media` or `print` entry. For what a node says about itself, use the named keys the repo's blocks version offers (`states`, `pseudo`, `nth`, `children`, `unless`, `inside`) and not a selector string; read the repo's own blocks contract or guide for the keys it has. Reason: a selector key makes a definition hard to read and ties it to markup it does not own, so the owning component's next change breaks it with nothing to warn you; a prop or a variant is typed and visible where the component is used.
