# Clerk (sign-in and user accounts)

## What it is

Clerk is a service that handles sign-up, sign-in and user accounts for your app, so the app never stores passwords itself. Your app talks to Clerk with two keys: a **publishable key** (safe to show in the browser) and a **secret key** (never shown to anyone).

## Why you need it

Any page that needs a signed-in user, and any server code that checks who is calling, depends on Clerk. Without the keys the app fails to start, or every protected page sends you in a loop back to sign-in. Clerk gives each application two instances: **Development** (for your computer and previews) and **Production** (for your real domain). Each has its own keys.

## Steps

1. Open https://dashboard.clerk.com and sign up or sign in (you do any two-factor yourself).
2. Click **Create application**. Name it after your app, choose how people sign in (email, Google and so on; you can change this later), and click **Create application**.
3. You land in the **Development** instance. Open **Configure** → **API keys**.
4. Note the two names your repo's `.env.example` uses. For a Next.js app they are `NEXT_PUBLIC_CLERK_PUBLISHABLE_KEY` (starts `pk_test_`) and `CLERK_SECRET_KEY` (starts `sk_test_`).
5. Copy each value from the API keys page into your local `.env.local` next to its name. The environment variables guide shows where that file goes. Don't paste the secret key anywhere else.
6. Add the same two Development keys in Vercel for **Preview** and **Development**, and in the cloud environment if cloud sessions run the app.
7. **When you're ready to launch:** switch the dashboard to **Production** (the instance switcher at the top) and follow Clerk's steps to add your domain. It asks you to add DNS records at your domain registrar; that part is yours. Social sign-in in production needs your own Google (or other) app credentials; the dashboard links the steps.
8. Copy the Production keys (`pk_live_`, `sk_live_`) into Vercel for **Production** only. Production keys work only on your real domain.

## Check it worked

Restart the app (stop the dev server and start it again; the agent gives you the command, `commands.dev` in your repo's profile) and open the sign-in page. Sign up with a test address. The new user should appear in the Clerk dashboard under **Users** for the Development instance, and the app should show you as signed in.

## Common errors

- **`Missing publishableKey`:** the publishable key isn't set where the app runs, or its name is wrong (for Next.js it must start with `NEXT_PUBLIC_` to reach the browser). Restart the dev server after adding it.
- **`Publishable key not valid`, or an endless redirect back to sign-in:** the publishable key and the secret key come from different instances or applications. Copy both again from the same **API keys** page.
- **Sign-in works locally but fails on a Vercel preview:** the preview has Production keys. Previews use the Development keys; Production keys work only on the production domain.
- **Production domain shows a DNS or certificate error:** the DNS records from step 7 aren't in place yet or are still spreading. Clerk's **Domains** page shows each record's status; it can take a few hours.

*Stuck? BEhive Tech can help: https://www.behivetech.com/contact*
