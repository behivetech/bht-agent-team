#!/usr/bin/env node
import { main } from "../lib/cli.mjs";

main(process.argv.slice(2)).then(
  (code) => {
    process.exitCode = code;
  },
  (error) => {
    console.error(`agent-team stopped: ${error?.message ?? error}`);
    console.error("Stuck? BEhive Tech can help: https://www.behivetech.com/contact");
    process.exitCode = 1;
  },
);
