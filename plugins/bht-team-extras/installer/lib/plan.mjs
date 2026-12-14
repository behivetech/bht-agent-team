// The manifest `agent-team init` shows before it writes anything: for every file, what it would do and
// why. Nothing the user owns is ever replaced: a file that is there and isn't the plugin's own is skipped
// with a diff, even with --update; shared files (.claude/settings.json, .claude/CLAUDE.md, .claude/.gitignore)
// only get lines added.
import { join } from "node:path";
import { GITIGNORE_LINE, HOOK_RUNNER, IMPORT_LINE, MANIFEST, PACKAGE_NAME, hookGroups, isTeamPath, sha256, teamFiles } from "./team.mjs";

const SETTINGS = ".claude/settings.json";
const CLAUDE_MD = ".claude/CLAUDE.md";
const GITIGNORE = ".claude/.gitignore";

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

/** settings.json with the team's hook entries added; nothing else changes. { text, added } or { error }. */
export const mergeSettings = (existing, groups) => {
  let settings = {};
  try {
    settings = existing.trim() ? JSON.parse(existing) : {};
  } catch {
    return { error: `${SETTINGS} isn't valid JSON, so the hooks can't be added to it. Fix the file, then run this again.` };
  }
  if (!settings || typeof settings !== "object" || Array.isArray(settings)) {
    return { error: `${SETTINGS} isn't a JSON object, so the hooks can't be added to it.` };
  }
  const hooks = settings.hooks && typeof settings.hooks === "object" ? settings.hooks : {};
  const added = [];
  const dropped = [];
  // An entry of the team's own whose script this release no longer ships would block every matching action.
  const shipped = new Set(Object.values(groups).flat().flatMap((group) => group.hooks.map((hook) => hook.command)));
  for (const [event, current] of Object.entries(hooks)) {
    if (Array.isArray(current)) {
      hooks[event] = current
        .map((group) => {
          const keep = (group.hooks ?? []).filter((hook) => !(String(hook.command ?? "").includes(HOOK_RUNNER) && !shipped.has(hook.command)));
          dropped.push(...(group.hooks ?? []).filter((hook) => !keep.includes(hook)).map((hook) => `${event} ${String(hook.command).split(" ").pop()}`));
          return { ...group, hooks: keep };
        })
        .filter((group) => group.hooks.length > 0);
      if (hooks[event].length === 0 && current.length > 0) {
        delete hooks[event];
      }
    }
  }
  for (const [event, newGroups] of Object.entries(groups)) {
    const current = Array.isArray(hooks[event]) ? hooks[event] : [];
    const have = new Set(current.flatMap((group) => (group.hooks ?? []).map((hook) => hook.command)));
    for (const group of newGroups) {
      const fresh = group.hooks.filter((hook) => !have.has(hook.command));
      if (fresh.length > 0) {
        current.push({ ...group, hooks: fresh });
        fresh.forEach((hook) => added.push(`${event} ${group.matcher ?? ""} ${hook.command.split(" ").pop()}`.replace(/\s+/g, " ")));
      }
    }
    if (current.length > 0) {
      hooks[event] = current;
    }
  }
  // Keep the file's own indentation, so only the team's entries show up as changed lines.
  const indent = (/\n([ \t]+)"/.exec(existing) ?? [])[1] ?? 2;
  const text = `${JSON.stringify({ ...settings, hooks }, null, indent)}\n`;
  return { text: added.length > 0 || dropped.length > 0 ? text : existing, added, dropped };
};

/** A file with one line appended when it isn't there yet. */
const withLine = (existing, line) => {
  const has = existing.split("\n").some((each) => each.trim() === line);
  const glue = existing === "" || existing.endsWith("\n") ? "" : "\n";
  return has ? existing : `${existing}${glue}${line}\n`;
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

  const settings = mergeSettings(read(SETTINGS) ?? "", hookGroups());
  if (settings.error) {
    entries.push({ path: SETTINGS, action: "skip", why: settings.error });
  } else {
    const said = [
      ...(settings.added.length > 0 ? [`adds ${settings.added.length} hook entries: ${settings.added.join(", ")}`] : []),
      ...(settings.dropped.length > 0 ? [`removes the team's entries for hooks this release dropped: ${settings.dropped.join(", ")}`] : []),
    ];
    const changed = said.length > 0;
    entries.push({ path: SETTINGS, action: changed ? "merge" : "same", content: settings.text, why: changed ? `${said.join("; ")}${read(SETTINGS) ? " (written back as JSON in the file's own indentation; your settings stay as they are)" : ""}` : null, created: read(SETTINGS) === null });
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
  return { entries, version };
};

export const CHANGES = new Set(["create", "update", "merge", "remove"]);
export const changes = (plan) => plan.entries.filter((entry) => CHANGES.has(entry.action));
