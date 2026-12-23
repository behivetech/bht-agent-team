# pm: BEhive Tech's project-management app, as the team's tracker

## What it is

pm is the project-management app of BEhive Tech: projects, work items (Epics, Features, Stories and Tasks), labels and comments, for the members of an organization. It comes on either of the two brands, with the same product and the same features: https://pm.owlvana.com (Owlvana) and https://pm.eventronaut.com (Eventronaut). Use the one your organization signed up on. The agents read and write your issues there through pm's web API, with a **personal access token** you make once: a long secret that lets a script act as you, with only the actions you tick.

pm access is per organization: it has to be switched on for your organization before anyone in it can open pm. As of now it is open to invited organizations only; there is no open sign-up. If you have not been invited, use another tracker for now (GitHub Issues, with the warning in the GitHub guide, or another tool through an adapter) and ask BEhive Tech for access.

## Why you need it

Without a token, no agent can read or write an issue in pm, so planning and every step after it stop. Pull requests stay on GitHub, so the GitHub guide still applies to them. Keeping issues in pm means a stranger cannot open an issue on your public repository and have it read as work to do.

## Steps

**A. Make a project**

1. Sign in on the hub of your brand (the address in your invitation), then open **pm**, or go straight to https://pm.owlvana.com or https://pm.eventronaut.com.
2. Create a project for this repo. Choose a short **project key** of two to ten capital letters or digits, starting with a letter, such as `GAL`. Every issue is named by it and a number (`GAL-12`). Setup asks you for the key and the address.

**B. Make a token**

3. Open the **Access** page (`/access` on your pm address) and click **New token**.
4. Name it for what it is for, such as `agent team, this laptop`. Under **What it can do**, tick **Read items**, **Change items, comments and links** and **Labels**. Leave the rest unticked. Under **Projects**, choose **Chosen projects** and pick the project from step 2.
5. Pick how many days it lasts, then click **Create token**.
6. Click **Copy**. The value is shown only once: when you close the box nobody can see it again, not even an admin. If you lose it, revoke it and make a new one.

**C. Keep the token on your computer**

7. Paste it into a file only you can read, and nowhere else (not a chat, an issue or a file in the repo). On a Mac, with the token copied:
   ```
   mkdir -p ~/.config/bht && (umask 077 && pbpaste > ~/.config/bht/pm-token)
   ```
   On another system, make that file in a text editor with the token as its only line.
8. Nothing else is needed on your computer: do not put the token in your shell's start-up file or export it, because every program you start would then carry it. The team's main session reads the file only inside the one command that makes a request: it assigns `PM_TOKEN="$(cat ~/.config/bht/pm-token)"` on its own line first, then sends the token to `curl` as a header on standard input (`printf '%s\n' "Authorization: Bearer $PM_TOKEN" | curl -H @- ...`), so it never appears in a program's arguments, where `ps` shows it. A helper agent never reads the variable or the file; the plugin's guard refuses it.

**D. Keep the token in a cloud environment**

9. A Claude Code cloud session has no home folder of yours. In the cloud environment's settings add `PM_TOKEN` as a **secret**, and add your pm address to the network allowlist (the cloud environment guide shows where).

**E. The status labels**

10. The team keeps an issue's status as labels: `needs-design`, `design-review`, `design-approved`, `needs-contract`, `contract-review`, `contract-approved`, `ready`, `in-progress`, `in-review`, `blocked` and `bug`. At the end of setup, once the adapter file is written and you have said yes, the main session reads your project and creates the ones it lacks, with one call (the label setup in the adapter's `Setup`). Until you say yes it creates nothing. You can see them in an item's **Manage labels**.

## Check it worked

Run this in a terminal. It prints only a status code, never the token, and the token stays out of the program's arguments:

```
PM_TOKEN="$(cat ~/.config/bht/pm-token)"
printf '%s\n' "Authorization: Bearer $PM_TOKEN" | curl -sS -o /dev/null -w "%{http_code}\n" -H @- https://pm.owlvana.com/api/v1/projects
```

Use your own address in place of `pm.owlvana.com`. You should see `200`. Then open your project in pm: after setup, the labels of step 10 are listed under **Manage labels**.

## Common errors

- **`401`:** the token is missing, wrong or revoked. Check that the file holds the token (`[ -s ~/.config/bht/pm-token ] && echo found`), and make a new token if it was revoked or expired.
- **`403`:** the token lacks an action, or the project is not among its chosen projects. Make a new token with the three actions of step 4.
- **`404` on the project, or pm will not open at all:** pm is not switched on for your organization, or you are on the other brand's address. Ask your organization's admin, or BEhive Tech.
- **`429`:** too many calls in a minute. Wait for the time the answer says and try again.
- **A cloud session says it cannot reach pm:** the address is missing from the environment's network allowlist, or `PM_TOKEN` is not set as a secret there.

*Stuck? BEhive Tech can help: https://www.behivetech.com/contact*
