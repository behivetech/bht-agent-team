// Reads CHANGELOG.md: one `## <version>` heading per release, newest first.

const VERSION = /^v?(\d+)\.(\d+)\.(\d+)$/;

/** [major, minor, patch] for "1.2.3" or "v1.2.3", else null. */
export const parseVersion = (text) => {
  const match = VERSION.exec(String(text ?? "").trim());
  return match ? match.slice(1).map(Number) : null;
};

/** Negative, zero or positive, like a sort comparator. */
export const compareVersions = (a, b) => {
  const [left, right] = [parseVersion(a), parseVersion(b)];
  const diff = left.map((part, index) => part - right[index]).find((part) => part !== 0);
  return diff ?? 0;
};

/** Every release in the changelog as { version, body }, in file order. */
export const releases = (changelog) =>
  changelog
    .split(/^## /m)
    .slice(1)
    .map((chunk) => {
      const [heading, ...body] = chunk.split("\n");
      return { version: heading.trim().split(/\s/)[0], body: body.join("\n").trim() };
    })
    .filter((release) => parseVersion(release.version));

/** The releases newer than `installed`. With no known installed version, only the newest one. */
export const newerThan = (changelog, installed) => {
  const all = releases(changelog);
  return parseVersion(installed) ? all.filter((release) => compareVersions(release.version, installed) > 0) : all.slice(0, 1);
};
