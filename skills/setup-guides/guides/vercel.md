# Vercel (hosting, with deploys only when you choose)

## What it is

Vercel is a hosting service: it builds your app and puts it on the web at an address people can visit. It's made by the team behind Next.js, and it runs Next.js and Astro apps with no server setup. Each deploy gets its own preview address, and production is the one your visitors see.

## Why you need it

Your app needs somewhere to run, and Vercel is the host this team recommends and the agents know best. Out of the box, though, Vercel builds every branch on every push, and comments and posts a check on every pull request. Every one of those builds spends your build minutes, and the CI it starts spends your GitHub Actions credits. This guide turns all of that off. Nothing builds or deploys until you run a deploy yourself, so you only spend minutes on the deploys you meant.

## Steps

**A. A Vercel account**

1. Open https://vercel.com/signup and sign up with your GitHub account (you do the sign-in and any two-factor yourself).
2. Pick the plan. The free **Hobby** plan is for personal, non-commercial projects. An app for a business, or one that earns money, needs the paid **Pro** plan. Vercel's pricing page lists what each includes: https://vercel.com/pricing

**B. The Vercel command-line tool**

3. In a terminal, at the root of your repo, add the tool (the `vercel` package) to the repo as a dev dependency, so everyone gets the same version. Use the package manager your repo already uses; the agent gives you the one line for it, from `packageManager` in your repo's profile. In a repo with workspaces it goes in the root package.
4. Sign in. A browser page opens; approve it there. This command and every `vercel` command below is run through your package manager, which finds the copy step 3 added: the agent gives you each line as your package manager writes it.
   ```
   vercel login
   ```

**C. Link the repo to a Vercel project**

5. Still at the repo root, run the command below. Answer its questions: your account or team, then **Link to existing project** if you made one, or let it create one. In a monorepo it asks which app; pick the one to host, and Vercel records that app's folder as the project's **Root Directory**.
   ```
   vercel link
   ```
6. It creates a `.vercel` folder and adds it to `.gitignore`. Leave both as they are: that folder holds your project's IDs and is never committed.

**D. Turn off automatic builds and pull request comments**

7. In the app's folder (the Root Directory from step 5; in a single-app repo, the repo root), create a file named `vercel.json` with exactly this, and commit it:
   ```
   {
     "$schema": "https://openapi.vercel.sh/vercel.json",
     "git": {
       "deploymentEnabled": false
     }
   }
   ```
   `false` covers every branch. Vercel now makes no deployment, and so posts no check, when anyone pushes.
8. Open https://vercel.com/dashboard, click your project, then **Settings** → **Git**. Turn off the comments Vercel posts on pull requests and on commits. The labels can move as the dashboard changes; they're under the project's **Git** settings.

**E. Deploy when you choose**

9. Add two scripts to the root `package.json`, under `"scripts"`:
   ```
   "deploy:preview": "vercel deploy",
   "deploy:production": "vercel deploy --prod"
   ```
   The `deploy:preview` script gives you a preview address to try. The `deploy:production` script updates your live site. Run each the way your package manager runs a script.
10. Optional, to deploy from GitHub instead of your computer: the agent copies a **Deploy** workflow into `.github/workflows/deploy.yml`, fitted to the package manager your repo uses, and shows it to you first. It runs only when you start it (**Actions** → **Deploy** → **Run workflow**) and never on a push. It needs three repository secrets, which the GitHub guide shows how to add:
    - `VERCEL_TOKEN`: create one at https://vercel.com/account/tokens (**Create**, name it "GitHub deploy", copy the value once).
    - `VERCEL_ORG_ID` and `VERCEL_PROJECT_ID`: open `.vercel/project.json` from step 6; they're the `orgId` and `projectId` values.

**F. Environment variables on Vercel**

11. Add each variable your app needs, once per environment. The tool asks for the value; you type or paste it there, never in chat:
    ```
    vercel env add <NAME> production
    vercel env add <NAME> preview
    ```
12. To copy the development values into a local `.env.local` file (never committed), run:
    ```
    vercel env pull .env.local
    ```

**G. Record it**

13. Tell the agent the project name and your production address. It records Vercel and the deploy commands in your repo's profile, `.claude/bht-profile.json`, under `hosting`, and the project, the production address and automatic deploys off (on, when you asked for it) under `## Deploy` in your repo's `CLAUDE.md`.

## Check it worked

Push a small change to any branch. On your project's **Deployments** page no new deployment appears, and the pull request shows no Vercel check or comment. Then run the `deploy:preview` script: it prints a preview address that opens your app.

## Common errors

- **A deployment still appears after a push:** `vercel.json` isn't in the project's Root Directory, or it isn't on the branch you pushed. Move it next to the app's `package.json` (step 7) and commit it on your base branch.
- **`vercel: command not found`:** run it through your package manager, as step 4 says, or step 3 hasn't run in this repo yet.
- **The tool asks you to link a project when you deploy:** this copy of the repo has no `.vercel` folder (a fresh clone, or another computer). Run step 5 again there.
- **The Deploy workflow fails at `vercel pull` with a token or not-found error:** one of the three secrets is missing or has a typo in its name, or the token belongs to another account. Check the names in step 10 under **Settings** → **Secrets and variables** → **Actions**.
- **A deploy fails with "Git author must have access" (or similar) on a private repo:** Vercel refuses to deploy a commit whose author isn't on your Vercel team or account, such as a commit made by a bot (`github-actions[bot]`) or by a collaborator who isn't on the team. It isn't a token problem. Deploy a ref whose latest commit is by someone on the team (for example, after your own merge commit), or add that person to the Vercel team.
- **Another app in the monorepo still builds on a push:** each Vercel project reads its own `vercel.json`. In a monorepo with several apps on Vercel, every app's folder needs one.

*Stuck? BEhive Tech can help: https://www.behivetech.com/contact*
