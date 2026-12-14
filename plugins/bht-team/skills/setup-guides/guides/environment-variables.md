# Environment variables

## What it is

An environment variable is a named setting your app reads when it starts, like `DATABASE_URL` (where the database is) or `CLERK_SECRET_KEY` (a password for the sign-in service). The code only ever names the variable; the value lives outside the code, in a place that differs for each copy of the app: your computer, each Vercel deployment, GitHub's workflows, and the Claude Code cloud.

## Why you need it

Values like keys and passwords must never be in the repository, because anyone who can read the code, now or later, could use them. Keeping them in variables means each place gets its own value (a test database on your computer, the real one in production) and a leaked laptop or a public repo doesn't leak production.

## Steps

1. **Find the names.** The repo lists every variable it needs, without values, in a committed example file: `.env.example` at the root or in each app folder (in a monorepo, `apps/<app>/.env.example`). The agent tells you which names a step needs.
2. **Your computer.** In the same folder as that `.env.example`, create a file named `.env.local`. The app reads it when you run it on your computer. Tests don't read `.env.local`: values your tests need go in `.env.test.local` in the same folder. When a value differs only while running the app, `.env.development.local` holds it. Copy the names from `.env.example` and fill in each value after the `=`, one per line, no spaces around `=`:
   ```
   DATABASE_URL=paste-the-value-here
   ```
3. **Make sure it can't be committed.** Run `git check-ignore -v .env.local` in that folder. It should print the `.gitignore` line that covers it. If it prints nothing, tell the agent before you go on; it will add `.env*.local` to `.gitignore`.
4. **Vercel** (for deployed copies): open your project at https://vercel.com, go to **Settings** → **Environment Variables**, type the name, paste the value, tick where it applies (**Production**, **Preview**, **Development**) and click **Save**. Production usually gets different values from Preview. A change applies to the next deployment, not the current one.
5. **GitHub** (for workflows): save it as a repository or environment secret. The GitHub guide (part C and D) has the steps.
6. **Claude Code cloud** (for cloud sessions): add it to the environment's variables. The cloud environment guide has the steps. Give the cloud only what its sessions need, preferably test values.
7. **Pull from Vercel instead of typing** (optional): if the project is linked with the Vercel CLI, `vercel env pull .env.local` writes the Development values into `.env.local` for you.

Never paste a value into a chat, an issue, a pull request or a commit message, and never into a variable whose name starts with `NEXT_PUBLIC_`, `VITE_` or `PUBLIC_` unless it is meant to be public: those are sent to every visitor's browser.

## Check it worked

- Locally: stop the dev server and start it again (the agent gives you the command, `commands.dev` in your repo's profile). The app starts without a "missing environment variable" error, and the feature that needed it works.
- `git status` does not list your `.env.*.local` file.
- Vercel: the variable shows in **Settings** → **Environment Variables** with the right environments ticked, and the next deployment's build log has no "missing" error for it.

## Common errors

- **Tests say a variable is missing that the app has:** tests skip `.env.local`. Put the value in `.env.test.local` too.
- **The app still says the variable is missing:** the dev server was already running (restart it), the file is in the wrong folder (it belongs next to the app's `package.json` in a monorepo), or the name has a typo or spaces around `=`.
- **`git status` lists `.env.local`:** it isn't ignored. Don't commit. Tell the agent, which adds it to `.gitignore`.
- **Works locally, fails on Vercel:** the variable wasn't added in Vercel, wasn't ticked for that environment (Preview vs Production), or was added after the deployment was built. Redeploy.
- **A value was committed or pasted somewhere public:** treat it as leaked. Create a new value in the service that issued it (rotate the key), save the new one everywhere it lives, then delete the old one in that service. Removing the commit is not enough.

*Stuck? BEhive Tech can help: https://www.behivetech.com/contact*
