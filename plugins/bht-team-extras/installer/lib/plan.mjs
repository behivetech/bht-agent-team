// The manifest `agent-team init` shows before it writes anything: for every file, what it would do and
// why. Nothing the user owns is ever replaced: a file that is there and isn't the plugin's own is skipped
// with a diff, even with --update; shared files (.claude/settings.json, .claude/CLAUDE.md, .claude/.gitignore)
// only get lines added.
import { join } from "node:path";
import { CannotPlace, openDoc, render, valueOf } from "./json-edit.mjs";
import { prettierFormat } from "./json-format.mjs";
import { OLD_HOOK, OLD_IGNORE_LINE, planMigration } from "./migrate.mjs";
import { GITIGNORE_LINE, HOOK_RUNNER, IMPORT_LINE, MANIFEST, MCP_SERVER, PACKAGE_NAME, PRETTIER_IGNORE, hookGroups, isTeamPath, sha256, teamFiles } from "./team.mjs";

const SETTINGS = ".claude/settings.json";
const CLAUDE_MD = ".claude/CLAUDE.md";
const GITIGNORE = ".claude/.gitignore";
const MCP_JSON = ".mcp.json";
const PRETTIER_IGNORE_FILE = ".prettierignore";
const FORMAT = { unit: "  ", eol: "\n", width: 80, tabWidth: 2 };

/** The plugin's record in the repo, or null when there is none or it isn't this package's. */
export const readManifest = (system, root) => {
  let parsed = null;
  try {
    const path = join(root, MANIFEST);
    parsed = system.exists(path) ? JSON.parse(system.read(path)) : null;
  } catch {
    parsed = null;
  }
  if (parsed?.package !== PACKAGE_NAME || !parsed.files || typeof parsed.files !== "object") {
    return null;
  }
  // The record is a file in the repo anyone can edit: only paths inside the team's own folders count,
  // so an edited record can never make init update or remove anything else.
  return { ...parsed, files: Object.fromEntries(Object.entries(parsed.files).filter(([path, hash]) => isTeamPath(path) && typeof hash === "string")) };
};

/** A short line diff (old → new) for a skipped file: enough to see what differs, capped. */
export const diff = (before, after, path, limit = 40) => {
  const a = before.split("\n");
  const b = after.split("\n");
  // Longest common subsequence over lines; files here are small.
  const table = Array.from({ length: a.length + 1 }, () => new Array(b.length + 1).fill(0));
  for (let i = a.length - 1; i >= 0; i -= 1) {
    for (let j = b.length - 1; j >= 0; j -= 1) {
      table[i][j] = a[i] === b[j] ? table[i + 1][j + 1] + 1 : Math.max(table[i + 1][j], table[i][j + 1]);
    }
  }
  const lines = [];
  let i = 0;
  let j = 0;
  while (i < a.length || j < b.length) {
    if (i < a.length && j < b.length && a[i] === b[j]) {
      i += 1;
      j += 1;
    } else if (i < a.length && (j === b.length || table[i + 1][j] >= table[i][j + 1])) {
      lines.push(`- ${a[i]}`);
      i += 1;
    } else {
      lines.push(`+ ${b[j]}`);
      j += 1;
    }
  }
  const shown = lines.slice(0, limit);
  return [`--- ${path} (yours)`, `+++ ${path} (agent-team)`, ...shown, ...(lines.length > limit ? [`  ... ${lines.length - limit} more changed lines`] : [])].join("\n");
};

/** One line saying what a hook entry is, for the plan: "SessionStart <matcher> script.sh". */
const hookLabel = (event, matcher, command) => `${event} ${matcher ?? ""} ${command.split(" ").pop()}`.replace(/\s+/g, " ");

/** Why a file was left as it is, and what to add to it by hand. */
const couldNot = (path, error, what, snippet) => ({ skipped: `${path}: ${error.message}. Nothing in it was changed. To add ${what} yourself, merge this in:`, snippet });

/** Take out the first hook entry whose command `test` accepts (with its group and event when it was the last in them); its label, or null. */
const dropOne = (doc, test) => {
  const hooks = doc.member(doc.root(), "hooks");
  if (!hooks || hooks.value.type !== "object") {
    return null;
  }
  for (const [at, event] of hooks.value.members.entries()) {
    if (event.value.type !== "array") {
      continue;
    }
    for (const [groupAt, group] of event.value.items.entries()) {
      const list = group.type === "object" ? group.members.find((member) => member.key === "hooks")?.value : null;
      for (const [hookAt, hook] of (list?.type === "array" ? list.items : []).entries()) {
        const command = hook.type === "object" ? hook.members.find((member) => member.key === "command")?.value : null;
        const text = command?.type === "scalar" ? valueOf(doc.text, command) : null;
        if (typeof text === "string" && test(text)) {
          if (list.items.length > 1) {
            doc.remove(list, [hookAt]);
          } else if (event.value.items.length > 1) {
            doc.remove(event.value, [groupAt]);
          } else {
            doc.remove(hooks.value, [at]);
          }
          return `${event.key} ${text.split(" ").pop()}`;
        }
      }
    }
  }
  return null;
};

/**
 * settings.json with the team's hook entries added, edited in place: only the team's own lines change, and the
 * rest of the file stays byte for byte. `dropIf` names more commands to take out (an older copy's). Returns
 * { text, added, dropped }, or { skipped, snippet } when the file can't be edited with confidence.
 */
export const mergeSettings = (existing, groups, { format = FORMAT, dropIf = () => false } = {}) => {
  const added = Object.entries(groups).flatMap(([event, list]) => list.flatMap((group) => group.hooks.map((hook) => hookLabel(event, group.matcher, hook.command))));
  if (existing.trim() === "") {
    return { text: `${render({ hooks: groups }, format)}${format.eol}`, added, dropped: [] };
  }
  // An entry of the team's own whose script this release no longer ships would block every matching action.
  const shipped = new Set(Object.values(groups).flat().flatMap((group) => group.hooks.map((hook) => hook.command)));
  const drop = (command) => (command.includes(HOOK_RUNNER) && !shipped.has(command)) || dropIf(command);
  try {
    const doc = openDoc(existing, format);
    const dropped = [];
    for (let label = dropOne(doc, drop); label !== null; label = dropOne(doc, drop)) {
      dropped.push(label);
    }
    const hooks = valueOf(doc.text, doc.root()).hooks;
    if (hooks !== undefined && (hooks === null || typeof hooks !== "object" || Array.isArray(hooks))) {
      throw new CannotPlace('"hooks" is not an object');
    }
    const pending = {};
    const fresh = [];
    for (const [event, list] of Object.entries(groups)) {
      const current = hooks?.[event];
      if (current !== undefined && !Array.isArray(current)) {
        throw new CannotPlace(`"hooks.${event}" is not a list`);
      }
      const have = new Set((current ?? []).flatMap((group) => (Array.isArray(group?.hooks) ? group.hooks : []).map((hook) => hook?.command)));
      for (const group of list) {
        const missing = group.hooks.filter((hook) => !have.has(hook.command));
        if (missing.length > 0) {
          pending[event] = [...(pending[event] ?? []), { ...group, hooks: missing }];
          missing.forEach((hook) => fresh.push(hookLabel(event, group.matcher, hook.command)));
        }
      }
    }
    if (hooks === undefined && fresh.length > 0) {
      doc.insertMember(doc.root(), "hooks", pending);
    } else {
      for (const [event, list] of Object.entries(pending)) {
        const events = () => doc.member(doc.root(), "hooks").value;
        if (doc.member(events(), event) === undefined) {
          doc.insertMember(events(), event, list);
        } else {
          list.forEach((group) => doc.appendItem(doc.member(events(), event).value, group));
        }
      }
    }
    return { text: doc.text, added: fresh, dropped };
  } catch (error) {
    if (error instanceof CannotPlace) {
      return couldNot(SETTINGS, error, "the team's hooks", render({ hooks: groups }, format));
    }
    throw error;
  }
};

/**
 * .mcp.json with the team's bht-cli server added, edited in place. A bht-cli entry that is the team's (this
 * release's or an older copy's) has only its command, args and missing timeout brought up to date, so any other
 * key you set on it (env, say) stays; one that is not the team's is left alone. Returns { text, added, replaced },
 * or { skipped } or { skipped, snippet }.
 */
export const mergeMcp = (existing, { format = FORMAT } = {}) => {
  const snippet = render({ mcpServers: { "bht-cli": MCP_SERVER } }, format);
  if (existing.trim() === "") {
    return { text: `${snippet}${format.eol}`, added: true, replaced: false };
  }
  try {
    const doc = openDoc(existing, format);
    const root = doc.root();
    const servers = doc.member(root, "mcpServers");
    if (servers && servers.value.type !== "object") {
      throw new CannotPlace('"mcpServers" is not an object');
    }
    const have = servers ? doc.member(servers.value, "bht-cli") : undefined;
    if (!have) {
      if (servers) {
        doc.insertMember(servers.value, "bht-cli", MCP_SERVER);
      } else {
        doc.insertMember(root, "mcpServers", { "bht-cli": MCP_SERVER });
      }
      return { text: doc.text, added: true, replaced: false };
    }
    // The team's own entry, now or in an older copy (the vendor script's .claude/bht-team/ folder).
    if (!/\.claude\/bht(-team)?\/mcp\/bin\/bht-cli\.sh/.test(doc.text.slice(have.value.start, have.value.end))) {
      return { skipped: `${MCP_JSON} already has a "bht-cli" server of your own, so the team's was not added. The agents' tools need that name: rename yours, then run init again.` };
    }
    if (have.value.type !== "object") {
      throw new CannotPlace('its "bht-cli" entry is not an object');
    }
    for (const [name, value] of Object.entries(MCP_SERVER)) {
      const entry = () => doc.member(doc.member(doc.root(), "mcpServers").value, "bht-cli").value;
      const member = doc.member(entry(), name);
      if (!member) {
        doc.insertMember(entry(), name, value);
      } else if (name !== "timeout" && JSON.stringify(valueOf(doc.text, member.value)) !== JSON.stringify(value)) {
        doc.replace(member.value, value);
      }
    }
    return { text: doc.text, added: doc.text !== existing, replaced: true };
  } catch (error) {
    if (error instanceof CannotPlace) {
      return couldNot(MCP_JSON, error, "the bht-cli server", snippet);
    }
    throw error;
  }
};

const eolOf = (text) => (text.includes("\r\n") ? "\r\n" : "\n");

/** A file with one line appended when it isn't there yet. */
const withLine = (existing, line) => {
  const has = existing.split("\n").some((each) => each.trim() === line);
  const eol = eolOf(existing);
  const glue = existing === "" || existing.endsWith("\n") ? "" : eol;
  return has ? existing : `${existing}${glue}${line}${eol}`;
};

/** The lines among `lines` that a file does not have yet. */
const missingLines = (existing, lines) => lines.filter((line) => !existing.split("\n").some((each) => each.trim() === line));

/** A file with each of the lines appended when it isn't there yet; the first one added is preceded by a note line. */
const withLines = (existing, lines, note) => {
  const missing = missingLines(existing, lines);
  if (missing.length === 0) {
    return existing;
  }
  const eol = eolOf(existing);
  const glue = existing === "" || existing.endsWith("\n") ? "" : eol;
  return `${existing}${glue}${missing.length === lines.length ? `${note}${eol}` : ""}${missing.join(eol)}${eol}`;
};

/** A file without the lines that are exactly `line` (spaces around it aside); everything else is as it was. */
const withoutLine = (existing, line) => {
  const parts = existing.split("\n");
  const kept = parts.filter((each) => each.trim() !== line);
  return kept.length === parts.length ? existing : kept.join("\n");
};

const PRETTIER_CONFIGS = [".prettierrc", ".prettierrc.json", ".prettierrc.yaml", ".prettierrc.yml", ".prettierrc.json5", ".prettierrc.js", ".prettierrc.cjs", ".prettierrc.mjs", ".prettierrc.ts", ".prettierrc.toml", "prettier.config.js", "prettier.config.cjs", "prettier.config.mjs", "prettier.config.ts", "prettier.config.mts", "prettier.config.cts"];

/** Does the repo show signs of running Prettier? A config file, a .prettierignore, or the word in package.json. */
const usesPrettier = (system, root) => {
  const manifest = system.exists(join(root, "package.json")) ? system.read(join(root, "package.json")) : "";
  return [...PRETTIER_CONFIGS, ".prettierignore"].some((name) => system.exists(join(root, name))) || /prettier/i.test(manifest);
};

/**
 * What init would do. Returns { entries, manifest } where each entry is
 * { path, action, why?, content?, executable?, diff? } and action is one of
 * create | update | merge | remove | same | skip.
 */
export const buildPlan = (system, root, { update = false, version }) => {
  const recorded = readManifest(system, root)?.files ?? {};
  const read = (path) => (system.exists(join(root, path)) ? system.read(join(root, path)) : null);
  const entries = [];
  const owned = {};

  for (const file of teamFiles()) {
    const current = read(file.path);
    if (current === null) {
      entries.push({ ...file, action: "create" });
      owned[file.path] = sha256(file.content);
    } else if (current === file.content) {
      entries.push({ ...file, action: "same" });
      owned[file.path] = sha256(file.content);
    } else if (update && file.path in recorded) {
      entries.push({ ...file, action: "update", why: sha256(current) === recorded[file.path] ? "newer release" : "newer release (replaces your edits to the team's copy)" });
      owned[file.path] = sha256(file.content);
    } else {
      const why = file.path in recorded ? "changed since it was installed; run with --update to replace it" : "already there and not the team's own; never overwritten";
      entries.push({ path: file.path, action: "skip", why, diff: diff(current, file.content, file.path) });
      if (file.path in recorded) {
        owned[file.path] = recorded[file.path];
      }
    }
  }

  if (update) {
    Object.keys(recorded)
      .filter((path) => !(path in owned) && read(path) !== null)
      .forEach((path) => entries.push({ path, action: "remove", why: "no longer in this release" }));
  }

  const format = prettierFormat(system, root);
  const notes = [];
  const migration = planMigration(system, root);
  if (migration) {
    migration.remove.forEach(({ path, why }) => entries.push({ path, action: "remove", why, old: true }));
  }
  const left = [...(migration?.left ?? [])];
  const dropIf = migration ? (command) => OLD_HOOK.test(command) : undefined;
  const settings = mergeSettings(read(SETTINGS) ?? "", hookGroups(), { format, dropIf });
  if (settings.skipped) {
    entries.push({ path: SETTINGS, action: "skip", why: settings.skipped, snippet: settings.snippet });
  } else {
    const said = [
      ...(settings.added.length > 0 ? [`adds ${settings.added.length} hook entries: ${settings.added.join(", ")}`] : []),
      ...(settings.dropped.length > 0 ? [`removes the team's entries for hooks this release dropped${migration ? " and the old copy's" : ""}: ${settings.dropped.join(", ")}`] : []),
    ];
    const changed = said.length > 0;
    const made = (read(SETTINGS) ?? "").trim() === "";
    notes.push(...(changed && made ? format.notes : []));
    // An entry of yours that runs a script from the old folder: init does not edit it, and the script goes with the folder.
    for (const command of migration ? [...new Set(settings.text.match(/"(?:[^"\\]|\\.)*\.claude\/bht-team\/(?:[^"\\]|\\.)*"/g) ?? [])] : []) {
      left.push({ path: SETTINGS, why: `your entry ${command} runs a file from the old folder, which init removes: point it at the new copy (.claude/bht/scripts/) or at a file of your own` });
    }
    entries.push({ path: SETTINGS, action: changed ? "merge" : "same", content: settings.text, why: changed ? `${said.join("; ")}${made ? "" : " (only these lines change; everything else in the file stays byte for byte)"}` : null, created: read(SETTINGS) === null });
  }
  const mcp = mergeMcp(read(MCP_JSON) ?? "", { format });
  if (mcp.skipped) {
    entries.push({ path: MCP_JSON, action: "skip", why: mcp.skipped, snippet: mcp.snippet });
  } else {
    const made = (read(MCP_JSON) ?? "").trim() === "";
    notes.push(...(mcp.added && made ? format.notes : []));
    entries.push({ path: MCP_JSON, action: mcp.added ? "merge" : "same", content: mcp.text, why: mcp.added ? `${mcp.replaced ? "points the team's bht-cli server at this release's copy (your other keys on it stay)" : "adds the bht-cli server"} (the tools the agents use for GitHub; your other servers stay as they are)` : null, created: read(MCP_JSON) === null });
  }
  const ignoreNote = "# The BEhive Tech agent team's copies: generated, so Prettier leaves them alone";
  const ignored = read(PRETTIER_IGNORE_FILE);
  if (usesPrettier(system, root)) {
    const withNew = withLines(ignored ?? "", PRETTIER_IGNORE, ignoreNote);
    const next = migration ? withoutLine(withNew, migration.ignoreLine) : withNew;
    const added = missingLines(ignored ?? "", PRETTIER_IGNORE).length;
    entries.push({ path: PRETTIER_IGNORE_FILE, action: next === ignored ? "same" : "merge", content: next, why: `${added > 0 ? `adds ${added} line${added === 1 ? "" : "s"}, so Prettier never rewrites the team's generated copies` : ""}${migration && next !== withNew ? `${added > 0 ? "; " : ""}removes the old copy's line ${migration.ignoreLine}` : ""}`, created: ignored === null });
  } else {
    notes.push(`Prettier was not found here (no config file, no .prettierignore, and package.json does not mention it), so ${PRETTIER_IGNORE_FILE} is left alone. If you run Prettier anyway, add these lines to ${PRETTIER_IGNORE_FILE}, or it will rewrite the team's generated copies: ${PRETTIER_IGNORE.join("  ")}`);
  }
  for (const [path, line] of [
    [CLAUDE_MD, IMPORT_LINE],
    [GITIGNORE, GITIGNORE_LINE],
  ]) {
    const current = read(path);
    const next = withLine(current ?? "", line);
    entries.push({ path, action: next === current ? "same" : "merge", content: next, why: current === null ? `new file, one line: ${line}` : `adds one line: ${line}`, created: current === null });
  }

  const manifestText = `${JSON.stringify({ package: PACKAGE_NAME, version, files: owned }, null, 2)}\n`;
  const currentManifest = read(MANIFEST);
  const foreign = currentManifest !== null && readManifest(system, root) === null;
  entries.push(
    foreign
      ? { path: MANIFEST, action: "skip", why: "already there and not the team's own; never overwritten" }
      : { path: MANIFEST, action: currentManifest === manifestText ? "same" : currentManifest === null ? "create" : "update", content: manifestText, why: "the copied release and the files the team owns" },
  );
  return { entries, version, notes, left, dirs: migration?.dirs ?? [] };
};

export const CHANGES = new Set(["create", "update", "merge", "remove"]);
export const changes = (plan) => plan.entries.filter((entry) => CHANGES.has(entry.action));
