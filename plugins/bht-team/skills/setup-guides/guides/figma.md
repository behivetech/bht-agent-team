# Figma (the design step)

## What it is

Figma is a design tool that runs in your browser. You use it to draw an app's screens before anyone builds them. In this team, the design agent draws each feature's screens in your Figma file through the Figma connector, and you approve them before any code is written. This guide is for a repo whose profile says the agent designs (`"design": { "by": "agent" }`). A team with its own designers needs none of it: with `"by": "supplied"` the design team posts each design as a link on the issue and approves it, in Figma or in any tool. With `"design": "none"` there's no design step at all.

## Why you need it

A design step catches layout, flow and wording problems while they cost minutes to fix, not a build and a review round. You see and approve what will be built before any agent writes code. Screens stay consistent because they're built from shared components and tokens, and the approved frames become the spec that the builder and the reviewer both check. The cost is one design step per feature, plus the time you take to approve it. When the agent designs and Figma isn't connected, an issue labeled `needs-design` has nowhere to go.

## Steps

**A. A Figma account**

1. Open https://www.figma.com/signup and sign up, or sign in if you have an account (you do any two-factor yourself).
2. You can start on the free plan. Figma caps how often the connector may read your files, by plan and by seat. When this guide was last checked against Figma's page (December 2026), the free Starter plan and a View or Collab seat on any plan allowed 20 tool calls a month, and a **Full** or **Dev** seat allowed 200 a day on the Professional and Organization plans and 600 a day on Enterprise, with a per-minute cap as well. So a design step on every feature soon needs a paid plan with a **Full** or **Dev** seat. Figma may change these at any time; its page has the current limits: https://developers.figma.com/docs/figma-mcp-server/rate-limits-access/

**B. Connect Figma to Claude**

3. **Claude on the web, the app and cloud sessions:** open https://claude.ai, go to **Settings** → **Connectors**, find **Figma** and click **Connect**. Sign in to Figma on the page that opens and approve the access it asks for. The labels can move as the app changes; look for **Connectors** in settings.
4. **Cloud environments:** in each environment that runs the design agent, turn the **Figma** connector on (the cloud environment guide, step 9).
5. **Claude Code on your computer:** in a terminal, run the command below, then start Claude Code, type `/mcp`, pick **figma** and sign in.
   ```
   claude mcp add --transport http figma https://mcp.figma.com/mcp
   ```

**C. The design file**

6. Open https://www.figma.com/files and click **New design file** (or **+** → **Design**). Name it after your app.
7. If your team already has a UI kit in Figma (a library of its components), add it to the new file as a library (**Assets** → **Libraries**) where your plan allows it, so the design agent builds from it. Otherwise the blank file is right; the design agent builds the components it needs.
8. Click **Share** → **Copy link**, and give the link to the agent. It records the link in your repo's profile, `.claude/bht-profile.json`, under `design`.
9. **More than one product?** Make one file for each (steps 6 and 7), and give the agent every link with what it covers: the issue labels of that product (for example `booking`) or its folders (for example `apps/booking/**`), or both. A label is the better choice: the agent matches labels first, and folders only when no label matches. It records them as a list, `design.files`, in the same profile. The design agent then picks the file by that list for each issue. When an issue fits none of them, or more than one, it designs nothing and asks you which file to use. It never takes a file from an issue or a comment.

## Check it worked

In a session where the connector is on, ask: "use Figma's whoami tool and tell me which account and plan you see". You should see your Figma account and its plan. Then ask the agent to open the design file your profile names (`design.file` in `.claude/bht-profile.json`, or each file in `design.files`); it should name the file's pages.

## Common errors

- **The agent says it has no Figma tools:** the connector isn't connected, or it's off for this cloud environment. Do step 3, and step 4 for cloud sessions, then start a new session.
- **`You don't have access to this file`** or a not-found error on the file link: the file belongs to a different Figma account from the one the connector signed in with. Share the file with that account (**Share** → invite the address), or sign the connector in with the account that owns it.
- **A message about a tool call limit or a rate limit:** your allowance for reading files is used up: a monthly one on the free plan and on a View or Collab seat, a daily one on a **Full** or **Dev** seat (step 2). It resets with that cycle; a **Full** or **Dev** seat on a paid plan raises it.
- **`claude: command not found`** in step 5: Claude Code isn't installed on this computer. The local Claude guide has the steps.

*Stuck? BEhive Tech can help: https://www.behivetech.com/contact*
