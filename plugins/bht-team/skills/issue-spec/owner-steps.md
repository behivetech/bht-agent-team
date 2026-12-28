# Steps only the owner can do

Read this when the work needs something only the owner can do (an account, a token, a secret, an environment variable, a setting) and you are about to write it into an issue, a handoff or a report.

## Owner steps

When the work needs something only the owner can do (create an account, a token, a secret, an environment variable, a setting), never write a one-line instruction like "set `CLERK_SECRET_KEY`". Name the step under Open questions with the guide that walks them through it, from the `bht-team:setup-guides` skill: for example "Add `CLERK_SECRET_KEY` to `.env.local` and to Vercel (setup-guides: `clerk.md`)". Names only, never values, and never ask for a value in a comment or in chat. The main session opens that guide and walks the owner through it.
