# Components and atomic design

Read this when you add or change a component, its props or its place in the folders, or when you review a diff that does.

## Components

**Each rule below names what it belongs to**, because this section holds rules of two style groups and two that follow a profile key.

- **A new component is generated, not hand-written, where the repo has a generator for it.** **Belongs to:** `generators` in the profile (coding-standards, "Generators first"), and no group of `standards.off`. Where the repo has a generator for components, `generators` in its profile names it and holds its command in full; it writes the files the build and the docs expect (for example, a registry made from the house starter `create-bht-component-registry` ships plop generators, `gen component <scope> <category> <name>`, `gen hook` and `gen util`, which write the spec, example, styles, README and build config). A repo whose profile lists no generator for components is asked for none: write the component by hand, following the repo's existing components. Start from the generated files and edit them, and never rename or move one. Where the repo has generators for components and none fits what you need, tell the owner in your handoff, then extend a generator or add one and use it; never copy an existing package as a starting point (coding-standards, "Generators first"). Reason: a component written by hand misses a file the build or the docs site expects, and nothing warns about it.
- Every component has an atomic level and imports downward only (Atomic design, below). **Group:** `atomicLevels`. Reason: an upward import makes a small component drag a large one into every page that uses it.
- Prefer fewer, dumber components with clear props over clever ones. Look at how Ant Design and MUI shape an equivalent API before inventing one. **Group:** `codeShape`. Reason: a component with a few plain props is used right without reading its source, and an API shaped like the libraries people already know needs no learning.
- Action callbacks are named `action` (singular) when there is one; `onX` for events that mirror DOM events. **Group:** `codeShape`. Reason: the same name for the same thing on every component, so a caller does not have to look it up.
- Props are documented with JSDoc inside the exported Props interface in the component file (react-docgen reads it); the README does not duplicate them. **Group:** `codeShape`. Reason: the props table is generated from the comment, so the docs cannot disagree with the code, and a second copy in the README would.
- No ad-hoc buttons or inputs in a repo that names a component source: use that source's component for every button, field, dialog and so on that it has (`component-source.md`, The repo's component source first). With `behivetech` that is the published `@behivetech` component, or the repo's own registry one. If a needed variant is missing, add it to the component when the component lives in the repo or in its own registry, or ask for it when the component is only published. With `components: none` there is no source to hold a button to, and this line raises nothing. **Belongs to:** `components` in the profile, and no group of `standards.off`. Reason: a second button is a second set of states, focus styles and bugs to keep in step.
- Micro-frontend boundaries: a page composes registry components and project organisms; shared state crosses a boundary only through the documented contract (props, events, or the data layer), never through a global. **Group:** `atomicLevels`. Reason: state shared through a global ties two parts of a page together where no import and no prop shows it, so neither can be moved or tested alone.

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
