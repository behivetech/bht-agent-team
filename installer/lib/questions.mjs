// The setup questions `init` asks. Every question is explained in plain words before it is asked.
// "Later" is always allowed: the first Claude Code session asks again, with the guide for it.
import { createInterface } from "node:readline/promises";

const YES_NO = { y: "yes", yes: "yes", n: "no", no: "no", l: "later", later: "later", "": "later" };

export const QUESTIONS = [
  {
    key: "stack",
    onlyWhenNew: true,
    explain: [
      "This repo has no app in it yet, so the first choice is what to build it with.",
      "We suggest Next.js for the app and Turborepo to organise the repo, with pnpm. The agents carry skills for both, so they build, review and keep CI cheap with them from the first issue.",
      "Astro or another React framework works too; the agents then lean on its official docs.",
    ],
    prompt: "Start with Next.js and Turborepo? (y)es / (n)o, something else / (l)ater",
    parse: (reply) => YES_NO[reply],
  },
  {
    key: "figma",
    explain: [
      "Figma is a design tool in the browser for drawing an app's screens before they're built.",
      "With it on, the design agent draws each feature's screens and you approve them before any code is written, so layout and wording problems cost minutes, not a rebuild.",
      "The trade-off is one design step per feature, and your time to approve it. A free Figma account is enough to start.",
    ],
    prompt: "Should this repo design in Figma? (y)es / (n)o / (l)ater",
    parse: (reply) => YES_NO[reply],
  },
  {
    key: "qa",
    explain: [
      "The QA agent checks a release before it reaches your users: it opens your staging site in a real browser, signs in with a test account, and checks each shipped feature and a short smoke checklist.",
      "It posts a report on the release pull request and never merges; you read it and decide.",
      "It needs a staging site, a test account just for QA and a short notes file about your app, set up once.",
    ],
    prompt: "Do you want the QA agent? (y)es / (n)o / (l)ater",
    parse: (reply) => YES_NO[reply],
  },
  {
    key: "hosting",
    explain: [
      "Your app has to live somewhere before anyone can open it. We recommend Vercel: it's made by the team behind Next.js, runs Astro as well, and its free plan covers a personal, non-commercial project.",
      "We set it up so nothing builds or deploys on a push. A host's default is to rebuild on every push to every branch, and with agents pushing all day that spends your build minutes and GitHub Actions credits fast. You deploy when you choose.",
    ],
    prompt: "Where will the app be hosted? (v)ercel / (o)ther / (n)one yet / (l)ater",
    parse: (reply) => ({ v: "vercel", vercel: "vercel", o: "other", other: "other", n: "none", none: "none", l: "later", later: "later", "": "later" })[reply],
    followUp: { when: "other", prompt: "Which host?", make: (name) => (name ? `other:${name}` : "later") },
  },
  {
    key: "registry",
    explain: [
      "A component registry is a separate repo that turns your own components into installable npm packages, each with a docs page. Packages are hard to make by hand, and the template does it for you.",
      "The agents build from the published @behivetech components first. When none fits, they propose one and build a temporary version so nobody waits. With a registry that version is a real package any of your apps can install; without one it lives inside the app that needed it.",
      '"No" is a fine answer, and you can change it later.',
    ],
    prompt: "Do you want your own component registry? (y)es / (n)o / (l)ater",
    parse: (reply) => YES_NO[reply],
  },
];

/** A terminal prompt. Returns the trimmed, lower-cased reply. */
export const terminalAsk = async (prompt) => {
  const readline = createInterface({ input: process.stdin, output: process.stdout });
  const reply = await readline.question(`${prompt}: `);
  readline.close();
  return reply.trim();
};

/**
 * Ask each question that applies. `ask(prompt)` returns the reply text; an unreadable reply asks once
 * more and then counts as "later". With `skip` (the --yes flag, or no terminal) every answer is "later".
 */
export const askAll = async ({ ask, log, isNew, skip }) => {
  const answers = {};
  for (const question of QUESTIONS.filter((each) => isNew || !each.onlyWhenNew)) {
    let answer = "later";
    if (!skip) {
      log("");
      question.explain.forEach((line) => log(line));
      answer = question.parse((await ask(question.prompt)).toLowerCase()) ?? question.parse((await ask(`Please answer with one of the letters. ${question.prompt}`)).toLowerCase()) ?? "later";
      if (question.followUp && answer === question.followUp.when) {
        answer = question.followUp.make(await ask(question.followUp.prompt));
      }
    }
    answers[question.key] = answer;
  }
  return answers;
};
