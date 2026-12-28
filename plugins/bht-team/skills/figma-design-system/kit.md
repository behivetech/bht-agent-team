# The kit: variables, components and brand artwork

Read this when you create, repair or change the file's variables, collections, modes or styles, when you build or change a main component on a kit page, and when a screen holds a logo, wordmark, app icon, favicon or hero art.

## Variables

- **Primitives**: one collection, one mode, every raw value in the file. Named `<brand or shared>/<hue>/<tone>`. Scopes empty and hidden from publishing, so no designer picks a primitive on a screen. No code syntax. With `design.theme` set, the theme export's names win ("The theme export").
- **Theme** (semantic): one collection whose variable names mirror the repo's design tokens exactly (for Material Design 3: `primary`, `on-primary`, `surface-container`, …), with the token's CSS name as web code syntax (`var(--md-sys-color-primary)`). Every value is an alias to a primitive; no raw value lives here. With `design.theme` set, the names are the export's, kept exactly, and a plain hex value in the export is written as a raw colour on that Theme variable: the one allowed raw value ("The theme export").
- **Modes**: one Theme mode per brand and scheme, named `<brand> / <Scheme>` (`brand-a / Dark`, `brand-b / Light`). With `design.theme` set, the modes are the export's two, named as it names them ("The theme export"). Check the plan's limit on modes per collection before designing the collections (`whoami` gives the plan; Figma's plans page gives the limit). If the limit does not allow brands × schemes, split brand and scheme into two collections and say so.
- **Per-mode strings** in Theme carry what is not a color: `brand/id`, `brand/name`, `brand/surface` (`light` or `dark`), the heading and body font families. Components bind to these (see Brand pieces).
- **Scopes** are set on every variable: text roles to text fill, `on-*` roles also to shape fill (icons), outlines also to frame and shape fill (dividers).
- **Typography**: a collection with size, line height and tracking per type role, bound into the text styles. Text on a screen uses a text style, never loose values.
- **Spacing, radius**: collections that mirror the code scale; auto-layout gaps, padding and corner radii bind to them.
- **Shadows**: effect styles whose colors are bound to variables. A variable-bound paint cannot carry its own opacity (it snaps back), so a translucent color is its own primitive.
- **Docs**: a separate one-mode collection and `Docs/*` text styles for annotation chrome (notes cards, labels, redlines), so documentation never borrows or pollutes product tokens.
- When repairing an old file, rename and re-alias collections in place. Renaming keeps collection, variable and mode ids, so every existing binding and every frame's mode setting survives.

## Components

- Every main component lives on the kit pages, named `<Category>/<PascalName>` after the code component, with property names in camelCase exactly as the code props. Brand artwork mains may stay on their brand page.
- **The kit mirrors the repo's component source.** `components` in the repo's profile says where the code components come from, and the kit's mains are named after the components of that one source. `behivetech`, the house default: the published `@behivetech` components, and the repo's own registry. A package scope or name, or a path with a slash: that library's components, by its own names. `none`, or no `components` key: the repo names no source, so the kit holds what the screens need, named after the app's own components where it has them, and no catalog is mirrored. Reason: frontend builds from the same source, and a main named after a component of another library maps to nothing in the code.
- One icon family (`Icon/<name>`) used through instance swap.
- A component gets a variant or property only when the code component has it or a screen needs it. Do not build components no screen uses.
- Documentation pieces are components too (`Docs/Note`, `Docs/Label`).
- Moving a main to another page keeps its id; recreating it does not. Move.

## Brand pieces follow the mode

**Group:** `darkFirst`. **Reason:** one version of each screen is drawn and built, and the others follow from the theme: artwork bound to the mode changes with it, where a copy per brand has to be swapped by hand on every frame.

Logo, wordmark, lockup, app icon, favicon and hero art are component sets with a `brand` variant (and `surface` where the artwork differs on light and dark). The instance's variant property is bound to the Theme string variable, so the frame's mode picks the artwork:

```js
instance.setProperties({ brand: { type: 'VARIABLE_ALIAS', id: brandIdVariable.id } })
```

The variant values must equal the string values exactly. Scale a brand instance with scale (`rescale`), never by resizing: a resized instance keeps its box and stretches the next brand's artwork. A preview that must pin a scheme inside a frame of another scheme (a "logo on light" tile in a dark page) sets its own mode on the tile; it never uses an inverse color role to fake it.
