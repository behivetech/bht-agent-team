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

/** The plugin ids Claude Code lists as installed (`claude plugin list --json`, or its text when JSON isn't there). */
const listedPlugins = (system) => {
  const fromText = () => [PLUGIN, EXTRAS_PLUGIN].filter((plugin) => (system.capture("claude", ["plugin", "list"]).stdout || "").includes(plugin));
  const asJson = system.capture("claude", ["plugin", "list", "--json"]);
  let ids = null;
  try {
    const parsed = asJson.status === 0 ? JSON.parse(asJson.stdout || "[]") : null;
    ids = Array.isArray(parsed) ? parsed.map((plugin) => plugin?.id).filter(Boolean) : null;
  } catch {
    ids = null;
  }
  return ids ?? fromText();
};

/** Whether the extras plugin is installed now. Read before the marketplace is moved, since removing it can uninstall its plugins. */
export const hasExtras = (system) => listedPlugins(system).includes(EXTRAS_PLUGIN);

const installedOne = (system, plugin) => system.passthrough("claude", ["plugin", "install", plugin]).status === 0 || system.capture("claude", ["plugin", "list"]).stdout.includes(plugin);
/** The core plugin always; the extras plugin only when it was installed before the move. Update never adds the extras to a computer that chose the core alone. */
const installed = (system, withExtras) => (withExtras ? [PLUGIN, EXTRAS_PLUGIN] : [PLUGIN]).every((plugin) => installedOne(system, plugin));

/**
 * Point Claude Code at this release: the marketplace pinned to v<version>, and the core plugin installed from it,
 * with the extras plugin installed again only when it was installed before.
 * A marketplace pinned elsewhere is removed and added again at this tag (Claude Code can't move a pin in place;
 * the plugin keeps no data of its own, so nothing is lost). One added from a local checkout is left alone.
 * Returns { ok, failed, note, extras }: `failed` names the step that failed ("remove", "add" or "install"), and
 * `extras` says whether the extras plugin was part of the install.
 */
export const pinPlugin = (system, version) => {
  const ref = releaseRef(version);
  const current = currentMarketplace(system);
  const withExtras = hasExtras(system);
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
  return { ...result, extras: withExtras };
};
