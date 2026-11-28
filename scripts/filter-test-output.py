import json, re, sys
try:
    d = json.load(sys.stdin)
except Exception:
    sys.exit(0)
cmd = (d.get("tool_input") or {}).get("command", "") or ""
resp = d.get("tool_response") or {}
if not isinstance(resp, dict):
    sys.exit(0)
if not (re.search(r"\b(vitest|jest|playwright|mocha|pytest|cargo test|go test)\b", cmd)
        or re.search(r"\b(pnpm|npm|yarn|npx|turbo)\b[^|;&]*\btest", cmd)):
    sys.exit(0)
# The user, or an agent, already filtered it.
if "|" in cmd and re.search(r"\|\s*(grep|rg|tail|head|sed|awk|python)", cmd):
    sys.exit(0)
stdout = resp.get("stdout") or ""
stderr = resp.get("stderr") or ""
text = stdout + ("\n" + stderr if stderr else "")
lines = text.splitlines()
if len(lines) <= 120:
    sys.exit(0)
keep_re = re.compile(
    r"(FAIL|✗|✘|×|●|AssertionError|Error:|TypeError|ReferenceError|expected|received|Expected|Received|"
    r"Test Files|Tests\s+\d|Snapshots|Duration|passed|failed|skipped|flaky|timed out|Timeout|"
    r"error TS\d+|\bat .+:\d+:\d+\)?$|^\s*-\s*\[|^\s+\d+\)\s|Unhandled|ELIFECYCLE|exit code|Exit code|✖|⨯|Error\b)",
    re.IGNORECASE)
kept, prev_kept = [], False
for i, line in enumerate(lines):
    hit = bool(keep_re.search(line))
    if hit or (prev_kept and line.strip() and len(kept) < 400):
        kept.append(line)
        prev_kept = hit
    else:
        prev_kept = False
if len(kept) >= len(lines) * 0.8:
    sys.exit(0)
tail = lines[-15:]
body = "\n".join(kept[:400])
summary = "\n".join(tail)
note = f"[bht-team hook: test output trimmed from {len(lines)} lines to the failure lines and the final summary. Re-run with | tail -n 200 if you need the raw log.]"
new_stdout = f"{note}\n\n{body}\n\n--- last lines ---\n{summary}\n"
out = {"hookSpecificOutput": {"hookEventName": "PostToolUse",
       "updatedToolOutput": {"stdout": new_stdout, "stderr": "", "interrupted": bool(resp.get("interrupted", False)), "isImage": False}}}
print(json.dumps(out))
