import { execFileSync } from "node:child_process";
import { chmodSync, mkdtempSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { github } from "./github.js";
import { checkLabels } from "./guards.js";
import { issueLabels } from "./tools/issues.js";
import { repoSlug } from "./repo.js";
import { checkProjectOwner } from "./tools/projects.js";

const saved = { dir: process.env.CLAUDE_PROJECT_DIR, path: process.env.PATH, allow: process.env.BHT_CLI_ALLOWED_PROJECT_OWNERS, token: process.env.GH_TOKEN };
afterEach(() => {
  process.env.CLAUDE_PROJECT_DIR = saved.dir;
  process.env.PATH = saved.path;
  for (const [key, value] of [["BHT_CLI_ALLOWED_PROJECT_OWNERS", saved.allow], ["GH_TOKEN", saved.token]] as const) {
    if (value === undefined) delete process.env[key];
    else process.env[key] = value;
  }
  vi.unstubAllGlobals();
});

function checkoutWithOrigin(url: string): void {
  const dir = mkdtempSync(join(tmpdir(), "bht-origin-"));
  execFileSync("git", ["init", "-q", dir]);
  execFileSync("git", ["remote", "add", "origin", url], { cwd: dir });
  process.env.CLAUDE_PROJECT_DIR = dir;
}

describe("look-alike gate labels", () => {
  it.each(["design-approved\u200b", "design\u2010approved", "design\u2011approved", "design-approved\u00a0", "design-\u00adapproved", "ｄｅｓｉｇｎ-approved", "contract\u2212approved", "design-approved\u2060"])(
    "refuses %j",
    (label) => {
      expect(() => checkLabels([label], [])).toThrow(/Only a human/);
      expect(() => checkLabels([], [label])).toThrow(/Only a human/);
    },
  );
  it("still lets an ordinary label through, emoji included", () => {
    expect(() => checkLabels(["in-review", "🐝 bee", "design-approvals"], [])).not.toThrow();
  });
});

describe("origin parsing", () => {
  it.each([
    ["https://github.com/Acme/Widgets.git", "Acme/Widgets"],
    [`https://user:tok${"@"}github.com/acme/widgets`, "acme/widgets"],
    ["git@github.com:acme/widgets.git", "acme/widgets"],
    ["ssh://git@github.com/acme/widgets", "acme/widgets"],
  ])("reads %s", (url, slug) => {
    checkoutWithOrigin(url);
    expect(repoSlug()).toBe(slug);
  });

  it.each([
    "https://gitlab.com/github.com/o/r",
    "https://evil.example/github.com/o/r.git",
    "git@gitlab.com:github.com/o/r.git",
    "https://github.com.evil.example/o/r",
    "https://evil.example/x?github.com/o/r",
  ])("does not read %s as a GitHub origin", (url) => {
    checkoutWithOrigin(url);
    expect(() => repoSlug()).toThrow(/Not a GitHub repo slug/);
  });

  function stubSsh(hostname: string): void {
    const bin = mkdtempSync(join(tmpdir(), "bht-ssh-"));
    const file = join(bin, "ssh");
    writeFileSync(file, `#!/bin/sh\n[ "$1" = -G ] || exit 2\necho "host $2"\necho "hostname ${hostname}"\n`);
    chmodSync(file, 0o755);
    process.env.PATH = `${bin}:${saved.path}`;
  }

  it("accepts an ssh host alias that ssh -G resolves to github.com, and no other", () => {
    stubSsh("github.com");
    checkoutWithOrigin("git@work-gh:acme/widgets.git");
    expect(repoSlug()).toBe("acme/widgets");
    checkoutWithOrigin("ssh://git@work-gh2/acme/widgets");
    expect(repoSlug()).toBe("acme/widgets");
    stubSsh("gitlab.com");
    checkoutWithOrigin("git@other-host:acme/widgets.git");
    expect(() => repoSlug()).toThrow(/Not a GitHub repo slug/);
  });

  it("fails closed when ssh errors", () => {
    const bin = mkdtempSync(join(tmpdir(), "bht-ssh-"));
    writeFileSync(join(bin, "ssh"), "#!/bin/sh\nexit 255\n");
    chmodSync(join(bin, "ssh"), 0o755);
    process.env.PATH = `${bin}:${saved.path}`;
    checkoutWithOrigin("git@broken-alias:acme/widgets.git");
    expect(() => repoSlug()).toThrow(/Not a GitHub repo slug/);
  });
});

describe("checkProjectOwner", () => {
  const viewer = (login: string) => async () => login;
  beforeEach(() => delete process.env.BHT_CLI_ALLOWED_PROJECT_OWNERS);

  it("accepts the repo's owner or the signed-in user, in any case", async () => {
    await expect(checkProjectOwner("Acme/3", "acme/widgets", viewer("nobody"))).resolves.toBeUndefined();
    await expect(checkProjectOwner("jane/3", "acme/widgets", viewer("Jane"))).resolves.toBeUndefined();
  });
  it("refuses another owner unless listed", async () => {
    await expect(checkProjectOwner("victim/3", "acme/widgets", viewer("jane"))).rejects.toThrow(/BHT_CLI_ALLOWED_PROJECT_OWNERS/);
    await expect(checkProjectOwner("victim/3", "acme/widgets", async () => Promise.reject(new Error("403")))).rejects.toThrow(/neither/);
    process.env.BHT_CLI_ALLOWED_PROJECT_OWNERS = "Victim, other";
    await expect(checkProjectOwner("victim/3", "acme/widgets", viewer("jane"))).resolves.toBeUndefined();
  });
});

describe("redirects", () => {
  it("are errors, never followed", async () => {
    process.env.GH_TOKEN = "t";
    const fetchMock = vi.fn(async (_url: string, _init?: object) => new Response("", { status: 301, headers: { location: "https://api.github.com/repositories/1/issues" } }));
    vi.stubGlobal("fetch", fetchMock);
    await expect(github("GET", "repos/o/r/issues/1")).rejects.toThrow(/redirected \(301\)/);
    expect(fetchMock.mock.calls[0]?.[1]).toMatchObject({ redirect: "manual" });
  });
});

describe("issueLabels removal", () => {
  function api(deleteReply: Response): void {
    process.env.GH_TOKEN = "t";
    vi.stubGlobal(
      "fetch",
      vi.fn(async (_url: string, init?: { method?: string }) =>
        init?.method === "DELETE" ? deleteReply : new Response(JSON.stringify({ labels: [{ name: "bug" }] }), { status: 200 }),
      ),
    );
    checkoutWithOrigin("https://github.com/acme/widgets.git");
  }
  const notFound = (message: string) => new Response(JSON.stringify({ message }), { status: 404 });

  it("treats only a missing label as fine", async () => {
    api(notFound("Label does not exist"));
    await expect(issueLabels(1, [], ["gone"])).resolves.toBeDefined();
  });
  it("fails on any other 404, such as a missing issue or repo", async () => {
    api(notFound("Not Found"));
    await expect(issueLabels(1, [], ["gone"])).rejects.toThrow(/returned 404/);
    api(notFound("Issue not found"));
    await expect(issueLabels(1, [], ["gone"])).rejects.toThrow(/returned 404/);
  });
});
