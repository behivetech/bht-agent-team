# Claude in Chrome

## What it is

Claude in Chrome is a Google Chrome extension from Anthropic that lets Claude see and click in a Chrome tab, with your permission. A local Claude Code session can connect to it, so an agent can do a step that only exists on a website.

## Why you need it

Some setup has no command or API, only a settings page: for example adding a trusted publisher to each package on npmjs.com, or a setting in a hosting dashboard. Done by hand across many packages, that's dozens of repetitive clicks. With Claude in Chrome connected, the agent offers to do those clicks while you watch. It is optional: every such step can also be done by hand from its guide.

The agent never signs in for you. When a site asks for a password, a passkey or a two-factor code, you do that part yourself, then tell the agent to carry on.

## Steps

1. Use Google Chrome (or another browser the extension supports). Open the Chrome Web Store at https://chromewebstore.google.com, search for **Claude**, and choose the extension published by **Anthropic**. Click **Add to Chrome**, then **Add extension**.
2. Click the puzzle-piece icon in Chrome's toolbar and pin **Claude** so its icon stays visible.
3. Click the Claude icon and sign in with the same Claude account you use for Claude Code. The extension needs a paid Claude plan; it tells you if yours doesn't include it.
4. Connect it to Claude Code. In the CLI, type `/chrome` in a session (or start one with `claude --chrome`) and choose to connect. In the desktop app, turn on the Chrome connection when the session offers it.
5. When the agent first opens a site, the extension asks whether Claude may act on it. Allow only the site the step is about.

## Check it worked

In a local Claude Code session, ask: "open https://www.npmjs.com in Chrome and tell me the page title." A Chrome tab should open on npmjs.com and Claude should answer with the title. Running `/chrome` again should show the extension as connected.

## Common errors

- **Claude Code says the extension isn't connected or can't be found:** Chrome must be open, the extension enabled, and signed in with the same Claude account as Claude Code. Restart Chrome, then run `/chrome` again.
- **The extension says your plan doesn't include it:** Claude in Chrome needs a paid plan. Do the step by hand from its guide instead; nothing else in the team depends on the extension.
- **The agent stops at a sign-in or code page:** that's on purpose. Sign in or enter the code yourself in that tab, then tell the agent to continue.
- **A site blocks the extension, or the agent keeps failing the same click:** do that step by hand. Website layouts change, and the guide for the step lists the buttons to click.

*Stuck? BEhive Tech can help: https://www.behivetech.com/contact*
