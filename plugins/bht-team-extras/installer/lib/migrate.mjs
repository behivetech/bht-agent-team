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
/** The hook entries the old script wrote: commands that run one of its copied scripts. */
export const OLD_HOOK = /\/\.claude\/bht-team\/scripts\/(welcome-once|update-notice|guard-lint-config|lint-on-write|filter-test-output|run-hook)\.(sh|py)(?![\w.-])/;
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

/**
 * The old vendor script's copy in this repo, or null when there is none:
 * { remove: [{ path, why }], dirs: [path, deepest first], left: [{ path, why }], ignoreLine }.
 */
export const planMigration = (system, root) => {
  if (!system.exists(join(root, OLD_MARKER))) {
    return null;
  }
  const rel = (path) => path.slice(root.length + 1);
  const remove = [];
  const dirs = [];
  const left = [];
  const own = tree(system, join(root, OLD_DIR));
  for (const entry of own) {
    if (entry.link) {
      left.push({ path: rel(entry.path), why: "a link, which init never follows or removes" });
    } else if (entry.dir) {
      dirs.push(rel(entry.path));
    } else {
      remove.push({ path: rel(entry.path), why: "the old vendor script's copy" });
    }
  }
  dirs.push(OLD_DIR);

  const { agents, skills } = written();
  for (const agent of agents) {
    const path = join(root, agent.path);
    if (system.exists(path) && !system.isLink?.(path)) {
      const verdict = judge(system.read(path), agent.content);
      if (verdict.same) {
        remove.push({ path: agent.path, why: verdict.exact ? "the old vendor script's copy of this agent" : `the old vendor script's copy of this agent, from an older release or edited (${verdict.percent}% of its lines are the team's)` });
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
          remove.push({ path, why: verdict.exact ? "the old vendor script's copy of this skill" : `the old vendor script's copy of this skill, from an older release or edited (${verdict.percent}% of its lines are the team's)` });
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
  return { remove, dirs: [...new Set(dirs)].sort((a, b) => b.length - a.length), left, ignoreLine: OLD_IGNORE_LINE };
};
