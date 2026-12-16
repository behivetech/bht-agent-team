# Submitting to Anthropic's plugin directory

What the owner needs to submit the core plugin, `bht-team`, to Anthropic's plugin directory: the answers for each step of the submission form, three example prompts, the findings to expect, and the gates that must be met first. Submitting is the owner's step; nothing here has been submitted.

The requirements were read from Anthropic's documentation on 2026-12-14: the plugin manifest reference and "Publish and distribute a plugin" (code.claude.com), and "Publish to the directory", "Submit your plugin", "Plugin pre-submission checklist" and "Plugin feature support across platforms" (claude.com/docs). Read them again before submitting; the form changes.

## Before submitting: the gates (open)

All three come from the epic's definition of done, and none is met yet:

- [ ] The owner has run version 3 (3.0.1 or later) on the owner's own work.
- [ ] One person outside the company has tried it on a repo of theirs.
- [ ] The owner has given an explicit go.

And the release itself:

- [x] The epic branch is merged into `main` (3.0.0, PR #61), so `PRIVACY.md`, the README and the manifest's links resolve on `main`.
- [x] `v3.0.1` is tagged and pushed, and the installer's release run has published `@behivetech/agent-team` 3.0.1 to npm (`docs/updating.md`, "Releasing"). 3.0.1 fixes two installer bugs; the core plugin is the same as in 3.0.0. A later release replaces this line with its own version.
- [x] `claude plugin validate plugins/bht-team --strict` passes on the tagged commit (checked on 3.0.1 with Claude Code 2.1.346: nothing to report).

## What is submitted

Only the core plugin. The extras plugin is not submitted: it starts a local MCP server through a shell script, reads a GitHub token from the environment, and runs Python scripts and the Codex CLI, each of which the directory holds for a reviewer, and its manifest has no icon. People who want it add this repository's marketplace.

## Step 1: Source

| Field | Answer |
| --- | --- |
| What would you like to submit? | **Plugin bundle** |
| Repository | `behivetech/bht-agent-team` |
| Plugin path | `plugins/bht-team` |
| Branch or tag | `main` (proposed, with auto-publish off, so a version goes live only when the owner selects **Publish**). The alternative is the release tag, changed in the portal's settings for each release |

Then select **Validate**, fix anything marked **Blocking**, push, and **Re-validate**. The local `claude plugin validate plugins/bht-team --strict` (Claude Code 2.1.346) runs a subset of these checks and found nothing to report.

**Findings to expect.** These are not errors to fix before submitting; each is a reviewer's hold or a warning, and a hold is not a rejection:

- **Scripts the validator couldn't follow** (held for a reviewer). The three repo hooks source a helper file beside them (`_hook-lib.sh`), the lint hook also reads `_node-path.sh`, and the lint hook runs the lint command the repo's own profile names. Both are by design: the helper keeps the three hooks' shared rules in one place, and the lint command is the repo's own. What to tell the reviewer: the hooks make no network call, act only in a repo with `.claude/bht-profile.json`, and are described in the README and in the repository's `docs/hooks.md`.
- **Package launchers named in skill text.** The setup skill mentions `npx create-bht-app` and `npx create-bht-component-registry` as starters a person may choose to run themselves, and `npx plugins add`. No hook or server runs them. If validation counts skill text, pin each to an exact version in a follow-up rather than at submission.
- **The icon** is read only the first time the plugin is saved or submitted in the portal; replacing the file later does not change the listing's icon. It is the square PNG the manifest's `icon` names.

## Step 2: Listing details

The portal reads these from `plugins/bht-team/.claude-plugin/plugin.json` and `plugins/bht-team/README.md`; to change one, change the file and validate again.

| Shown | Comes from |
| --- | --- |
| Name | `displayName`: BEhive Agent Team (the plugin's `name` stays `bht-team`; a published plugin is never renamed) |
| Short description | `description` |
| Listing description | `plugins/bht-team/README.md` |
| Icon | `icon` |
| Documentation, support, privacy policy | `documentationUrl` (the repository's README), `supportUrl` (the company's contact page), `privacyPolicyUrl` (`PRIVACY.md` on `main`) |
| Surfaces | Chat, Cowork and Claude Code: skills load in all three; agents and hooks in Cowork and Claude Code |

The listing claims GitHub as the only tracker and code host. It names no price.

## Step 3: Data handling

The form asks four questions. The answers below follow `PRIVACY.md`; the owner confirms each before submitting.

**Does the plugin read or store personal data?**
Nothing leaves the user's computer except to the destinations in `PRIVACY.md`, and the publisher receives nothing; but the plugin does keep local notes. It reads what the user points it at, in the user's own session: the repository's files and the repository's GitHub issues and pull requests, which can hold personal data such as account names. It writes into the user's own repository and GitHub (issues, comments, pull requests, setup files) and, on the user's computer, a welcome marker holding a timestamp, the agents' own notes in Claude Code's agent memory (`~/.claude/agent-memory/`, which eight agents may write on their own and can hold notes about the user and their projects), and, in a repo with its own copy of the team, a gitignored hook log (`.claude/bht/logs/hooks.log`). The review standards it carries hold the code it writes to a personal-data floor and to HIPAA where a repo declares health data. Proposed answer: reads, yes (incidentally, the user's own repository and GitHub content); stores, only locally on the user's computer (agent memory and the hook log), never anywhere else.

**Does it send data to services other than its declared connectors?**
The plugin declares no connector and runs no server. It reaches GitHub (`api.github.com`, and the repository's remote) with the user's own sign-in, and searches the public npm registry (`registry.npmjs.org`) for `@behivetech` packages when the repo chooses those components; both hosts are declared in the manifest's `network.hosts`. Beyond those, it sends the user's data only to services the user's repo names in its profile and the user has signed in to: their Figma connector, their staging site for QA (with one private evidence page on their own claude.ai account), their host for a deploy they permit. A component proposal, filed only on the user's yes, is a public issue on the plugin's own GitHub repository. The agents also read public documentation (`nextjs.org`, `turborepo.dev`, `lingui.dev`, a package's docs page) and install public packages and tools (the `@behivetech` packages, Playwright and its browser, npm itself), requests that carry a URL or a package name and no user data; these hosts are not in `network.hosts`, and `PRIVACY.md` lists each. Proposed answer: no user data to an undeclared destination; every destination is listed in `PRIVACY.md`.

**How long does it keep data?**
The publisher keeps nothing. Everything the plugin writes lives in the user's own repository and GitHub account, or in local files on the user's computer (agent memory, the hook log), and the user keeps or deletes it there. Proposed answer: no retention outside the user's own repository and computer.

**Is it intended for people under 18?**
No. It is a tool for software teams.

## Step 4: Compliance

- **Contact email:** check that it is an address the owner reads; Anthropic writes there about the submission.
- **The four acknowledgements:** the documentation does not list them. They concern the Anthropic Software Directory Terms and the Anthropic Software Directory Policy; read both before ticking. Points from the policy this plugin meets on purpose: it collects nothing, describes everything it runs and sends in its README and `PRIVACY.md`, ships readable source with no compiled or minified file, holds no credential, and asks the user for no secret's value.

## Step 5: Review and submit

- **How new versions reach the directory:** proposed **GitHub push webhook** (setting it up needs admin access to the repository), with the scheduled check behind it.
- **Auto-publish passing versions:** proposed off, so every version waits for the owner's **Publish**, as a merge waits for the owner here.

After submitting, the portal's **Versions** tab shows each scanned commit; the plugin's `version` must rise with every release, or the directory and every marketplace install keep the old copy.

## Three example prompts

Whether the directory asks for example prompts was not found in the documentation read on 2026-12-14; these are ready in case it does, and they suit the listing's description. Each runs in Claude Code or Cowork in a GitHub repository.

1. **Set up a repo:** `/bht-team:setup-project` — "Set this repo up for the team. Read what it already shows, ask me only what you can't tell, and show me the profile before you write it."
2. **Plan a feature:** `/bht-team:plan-feature Customers can save a cart and come back to it from any device` — the team interviews you, explores the repo, proposes a Feature and its Stories, and creates them as GitHub issues on your yes.
3. **Build one issue to a pull request:** `/bht-team:work-issue 12` — takes issue 12 through design or contract, build, tests and one private review round with a security pass, and stops at the next gate that is yours: an approval, or a reviewed pull request for you to merge.

No test account is needed: the plugin has no account of its own, and a reviewer can try it on any GitHub repository they can push to.
