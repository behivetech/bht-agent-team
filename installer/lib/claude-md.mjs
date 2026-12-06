// Keeps a repo's CLAUDE.md current with the template on `update`: sections the template has and the
// file lacks are added with their placeholders. Existing sections are never touched.

/** The [start, end) line range of a `## heading` section's body, or null when the section is absent. */
const sectionRange = (lines, heading) => {
  const start = lines.findIndex((line) => line.trim() === `## ${heading}`);
  const next = start === -1 ? -1 : lines.findIndex((line, index) => index > start && line.startsWith("## "));
  return start === -1 ? null : [start + 1, next === -1 ? lines.length : next];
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
