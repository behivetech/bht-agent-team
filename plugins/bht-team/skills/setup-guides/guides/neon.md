# Neon (the Postgres database)

## What it is

Neon is a hosted Postgres database. Your app reaches it with a **connection string**: one long line holding the database's address, its name, a user and that user's password. Neon can also make **branches**: instant copies of the database for development or a preview, so testing never touches real data.

## Why you need it

Anything the app stores (users' records, settings, content) lives in the database. Without a connection string the app can't start or can't save anything, and migrations (the scripts that create and change tables) can't run.

## Steps

1. Open https://console.neon.tech and sign up or sign in (two-factor is yours to do).
2. Click **New project**. Name it after your app, pick the Postgres version Neon suggests, and choose the region closest to where the app is hosted (for Vercel, the region of your functions; US East is the usual default). Click **Create project**.
3. On the project's dashboard click **Connect**. Choose the database and role it shows.
4. Your repo's `.env.example` names the variables. Usually:
   - `DATABASE_URL`: the **pooled** connection string (its host has `-pooler` in it). The app uses this one.
   - `DATABASE_URL_UNPOOLED` (or `DIRECT_URL`): the same string with **Connection pooling** switched off. Migrations use this one.
5. Copy each string into your local `.env.local` next to its name (the environment variables guide shows where). The strings contain a password: paste them nowhere else.
6. For your own development, make a branch so local work never touches production: in the console open **Branches** → **Create branch**, name it `dev`, and take its connection strings from **Connect** with that branch selected.
7. On Vercel, the simplest path is Neon's Vercel integration (Vercel → **Integrations** → **Neon**), which fills `DATABASE_URL` for each environment and can make a branch per preview. Otherwise add the strings by hand in Vercel: production's branch for **Production**, a non-production branch for **Preview**.
8. Run the repo's migration command (the agent tells you which; it is one of the scripts in your `package.json`, often named `db:migrate`) to create the tables.

## Check it worked

Run the migration command from step 8. It should finish without an error, and the tables should appear in the console under **Tables** for the branch you used. Then start the app and do one thing that saves data; it should still be there after a reload.

## Common errors

- **`password authentication failed for user`:** the password in the string is wrong or was reset. Copy the string again from **Connect**; resetting a role's password changes every string that uses it.
- **`connection is insecure (try using sslmode=require)`:** the string lost its `?sslmode=require` ending. Copy it again in full.
- **`too many connections` or random timeouts under load:** the app is using the direct string. Use the pooled one (with `-pooler`) for the app.
- **A migration fails on the pooled string:** migrations need the direct (unpooled) string. Check `DATABASE_URL_UNPOOLED` or `DIRECT_URL`.
- **The first request after a while is slow:** Neon pauses idle databases and wakes them on the next query, which takes a moment. That's normal on the free plan.

*Stuck? BEhive Tech can help: https://www.behivetech.com/contact*
