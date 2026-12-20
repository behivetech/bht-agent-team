// What a new JSON file should look like in this repo: read from the repo's Prettier configuration where that
// is plain JSON, with Prettier's defaults (two spaces, 80 columns, LF) where it is not. A file that is already
// there is never re-laid-out (see json-edit.mjs): this only decides how a file init creates is written, and
// the print width a new entry in an existing file is wrapped at.
import { join } from "node:path";

const DEFAULTS = { unit: "  ", eol: "\n", width: 80, tabWidth: 2 };

/** Config files Prettier looks for after package.json and .prettierrc/.prettierrc.json, in its search order. */
const OTHER_CONFIGS = [
  "package.yaml",
  ".prettierrc.json5",
  ".prettierrc.yaml",
  ".prettierrc.yml",
  ".prettierrc.js",
  ".prettierrc.ts",
  ".prettierrc.mjs",
  ".prettierrc.mts",
  ".prettierrc.cjs",
  ".prettierrc.cts",
  "prettier.config.js",
  "prettier.config.ts",
  "prettier.config.mjs",
  "prettier.config.mts",
  "prettier.config.cjs",
  "prettier.config.cts",
  ".prettierrc.toml",
];

const readJson = (system, path) => {
  try {
    return system.exists(path) ? { found: true, value: JSON.parse(system.read(path)) } : { found: false };
  } catch {
    return { found: true, value: undefined };
  }
};

const ENDINGS = { lf: "\n", crlf: "\r\n", cr: "\r" };

/**
 * { unit, eol, width, tabWidth, notes }: how to write a JSON file init creates, from the first Prettier
 * configuration found (package.json's "prettier" key, then .prettierrc, .prettierrc.json, then the rest).
 * `notes` says, in plain words, when that configuration is in a form this does not read, so the person runs
 * their formatter on the new file.
 */
export const prettierFormat = (system, root) => {
  const notes = [];
  const manifest = readJson(system, join(root, "package.json"));
  let options = null;
  let source = null;
  if (manifest.found && manifest.value && typeof manifest.value === "object" && "prettier" in manifest.value) {
    source = "the \"prettier\" entry in package.json";
    const entry = manifest.value.prettier;
    if (entry && typeof entry === "object") {
      options = entry;
    } else {
      notes.push(`package.json's "prettier" entry names a shared configuration${typeof entry === "string" ? ` (${entry})` : ""}, which init does not read.`);
    }
  } else {
    for (const name of [".prettierrc", ".prettierrc.json"]) {
      const read = readJson(system, join(root, name));
      if (read.found) {
        source = name;
        if (read.value && typeof read.value === "object") {
          options = read.value;
        } else {
          notes.push(`${name} is not plain JSON (YAML, say), which init does not read.`);
        }
        break;
      }
    }
    const other = source ? null : OTHER_CONFIGS.find((name) => system.exists(join(root, name)));
    if (other) {
      source = other;
      notes.push(`${other} is a form init does not read (YAML, TOML or a script).`);
    }
  }
  if (options && Array.isArray(options.overrides) && options.overrides.length > 0) {
    notes.push(`${source} has "overrides", which init does not apply.`);
  }
  if (system.exists(join(root, ".editorconfig"))) {
    notes.push("Prettier also reads .editorconfig, which init does not.");
  }
  const tabWidth = Number.isInteger(options?.tabWidth) && options.tabWidth > 0 ? options.tabWidth : DEFAULTS.tabWidth;
  return {
    unit: options?.useTabs === true ? "\t" : " ".repeat(tabWidth),
    eol: ENDINGS[options?.endOfLine] ?? DEFAULTS.eol,
    width: Number.isInteger(options?.printWidth) && options.printWidth > 0 ? options.printWidth : DEFAULTS.width,
    tabWidth,
    notes: notes.length > 0 ? [`${notes.join(" ")} A new JSON file is written with Prettier's defaults where the setting is not read (2 spaces, 80 columns, LF): if your formatter would lay it out differently, run it on that file before you commit.`] : [],
  };
};
