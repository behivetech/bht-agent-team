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
7. If your team already has a UI kit in Figma (a library of its components), add it to the new file as a library (**Assets** → **Libraries**) where your plan allows it, so the design agent builds from it. Otherwise the blank file is right: the design agent's setup run fills it (its variables, its styles and the components your app already uses), and part D is how to bring the `@behivetech` library in so it has less to build.
8. Click **Share** → **Copy link**, and give the link to the agent. It records the link in your repo's profile, `.claude/bht-profile.json`, under `design`.
9. **More than one product?** Make one file for each (steps 6 and 7), and give the agent every link with what it covers: the issue labels of that product (for example `booking`) or its folders (for example `apps/booking/**`), or both. A label is the better choice: the agent matches labels first, and folders only when no label matches. It records them as a list, `design.files`, in the same profile. The design agent then picks the file by that list for each issue. When an issue fits none of them, or more than one, it designs nothing and asks you which file to use. It never takes a file from an issue or a comment.

**D. The `@behivetech` Figma library (optional)**

The design agent builds a kit of your app's components inside each design file before it draws a screen. A library does that work once. Setup asks once whether to use the `@behivetech` Figma library, and records the answer in `design.library`. A no is a full answer: the agent then builds the kit in the file, as it did before. Which steps you do depends on the form you chose. Figma's labels move now and then; where a label below is not where you look, Figma's help (https://help.figma.com) has the current page: search for "publish a library" and "use a library".

*Linked, for the BEhive team's own Figma team:*

10. Open the design file, then **Assets** → **Libraries** (the book icon), find the published `@behivetech` library, and switch it on for this file. With no key list the agent can only reach a library that is on in the file; with one it imports by key from any file of your team, and switching the library on is still what lets people use it from the Assets panel. Give the agent the library's link; it records `design.library` as `linked`, with that link. When the library's key list is committed to your repo, give it the path as well (`design.library.keys`): without it the agent finds components by name.

*Duplicated, for everyone else:* as far as is known, Figma lets no other team enable a Community file as a library, so you take a copy and, on a paid plan, publish the copy as your own library. Check Figma's current help: if the Community kit can be added to your file as a library directly, do that and choose `linked` instead.

11. **Duplicate the Community kit.** Open the Community listing of the `@behivetech` kit and click **Open in Figma**, or **Duplicate**, then pick the team or the drafts where the copy goes. The listing does not exist yet, so there is no link here: it will be written here, in this step, once the listing is published. Until then, ask BEhive Tech for the kit (the contact link below).
12. **Publish the copy as a library** (paid plan; a team library needs edit access to the copy). Open the copy, **Assets** → **Libraries** → **Publish** (or the library icon in the assets panel), tick everything, and click **Publish**. As far as is known, the free plan cannot publish a library (check Figma's current help): keep the design in the copy itself and tell the agent so, with the link of the copy as the file. On the free plan the agent works in the copy and does not link it.
13. **Enable the library in a file.** Open the file the design agent works in, **Assets** → **Libraries**, and switch the library on. This is also how any later file gets the kit.
14. Give the agent the link of your copy. It records `design.library` as `duplicated`, with that link. A copy has new keys of its own, so the agent finds components and variables by name: do not rename them.

A library is yours to keep up to date: when a later release of the kit comes out, duplicate it again or follow what its listing says, then publish the update from the copy. Publishing a library, and enabling one in a file, are your steps: Figma gives the agent no way to do either, so when the agent needs one it stops and tells you which button to click.

**E. A theme file (optional)**

15. If your seed colours come from the BEhive theme builder, download its theme export (a JSON file) from the builder, or produce the same shape with your own tool (`templates/design-theme.schema.json` in the plugin describes it), and commit it to your repo, for example as `design/theme.json`. Give the agent the path. It records it as `design.theme`, on the base branch, and writes the file's colours into the design file as variables. The agent never downloads it. Without one, the agent builds the variables from your code's own tokens.

## Check it worked

In a session where the connector is on, ask: "use Figma's whoami tool and tell me which account and plan you see". You should see your Figma account and its plan. Then ask the agent to open the design file your profile names (`design.file` in `.claude/bht-profile.json`, or each file in `design.files`); it should name the file's pages.

## Common errors

- **The agent says it has no Figma tools:** the connector isn't connected, or it's off for this cloud environment. Do step 3, and step 4 for cloud sessions, then start a new session.
- **`You don't have access to this file`** or a not-found error on the file link: the file belongs to a different Figma account from the one the connector signed in with. Share the file with that account (**Share** → invite the address), or sign the connector in with the account that owns it.
- **A message about a tool call limit or a rate limit:** your allowance for reading files is used up: a monthly one on the free plan and on a View or Collab seat, a daily one on a **Full** or **Dev** seat (step 2). It resets with that cycle; a **Full** or **Dev** seat on a paid plan raises it.
- **The agent says the library is not enabled in the file:** do step 10 or 13 for that file. The agent cannot switch a library on itself. It builds the kit in the file meanwhile and says so in its handoff; with `"owned": true` in `design.library` it builds nothing meanwhile, and waits for that step.
- **`claude: command not found`** in step 5: Claude Code isn't installed on this computer. The local Claude guide has the steps.

*Stuck? BEhive Tech can help: https://www.behivetech.com/contact*
