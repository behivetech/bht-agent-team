# The questions of section 3, in order

Read this when you reach section 3 of `SKILL.md` and have to ask: the tracker first, then the nine questions in their order, each with its options and its default.

**The tracker comes first, before the numbered questions.** `tracker`: asked on a first run when the profile records none; never on a re-run, and never on an upgrade from version 1, which keeps `"tracker": "github"` as it is. Options, in this order: `pm` (recommended), `github`, or another tracker through an adapter (Jira, Linear, anything with an API). Default: `github` in an existing repo, because its issues are already there and nothing may break; `pm` in a new repo. `questions.md` ("Tracker") has the text, the pm steps and the warning shown beside `github`. The person can always pick another; never pick for them.

1. **Branch flow** (`branches.flow`). Asked when the profile records no flow and the branches do not show one. Options: `release-train`, `main-only`. Default: `main-only` in an existing repo with one long-lived branch, because that is what the repo already does; `release-train` in a new repo, because the heavy checks and the deploys then run a few times per release and not on every merge. In an existing repo still recommend the release train and give that reason.
2. **Data** (`compliance.data`, then `compliance.regimes` and `compliance.vendors` in the same message). Always asked on a first run. Options: `personal`, `health`, `payment`, `children`, `none`. Default: `personal`, because almost every repo holds some. Never assume health data is absent: ask an unsure answer again. Offer the vendors you found; the person confirms each.
3. **Design** (`design`). Always asked on a first run, because a repo does not show who designs. Options: `agent`, `supplied`, `none`. Default: `none`, because no step may wait on a tool the repo has not named.
   - On `agent`, ask for the Figma file link (`design.file`), or for each file's link and what it covers when the repo has more than one product (`design.files`).
   - On `agent` or `supplied`, then offer the `@behivetech` Figma library (`design.library`) in a message of its own, as `questions.md` ("The Figma library") says: a reason beside it, `linked`, `duplicated` or `none`, and a no is a full answer.
   - It is the second half of this question, not a ninth.
   - Asked on a first run, and on a re-run only when `design.library` is absent; once the profile records it, whatever its mode, it is not asked again.
4. **Second opinion** (`secondOpinion`). Always asked, because the choice is the owner's and never the repo's to infer. Options: `none`, `codex`, `copilot`, a command the repo names, each listed with what it sends where (`questions.md`, "Second opinion"). Codex and a command are offered only when the extras plugin is installed; without it say so and offer `none` and `copilot`. Default: `none`, because a second opinion sends the diff to another company.
   - The owner picks: never pick for them, and never write a tool they did not name.
   - On `codex`, give the warning that Codex can read files outside the export and offer the container (`secondOpinion.container`).
   - Say with the warning: On macOS a command can still ask the system for the environment that other programs of your account were started with, your session's included, and no setting here stops that. If your session holds tokens, use the container.
   - When the repo declares health data, say that a diff can hold it and that the other company must be covered by an agreement first.
5. **QA** (`qa`). Asked only on the release train, because QA checks the release pull request; with main only write `none` and say so in the proposal. Options: yes, with the five settings each by name, or `none`. Default: `none`, because QA needs a staging site and an account of its own. With one setting still unknown, write `none` and say how to turn QA on later.
6. **Hosting** (`hosting`). Asked when no host's config file was found. Options: a provider by name, or `none`. Default: `none`, because no step may wait on a tool the repo has not named. With a provider, ask for the two deploy commands, which may be left out.
7. **House style** (`standards.off`, `standards.i18n`). An existing repo only; section 4 has the question. Options: `adopt`, `keep`. Default: `adopt`, because the style is on by default.
8. **Components** (`components`). Asked when the repo has a UI (a UI framework such as React, Vue or Svelte among its dependencies), including a repo that already has a component library of its own: the library read in section 1 is the proposal, and `behivetech` is offered beside it as one more choice, with its reason. Not asked again once the profile records an answer, whatever it is. Options: `behivetech`, the repo's own scope, name or path, or `none`. Default: the repo's own library when one was read, else `none`, because no agent may install a package the repo did not choose.
   - When the repo adopts the house style, or is new, recommend `behivetech` and say why: its components already follow the house style, so the agents reuse them and build less.
   - Never write it without a yes.
   - In a new repo this question may already have been asked, before a starter was given (`questions.md`, "A new repo's stack"): that answer stands and is not asked again.
9. **Scanners** (`scanners`). Optional and off by default, so never pushed.
   - Asked on a first run after the other questions, and on a re-run only when the person brings it up.
   - Read first: a `dependabot.yml`, and workflows that name CodeQL, gitleaks, Semgrep or zizmor, are what the repo already runs; propose them.
   - Then ask whether the repo is public or private on GitHub, and offer the free scanners that fit, with the guide (setup-guides `scanners.md`): on a public repo, Dependabot alerts, GitHub secret scanning with push protection, and CodeQL; on a private repo, where secret scanning and CodeQL code scanning are paid add-ons, Dependabot alerts, gitleaks and Semgrep as the free stand-ins.
   - Word every free or paid statement as what GitHub's pricing page lists, which the owner confirms there, and say that on a private repo the dependency read may need an endpoint that answers only on a paid plan: where it does not answer, the reviewers say so in one line and do that check by hand.
   - Say what naming one does: the reviewers read its results and do not repeat its check, and a result they cannot read is done by hand and said so.
   - Say that naming a scanner turns nothing on: the owner does that, in the guide, and setup never changes a repo setting or adds a scanner workflow without their yes.
   - Offer a scanner with a free limit as a per-release step, and two tools on one check only where the guide gives the reason (workflow files: zizmor and CodeQL, for a repo that publishes through a workflow).
   - Options: `none`, or the scanners for the checks the person names. Default: `none`, because a scanner is named only once it is on, and the owner turns it on.
   - Record only a scanner that is on, or that the person says they will turn on now.

One key is written without a question and shown in the proposal: `standards.a11y`, as `WCAG 2.2 AA`. Say that another level can be named. End-to-end tests are not asked about either: `e2e` is what the repo shows, or `none`, in the list of section 2.
