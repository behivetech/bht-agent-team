/**
 * The text side of `scripts/pm-mark-delivered.mjs`: what a merged pull request's body is allowed to
 * do. It is untrusted, so it is only ever read as data here: the one line that counts is found by a
 * scanner, and no text of the pull request is written anywhere.
 */

const KEY_SOURCE = "[A-Z][A-Z0-9]{1,9}-[1-9][0-9]{0,8}";

/** A pm item key, the shape checked before a key goes in a URL. */
export const KEY_PATTERN = new RegExp(`^${KEY_SOURCE}$`, "u");

/** The only line that counts: `Delivers <KEY>`, at most three spaces in, nothing after the key. */
const DELIVERS_LINE = new RegExp(
  `^ {0,3}Delivers[ \\t]+(${KEY_SOURCE})[ \\t]*$`,
  "u",
);
const FENCE_OPEN = /^ {0,3}(`{3,}|~{3,})(.*)$/u;
const FENCE_CLOSE = /^ {0,3}(`{3,}|~{3,})[ \t]*$/u;
const LINE_BREAK = /\r\n|\n|\r/u;
/** A squash merge's first line ends in `(#12)`; a merge commit's first line starts `Merge pull request #12 from`. */
const SQUASH_SUFFIX = /\(#([1-9][0-9]{0,8})\)\s*$/u;
const MERGE_PREFIX = /^Merge pull request #([1-9][0-9]{0,8}) from /u;

/** Removes `<!-- -->` comments from one line; `open` says a comment from an earlier line is still open. */
const stripComments = (line, open) => {
  let text = "";
  let rest = line;
  let inside = open;
  while (rest.length > 0) {
    const marker = inside ? "-->" : "<!--";
    const at = rest.indexOf(marker);
    if (at < 0) {
      text += inside ? "" : rest;
      rest = "";
    } else {
      text += inside ? "" : rest.slice(0, at);
      rest = rest.slice(at + marker.length);
      inside = !inside;
    }
  }
  return { text, open: inside };
};

/** Whether a line closes the fence that `fence` ({ char, length }) opened. */
const closesFence = (line, fence) => {
  const match = FENCE_CLOSE.exec(line);
  return (
    match !== null &&
    match[1][0] === fence.char &&
    match[1].length >= fence.length
  );
};

/** The fence a line opens, or null; a backtick fence's info string may not hold a backtick. */
const opensFence = (line) => {
  const match = FENCE_OPEN.exec(line);
  const valid =
    match !== null && !(match[1][0] === "`" && match[2].includes("`"));
  return valid ? { char: match[1][0], length: match[1].length } : null;
};

/**
 * Every distinct key on a line that is exactly `Delivers <KEY>`, outside code fences and HTML
 * comments (several lines long too). A quoted line, a list item, a key in running text or an
 * indented code block does not count.
 * @param {string} body The pull request body, as data.
 * @returns {string[]} The keys, in order, each once.
 */
export const deliveredKeys = (body) => {
  const keys = [];
  let fence = null;
  let comment = false;
  for (const line of String(body ?? "").split(LINE_BREAK)) {
    if (fence) {
      fence = closesFence(line, fence) ? null : fence;
    } else {
      const opener = comment ? null : opensFence(line);
      if (opener) {
        fence = opener;
      } else {
        const stripped = stripComments(line, comment);
        comment = stripped.open;
        const key = DELIVERS_LINE.exec(stripped.text)?.[1];
        if (key && !keys.includes(key)) {
          keys.push(key);
        }
      }
    }
  }
  return keys;
};

/**
 * The one key a body delivers, or the fixed reason none is used.
 * @param {string} body The pull request body, as data.
 * @param {readonly string[]} projects The project keys that may be written.
 * @returns {{ key?: string, reason?: string }} A key, or a reason code.
 */
export const deliveredKey = (body, projects) => {
  const keys = deliveredKeys(body);
  let result = { key: keys[0] };
  if (keys.length === 0) {
    result = { reason: "no-delivers-line" };
  } else if (keys.length > 1) {
    result = { reason: "several-keys" };
  } else if (!projects.includes(keys[0].slice(0, keys[0].lastIndexOf("-")))) {
    result = { reason: "project-not-listed" };
  }
  return result;
};

/**
 * The pull request's number from a merge commit message's first line, or null: a merge commit
 * (`Merge pull request #12 from owner/branch`) or a squash commit (`Title (#12)`). It only names a
 * candidate; the pull request is confirmed against GitHub before anything is written.
 */
export const mergedNumber = (message) => {
  const first = String(message ?? "").split(LINE_BREAK)[0];
  const found = (MERGE_PREFIX.exec(first) ?? SQUASH_SUFFIX.exec(first))?.[1];
  return found === undefined ? null : Number(found);
};

/** The comment's first line: the repeat key, built from the base branch and the pull request's URL only. */
export const repeatLine = (branch, url) => `Merged into ${branch}: ${url}`;

/** The first line of a comment body, as pm stores it. */
export const firstLine = (text) => String(text ?? "").split(LINE_BREAK)[0];

/**
 * The comment written on the item. It holds only what this script built: the repeat line and the
 * pull request's number. Nothing a person wrote on the pull request (title, body) goes in, because
 * the comment is authored by the token's owner and the team reads it as trusted.
 * @param {string} branch The base branch the pull request merged into.
 * @param {{ url: string, number: number }} pull The URL (built from the listed repo and the number) and the number.
 * @returns {string} The comment body.
 */
export const commentBody = (branch, { url, number }) =>
  `${repeatLine(branch, url)}\n\nPull request #${number}`;
