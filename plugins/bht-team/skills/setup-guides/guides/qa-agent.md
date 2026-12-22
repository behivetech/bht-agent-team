# The QA agent

## What it is

The QA agent checks a release before it reaches your real users. When a release pull request is ready, it opens your staging site (a private copy of the app with the new changes) in a real browser and signs in with a test account. It then checks each shipped issue's acceptance criteria and your smoke checklist, takes a screenshot of each check, returns a QA report and a verdict, which your session posts on the pull request together with the label `qa-passed` or `qa-failed`. It never merges: you read the report and decide.

## Why you need it

Automated tests check what someone thought to write a test for. The QA agent uses the site the way a person would, so it catches a broken page, a missing button or a sign-in loop before your users do. It needs four things from you, once: which branches a release goes between, the staging address, a test account it may use, and a short notes file that describes your app. Without them your profile's `qa` stays `none`, and `/qa-release` says in one line that QA is skipped.

## Steps

**A. The branches**

1. On the release train (the release-train guide), this is already done: a release is the pull request from `staging` into `main`, and the agent has recorded both. Otherwise, tell the agent which branch holds the changes that are about to ship and which branch is production. A release is a pull request from the first into the second. If you have no staging site and release straight to production, the QA agent can't help yet; your profile keeps `qa` as `none`, and a release reports QA as skipped.

**B. The staging address and its variable**

2. Open your staging site in a browser and copy its address up to the first single `/`, for example `https://staging.example.com`.
3. Pick a name for the variable that will hold it. The agent suggests `QA_BASE_URL`; keep it unless your repo already uses another name for this.

**C. A dedicated QA account**

4. Open your sign-in provider's dashboard for the copy of the app that staging uses. For Clerk: https://dashboard.clerk.com, pick the application, then the instance your staging site uses.
5. Create a new user just for QA. For Clerk: **Users** → **Create user**. Use an email address you control that no real person signs in with (many mail services accept `you+qa@yourdomain.com`), and a long new password used nowhere else.
6. Leave two-factor and email codes off for this account: the agent can't type a code. That's why this account exists only for staging and never for production. If your staging site signs in against the same instance as production, this account would be a real production account with two-factor off. Then give it the lowest role that still covers your QA checklist (never an admin role), or leave QA off until staging has an instance of its own.
7. Give it the role your app's admins have (or the role your QA notes will name), the way your app assigns roles, unless step 6 says to use a lower one.
8. Pick names for its two variables. The agent suggests `QA_USER_EMAIL` and `QA_USER_PASSWORD`.

**D. The QA notes**

9. The agent copies a starter notes file into your app, by default `apps/<app>/docs/qa.md` (or `docs/qa.md` in a single-app repo), from the agent team's `templates/qa.md.template`.
10. Fill it in with the agent's help: how to reach each part of the app, the staging address, what the agent must never touch, and the smoke checklist (the few steps that prove the app still works). Put no password or real customer details in it; it's committed to the repo.

**E. The QA labels**

11. Setup already created `qa-review`, `qa-passed` and `qa-failed` on GitHub. `qa-review` goes on the release pull request when it's ready for QA (your release workflow adds it, or you add it by hand); the agent replaces it with `qa-passed` or `qa-failed`.

**F. Where the values go**

12. **Claude Code cloud** (where `/qa-release` usually runs): in the environment's variables, add the three names with their values, as the cloud environment guide shows (step 7 there). Values go only there, never in the repo, a chat or an issue.
13. Still in that environment, under **Network access**, add the staging site's host (for example `staging.example.com`), your sign-in provider's front-end host for that instance (Clerk shows it on the **API keys** page as the **Frontend API URL**) and any image or file host your pages load from. Add nothing else.
14. Nothing to do for the screenshots: the agent publishes them as a private Artifact page that only your account can open.
15. **Your computer** (only if you'll run QA locally): export the three variables in the terminal you start Claude Code from (for example `export QA_BASE_URL=…`), since the agent reads them from its own environment and loads no `.env` file. Keep the values out of the repo and out of any file it commits.
16. Tell the agent you're done. It records the app, the notes path and the three variable names (never the values) in your repo's profile, `.claude/bht-profile.json`, under `qa`.

## Check it worked

In a cloud session with that environment, run `/qa-release <number>` on an open release pull request. A QA report comment appears on the pull request with a screenshot link per row, and the pull request gets `qa-passed` or `qa-failed`.

## Common errors

- **`QA skipped: the profile names no QA step`:** your repo's profile, `.claude/bht-profile.json`, says `"qa": "none"` or has no `qa` key (a profile written before version 2 counts as `none` too). That's a choice, not a fault: the release goes on without a QA report. To turn QA on, run `/bht-team:setup-project` again (`/bht-setup-project` in a repo with its own copy from `init`) and say yes to QA.
- **`QA stopped: <NAME> is not set in this environment`:** that variable isn't in the cloud environment, or its name differs from the one in your profile (`qa.baseUrlEnv`, `qa.emailEnv` or `qa.passwordEnv` in `.claude/bht-profile.json`). Add it (step 12) or fix the spelling, then start a new session.
- **`QA stopped: the staging site URL variable does not match the staging site in the QA notes`:** the address in the variable and the one in section 2 of your QA notes differ. Make them the same; the agent never tests a site the notes don't name.
- **Every row fails at sign-in, and the screenshot shows a code prompt:** the QA account has two-factor or email verification on. Turn it off for that account (step 6).
- **`no screenshot published` in every Evidence cell:** the session couldn't publish the screenshot page, and the line under the table says why. The pull request keeps `qa-review`; run `/qa-release` again once that's fixed.
- **Pages load without styles, or sign-in never finishes:** a host the page needs isn't in the network allowlist. Add the sign-in provider's front-end host and your image host (step 13).

*Stuck? BEhive Tech can help: https://www.behivetech.com/contact*
