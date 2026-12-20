// JSON written the way Prettier writes it, so a file the installer adds to still passes the repo's
// own `prettier --check` and its diff shows only what was added: objects open one key to a line, except
// an object the file already had on one line (Prettier keeps those as written); an array of plain values
// stays on one line when it fits the print width. JSON.stringify would spread every short array.

const PRETTIER_FILES = [".prettierrc", ".prettierrc.json"];

/** The repo's print width: `printWidth` in .prettierrc or .prettierrc.json, else Prettier's default of 80. */
export const printWidth = (system, root) => {
  for (const name of PRETTIER_FILES) {
    const path = `${root}/${name}`;
    try {
      const width = system.exists(path) ? JSON.parse(system.read(path)).printWidth : undefined;
      if (Number.isInteger(width) && width > 0) {
        return width;
      }
    } catch {
      // A config that is not plain JSON (YAML, say) keeps the default.
    }
  }
  return 80;
};

const plain = (value) => value === null || typeof value !== "object";
const flat = (value) => (Array.isArray(value) ? `[${value.map((each) => JSON.stringify(each)).join(", ")}]` : JSON.stringify(value));
/** An object whose values are plain, or lists of plain values: the kind that can sit on one line. */
const shallow = (node) => !plain(node) && !Array.isArray(node) && Object.values(node).every((value) => plain(value) || (Array.isArray(value) && value.every(plain)));
const oneLine = (node) => (Object.keys(node).length === 0 ? "{}" : `{ ${Object.entries(node).map(([key, value]) => `${JSON.stringify(key)}: ${flat(value)}`).join(", ")} }`);
const key = (node) => JSON.stringify(node);

/**
 * The objects a JSON text already holds on one line (`{ "type": "command" }`), as a set of their
 * canonical forms. Only objects with no object inside them count.
 */
export const inlineObjects = (text) => {
  const found = new Set();
  const open = [];
  let quoted = false;
  for (let at = 0; at < text.length; at += 1) {
    const char = text[at];
    if (quoted) {
      quoted = char === '"' ? false : quoted;
      at += char === "\\" ? 1 : 0;
    } else if (char === '"') {
      quoted = true;
    } else if (char === "{") {
      open.forEach((each) => (each.nested = true));
      open.push({ at, nested: false });
    } else if (char === "}" && open.length > 0) {
      const start = open.pop();
      const body = text.slice(start.at, at + 1);
      if (!start.nested && !body.includes("\n")) {
        try {
          found.add(key(JSON.parse(body)));
        } catch {
          // Not JSON (a comment in the file, say): it is just not counted.
        }
      }
    }
  }
  return found;
};

/**
 * `value` as JSON text. `indent` is a string (two spaces, a tab); `inline` is what `inlineObjects` found in
 * the file being added to. `column` is how far in the line already is where a value starts, and `tail` how
 * many characters follow it on the line (a comma).
 */
export const prettierJson = (value, { indent = "  ", width = 80, inline = new Set() } = {}) => {
  const small = (node) => shallow(node) && inline.has(key(node));
  const render = (node, depth, column, tail) => {
    if (plain(node)) {
      return JSON.stringify(node);
    }
    const pad = indent.repeat(depth + 1);
    const close = indent.repeat(depth);
    if (Array.isArray(node)) {
      if (node.length === 0) {
        return "[]";
      }
      const lined = `[${node.map((each) => (plain(each) ? JSON.stringify(each) : oneLine(each))).join(", ")}]`;
      const listable = node.every(plain) || node.every(small);
      // Prettier breaks a list of several objects that each have more than one key.
      const forced = node.length > 1 && node.every((each) => !plain(each) && Object.keys(each).length > 1);
      if (listable && !forced && column + lined.length + tail <= width) {
        return lined;
      }
      const items = node.map((each, at) => `${pad}${render(each, depth + 1, pad.length, at < node.length - 1 ? 1 : 0)}`);
      return `[\n${items.join(",\n")}\n${close}]`;
    }
    const keys = Object.keys(node);
    if (keys.length === 0) {
      return "{}";
    }
    if (small(node) && column + oneLine(node).length + tail <= width) {
      return oneLine(node);
    }
    const lines = keys.map((name, at) => {
      const head = `${pad}${JSON.stringify(name)}: `;
      return `${head}${render(node[name], depth + 1, head.length, at < keys.length - 1 ? 1 : 0)}`;
    });
    return `{\n${lines.join(",\n")}\n${close}}`;
  };
  return `${render(value, 0, 0, 0)}\n`;
};
