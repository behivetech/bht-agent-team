# GitHub: sign-in, scopes, secrets, the project token and Projects

## What it is

The agents work through GitHub: they read and write issues, open pull requests and place issues in your GitHub Project. On your computer they do that through `gh`, GitHub's command-line tool, signed in as you. A **GitHub Project** is a board that lists issues; planning puts every issue it creates in one. Some automation also needs a **secret**: a password-like value GitHub stores for your repository and hands only to its own workflows. `BHT_PROJECT_TOKEN` is one of those.

**Before you keep your issues in GitHub Issues:** on a public repository anyone on the internet can open an issue or comment on one, and the team's commands read issues as work to do, so a stranger's text can end up steering an agent or starting work. That is why BEhive Tech moved its own work off GitHub Issues. Safer: pm or another private tracker (the pm guide), or keep GitHub but track the issues in a separate private repository. The check that only a trusted author's comments count stays as the last guard, not the only one.

## Why you need it

Without a signed-in `gh`, no agent can read an issue or open a pull request. Without a Project listed in your repo's `CLAUDE.md`, planning stops and asks; without the `project` scope, it can't put issues in that Project from your computer. `BHT_PROJECT_TOKEN` is for cloud sessions: the cloud blocks the kind of request Projects need, so a small GitHub workflow in your repo (`.github/workflows/bht-project-sync.yml`, added by setup) places the issues with this token. Create it only when an agent asks for it and that workflow is in your repo; without the workflow nothing reads the token.

## Steps

**A. Sign `gh` in (once per computer)**

1. Install `gh` if it's missing: follow https://cli.github.com (on a Mac with Homebrew: `brew install gh`).
2. In a terminal, run:
   ```
   gh auth login
   ```
3. Answer the questions: **GitHub.com**, **HTTPS**, **Yes** to authenticate Git, **Login with a web browser**.
4. Copy the one-time code it shows, press Enter, paste the code on the page that opens, and approve. Sign in and finish two-factor yourself if GitHub asks.

**B. Add the `project` scope (once per computer)**

5. Run:
   ```
   gh auth refresh -s project
   ```
   Approve in the browser the same way. This lets planning add issues to your Projects.

**C. Add a repository secret (any secret, any time)**

6. Open `https://github.com/<owner>/<repo>/settings/secrets/actions` (your repo's **Settings** → **Secrets and variables** → **Actions**).
7. Click **New repository secret**, type the name exactly as the agent gave it, paste the value, click **Add secret**.
   Or, in a terminal, `gh secret set <NAME> --repo <owner>/<repo>` and paste the value when it asks. It isn't shown as you paste.

**D. Add an environment (only when an agent asks for one)**

8. Open `https://github.com/<owner>/<repo>/settings/environments` and click **New environment**.
9. Type the name the agent gave (for example `preview` or `production`) and click **Configure environment**.
10. Under **Environment secrets**, click **Add environment secret** and add each name the agent listed.

**E. Create `BHT_PROJECT_TOKEN` (only when an agent asks, and `.github/workflows/bht-project-sync.yml` is in your repo)**

You can skip this part. If you'd rather not create the token or spend a GitHub Actions run on each batch, run planning from Claude Code on your own computer instead of a cloud session. There the agents put issues in your Project directly with your signed-in `gh` (part A, with the `project` scope), and no workflow or token is needed.

11. Decide who owns your Project: an organization, or your personal account. The Project's address tells you: `github.com/orgs/<name>/projects/...` is an organization, `github.com/users/<name>/projects/...` is personal.
12. **Organization:** open https://github.com/settings/personal-access-tokens/new. Give it a name ("agent team project sync"), an expiration date you'll remember, and set **Resource owner** to the organization. Under **Repository access** choose **Only select repositories** and pick this repo; give **Issues: Read-only**. Under **Organization permissions** give **Projects: Read and write**. Click **Generate token**.
13. **Personal account:** fine-grained tokens can't always reach a personal account's Projects. If the page in step 12 shows no **Projects** permission for your account, open https://github.com/settings/tokens/new instead (a classic token), tick **repo** and **project**, set an expiration, and click **Generate token**. Be aware that a classic token with **repo** can read and write every repository your account can reach, not just this one, and anyone who gets it gets that too. Keep the expiration short, save it only as the secret in step 15, and delete it at https://github.com/settings/tokens once a fine-grained token can reach your Projects.
14. Copy the token. GitHub shows it only once.
15. Save it as a repository secret named `BHT_PROJECT_TOKEN`, as in step 7. Don't paste it anywhere else.
16. Put a reminder in your calendar a few days before it expires; a new token goes in the same way.

**F. Create a GitHub Project (only when an agent asks, or you have none yet)**

17. Open your Projects page: `https://github.com/orgs/<org>/projects` for an organization, or `https://github.com/<you>?tab=projects` for your personal account.
18. Click **New project**, pick **Table** (or **Board**, if you prefer columns), give it a name, and click **Create project**.
19. Look at the address bar. It ends in `/projects/<number>`. Tell the agent the owner and that number, for example `acme/3`. It goes in your repo's `CLAUDE.md` under `## Projects`.
20. Optional: in the repo, open the **Projects** tab and click **Link a project** to show it there too.

## Check it worked

- Run `gh auth status`. You should see `Logged in to github.com account <you>` and, on the **Token scopes** line, `repo` and `project`.
- Run `gh secret list --repo <owner>/<repo>`. Each secret you added is listed with the time you saved it (never its value).
- Run `gh project list --owner <owner>`. Your new Project is listed with its number.

## Common errors

- **`To get started with GitHub CLI, please run: gh auth login`**: `gh` isn't signed in on this computer. Do part A.
- **`Your token has not been granted the required scopes ... requires one of the following scopes: ['project']`**: part B wasn't done, or was done for a different account. Run `gh auth refresh -s project` again.
- **`HTTP 404: Not Found`** on a repo you can see in the browser: `gh` is signed in as a different account. `gh auth status` shows which; `gh auth switch` changes it.
- **`Resource not accessible by personal access token`** from the project workflow: the token lacks **Projects: Read and write**, its resource owner isn't the Project's owner, or an organization admin hasn't approved it yet. Organizations can require approval for fine-grained tokens; the token's page then says **Pending**.
- **`Bad credentials`** from the project workflow: the token expired or was deleted. Make a new one (part E) and save it under the same name.
- **An error or an empty list from `gh project list`**: part B wasn't done, or the owner name is wrong. Use the name from the Project's address.
- **No Environments page:** environments on private repositories need a paid GitHub plan. Use a repository secret instead and tell the agent you did.

*Stuck? BEhive Tech can help: https://www.behivetech.com/contact*
