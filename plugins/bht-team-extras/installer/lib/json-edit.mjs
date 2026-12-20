// Edits a JSON file as text: it inserts, replaces or removes only the entries it is asked to, in place,
// and every other byte stays as it was (the file's indentation, line endings, byte order mark, the way it
// writes numbers and escapes, key order and duplicate keys). It never parses a file and writes it back.
// When it cannot place an entry with confidence (a file that is not valid JSON, an entry of the wrong
// type, a container written on one line) it throws CannotPlace, and the caller leaves the file untouched.

export class CannotPlace extends Error {}

const isSpace = (char) => char === " " || char === "\t" || char === "\r" || char === "\n";

/**
 * The JSON text as a tree of { type, start, end, ... } nodes with offsets into `text`. An object holds
 * `members` ({ key, start, end, value }: start is the key's, end the value's), an array `items`. Throws
 * CannotPlace when the text is not strict JSON.
 */
export const parse = (text) => {
  const bom = text.charCodeAt(0) === 0xfeff ? 1 : 0;
  try {
    JSON.parse(text.slice(bom));
  } catch (error) {
    throw new CannotPlace(`it is not valid JSON (${error.message})`);
  }
  let at = bom;
  const skip = () => {
    while (at < text.length && isSpace(text[at])) {
      at += 1;
    }
  };
  const string = () => {
    at += 1;
    while (text[at] !== '"') {
      at += text[at] === "\\" ? 2 : 1;
    }
    at += 1;
  };
  const node = () => {
    skip();
    const start = at;
    if (text[at] === "{" || text[at] === "[") {
      const object = text[at] === "{";
      const children = [];
      at += 1;
      skip();
      if (text[at] === (object ? "}" : "]")) {
        at += 1;
      } else {
        for (;;) {
          skip();
          if (object) {
            const keyStart = at;
            string();
            const key = JSON.parse(text.slice(keyStart, at));
            skip();
            at += 1;
            const value = node();
            children.push({ key, start: keyStart, end: value.end, value });
          } else {
            children.push(node());
          }
          skip();
          at += 1;
          if (text[at - 1] !== ",") {
            break;
          }
        }
      }
      return object ? { type: "object", start, end: at, members: children } : { type: "array", start, end: at, items: children };
    }
    if (text[at] === '"') {
      string();
    } else {
      while (at < text.length && !",]} \t\r\n".includes(text[at])) {
        at += 1;
      }
    }
    return { type: "scalar", start, end: at };
  };
  try {
    return node();
  } catch (error) {
    if (error instanceof RangeError) {
      throw new CannotPlace("it is nested too deeply to read safely");
    }
    throw error;
  }
};

/** A node's children: an object's members or an array's items. */
export const children = (container) => (container.type === "object" ? container.members : container.items);

/** The value a node holds. */
export const valueOf = (text, container) => JSON.parse(text.slice(container.start, container.end));

const lineStart = (text, at) => {
  const from = text.lastIndexOf("\n", at - 1) + 1;
  return from === 0 && text.charCodeAt(0) === 0xfeff ? 1 : from;
};
/** The whitespace a line starts with, for the line holding `at`. */
const indentAt = (text, at) => /^[ \t]*/.exec(text.slice(lineStart(text, at)))[0];
/** Does the node begin its line (only whitespace before it)? */
const startsLine = (text, at) => text.slice(lineStart(text, at), at).trim() === "";

/** The line ending, indentation unit and first-found layout of a text, or null for what it does not show. */
export const layoutOf = (text) => {
  const eol = text.includes("\r\n") ? "\r\n" : text.includes("\n") ? "\n" : null;
  const root = parse(text);
  const first = root.type === "scalar" ? undefined : children(root)[0];
  let unit = null;
  if (first && startsLine(text, first.start)) {
    unit = indentAt(text, first.start);
  }
  return { eol, unit: unit === "" ? null : unit };
};

const plain = (value) => value === null || typeof value !== "object";
const widthOf = (text, tabWidth) => [...text].reduce((sum, char) => sum + (char === "\t" ? tabWidth : 1), 0);

/**
 * `value` as JSON text the way Prettier lays it out, so a file passes `prettier --check` after the edit: an
 * object always has one key to a line, an array of plain values stays on one line while it fits the print
 * width, and any other array has one item to a line. `base` is the indent of the line the value starts on,
 * `column` how far in that line it starts, and `tail` the characters that follow it on the line.
 */
export const render = (value, { unit = "  ", eol = "\n", width = 80, tabWidth = 2, base = "", column = 0, tail = 0 } = {}) => {
  const draw = (node, here, at, after) => {
    if (plain(node)) {
      return JSON.stringify(node);
    }
    const pad = here + unit;
    if (Array.isArray(node)) {
      if (node.length === 0) {
        return "[]";
      }
      const lined = `[${node.map((each) => JSON.stringify(each)).join(", ")}]`;
      if (node.every(plain) && at + lined.length + after <= width) {
        return lined;
      }
      return `[${eol}${node.map((each, i) => `${pad}${draw(each, pad, widthOf(pad, tabWidth), i < node.length - 1 ? 1 : 0)}`).join(`,${eol}`)}${eol}${here}]`;
    }
    const keys = Object.keys(node);
    if (keys.length === 0) {
      return "{}";
    }
    return `{${eol}${keys
      .map((name, i) => {
        const head = `${pad}${JSON.stringify(name)}: `;
        return `${head}${draw(node[name], pad, widthOf(head, tabWidth), i < keys.length - 1 ? 1 : 0)}`;
      })
      .join(`,${eol}`)}${eol}${here}}`;
  };
  return draw(value, base, column, tail);
};

/**
 * One JSON file being edited. `doc.text` is the text so far; every method re-reads it, so a node from an
 * earlier call must not be reused after an edit. `format` holds the fallbacks for what the file does not show:
 * { unit, eol, width, tabWidth }.
 */
export const openDoc = (original, format) => {
  const doc = { text: original };
  const layout = layoutOf(original);
  const style = { ...format, unit: layout.unit ?? format.unit, eol: layout.eol ?? format.eol };
  doc.root = () => parse(doc.text);

  /** The one member called `key` of an object node, or undefined. Two of them is a file this cannot place into. */
  doc.member = (container, key) => {
    if (container.type !== "object") {
      throw new CannotPlace(`${key} cannot go in something that is not an object`);
    }
    const found = container.members.filter((member) => member.key === key);
    if (found.length > 1) {
      throw new CannotPlace(`"${key}" appears more than once in the same object`);
    }
    return found[0];
  };

  const splice = (from, to, replacement) => {
    doc.text = `${doc.text.slice(0, from)}${replacement}${doc.text.slice(to)}`;
  };

  /** Where a new child goes in a container, and the text to put there: { from, to, insert }. */
  const place = (container, head, value) => {
    const open = container.type === "object" ? "{" : "[";
    const close = container.type === "object" ? "}" : "]";
    const kids = children(container);
    const here = indentAt(doc.text, container.start);
    const pad = kids.length === 0 ? here + style.unit : indentAt(doc.text, kids[kids.length - 1].start);
    const fragment = (indent) => `${head}${render(value, { ...style, base: indent, column: widthOf(indent + head, style.tabWidth) })}`;
    if (kids.length === 0) {
      return { from: container.start, to: container.end, insert: `${open}${style.eol}${pad}${fragment(pad)}${style.eol}${here}${close}` };
    }
    const last = kids[kids.length - 1];
    const own = startsLine(doc.text, kids[0].start) && startsLine(doc.text, last.start) && doc.text.slice(last.end, container.end).includes("\n");
    if (!own) {
      throw new CannotPlace("the object or list it belongs in is written on one line");
    }
    return { from: last.end, to: last.end, insert: `,${style.eol}${pad}${fragment(pad)}` };
  };

  /** Add a member to an object node. */
  doc.insertMember = (container, key, value) => {
    const { from, to, insert } = place(container, `${JSON.stringify(key)}: `, value);
    splice(from, to, insert);
  };

  /** Add an item at the end of an array node. */
  doc.appendItem = (container, value) => {
    const { from, to, insert } = place(container, "", value);
    splice(from, to, insert);
  };

  /** Replace the value of a node (a member's value, an item) with `value`. */
  doc.replace = (node, value) => {
    const base = indentAt(doc.text, node.start);
    splice(node.start, node.end, render(value, { ...style, base, column: widthOf(doc.text.slice(lineStart(doc.text, node.start), node.start), style.tabWidth) }));
  };

  /** Remove the children at `indexes` of a container, with their commas, leaving every other child as it was. */
  doc.remove = (container, indexes) => {
    const kids = children(container);
    const gone = new Set(indexes);
    if (gone.size === kids.length) {
      splice(container.start, container.end, container.type === "object" ? "{}" : "[]");
      return;
    }
    // From the last run to the first, so the offsets of the runs before it stay true.
    const runs = [];
    kids.forEach((_kid, at) => {
      if (gone.has(at)) {
        const run = runs[runs.length - 1];
        if (run && run[1] === at - 1) {
          run[1] = at;
        } else {
          runs.push([at, at]);
        }
      }
    });
    for (const [a, b] of runs.reverse()) {
      if (b < kids.length - 1) {
        splice(kids[a].start, kids[b + 1].start, "");
      } else {
        splice(kids[a - 1].end, kids[b].end, "");
      }
    }
  };

  doc.style = style;
  return doc;
};
