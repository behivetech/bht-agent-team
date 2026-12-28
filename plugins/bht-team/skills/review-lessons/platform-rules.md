# Checks for platforms and runtimes

Read this when the diff touches a workflow, a deploy or a hosting setting, a script that runs on a given Node version or on BSD and GNU tools, or a development check in a browser bundle. Walk every check below against it, like the headings in the main file.

## The platform's own rules

Behaviour that depends on an external service is checked against that service's documented rules, not assumed.
- Vercel refuses to deploy a private repo's commit whose author is not on the team; a commit made by `github-actions[bot]` cannot be deployed.
- Events caused by `GITHUB_TOKEN` start no other workflow; a review comment's `commit_id` moves with the head while `original_commit_id` does not.
- An environment variable or flag exists only from a given runtime version (`NODE_USE_ENV_PROXY`: Node 22.21+ and 24+, no 23.x); a version check is a range, not a minimum. BSD and GNU tools differ (`mktemp` suffixes, `sort -V`, `sed -i`). [bht-cli.sh, setup-project.sh]
- A development check written as `typeof process !== "undefined" && process.env.NODE_ENV …` is always false in a browser bundle that only replaces `process.env.NODE_ENV`. Bundle it with a define for the browser and run it without a `process` before trusting it.
