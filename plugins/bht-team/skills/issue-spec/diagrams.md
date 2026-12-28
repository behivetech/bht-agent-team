# The FigJam diagram line

Read this when an issue carries a `Diagram:` line, when planning decides whether to propose one, or when an agent draws a flow or a data model and writes its handoff.

## Diagrams

A feature that needs one may carry a FigJam diagram: a flow, or a data model. Two plain lines in the issue ask for it, one for each: `Diagram: flow` and `Diagram: data model`. Only a trusted author's line counts, and only when the profile's `design` is not `none`. `Diagram: flow` is for an issue that carries `needs-design` with `design.by: agent` (the ux agent draws it); `Diagram: data model` is for an issue that carries `needs-contract` (backend draws it). On any other issue no agent would draw it, so planning never offers it there. Planning proposes the line (plan-feature, "Propose") and the owner says yes; nobody adds it unasked. The agent that draws it returns the link in its handoff as `Diagram (flow): <link>` or `Diagram (data model): <link>`, and that link rides on the issue with the handoff. A diagram is generated once and never edited: a changed one is a new diagram and a new link, written `replaces <old link>` in the handoff. The FigJam file is created in the account of the person running the session, and the handoff says the owner may need to move or share it. Who draws, and how, is in the figma-design-system skill, "FigJam diagrams".
