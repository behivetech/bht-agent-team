import { execFileSync } from "node:child_process";
import { mkdtempSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { afterEach, beforeEach, describe, expect, it } from "vitest";
import { githubGet, issueComment, issueLabels, issueList, issueRead } from "./tools/issues.js";
import { postReview, prContext, prDiff } from "./tools/pull-requests.js";
import { projectSync } from "./tools/projects.js";
import { codexReview } from "./tools/scripts.js";
import { checkGetPath, checkLabels, hasWriteAccess, markerAuthors, markerLast, reviewerMarkers, unresolvedRequest } from "./guards.js";
import { humanOnlyLabels, repoSlug } from "./repo.js";

describe("checkLabels", () => {
  it("reads the human-only gates from the team's labels.json", () => {
    expect(humanOnlyLabels()).toEqual(["design-approved", "contract-approved"]);
  });

  it("keeps the two gates whatever the labels file says, and adds the ones it marks", () => {
    const dir = mkdtempSync(join(tmpdir(), "labels-"));
    const none = join(dir, "none.json");
    const more = join(dir, "more.json");
    writeFileSync(none, "[]");
    writeFileSync(more, JSON.stringify([{ name: "legal-approved", humanOnly: true }, { name: "bug" }]));
    expect(humanOnlyLabels(none)).toEqual(["design-approved", "contract-approved"]);
    expect(humanOnlyLabels(more)).toEqual(["design-approved", "contract-approved", "legal-approved"]);
  });

  it("refuses a gate label in either direction", () => {
    expect(() => checkLabels(["design-approved"], [])).toThrow(/Only a human/);
    expect(() => checkLabels([], ["contract-approved"])).toThrow(/Only a human/);
  });

  it("allows the labels agents move", () => {
    expect(() => checkLabels(["in-review"], ["in-progress"])).not.toThrow();
  });

  it("names no command that adds or removes a gate, so a subagent is not handed a bypass", () => {
    for (const gates of [["design-approved"], ["contract-approved", "design-approved"]]) {
      let message = "";
      try {
        checkLabels(gates, []);
      } catch (e) {
        message = String(e);
      }
      expect(message).toMatch(/Only a human/);
      expect(message).toMatch(/owner's to set/);
      expect(message).not.toMatch(/gh issue edit|gh api|\/labels|-X (POST|DELETE)|without this tool/);
    }
  });

  it.each(["Design-Approved", "CONTRACT-APPROVED", "design-approved ", " contract-approved"])(
    "refuses the gate spelled %j, since GitHub label names are case-insensitive",
    (label) => {
      expect(() => checkLabels([label], [])).toThrow(/Only a human/);
    },
  );
});

describe("repoSlug", () => {
  const saved = { dir: process.env.CLAUDE_PROJECT_DIR, allow: process.env.BHT_CLI_ALLOWED_REPOS };
  beforeEach(() => {
    const dir = mkdtempSync(join(tmpdir(), "bht-origin-"));
    execFileSync("git", ["init", "-q", dir]);
    execFileSync("git", ["remote", "add", "origin", "https://github.com/Acme/Widgets.git"], { cwd: dir });
    process.env.CLAUDE_PROJECT_DIR = dir;
    delete process.env.BHT_CLI_ALLOWED_REPOS;
  });
  afterEach(() => {
    for (const [key, value] of [["CLAUDE_PROJECT_DIR", saved.dir], ["BHT_CLI_ALLOWED_REPOS", saved.allow]] as const) {
      if (value === undefined) delete process.env[key];
      else process.env[key] = value;
    }
  });

  it("defaults to origin, and accepts the same repo in any case", () => {
    expect(repoSlug()).toBe("Acme/Widgets");
    expect(repoSlug("acme/widgets")).toBe("acme/widgets");
    expect(repoSlug("ACME/WIDGETS")).toBe("ACME/WIDGETS");
  });

  it("refuses a repo other than origin unless the allow list names it, in any case", () => {
    expect(() => repoSlug("acme/other")).toThrow(/only on the checkout's own repo \(Acme\/Widgets\)/);
    expect(() => repoSlug("evil/widgets")).toThrow(/BHT_CLI_ALLOWED_REPOS/);
    process.env.BHT_CLI_ALLOWED_REPOS = "Acme/Other, third/repo";
    expect(repoSlug("acme/other")).toBe("acme/other");
    expect(repoSlug("THIRD/Repo")).toBe("THIRD/Repo");
    expect(() => repoSlug("acme/fourth")).toThrow(/only on the checkout's own repo/);
  });

  it("refuses a given repo when the checkout has no origin and nothing is allowed", () => {
    process.env.CLAUDE_PROJECT_DIR = mkdtempSync(join(tmpdir(), "bht-noorigin-"));
    expect(() => repoSlug("acme/widgets")).toThrow(/only on the checkout's own repo/);
    expect(() => repoSlug()).toThrow(/Not a GitHub repo slug/);
  });

  it("refuses dot-only components that the URL parser would collapse", () => {
    process.env.BHT_CLI_ALLOWED_REPOS = "o.rg/re.po";
    expect(repoSlug("o.rg/re.po")).toBe("o.rg/re.po");
    for (const bad of ["../user", "o/..", "./r", "o/.", "o/r/x", "o", "../.."]) {
      expect(() => repoSlug(bad)).toThrow(/Not a GitHub repo slug/);
    }
  });

  it("is applied by every tool that takes repo, before any network call", async () => {
    const other = "evil/elsewhere";
    const calls: Array<() => Promise<unknown>> = [
      () => prContext(1, other),
      () => prDiff(1, undefined, other),
      () => postReview(1, "b", other),
      () => issueRead(1, other),
      () => issueList([], "open", other),
      () => issueComment(1, "b", other),
      () => issueLabels(1, ["bug"], [], other),
      () => githubGet(`repos/${other}/pulls`, other),
      () => projectSync({ project: "acme/3", issues: [1], repo: other }),
      () => codexReview(1, "normal", false, other),
    ];
    for (const call of calls) {
      await expect(call()).rejects.toThrow(/only on the checkout's own repo/);
    }
  });
});

describe("unresolvedRequest", () => {
  const m = (head: string, codex: "ran" | "requested" | "skipped" | "none") => ({ head, codex, at: null, url: undefined });
  it("is the requested head until a later ran or skipped marker resolves it", () => {
    expect(unresolvedRequest([m("a", "requested")])).toBe("a");
    expect(unresolvedRequest([m("a", "requested"), m("b", "none")])).toBe("a");
    expect(unresolvedRequest([m("a", "requested"), m("a", "ran")])).toBeNull();
    expect(unresolvedRequest([m("a", "requested"), m("b", "skipped"), m("c", "requested")])).toBe("c");
    expect(unresolvedRequest([m("a", "ran")])).toBeNull();
  });
});

describe("checkGetPath", () => {
  it("accepts paths inside the repo's API and strips a leading slash or host", () => {
    expect(checkGetPath("o/r", "/repos/o/r/actions/runs?branch=dev")).toBe("repos/o/r/actions/runs?branch=dev");
    expect(checkGetPath("o/r", "https://api.github.com/repos/o/r/pulls/2")).toBe("repos/o/r/pulls/2");
  });

  it.each([
    "repos/o/other/pulls",
    "repos/o/rx/pulls",
    "repos/o/r/../../user",
    "repos/o/r/%2e%2e/%2e%2e/user",
    "repos/o/r/./pulls",
    "repos/o/r/pulls%3F",
    "repos/o/r\\..\\user",
    "user/repos",
    "repos/o/r/pulls #x",
  ])("refuses %s", (path) => {
    expect(() => checkGetPath("o/r", path)).toThrow(/must start with/);
  });
});

describe("reviewerMarkers", () => {
  it("parses markers, oldest first, and skips bodies without one", () => {
    const markers = reviewerMarkers([
      { author_association: "OWNER", body: "late\n<!-- bht-reviewer head=bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb codex=ran -->", submitted_at: "2026-11-04T10:00:00Z" },
      { author_association: "OWNER", body: "<!-- bht-reviewer head=eeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeee codex=requested -->", submitted_at: "2026-11-04T11:00:00Z" },
      { author_association: "OWNER", body: "no marker", submitted_at: "2026-11-04T09:30:00Z" },
      { author_association: "OWNER", body: "<!-- bht-reviewer head=aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa codex=skipped -->\n", submitted_at: "2026-11-04T09:00:00Z" },
      { author_association: "OWNER", body: null, submitted_at: "2026-11-04T08:00:00Z" },
    ]);
    expect(markers.map((m) => [m.head, m.codex])).toEqual([
      ["aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa", "skipped"],
      ["bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb", "ran"],
      ["eeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeee", "requested"],
    ]);
  });

  it("ignores a marker from a review by someone outside the repo", () => {
    const body = "<!-- bht-reviewer head=dddddddddddddddddddddddddddddddddddddddd codex=ran -->";
    expect(reviewerMarkers([{ body, author_association: "CONTRIBUTOR", submitted_at: "x" }])).toEqual([]);
    expect(reviewerMarkers([{ body, author_association: "NONE", submitted_at: "x" }])).toEqual([]);
    expect(reviewerMarkers([{ body, author_association: "OWNER", submitted_at: "x" }]).length).toBe(1);
  });

  it("ignores a marker from a review with no author association, and one with a short sha", () => {
    const full = "<!-- bht-reviewer head=" + "a".repeat(40) + " codex=ran -->";
    expect(reviewerMarkers([{ body: full, submitted_at: "x" }])).toEqual([]);
    expect(reviewerMarkers([{ body: full, author_association: null, submitted_at: "x" }])).toEqual([]);
    expect(reviewerMarkers([{ body: full, author_association: "OWNER", submitted_at: "x" }]).length).toBe(1);
    for (const sha of ["aaaaaaa", "a".repeat(39), "a".repeat(41)]) {
      const body = `<!-- bht-reviewer head=${sha} codex=ran -->`;
      expect(reviewerMarkers([{ body, author_association: "OWNER", submitted_at: "x" }])).toEqual([]);
    }
  });

  it("skips a review that is pending or has no submit time, and one with neither a state nor a submit time", () => {
    const body = "<!-- bht-reviewer head=" + "c".repeat(40) + " codex=ran -->";
    const owner = { author_association: "OWNER", body };
    expect(reviewerMarkers([{ ...owner, state: "PENDING", submitted_at: "2026-11-04T10:00:00Z" }])).toEqual([]);
    expect(reviewerMarkers([{ ...owner, state: "pending", submitted_at: "2026-11-04T10:00:00Z" }])).toEqual([]);
    expect(reviewerMarkers([{ ...owner, state: "COMMENTED" }])).toEqual([]);
    expect(reviewerMarkers([{ ...owner, state: "COMMENTED", submitted_at: null, created_at: "2026-11-04T10:00:00Z" }])).toEqual([]);
    expect(reviewerMarkers([{ ...owner, submitted_at: null }])).toEqual([]);
    expect(reviewerMarkers([{ ...owner, state: "COMMENTED", submitted_at: "2026-11-04T10:00:00Z" }]).length).toBe(1);
    expect(reviewerMarkers([{ ...owner }])).toEqual([]);
    expect(reviewerMarkers([{ ...owner, created_at: "2026-11-04T10:00:00Z" }])).toEqual([]);
  });

  it("ignores a marker that is not the body's last line, such as a quoted review", () => {
    expect(
      reviewerMarkers([{ author_association: "OWNER", body: "> <!-- bht-reviewer head=cccccccccccccccccccccccccccccccccccccccc codex=ran -->\nfixed it", submitted_at: "x" }]),
    ).toEqual([]);
    expect(
      reviewerMarkers([{ author_association: "OWNER", body: "<!-- bht-reviewer head=cccccccccccccccccccccccccccccccccccccccc codex=ran -->\n\nthanks", submitted_at: "x" }]),
    ).toEqual([]);
  });

  const marker = "<!-- bht-reviewer head=ffffffffffffffffffffffffffffffffffffffff codex=none -->";
  const footer = "---\n_Generated by [Claude Code](https://claude.ai/code)_";

  it.each([
    `Reviewed ffffffffffffffffffffffffffffffffffffffff against dev\n${marker}\n\n${footer}`,
    `Reviewed ffffffffffffffffffffffffffffffffffffffff against dev\r\n${marker}\r\n\r\n---\r\n_Generated by [Claude Code](https://claude.ai/code)_\r\n`,
    `${marker}\n_Generated by [Claude Code](https://claude.ai/code)_`,
    `${marker}\n\n🤖 Generated with [Claude Code](https://claude.com/claude-code)`,
    `${marker}\n\n---\n_Generated by [Claude Code](https://claude.ai/code/session_01Abc)_`,
    `Reviewed ffffffffffffffffffffffffffffffffffffffff against dev\n\n${footer}\n\n${marker}`,
  ])("accepts a Claude Code footer after the marker, or above it", (body) => {
    expect(reviewerMarkers([{ author_association: "OWNER", body, submitted_at: "x" }]).map((m) => m.head)).toEqual(["ffffffffffffffffffffffffffffffffffffffff"]);
  });

  it("accepts nothing else after the marker, and no marker that shares its line", () => {
    const bodies = [
      `${marker}\n\nthanks\n\n${footer}`,
      `> ${marker}\n\n${footer}`,
      `> ${marker}`,
      `${marker} and more`,
      `${marker}\n\n${footer}\n\n${footer}`,
      `${marker}\n\n---\n_Generated by someone else_`,
    ];
    expect(reviewerMarkers(bodies.map((body) => ({ author_association: "OWNER", body, submitted_at: "x" })))).toEqual([]);
  });

  it("counts a member or collaborator only with write access, and the owner without a lookup", () => {
    const body = "<!-- bht-reviewer head=" + "d".repeat(40) + " codex=ran -->";
    const review = (author_association: string, login: string) => ({ body, author_association, user: { login }, submitted_at: "2026-11-04T10:00:00Z" });
    const writers = new Set(["ann"]);
    expect(reviewerMarkers([review("MEMBER", "Ann")], writers).length).toBe(1);
    expect(reviewerMarkers([review("COLLABORATOR", "ann")], writers).length).toBe(1);
    expect(reviewerMarkers([review("MEMBER", "bob")], writers)).toEqual([]);
    expect(reviewerMarkers([review("COLLABORATOR", "bob")])).toEqual([]);
    expect(reviewerMarkers([{ body, author_association: "MEMBER", submitted_at: "x" }], writers)).toEqual([]);
    expect(reviewerMarkers([review("OWNER", "carl")]).length).toBe(1);
    expect(reviewerMarkers([review("CONTRIBUTOR", "ann")], writers)).toEqual([]);
  });
});

describe("hasWriteAccess", () => {
  it.each([
    [{ permission: "admin" }, true],
    [{ permission: "write" }, true],
    [{ permission: "write", role_name: "maintain" }, true],
    [{ permission: "read", role_name: "maintain" }, true],
    [{ permission: "admin", role_name: "admin" }, true],
    [{ permission: "read", role_name: "triage" }, false],
    [{ permission: "read", role_name: "read" }, false],
    [{ permission: "none" }, false],
    [{}, false],
    [null, false],
    [undefined, false],
  ])("%j is %s", (answer, expected) => {
    expect(hasWriteAccess(answer)).toBe(expected);
  });
});

describe("markerAuthors", () => {
  it("lists only members and collaborators of a posted review that ends in a marker, once each", () => {
    const body = "<!-- bht-reviewer head=" + "e".repeat(40) + " codex=ran -->";
    const at = "2026-11-04T10:00:00Z";
    const authors = markerAuthors([
      { body, author_association: "MEMBER", user: { login: "Ann" }, submitted_at: at },
      { body, author_association: "COLLABORATOR", user: { login: "ann" }, submitted_at: at },
      { body, author_association: "OWNER", user: { login: "carl" }, submitted_at: at },
      { body, author_association: "CONTRIBUTOR", user: { login: "dan" }, submitted_at: at },
      { body: "no marker", author_association: "MEMBER", user: { login: "eve" }, submitted_at: at },
      { body, author_association: "MEMBER", user: { login: "fay" }, state: "PENDING", submitted_at: at },
      { body, author_association: "MEMBER", user: { login: "gus" } },
      { body, author_association: "MEMBER", user: null, submitted_at: at },
    ]);
    expect(authors).toEqual(["ann"]);
  });
});

describe("markerLast", () => {
  const marker = "<!-- bht-reviewer head=ffffffffffffffffffffffffffffffffffffffff codex=none -->";
  const footer = "---\n_Generated by [Claude Code](https://claude.ai/code)_";

  it("moves a footer written after the marker above it", () => {
    const body = markerLast(`Reviewed ffffffffffffffffffffffffffffffffffffffff against dev\n\n${marker}\n\n${footer}\n`);
    expect(body).toBe(`Reviewed ffffffffffffffffffffffffffffffffffffffff against dev\n\n${footer}\n\n${marker}`);
    expect(reviewerMarkers([{ author_association: "OWNER", body, submitted_at: "x" }]).length).toBe(1);
  });

  it("leaves every other body alone", () => {
    const bodies = [`verdict\n${marker}`, `verdict\n\n${footer}`, `> ${marker}\n\n${footer}`, "", marker];
    expect(bodies.map(markerLast)).toEqual(bodies);
  });
});
