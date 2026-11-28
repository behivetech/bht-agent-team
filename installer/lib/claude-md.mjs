// Records the answers `init` collected in the repo's CLAUDE.md. It only ever replaces a line that still
// holds the template's placeholder, so an answer the owner (or setup-project) already wrote is never changed.

const isListLine = (line) => line.startsWith("- ");

/** The [start, end) line range of a `## heading` section's body, or null when the section is absent. */
const sectionRange = (lines, heading) => {
  const start = lines.findIndex((line) => line.trim() === `## ${heading}`);
  const next = start === -1 ? -1 : lines.findIndex((line, index) => index > start && line.startsWith("## "));
  return start === -1 ? null : [start + 1, next === -1 ? lines.length : next];
};

/**
 * In one section, replace the run of list lines that starts at the line beginning with `placeholder`
 * (through the last list line of that run) with `replacement`. No placeholder, no change.
 */
const replaceRun = (text, heading, placeholder, replacement, { wholeRun = true } = {}) => {
  const lines = text.split("\n");
  const range = sectionRange(lines, heading);
  const from = range ? lines.findIndex((line, index) => index >= range[0] && index < range[1] && line.startsWith(placeholder)) : -1;
  let result = text;
  if (from !== -1) {
    let to = from + 1;
    while (wholeRun && to < range[1] && isListLine(lines[to])) {
      to += 1;
    }
    result = [...lines.slice(0, from), ...replacement, ...lines.slice(to)].join("\n");
  }
  return result;
};

const dropLine = (text, heading, prefix) => {
  const lines = text.split("\n");
  const range = sectionRange(lines, heading);
  const at = range ? lines.findIndex((line, index) => index >= range[0] && index < range[1] && line.startsWith(prefix)) : -1;
  return at === -1 ? text : [...lines.slice(0, at), ...lines.slice(at + 1)].join("\n");
};

// One entry per answer that can be written down without a guide. Anything else stays a placeholder,
// and setup-project asks about it in the first session.
const RECORDERS = {
  stack: (text, answer) =>
    answer === "yes"
      ? replaceRun(text, "Stack", "- <Framework, language", ["- Next.js, TypeScript, pnpm, Turborepo (chosen at install; not scaffolded yet)"], { wholeRun: false })
      : text,
  figma: (text, answer) => (answer === "no" ? replaceRun(text, "Design", "- Figma: <on or off>", ["- Figma: off"]) : text),
  registry: (text, answer) =>
    answer === "no" ? replaceRun(text, "Component registry", "- Component registry: <owner/repo", ["- Component registry: off"]) : text,
  qa: (text, answer) =>
    answer === "no"
      ? dropLine(replaceRun(text, "Release and QA", "- QA agent: <on or off>", ["- QA agent: off"]), "Agent team", "- QA notes:")
      : text,
  hosting: (text, answer) => {
    const other = /^other:(.+)$/.exec(answer ?? "");
    const lookup = { none: ["- Host: none yet"] };
    const line = other ? [`- Host: ${other[1].trim()}`] : lookup[answer];
    const written = line ? replaceRun(text, "Deploy", "- Host: <Vercel", line, { wholeRun: false }) : text;
    return other && written !== text ? dropLine(dropLine(written, "Deploy", "- Vercel project:"), "Deploy", "- Automatic deploys: <off") : written;
  },
};

/** Apply every answer. Returns { text, recorded: [keys that changed the file] }. */
export const recordAnswers = (text, answers) => {
  const recorded = [];
  let current = text;
  for (const [key, record] of Object.entries(RECORDERS)) {
    const next = record(current, answers[key]);
    if (next !== current) {
      recorded.push(key);
    }
    current = next;
  }
  return { text: current, recorded };
};

const headings = (lines) => lines.filter((line) => line.startsWith("## ")).map((line) => line.slice(3).trim());

/**
 * Add each `## section` the template has and `text` lacks, placeholders and all, in the template's order:
 * before the next template section the file already has, or at the end. Existing sections are never
 * touched. Returns { text, added: [headings] }.
 */
export const addMissingSections = (text, template) => {
  const templateLines = template.split("\n");
  const order = headings(templateLines);
  const added = [];
  let lines = text.split("\n");
  for (const heading of order) {
    if (!sectionRange(lines, heading)) {
      const [from, to] = sectionRange(templateLines, heading);
      const block = [`## ${heading}`, ...templateLines.slice(from, to)];
      const later = order.slice(order.indexOf(heading) + 1).find((name) => sectionRange(lines, name));
      const at = later ? lines.findIndex((line) => line.trim() === `## ${later}`) : lines.length;
      const padded = later ? block : ["", ...block];
      lines = [...lines.slice(0, at), ...padded, ...lines.slice(at)];
      added.push(heading);
    }
  }
  return { text: lines.join("\n"), added };
};
