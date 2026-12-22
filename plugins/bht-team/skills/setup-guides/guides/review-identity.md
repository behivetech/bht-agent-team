# A separate identity for the closing review

## What it is

The closing review of a pull request is posted by the session that runs `/work-issue`, from your own GitHub sign-in. This guide sets up the option to post it from a different account instead: a GitHub App that you create for the purpose (or a machine user). You name its login in the profile as `reviewLogin`, and the flow then counts a verdict only when its author is exactly that login.

## Why you need it

A review from your own account looks the same whoever wrote it, you or something running as you. A separate account makes a verdict recognizable. It is only as strong as where the key of that account lives:

- A key in an environment variable or a file on your computer can be read by a builder agent, which runs there as you. It can post as the App too, so you gain nothing.
- A key kept in a store that asks you each time it is used (a keychain that prompts, a hardware key, a signing service you approve) cannot be used by a builder without you seeing the prompt. That is the case where this helps.
- A cloud session cannot offer such a store. Skip this guide there: the verdict counts by the id the session holds, and the audit after each builder catches the rest.

If you are not sure, skip it. Nothing in the flow needs it.

## Steps

1. In GitHub, under your account or organization **Settings**, **Developer settings**, **GitHub Apps**, choose **New GitHub App**. Name it for its job (for example `<your-org>-reviewer`). Turn webhooks off.
2. Give it only these repository permissions: **Pull requests: Read and write**, **Contents: Read-only**, **Issues: Read-only**, **Metadata: Read-only**. Nothing else.
3. Install the App on the repositories that should use it, and only those.
4. Generate its private key. Store it where the paragraph above says it helps (a store that asks you each use). Never put the key in the profile, an issue or a chat, and never in a file in the repository.
5. Make the closing review come from the App. With `gh`, the App signs in with an installation token that its key mints and that lasts one hour, so mint one for each review and give it to that one command through its environment (`GH_TOKEN`), from the store that asks you. **Do not leave the token in a file** (`hosts.yml` in a `gh` config folder, a shell profile, a `.env`): a builder reads any file you can read, and a token it can read posts as the App. The plugin does not mint tokens or switch sign-ins for you.
6. Write the App's login in `.claude/bht-profile.json`, on the base branch: `"reviewLogin": "<app-name>[bot]"`. The login is compared as a whole string, `[bot]` included, without regard to case (as GitHub compares logins); the server's `pr_context` reads it from the profile on the base branch and counts a marker from that login only. An App's bot account is never `trusted` (the write-access rule looks up a collaborator permission, which a bot does not have), so with `reviewLogin` set the flow counts a verdict from exactly that login and from nobody else, you included: that is deliberate, and it means a review posted from your own account stops counting as the verdict once the key is set.
7. Ask the flow to post one closing review and check, on GitHub, that its author is the App. A review from your own account is then not counted as the verdict.

## Check it worked

One closing review posted by the flow shows the App as its author on GitHub, and a review from your own account is not counted as the verdict. To go back, delete the `reviewLogin` key.

## Common errors

- The flow says a verdict is not the one it posted: the review's author is not exactly `reviewLogin`. Check the spelling, including `[bot]`.
- The App cannot post: check that it is installed on this repository and has **Pull requests: Read and write**.

*Stuck? BEhive Tech can help: https://www.behivetech.com/contact*
