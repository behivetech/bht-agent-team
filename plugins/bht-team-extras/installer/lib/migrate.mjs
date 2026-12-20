// A repo that carries a copy made by the old vendor script (its .claude/bht-team/ folder, agents and skills
// under bare names, hook entries pointing into that folder) is moved to the copy init makes: the plan lists what
// the old script wrote, removes it in the same commit as the new copy, and names anything it is not sure is the
// script's as left for the person to check. Only files this package would have written are removed.
import { existsSync, readdirSync, readFileSync, statSync } from "node:fs";
import { join } from "node:path";
import { CORE_ROOT, EXTRAS_ROOT } from "./run.mjs";

export const OLD_DIR = ".claude/bht-team";
export const OLD_MARKER = `${OLD_DIR}/VENDORED`;
export const OLD_IGNORE_LINE = `${OLD_DIR}/mcp/bundle/`;
/**
 * The hook commands the old script wrote, exactly: the core plugin's `sh "${CLAUDE_PLUGIN_ROOT}/scripts/<name>"`, with
 * the plugin root rewritten to the old folder. A command that only mentions one of these paths (in a comment, an argument
 * or a longer command line) is the repo's own and is not one of them.
 */
const OLD_SCRIPTS = ["welcome-once.sh", "update-notice.sh", "guard-lint-config.sh", "lint-on-write.sh", "filter-test-output.sh"];
const OLD_HOOKS = new Set(
  OLD_SCRIPTS.flatMap((name) => ["sh", "bash", "python3"].map((tool) => `${tool} "\${CLAUDE_PROJECT_DIR}/${OLD_DIR}/scripts/${name}"`)),
);
export const isOldHook = (command) => OLD_HOOKS.has(command);
/** Does a command run one of the old script's hook files, in any quoting? (A command that is not exactly one of the forms above is left in place.) */
export const mentionsOldHook = (command) => OLD_SCRIPTS.some((name) => command.includes(`${OLD_DIR}/scripts/${name}`));
/** The server entry's launcher as the old script wrote it. */
export const OLD_LAUNCHER = `\${CLAUDE_PROJECT_DIR:-.}/${OLD_DIR}/mcp/bin/bht-cli.sh`;
/** How much of a file's lines must be the team's for it to count as the old script's, once edited or from an older release. */
const SAME_ENOUGH = 0.8;

/** What the old script's `rewrite` did to a file. */
export const oldRewrite = (text) =>
  text
    .replaceAll("mcp__plugin_bht-team-extras_bht-cli__", "mcp__bht-cli__")
    .replaceAll("bht-team-extras:", "")
    .replaceAll("bht-team:", "")
    .replaceAll("${CLAUDE_PLUGIN_ROOT}", "${CLAUDE_PROJECT_DIR}/.claude/bht-team");

const files = (dir, prefix = "") =>
  readdirSync(join(dir, prefix))
    .filter((name) => !name.startsWith("."))
    .sort()
    .flatMap((name) => {
      const rel = prefix ? `${prefix}/${name}` : name;
      return statSync(join(dir, rel)).isDirectory() ? files(dir, rel) : [rel];
    });

/** What the old script copies from this package: agent files and, per skill, its files and their old content. */
const written = () => {
  const agents = files(join(CORE_ROOT, "agents"))
    .filter((file) => file.endsWith(".md"))
    .map((file) => ({ path: `.claude/agents/${file}`, content: oldRewrite(readFileSync(join(CORE_ROOT, "agents", file), "utf8")) }));
  const skills = [CORE_ROOT, EXTRAS_ROOT].flatMap((root) =>
    existsSync(join(root, "skills"))
      ? readdirSync(join(root, "skills"))
          .filter((name) => name !== "setup-project" && statSync(join(root, "skills", name)).isDirectory())
          .map((name) => ({
            name,
            files: Object.fromEntries(files(join(root, "skills", name)).map((rel) => [rel, (text => (rel === "SKILL.md" ? oldRewrite(text) : text))(readFileSync(join(root, "skills", name, rel), "utf8"))])),
          }))
      : [],
  );
  return { agents, skills };
};

/** The share of a file's lines that the other has, as a number from 0 to 1. */
const overlap = (a, b) => {
  const left = a.split("\n");
  const right = new Set(b.split("\n"));
  return left.length === 0 ? 1 : left.filter((line) => right.has(line)).length / left.length;
};

/** Is `text` the old script's copy of `expected`? { same: true, exact, percent }. */
const judge = (text, expected) => {
  const share = Math.min(overlap(text, expected), overlap(expected, text));
  return { same: text === expected || share >= SAME_ENOUGH, exact: text === expected, percent: Math.round(share * 100) };
};

const tree = (system, dir) =>
  system.list(dir).flatMap((name) => {
    const path = join(dir, name);
    if (system.isLink?.(path)) {
      return [{ path, link: true }];
    }
    return system.isDir?.(path) ? [{ path, dir: true }, ...tree(system, path)] : [{ path }];
  });

/** The environment git runs in: a GIT_DIR or GIT_WORK_TREE inherited from a hook or a script would point it at some other repository. */
const GIT_ENV = ["GIT_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE", "GIT_COMMON_DIR", "GIT_OBJECT_DIRECTORY", "GIT_ALTERNATE_OBJECT_DIRECTORIES", "GIT_NAMESPACE"];
const gitOptions = (system) => ({ env: Object.fromEntries(Object.entries(system.env ?? process.env).filter(([name]) => !GIT_ENV.includes(name))) });
const paths = (result) => (result.status === 0 ? new Set(result.stdout.split("\0").filter(Boolean)) : null);

/** The paths git tracks under .claude/, or null when git cannot say (then nothing is removed, since nothing can be restored). */
const trackedPaths = (system, root) => paths(system.capture("git", ["-C", root, "ls-files", "-z", "--", ".claude"], gitOptions(system)));

/** The tracked paths under .claude/ with uncommitted edits (staged or not, deleted ones too), or null when git cannot say. */
const editedPaths = (system, root) => paths(system.capture("git", ["-C", root, "diff", "HEAD", "--name-only", "-z", "--", ".claude"], gitOptions(system)));

const NOT_TRACKED = "not tracked by git (untracked or ignored), so removing it could not be undone: init leaves it";

/** Says how far a file is from the team's, in plain words, for the plan. */
const differs = (what, verdict) =>
  verdict.exact
    ? `the old vendor script's copy of this ${what}`
    : `the old vendor script's copy of this ${what}, but it differs from this release's copy by about ${100 - verdict.percent}% of its lines (an older release, or your own edits): look at it in the pull request before you merge`;

/**
 * The old vendor script's copy in this repo, or null when there is none:
 * { remove: [{ path, why }], dirs: [path, deepest first], left: [{ path, why }], ignoreLine }.
 * Only files git tracks, with no uncommitted edits, are removed (what git holds can always be restored); every other file is left for the person,
 * and so is the folder that holds it. A link, even to a folder, is never followed.
 */
export const planMigration = (system, root) => {
  if (!system.exists(join(root, OLD_MARKER))) {
    return null;
  }
  const tracked = trackedPaths(system, root);
  const edited = tracked ? editedPaths(system, root) : null;
  const rel = (path) => path.slice(root.length + 1);
  const remove = [];
  const dirs = [];
  const left = [];
  /** Remove `path` when git tracks it; otherwise it is left, and the folders above it stay. */
  const take = (path, why) => {
    if (tracked?.has(path) && edited?.has(path) === false) {
      remove.push({ path, why });
      return true;
    }
    if (tracked?.has(path)) {
      left.push({ path, why: edited === null ? "git could not say whether this has uncommitted edits, so init leaves it" : "tracked, but it has uncommitted edits that removing it would lose: commit or discard them, then remove it by hand if it is not yours" });
    } else {
      left.push({ path, why: tracked === null ? "git could not say whether this is tracked, so init leaves it" : NOT_TRACKED });
    }
    return false;
  };
  const keepers = [];
  if (system.isLink?.(join(root, OLD_DIR))) {
    left.push({ path: OLD_DIR, why: "a link, so init lists nothing from it and neither follows nor removes it" });
  } else {
    for (const entry of tree(system, join(root, OLD_DIR))) {
      const path = rel(entry.path);
      if (entry.link) {
        left.push({ path, why: "a link, which init never follows or removes" });
        keepers.push(path);
      } else if (entry.dir) {
        dirs.push(path);
      } else if (!take(path, "the old vendor script's copy")) {
        keepers.push(path);
      }
    }
    dirs.push(OLD_DIR);
  }

  const { agents, skills } = written();
  for (const agent of agents) {
    const path = join(root, agent.path);
    if (system.exists(path) && !system.isLink?.(path)) {
      const verdict = judge(system.read(path), agent.content);
      if (verdict.same) {
        take(agent.path, differs("agent", verdict));
      } else {
        left.push({ path: agent.path, why: `has the name of a team agent but only ${verdict.percent}% of its lines are the team's, so it looks like your own` });
      }
    }
  }
  for (const skill of skills) {
    const base = `.claude/skills/${skill.name}`;
    if (!system.exists(join(root, base))) {
      continue;
    }
    if (system.isLink?.(join(root, base))) {
      left.push({ path: base, why: "a link, which init never follows or removes" });
      continue;
    }
    let emptied = true;
    const skillDirs = [];
    for (const entry of tree(system, join(root, base))) {
      const path = rel(entry.path);
      const inside = path.slice(base.length + 1);
      if (entry.dir) {
        skillDirs.push(path);
      } else if (entry.link) {
        left.push({ path, why: "a link, which init never follows or removes" });
        emptied = false;
      } else if (!(inside in skill.files)) {
        left.push({ path, why: "not a file the team's skill has" });
        emptied = false;
      } else {
        const verdict = judge(system.read(entry.path), skill.files[inside]);
        if (verdict.same) {
          emptied = take(path, differs("skill", verdict)) && emptied;
        } else {
          left.push({ path, why: `a file of a team skill but only ${verdict.percent}% of its lines are the team's, so it looks like your own` });
          emptied = false;
        }
      }
    }
    skillDirs.push(base);
    dirs.push(...(emptied ? skillDirs : skillDirs.slice(0, -1)));
  }
  if (system.exists(join(root, ".claude", "bht-profile.md"))) {
    left.push({ path: ".claude/bht-profile.md", why: "the old script refreshed this guide; it is yours now, and init leaves it" });
  }
  // A folder that still holds a file init leaves stays, with every folder above it.
  const stays = (dir) => [...keepers, ...left.map((entry) => entry.path)].some((path) => path === dir || path.startsWith(`${dir}/`));
  return { remove, dirs: [...new Set(dirs)].filter((dir) => !stays(dir)).sort((a, b) => b.length - a.length), left, ignoreLine: OLD_IGNORE_LINE };
};
