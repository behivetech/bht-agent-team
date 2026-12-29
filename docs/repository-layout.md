# Repository layout

Where each part of the repository lives.

```
.claude-plugin/marketplace.json     this repo as a marketplace of the two plugins below
plugins/bht-team/                   the core plugin
  .claude-plugin/plugin.json        its manifest and the directory listing's fields; its version is the release, the same as package.json and the top of CHANGELOG.md
  .claude-plugin/icon.png           the listing's icon
  README.md                         what the directory shows as the listing's description
  agents/                           one file per agent
  skills/                           orchestrator skills + standards skills; setup-guides/guides/ holds one owner guide per topic
  hooks/hooks.json, scripts/        the hooks and the POSIX shell scripts they run, and issue-labels.sh (the label script of the seams' gh form, not a hook)
  templates/                        labels, feature issue template, CLAUDE.md template, repo profile schema and guide, compliance doc template
plugins/bht-team-extras/            the optional extras plugin (it depends on bht-team)
  .claude-plugin/plugin.json        its manifest, at the same version
  mcp/, .mcp.json                   the bht-cli MCP server and its registration
  scripts/                          codex-review, repo-profile, project-sync, setup-project, the npm publishing helpers and their workspace lister, pq-handshake (a report of each host's TLS key exchange), security-scan (a report of a base branch's critical and high findings from four free tools), the update notice
  skills/extras-scripts/            where those scripts are, for the core plugin's agents and skills
  installer/                        the `npx @behivetech/agent-team` installer and its tests
  cloud/                            the cloud environment's setup script and notes
package.json                        the installer's npm package; it ships both plugins' files
scripts/                            release-check.sh, the tests run as the release runner will (`npm run test:release`); pm-mark-delivered.mjs, lib/ and their tests, the merge workflow's script (`docs/pm-delivered.md`); not part of the npm package
tests/                              the Python tests of both plugins and of this layout (`npm run test:all`)
.github/workflows/                  release-installer.yml tests on a tag or by hand, and publishes the installer to npmjs on a tag with trusted publishing; zizmor.yml checks the workflow files on a pull request that changes them; pm-delivered.yml moves the delivered tracker item after a merge into `main`, once the owner turns it on (`docs/pm-delivered.md`)
CLAUDE.md, .claude/                 this repo's own instructions for the agents: its profile, and its pm tracker adapter in bht-adapters/; not part of the npm package
LICENSE, CHANGELOG.md               MIT; what changed in each release
SECURITY.md                         how to report a vulnerability in the plugin privately
PRIVACY.md                          what the plugins read, where they send it, and every network call they make
docs/                               the long guides the README links to (including `security-checks.md`, which tool owns each security check), the directory submission answers, and contract records
```
