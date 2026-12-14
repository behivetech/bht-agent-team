// Installing the plugin pinned to this release: the bht-agent-team marketplace is added from the tag
// v<version>, so the plugin Claude Code loads always matches the copy this package vendors and sets up.
import { EXTRAS_PLUGIN, MARKETPLACE, PLUGIN } from "./run.mjs";

export const MARKETPLACE_NAME = "bht-agent-team";

/** The release tag a version is published under. */
export const releaseRef = (version) => `v${version}`;

/** The bht-agent-team marketplace as Claude Code has it now, or null when it isn't added. */
export const currentMarketplace = (system) => {
  let listed = [];
  try {
    const parsed = JSON.parse(system.capture("claude", ["plugin", "marketplace", "list", "--json"]).stdout || "[]");
    listed = Array.isArray(parsed) ? parsed : [];
  } catch {
    listed = [];
  }
  return listed.find((marketplace) => marketplace?.name === MARKETPLACE_NAME) ?? null;
};

/** Added from GitHub (and so pinnable), as opposed to a local checkout someone develops in. */
const fromGitHub = (marketplace) => ["github", "git"].includes(marketplace?.source);

/** The extras plugin's state in `claude plugin list --json` entries: "enabled", "disabled" or "absent". */
const stateInJson = (entries) => {
  const entry = entries.find((plugin) => plugin?.id === EXTRAS_PLUGIN);
  return entry ? (entry.enabled === false ? "disabled" : "enabled") : "absent";
};

/** The same from the plain list, where each plugin is a block that starts `❯ <id>` and holds a `Status:` line. */
const stateInText = (text) => {
  const block = text.split(/\n\s*\n/).find((part) => part.split("\n").some((line) => line.replace(/^[\s❯>*-]+/, "").trim() === EXTRAS_PLUGIN));
  return block ? (/Status:.*\bdisabled\b/i.test(block) ? "disabled" : "enabled") : "absent";
};

/**
 * Whether the extras plugin is installed now: "enabled", "disabled", "absent", or "unknown" when neither
 * `claude plugin list --json` nor the plain `claude plugin list` could be read. Read before the marketplace
 * is moved, since removing it can uninstall its plugins.
 */
export const extrasState = (system) => {
  const asJson = system.capture("claude", ["plugin", "list", "--json"]);
  let parsed = null;
  try {
    parsed = asJson.status === 0 ? JSON.parse(asJson.stdout || "[]") : null;
  } catch {
    parsed = null;
  }
  let state = "unknown";
  if (Array.isArray(parsed)) {
    state = stateInJson(parsed);
  } else {
    const asText = system.capture("claude", ["plugin", "list"]);
    state = asText.status === 0 ? stateInText(asText.stdout || "") : "unknown";
  }
  return state;
};

const installedOne = (system, plugin) => system.passthrough("claude", ["plugin", "install", plugin]).status === 0 || system.capture("claude", ["plugin", "list"]).stdout.includes(plugin);
/** The core plugin always; the extras plugin only when it was installed before the move. Update never adds the extras to a computer that chose the core alone. */
const installed = (system, withExtras) => (withExtras ? [PLUGIN, EXTRAS_PLUGIN] : [PLUGIN]).every((plugin) => installedOne(system, plugin));

/** An extras plugin that was installed but turned off stays off: install turns it on, so turn it off again. */
const keepDisabled = (system) => system.passthrough("claude", ["plugin", "disable", EXTRAS_PLUGIN]).status === 0;

/**
 * Point Claude Code at this release: the marketplace pinned to v<version>, and the core plugin installed from it,
 * with the extras plugin installed again only when it was installed before.
 * A marketplace pinned elsewhere is removed and added again at this tag (Claude Code can't move a pin in place;
 * the plugin keeps no data of its own, so nothing is lost). One added from a local checkout is left alone.
 * Returns { ok, failed, note, extras }: `failed` names the step that failed ("remove", "add" or "install"), and
 * `extras` is the extras plugin's state before the move ("enabled", "disabled", "absent" or "unknown"), and
 * `stillDisabled` whether an extras plugin that was turned off is off again (null when it was not off).
 */
export const pinPlugin = (system, version) => {
  const ref = releaseRef(version);
  const current = currentMarketplace(system);
  const extras = extrasState(system);
  const withExtras = extras === "enabled" || extras === "disabled";
  let result = { ok: true, failed: null, note: null };
  if (current && !fromGitHub(current)) {
    result.note = `The bht-agent-team marketplace on this computer comes from a local folder, so it was left as it is (not pinned to ${ref}).`;
  } else if (current && current.ref !== ref) {
    const removed = system.passthrough("claude", ["plugin", "marketplace", "remove", MARKETPLACE_NAME]).status === 0;
    result = removed ? { ...result, note: `Moved the plugin from ${current.ref ? current.ref : "the default branch"} to release ${ref}.` } : { ok: false, failed: "remove", note: null };
  }
  const needsAdd = result.ok && (!current || (fromGitHub(current) && current.ref !== ref));
  if (needsAdd && system.passthrough("claude", ["plugin", "marketplace", "add", `${MARKETPLACE}#${ref}`]).status !== 0) {
    result = { ok: false, failed: "add", note: null };
  }
  if (result.ok && !installed(system, withExtras)) {
    result = { ok: false, failed: "install", note: null };
  }
  const stillDisabled = result.ok && extras === "disabled" ? keepDisabled(system) : null;
  return { ...result, extras, stillDisabled };
};
