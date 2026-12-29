# When the profile has no QA step

Read this when the profile's `qa` is `none` and step 0 of `SKILL.md` says to explain once what QA would do and how to turn it on.

- What the QA agent would do: before a release it opens the staging site in a real browser and signs in with a test account, checks each shipped issue's acceptance criteria and a smoke checklist with a screenshot per check and returns a QA report and a verdict, which the main session posts on the release pull request with `qa-passed` or `qa-failed`. It never merges.
- How to turn it on: run `/bht-team:setup-project` again and say yes to QA. It walks through setup-guides `qa-agent.md` (the branches, the staging address, a dedicated QA account, the QA notes, the labels, the cloud variables and allowed hosts) and records the names in the profile under `qa`.
