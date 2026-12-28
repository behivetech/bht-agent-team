# The house style, said to the person

Read this when you reach section 4 of `SKILL.md`: what to tell a new or an existing repo about the house style, and the one question it ends with.

A new repo gets the house style and is told so. An existing repo is told the same lines and asked one question. Reason: nobody's first review should be a surprise.

State the style in these lines, each with its reason from the guide ("The house style": the table, and under it the reason for the text rule):

- Styles: one block per component, built to CSS with BEM class names on the web and to native styles on React Native, tokens only (`styling`).
- Text: through an i18n library, Lingui unless the repo has another (`standards.i18n`).
- Components: at atomic levels, importing downward, and with them the boundary rule: state shared between parts of a page crosses through props, events or the data layer, never through a global (`atomicLevels`).
- Code shape: control flow, function and file limits, naming, a comment on every export, and with them the conventions that keep code and pages one shape: a component's API (few plain props, one callback named `action`, props documented in a comment), builds that fail on a warning, tests named as sentences, snapshots only of generated class names, and one `h1` per page (`codeShape`). On React Native the last one reads as one title with the heading role per screen.
- Backend: business components in three one-way layers, and with them the conventions the layout carries: one error type handled in one place, one validated config module, structured logs with a correlation id, and tests by layer (`backendLayout`).
- Design: dark first, brand and scheme by mode (`darkFirst`).

Where you can see what the repo uses today, say so first ("this repo styles with Tailwind and has no i18n library"). Then ask: **adopt the house style, or keep the repo's own conventions?**

- **Adopt:** `standards.off` is `[]`. `standards.i18n` is the library the app depends on, or `lingui` when it has none.
- **Keep:** `standards.off` lists the five style groups. `standards.i18n` is the library the app depends on, or `none` when it has none.
- An answer in between ("keep ours, but hold us to the code shape") is written as given.

The four defaults (`performance`, `ciBudget`, `manualDeploys`, `toolchainPins`) are not part of the question, and "keep" does not turn them off. They stay on; after the answer, say in one line that each can be turned off on request and what it protects. `manualDeploys` off only stops the reviewer flagging the host's own automatic deploys: an agent deploys only when a person gives it permission for that one deploy, and no setting grants that.
