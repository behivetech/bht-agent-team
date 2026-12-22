// #107: the commit the release workflow writes into package.json (npm pkg set gitHead) survives `npm pack`, and the
// installer unpacked from that tarball names it, with no git anywhere near it.
import assert from "node:assert/strict";
import { spawnSync } from "node:child_process";
import { cpSync, existsSync, mkdirSync, mkdtempSync, readFileSync, rmSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { test } from "node:test";
import { PACKAGE_ROOT } from "../lib/run.mjs";

const SHA = "89abcdef0123456789abcdef0123456789abcdef";

test("a package published with gitHead set as the workflow sets it records that commit as its source", () => {
  const work = mkdtempSync(join(tmpdir(), "agent-team-pack-"));
  try {
    // A copy of just what the installer's source needs, as its own package (no .git anywhere above the temp folder's copy).
    const pkgDir = join(work, "package-src");
    mkdirSync(join(pkgDir, "plugins", "bht-team-extras"), { recursive: true });
    cpSync(join(PACKAGE_ROOT, "plugins", "bht-team-extras", "installer"), join(pkgDir, "plugins", "bht-team-extras", "installer"), { recursive: true });
    const manifest = JSON.parse(readFileSync(join(PACKAGE_ROOT, "package.json"), "utf8"));
    writeFileSync(join(pkgDir, "package.json"), JSON.stringify({ name: manifest.name, version: manifest.version, type: manifest.type, files: ["plugins/bht-team-extras/installer"] }));
    const env = { ...process.env, SOURCE_COMMIT: SHA };
    const set = spawnSync("npm", ["pkg", "set", `gitHead=${SHA}`], { cwd: pkgDir, encoding: "utf8", env });
    assert.equal(set.status, 0, set.stderr);
    const packed = spawnSync("npm", ["pack", "--pack-destination", work, "--json"], { cwd: pkgDir, encoding: "utf8", env });
    assert.equal(packed.status, 0, packed.stderr);
    const tarball = join(work, JSON.parse(packed.stdout)[0].filename);
    assert.ok(existsSync(tarball));
    const out = join(work, "unpacked");
    mkdirSync(out);
    const untar = spawnSync("tar", ["-xzf", tarball, "-C", out], { encoding: "utf8" });
    assert.equal(untar.status, 0, untar.stderr);
    const root = join(out, "package");
    // Run the unpacked installer's own sourceOf, with real file reads, and no git repo above it.
    const probe = join(work, "probe.mjs");
    const update = join(root, "plugins", "bht-team-extras", "installer", "lib", "update.mjs");
    writeFileSync(probe, `import { sourceOf } from ${JSON.stringify("file://" + update)};\nimport { system } from ${JSON.stringify("file://" + join(root, "plugins", "bht-team-extras", "installer", "lib", "run.mjs"))};\nconsole.log(JSON.stringify(sourceOf(system)));\n`);
    const ran = spawnSync(process.execPath, [probe], { encoding: "utf8", env: { ...process.env, GIT_CEILING_DIRECTORIES: work } });
    assert.equal(ran.status, 0, ran.stderr);
    assert.equal(JSON.parse(ran.stdout).commit, SHA);
  } finally {
    rmSync(work, { recursive: true, force: true });
  }
});

test("without gitHead and outside a repo, a packed installer cannot name a commit", () => {
  const work = mkdtempSync(join(tmpdir(), "agent-team-pack-"));
  try {
    const root = join(work, "package");
    mkdirSync(join(root, "plugins", "bht-team-extras"), { recursive: true });
    cpSync(join(PACKAGE_ROOT, "plugins", "bht-team-extras", "installer"), join(root, "plugins", "bht-team-extras", "installer"), { recursive: true });
    writeFileSync(join(root, "package.json"), JSON.stringify({ name: "x", version: "1.0.0", type: "module" }));
    const update = join(root, "plugins", "bht-team-extras", "installer", "lib");
    const probe = join(work, "probe.mjs");
    writeFileSync(probe, `import { sourceOf } from ${JSON.stringify("file://" + join(update, "update.mjs"))};\nimport { system } from ${JSON.stringify("file://" + join(update, "run.mjs"))};\nconsole.log(JSON.stringify(sourceOf(system)));\n`);
    const ran = spawnSync(process.execPath, [probe], { encoding: "utf8", env: { ...process.env, GIT_CEILING_DIRECTORIES: work } });
    assert.equal(ran.status, 0, ran.stderr);
    assert.equal(JSON.parse(ran.stdout).commit, null);
  } finally {
    rmSync(work, { recursive: true, force: true });
  }
});
