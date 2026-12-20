# The release train (branches and their protection)

## What it is

A release train is a way of shipping in batches. Everyday work goes into a branch called `dev`. When you're ready to ship, a release branch (`release/<version>`, for example `release/1.4.0`) is cut from `dev` and goes into `staging`, where you can try it on a staging site. Then `staging` goes into `main`, which is your live site. This guide creates those branches on GitHub and protects them so nothing skips a step.

## Why you need it

Without it, every merge can start a full test run and a deploy, and those spend your GitHub Actions credits and your hosting build minutes fast. With the train, the full end-to-end tests run once per release, on the release pull request into `staging`, and your live site changes only when you merge `staging` into `main`. The QA agent, when it's on, checks that last step for you. The agents already open their pull requests into `dev` once setup records the flow; the protection rules here stop anyone, agent or person, from pushing straight to `staging` or `main`.

## Steps

**A. Create the branches**

1. Open your repo on GitHub, click the branch menu above the file list (it shows `main`), type `dev` and click **Create branch dev from main**.
2. Do the same for `staging`. Skip either step if the branch already exists; the agent may have created both during setup.

**B. Make `dev` the default branch**

3. Open `https://github.com/<owner>/<repo>/settings` (your repo's **Settings** tab). Under **Default branch**, click the switch icon beside `main`, choose `dev`, click **Update**, and confirm. New pull requests now aim at `dev` unless someone picks another branch.

**C. Allow both merge styles**

4. On the same **Settings** page, under **Pull Requests**, tick **Allow squash merging** and **Allow merge commits**. Work goes into `dev` squashed into one commit; releases go into `staging` and `main` as merge commits, so the branches keep the same history.

**D. Protect the branches**

On a free GitHub plan, these rules only work on public repositories. A private repo needs a paid plan (GitHub Pro for a personal account, or Team for an organization) to enforce them.

5. Open `https://github.com/<owner>/<repo>/settings/rules`, click **New ruleset** → **New branch ruleset**.
6. Name it `main`. Set **Enforcement status** to **Active**. Under **Target branches**, click **Add target** → **Include by pattern** and type `main`.
7. Tick **Restrict deletions**, **Block force pushes** and **Require a pull request before merging**. Under that last one, if you see **Allowed merge methods**, keep only **Merge**. Click **Create**.
8. Repeat steps 5 to 7 for `staging`, with the name and pattern `staging`.
9. Repeat them once more for `dev`, but under **Allowed merge methods** keep only **Squash**.
10. If you work alone, leave **Required approvals** at 0: you can't approve your own pull request, and a required approval would lock you out.

**E. Record it**

11. Tell the agent which flow you chose. It records the flow and the branch names in your repo's profile, `.claude/bht-profile.json`: `branches.flow` is `release-train` and `branches.base` is `dev`.

**F. Protect release tags (only when a tag starts a release)**

Skip this part unless a workflow in your repo publishes or deploys when a version tag (such as `v1.4.0`) is pushed. There, whoever can push such a tag can start a release, and the branch rules above do not cover tags. Like the branch rules, a tag ruleset is enforced on a private repo only with a paid plan (part D).

12. Open `https://github.com/<owner>/<repo>/settings/rules`, click **New ruleset** → **New tag ruleset**. Name it `release tags`, set **Enforcement status** to **Active**, and under **Target tags** add the pattern your release tags use, for example `v*`.
13. Tick **Restrict creations**, **Restrict updates** and **Restrict deletions**. Under **Bypass list**, add the role or the people who release (for a person working alone, **Repository admin**). Click **Create**. The agents work through your GitHub sign-in, so a rule that lets you through lets a session through too: this rule stops other people and accidents, not an agent acting as you.
14. If that workflow publishes to npm, the npm-publishing skill (part E) has the other half: a GitHub environment for the publish job, named on npm's trusted publisher. Ask the agent for it.

**Main only instead**

For a small repo, setup may offer the simpler flow: everything goes into `main`, with no `dev` or `staging`. Then skip parts A and B, and in part D protect only `main` (steps 5 to 7, with **Squash** as the allowed merge method).

## Check it worked

Open `https://github.com/<owner>/<repo>/settings/rules`: you should see three rulesets, `main`, `staging` and `dev`, each marked **Active**. Then open a pull request from any branch: GitHub should suggest `dev` as the base, and once it can merge, the merge button should offer only **Squash and merge**. With main only instead, you should see one ruleset, `main`, marked **Active**. If you did part F, the list also shows `release tags`, marked **Active**.

## Common errors

- **GitHub says the rules won't be enforced, or a ruleset isn't marked Active:** the repo is private on a free plan (part D), or **Enforcement status** was left at **Disabled** or **Evaluate**. Set it to **Active**, or upgrade the plan.
- **GitHub wants an approving review on your own pull request:** the ruleset requires approvals and you're the only person on the repo. Set **Required approvals** to 0 (step 10).
- **The merge button won't offer a merge commit into `dev`:** that's the rule doing its job. Use **Squash and merge**.
- **A pull request still targets `main` by default:** the default branch is still `main` (step 3), or the pull request was opened before you changed it. Change its base with **Edit** next to its title.

*Stuck? BEhive Tech can help: https://www.behivetech.com/contact*
