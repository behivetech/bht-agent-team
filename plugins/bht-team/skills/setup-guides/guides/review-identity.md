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
5. Make the closing review come from the App. With `gh`, that is a separate sign-in for the App (its own `GH_CONFIG_DIR`, holding an installation token the key mints: an installation token lasts one hour, so it is minted for each review, which is what makes the key's store matter). The plugin does not mint tokens or switch sign-ins for you.
6. Write the App's login in `.claude/bht-profile.json`, on the base branch: `"reviewLogin": "<app-name>[bot]"`. The login is compared as a whole string, `[bot]` included.
7. Ask the flow to post one closing review and check, on GitHub, that its author is the App. A review from your own account is then not counted as the verdict.

## Check it worked

One closing review posted by the flow shows the App as its author on GitHub, and a review from your own account is not counted as the verdict. To go back, delete the `reviewLogin` key.

## Common errors

- The flow says a verdict is not the one it posted: the review's author is not exactly `reviewLogin`. Check the spelling, including `[bot]`.
- The App cannot post: check that it is installed on this repository and has **Pull requests: Read and write**.

*Stuck? BEhive Tech can help: https://www.behivetech.com/contact*
