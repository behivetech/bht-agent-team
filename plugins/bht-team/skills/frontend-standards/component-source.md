# Where components come from

Read this when you do any UI work that adds a component or a piece of UI, or when you design, plan or review one: the `components` key in the profile decides what is reused and what is built. Read the sections after the first only when the key is `behivetech`.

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

The two blocks packages (`@behivetech/blocks.core`, `@behivetech/blocks.builder`) are the styling tool of "Blocks", in `blocks.md`, not a component source. This key neither asks for them nor rules them out.

## Class names

The third rule of "Class names" is here, because it holds only where `components` is `behivetech`. **Group:** `styling`.

- **Shared components carry the `BHT` prefix on their root class, in a repo whose `components` is `behivetech`**: `defineBlock("BHT__HeroBanner", …)`. In the component registry every class carries the prefix. Project-local components do not use the prefix. With any other value of `components` (The repo's component source first, above) no prefix is asked for and its absence is never raised. Reason: the prefix is the BEhive registry's own namespace, there so that a class from a published component never collides with a class of the app that installs it; a repo on another library has that library's names to follow.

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
- **`Component registry: off`:** build it app-local at its atomic level (`components.md`, Atomic design). Don't offer a registry; the person already said no, and setup-project mentions it again only when they re-run it with `--refresh`.
- **The section is missing, or still holds the placeholder:** build it app-local at its atomic level for now, and return the registry question to the orchestrator, which asks the person (a subagent can't). The orchestrator explains what a registry is in plain words before asking: a separate repo that turns components into installable npm packages, with a docs page for each. Packages are hard to make by hand (the build, the types, the styles, the docs and the versions all have to line up), and the template does that for you. Then it offers to set one up with `npx create-bht-component-registry <folder>`, which asks for their npm scope and builds a first registry, which the person runs (`npx` because it comes with Node, and a registry that does not exist yet has no package manager of its own). On a yes it walks them through it and records the registry's repo under `## Component registry`; on a no it records `- Component registry: off`.

Mark the temporary version the same way in both places, so it can be found again: `TEMPORARY(bht-agent-team#<proposal number>)` in a comment on the first line of the component file, and in a registry package also at the start of its `package.json` description. With no proposal filed, use `TEMPORARY(no proposal)`. Give it the props API from the draft, so the swap later is a change of import.

**3. Swap it when the package ships.** At the start of any UI work, `grep -rn "TEMPORARY(bht-agent-team#" --include="*.ts*" --include=package.json .` (it walks `node_modules` on purpose: with a registry, the installed package is the only place the marker shows up in the app) and check each hit's proposed name against the catalog. When the `@behivetech` package is published: install it, change the imports at every call site, adjust any prop that ended up different, delete the temporary component (in a registry, deprecate the temporary package instead of unpublishing it), and say so in the PR body. A `TEMPORARY(no proposal)` component isn't found by that search; it stays until someone files a proposal for it.
