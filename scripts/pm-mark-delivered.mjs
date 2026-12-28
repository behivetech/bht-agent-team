/**
 * Entry point of `.github/workflows/pm-delivered.yml`: after a merge into `main`, comments on the
 * pm item the pull request delivers and moves it to Ready to release. The input comes through the
 * environment only (PUSHED_SHA, REPOSITORY, GH_TOKEN, PM_TOKEN_ATEAM); the logic is in
 * `scripts/lib/pm-delivered.mjs`.
 */
import { setTimeout as wait } from "node:timers/promises";
import { markDelivered } from "./lib/pm-delivered.mjs";

process.exitCode = await markDelivered(process.env, {
  fetchFn: fetch,
  sleep: wait,
  print: (line) => console.log(line),
});
