# git, Node and your package manager

## What it is

Three programs on your computer that the agents use to work in your repo. **git** keeps your code's history and makes the branches the agents work on. **Node** runs JavaScript outside a browser: a JavaScript or TypeScript app needs it to install its packages, run its tests and build. A **package manager** (npm, pnpm, yarn or bun) installs those packages. npm comes with Node, and setup tells you which one your repo uses.

## Why you need it

The plugin runs without them, but the work doesn't. Without git, no agent can make a branch or a commit. Without Node and the package manager, no agent can install the repo's dependencies or run its tests, lint and build. Then nothing is checked before a pull request reaches you, and a new app's starter command can't run. Setup tells you which of the three are missing.

## Steps

**A. git**

1. In a terminal, run:
   ```
   git --version
   ```
   If it prints a version, go on to B.
2. On a Mac, run the command below and click **Install** in the window that opens. It installs git with Apple's command line tools.
   ```
   xcode-select --install
   ```
3. On Linux, or Windows inside WSL with Ubuntu, run:
   ```
   sudo apt update && sudo apt install -y git
   ```
   Other Linux systems: follow https://git-scm.com/downloads/linux.
4. Tell git who you are, once per computer. It writes this on every commit, and refuses to commit without it. Use your own name and the email of your GitHub account:
   ```
   git config --global user.name "<your name>"
   git config --global user.email "<the email of your GitHub account>"
   ```

**B. Node**

5. Run:
   ```
   node --version
   ```
   If it prints `v26` or higher, go on to C. The team sets every repo up for **Node 26**, the current LTS (long-term support) version, and the house style needs it: its block builder is built and tested on Node 26, so on an older Node the first block fails.
6. Open https://nodejs.org/en/download and choose **Node 26** (the LTS).
   - On a Mac: click **macOS Installer (.pkg)** and open the file it downloads. Click through the installer.
   - On Linux or WSL: choose **Linux** and **nvm**, then run the commands the page shows, one at a time, in your terminal. Then run `nvm install 26`.
   - Already use nvm? Run `nvm install 26 && nvm alias default 26`.
7. Close the terminal and open a new one, so it finds Node.

**C. The package manager**

8. npm came with Node, so a repo on npm needs nothing more. A repo on pnpm needs it installed once, because the agents run the repo's commands through it. Run:
   ```
   npm install -g pnpm
   ```
   For yarn, run `npm install -g yarn`. For bun, follow https://bun.sh.

## Check it worked

In a new terminal, run these two. Each prints a version number:

```
git --version
node --version
```

Then run your repo's package manager with `--version` the same way: `npm`, `pnpm`, `yarn` or `bun`.

Then tell the agent you've installed them. Setup checks again and carries on.

## Common errors

- **command not found: node** (or `git`, or the package manager: `npm`, `pnpm`, `yarn` or `bun`) right after installing: the terminal was open before the install. Close it, open a new one, and try again.
- **EACCES: permission denied** from `npm install -g`: npm can't write to the system folder. Install pnpm on its own instead, because its own installer needs no system folder, then open a new terminal:
  ```
  curl -fsSL https://get.pnpm.io/install.sh | sh -
  ```
- **node prints v25 or lower:** that Node is older than what the team sets repos up for, which is Node 26, the one the house style's block builder needs. Install Node 26 as in step 6. With nvm, run `nvm install 26 && nvm alias default 26`; with a Mac installer, download the Node 26 one and run it over the old one. Then open a new terminal and run `node --version` again.
- **Please tell me who you are** when something commits: git doesn't know your name yet. Do step 4.
- **xcode-select: error: command line tools are already installed:** git is already there. Run `git --version` to see it.

*Stuck? BEhive Tech can help: https://www.behivetech.com/contact*
