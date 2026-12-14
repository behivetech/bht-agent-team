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

/** Both plugins: the core one, and the extras one that carries the bht-cli server and the Codex second opinion, as the one plugin did before the split. */
const installedOne = (system, plugin) => system.passthrough("claude", ["plugin", "install", plugin]).status === 0 || system.capture("claude", ["plugin", "list"]).stdout.includes(plugin);
const installed = (system) => [PLUGIN, EXTRAS_PLUGIN].every((plugin) => installedOne(system, plugin));

/**
 * Point Claude Code at this release: the marketplace pinned to v<version>, and the plugin installed from it.
 * A marketplace pinned elsewhere is removed and added again at this tag (Claude Code can't move a pin in place;
 * the plugin keeps no data of its own, so nothing is lost). One added from a local checkout is left alone.
 * Returns { ok, failed, note }: `failed` names the step that failed ("remove", "add" or "install").
 */
export const pinPlugin = (system, version) => {
  const ref = releaseRef(version);
  const current = currentMarketplace(system);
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
  if (result.ok && !installed(system)) {
    result = { ok: false, failed: "install", note: null };
  }
  return result;
};
