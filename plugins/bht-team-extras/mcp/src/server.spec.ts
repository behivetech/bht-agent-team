import { spawn } from "node:child_process";
import { existsSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";
import { describe, expect, it } from "vitest";

const MCP_DIR = join(dirname(fileURLToPath(import.meta.url)), "..");
const LAUNCHER = join(MCP_DIR, "bin", "bht-cli.sh");
const BUNDLE = join(MCP_DIR, "dist", "index.js");

function exchange(messages: object[]): Promise<Array<{ id: number; result?: any; error?: any }>> {
  return new Promise((resolve) => {
    // A bare PATH, as some sessions start with: the launcher must still find node.
    const child = spawn("bash", [LAUNCHER], { env: { ...process.env, PATH: "/usr/bin:/bin" } });
    let out = "";
    child.stdout.on("data", (chunk) => {
      out += chunk;
    });
    for (const message of messages) child.stdin.write(`${JSON.stringify(message)}\n`);
    setTimeout(() => {
      child.kill();
      resolve(out.split("\n").filter(Boolean).map((line) => JSON.parse(line)));
    }, 2500);
  });
}

describe.skipIf(!existsSync(BUNDLE))("the built server over stdio", () => {
  it("starts from the launcher, lists the tools, and refuses a gate label before any network call", async () => {
    const replies = await exchange([
      { jsonrpc: "2.0", id: 1, method: "initialize", params: { protocolVersion: "2025-06-18", capabilities: {}, clientInfo: { name: "spec", version: "0" } } },
      { jsonrpc: "2.0", method: "notifications/initialized" },
      { jsonrpc: "2.0", id: 2, method: "tools/list" },
      { jsonrpc: "2.0", id: 3, method: "tools/call", params: { name: "issue_labels", arguments: { issue: 1, add: ["design-approved"], repo: "o/r" } } },
      { jsonrpc: "2.0", id: 4, method: "tools/call", params: { name: "pr_diff", arguments: { pr: "one" } } },
      { jsonrpc: "2.0", id: 5, method: "tools/call", params: { name: "issue_read", arguments: { issue: 1, repo: "not-the-origin/elsewhere" } } },
    ]);
    const byId = new Map(replies.map((r) => [r.id, r]));
    expect(byId.get(1)?.result.serverInfo.name).toBe("bht-cli");
    const names = byId.get(2)?.result.tools.map((t: { name: string }) => t.name);
    expect(names).toEqual(
      expect.arrayContaining(["pr_context", "pr_diff", "pr_alerts", "thread_read", "post_review", "issue_labels", "codex_review", "repo_profile", "project_add_item", "project_set_field"]),
    );
    expect(names).toHaveLength(15);
    expect(byId.get(3)?.result.isError).toBe(true);
    expect(byId.get(3)?.result.content[0].text).toMatch(/Only a human/);
    expect(byId.get(4)?.result?.isError ?? byId.get(4)?.error).toBeTruthy();
    expect(byId.get(5)?.result.isError).toBe(true);
    expect(byId.get(5)?.result.content[0].text).toMatch(/only on the checkout's own repo/);
    expect(byId.get(3)?.result.content[0].text).not.toMatch(/gh issue edit|gh api/);
  }, 10_000);
});
