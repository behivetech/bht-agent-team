#!/usr/bin/env python3
"""Place issues in a GitHub Project (Projects v2) and set its fields, from local and cloud sessions alike.

Projects v2 is GraphQL-only, and the Claude Code cloud proxy rejects GraphQL. So this script tries
GraphQL first (`gh api graphql`, which works locally), and when the proxy refuses it, dispatches the
repo's `bht-project-sync.yml` workflow once for the whole batch over REST, which the proxy allows.
The workflow runs this same script inside GitHub Actions with the `BHT_PROJECT_TOKEN` secret, and
this script waits for that run to finish and reports how it ended.

  project-sync.py --repo owner/name --project OWNER/NUMBER --issue N [--issue N]... [--fields-json '{"Status":"Todo"}']
  project-sync.py --repo owner/name --payload-env VAR --no-dispatch --quiet      (the workflow's call)

The payload names only the project (owner and number), issue numbers and field values: no node ids,
no tokens. Output is one JSON object on stdout. Errors go to stderr with node ids masked, exit 1.
With --quiet (public Actions logs) an error is only its category, as a workflow annotation, so the
dispatching session can read why a run failed without the log holding a project or field name.
Nothing here prints a token, a project id or an item id.
"""
import argparse, datetime, json, math, os, re, subprocess, sys, time, uuid

WORKFLOW = "bht-project-sync.yml"
CALL_TIMEOUT = 60
# The bht-cli server kills this script at 300 s (PROJECT_TIMEOUT_MS). The whole run, the issue checks,
# the dispatch and the wait, fits in BUDGET from the start, leaving room for one last call of
# CALL_TIMEOUT, so a dispatched run is reported on and never cut off as a failure.
BUDGET = 230
STARTED = time.monotonic()
NUMBER = re.compile(r"-?(?:\d+\.?\d*|\.\d+)(?:[eE][-+]?\d+)?")
MAX_ISSUES = 100
MAX_FIELDS = 20
BATCH = 25  # aliased mutations per GraphQL request
OWNER = re.compile(r"^[A-Za-z0-9](?:[A-Za-z0-9-]{0,38})$")
# Each component needs a non-dot character: `..` or `.` would be normalized out of the API path
# (the same rule as the server's mcp/src/repo.ts).
SLUG = re.compile(r"^(?=[^/]*[A-Za-z0-9_-])[A-Za-z0-9_.-]+/(?=[^/]*[A-Za-z0-9_-])[A-Za-z0-9_.-]+$")
# Global node ids look like I_kwDOAbc123, PVT_kwHO..., PVTI_lADO...; never echo one.
NODE_ID = re.compile(r"\b[A-Z]{1,6}_[a-z][A-Za-z0-9_-]{5,}")
BLOCKED = re.compile(r"GraphQL is not available", re.I)
STATUS = re.compile(r"\bHTTP (\d{3})\b")
GUIDE = "setup-guides: github.md"

# Failure categories. In --quiet mode only the category is printed; the dispatching session turns it
# back into one of these sentences.
KINDS = {
    "payload": "the workflow refused the request's shape",
    "token": f"the BHT_PROJECT_TOKEN repo secret is missing, expired or lacks Projects access ({GUIDE}, part E)",
    "project": f"the workflow's token can't see that Project: check the number, and the token's Projects access ({GUIDE}, part E)",
    "field": "the Project has no field by one of those names",
    "value": "a value doesn't fit its field (an unknown option or iteration, or not a number or date)",
    "issue": "one of the issue numbers wasn't found in the repo",
    "graphql": "GitHub refused a Project write",
    "github": "a GitHub call failed inside the workflow",
}

PROJECT_QUERY = """
query($login: String!, $number: Int!) {
  repositoryOwner(login: $login) {
    ... on ProjectV2Owner {
      projectV2(number: $number) {
        id
        fields(first: 100) {
          nodes {
            ... on ProjectV2Field { id name dataType }
            ... on ProjectV2SingleSelectField { id name dataType options { id name } }
            ... on ProjectV2IterationField {
              id name dataType
              configuration { iterations { id title } completedIterations { id title } }
            }
          }
        }
      }
    }
  }
}"""


class Blocked(Exception):
    """The session's proxy refuses GraphQL: dispatch the workflow instead."""


class Failure(Exception):
    def __init__(self, message, kind="github", status=None):
        super().__init__(message)
        self.kind = kind
        self.status = status


def mask(text):
    return NODE_ID.sub("<id>", str(text))


def run(cmd, stdin=None):
    try:
        return subprocess.run(cmd, input=stdin, capture_output=True, text=True, timeout=CALL_TIMEOUT)
    except subprocess.TimeoutExpired:
        return subprocess.CompletedProcess(cmd, 124, "", "timed out")


def http_status(text):
    m = STATUS.search(text or "")
    return int(m.group(1)) if m else None


def rest(method, path, body=None):
    cmd = ["gh", "api", "-X", method, path, "-H", "Accept: application/vnd.github+json"]
    if body is not None:
        cmd += ["--input", "-"]
    r = run(cmd, json.dumps(body) if body is not None else None)
    if r.returncode != 0:
        detail = (r.stderr or r.stdout).strip()
        status = http_status(detail)
        kind = "token" if status == 401 else "github"
        raise Failure(f"GitHub {method} {path} failed: {mask(detail)[:300]}", kind, status)
    return json.loads(r.stdout) if r.stdout.strip() else None


def graphql(query, variables, partial=False):
    """Returns data. With partial=True, returns (data, errors) when GitHub answered with both."""
    # The query and variables go on stdin, so nothing lands on a command line or in a process list.
    r = run(["gh", "api", "graphql", "--input", "-"], json.dumps({"query": query, "variables": variables}))
    out = (r.stderr or "") + (r.stdout or "")
    if r.returncode != 0 and BLOCKED.search(out):
        raise Blocked()
    data = None
    try:
        data = json.loads(r.stdout) if r.stdout.strip() else None
    except ValueError:
        data = None
    errors = (data or {}).get("errors")
    if partial and errors and (data or {}).get("data"):
        return data["data"], errors
    if r.returncode != 0 or not data or errors:
        errors = errors or [{"message": out.strip()}]
        status = http_status(out)
        kind = "token" if status == 401 or "Bad credentials" in out else "graphql"
        if any(e.get("type") == "NOT_FOUND" for e in errors):
            kind = "project"
        raise Failure("GraphQL: " + mask("; ".join(e.get("message", "") for e in errors))[:500], kind, status)
    return (data["data"], []) if partial else data["data"]


def check_payload(p):
    """The payload crosses a trust boundary (a dispatch input): accept only its exact shape."""
    if not isinstance(p, dict) or set(p) - {"project", "issues", "fields"}:
        raise Failure("payload must be an object with project, issues and fields", "payload")
    project = p.get("project")
    if not isinstance(project, dict) or set(project) != {"owner", "number"}:
        raise Failure("payload.project must be {owner, number}", "payload")
    if not isinstance(project["owner"], str) or not OWNER.fullmatch(project["owner"]):
        raise Failure("payload.project.owner is not a GitHub login", "payload")
    if type(project["number"]) is not int or not 0 < project["number"] < 10**7:
        raise Failure("payload.project.number must be a positive integer", "payload")
    issues = p.get("issues")
    if not isinstance(issues, list) or not 0 < len(issues) <= MAX_ISSUES or any(type(n) is not int or n <= 0 for n in issues):
        raise Failure(f"payload.issues must be 1 to {MAX_ISSUES} issue numbers", "payload")
    fields = p.get("fields", {})
    if not isinstance(fields, dict) or len(fields) > MAX_FIELDS:
        raise Failure(f"payload.fields must be an object of at most {MAX_FIELDS} fields", "payload")
    for name, value in fields.items():
        if not isinstance(name, str) or not 0 < len(name.strip()) <= 100 or not isinstance(value, str) or len(value) > 1000:
            raise Failure("each field must be a name of at most 100 characters and a text value of at most 1000", "payload")
    return {"project": project, "issues": list(dict.fromkeys(issues)), "fields": fields}


def field_value(field, raw):
    kind = field.get("dataType")
    name = field.get("name")
    if kind == "TEXT":
        return {"text": raw}
    if kind == "NUMBER":
        number = float(raw) if NUMBER.fullmatch(raw) else None
        if number is None or not math.isfinite(number):
            raise Failure(f'field "{name}" takes a number, not "{raw}"', "value")
        return {"number": number}
    if kind == "DATE":
        try:
            valid = re.fullmatch(r"\d{4}-\d{2}-\d{2}", raw) and datetime.date.fromisoformat(raw)
        except ValueError:
            valid = False
        if not valid:
            raise Failure(f'field "{name}" takes a date as YYYY-MM-DD, not "{raw}"', "value")
        return {"date": raw}
    if kind == "SINGLE_SELECT":
        for option in field.get("options", []):
            if option["name"].strip().lower() == raw.strip().lower():
                return {"singleSelectOptionId": option["id"]}
        names = ", ".join(o["name"] for o in field.get("options", []))
        raise Failure(f'field "{name}" has no option "{raw}" (options: {names})', "value")
    if kind == "ITERATION":
        config = field.get("configuration") or {}
        for it in (config.get("iterations") or []) + (config.get("completedIterations") or []):
            if it["title"].strip().lower() == raw.strip().lower():
                return {"iterationId": it["id"]}
        raise Failure(f'field "{name}" has no iteration "{raw}"', "value")
    raise Failure(f'field "{name}" is a {kind} field, which this tool cannot set', "field")


def resolve_issues(repo, numbers):
    """Every issue's node id, over REST, before anything is written or dispatched."""
    ids = []
    for n in numbers:
        try:
            ids.append(rest("GET", f"repos/{repo}/issues/{n}")["node_id"])
        except Failure as e:
            if e.status in (404, 410):
                raise Failure(f"issue #{n} was not found in {repo}", "issue", e.status)
            raise
    return ids


def chunks(items, size=BATCH):
    return [items[i:i + size] for i in range(0, len(items), size)]


def add_items(project_id, contents):
    """Adds the issues in aliased batches. Returns item ids in order; on a failure, says how far it got."""
    items = []
    for batch in chunks(contents):
        decls = ", ".join(f"$c{i}: ID!" for i in range(len(batch)))
        body = "\n".join(f"  a{i}: addProjectV2ItemById(input: {{projectId: $p, contentId: $c{i}}}) {{ item {{ id }} }}"
                         for i in range(len(batch)))
        variables = {"p": project_id, **{f"c{i}": c for i, c in enumerate(batch)}}
        try:
            data, errors = graphql(f"mutation($p: ID!, {decls}) {{\n{body}\n}}", variables, partial=True)
        except Failure as e:
            raise Failure(f"added {len(items)} of {len(contents)} issues, then: {e}", e.kind, e.status)
        done = [((data.get(f"a{i}") or {}).get("item") or {}).get("id") for i in range(len(batch))]
        items += [d for d in done if d]
        if errors or not all(done):
            raise Failure(f"added {len(items)} of {len(contents)} issues, then GraphQL: "
                          + mask("; ".join(e.get("message", "") for e in errors))[:300], "graphql")
    return items


def set_fields(project_id, items, values):
    """Sets every (item, field) pair in aliased batches. Returns the count; on a failure, says how far it got."""
    pairs = [(item, field_id, value) for item in items for _, field_id, value in values]
    done_count = 0
    for batch in chunks(pairs):
        decls = ", ".join(f"$i{i}: ID!, $f{i}: ID!, $v{i}: ProjectV2FieldValue!" for i in range(len(batch)))
        body = "\n".join(f"  s{i}: updateProjectV2ItemFieldValue(input: {{projectId: $p, itemId: $i{i}, fieldId: $f{i}, value: $v{i}}}) {{ projectV2Item {{ id }} }}"
                         for i in range(len(batch)))
        variables = {"p": project_id}
        for i, (item, field_id, value) in enumerate(batch):
            variables.update({f"i{i}": item, f"f{i}": field_id, f"v{i}": value})
        try:
            data, errors = graphql(f"mutation($p: ID!, {decls}) {{\n{body}\n}}", variables, partial=True)
        except Failure as e:
            raise Failure(f"set {done_count} of {len(pairs)} field values, then: {e}", e.kind, e.status)
        ok = [bool(data.get(f"s{i}")) for i in range(len(batch))]
        done_count += sum(ok)
        if errors or not all(ok):
            raise Failure(f"set {done_count} of {len(pairs)} field values, then GraphQL: "
                          + mask("; ".join(e.get("message", "") for e in errors))[:300], "graphql")
    return done_count


def apply(repo, payload):
    """Add every issue to the Project and set the fields, over GraphQL. Raises Blocked in the cloud."""
    owner, number = payload["project"]["owner"], payload["project"]["number"]
    # The first GraphQL call doubles as the probe: in the cloud it raises Blocked before any write.
    data = graphql(PROJECT_QUERY, {"login": owner, "number": number})
    project = ((data or {}).get("repositoryOwner") or {}).get("projectV2")
    if not project:
        raise Failure(f"no Project {owner}/{number} visible to this token (check the number, and the token's Projects access: {GUIDE}, part B or E)", "project")
    by_name = {f["name"].strip().lower(): f for f in project["fields"]["nodes"] if f and f.get("name")}
    values = []
    for name, raw in payload["fields"].items():
        field = by_name.get(name.strip().lower())
        if not field:
            raise Failure(f'the Project has no field "{name}" (fields: {", ".join(sorted(f["name"] for f in by_name.values()))})', "field")
        values.append((field["name"], field["id"], field_value(field, raw)))
    # Resolve every issue before the first write, so a typo in one number changes nothing.
    contents = resolve_issues(repo, payload["issues"])
    items = add_items(project["id"], contents)
    set_fields(project["id"], items, values)
    return {"via": "graphql", "project": f"{owner}/{number}", "added": len(items), "fieldsSet": [v[0] for v in values]}


def run_failure_kind(repo, run_id):
    """The category the workflow's own --quiet call annotated, read back over REST; None if there is none."""
    jobs = (rest("GET", f"repos/{repo}/actions/runs/{run_id}/jobs") or {}).get("jobs", [])
    for job in jobs:
        check = (job.get("check_run_url") or "").rstrip("/").rsplit("/", 1)[-1]
        if not check.isdigit():
            continue
        for note in rest("GET", f"repos/{repo}/check-runs/{check}/annotations") or []:
            m = re.search(r"project-sync: ([a-z]+)\b", note.get("message") or "")
            if m and m.group(1) in KINDS:
                return m.group(1)
    return None


def dispatch(repo, payload, wait_seconds=180, poll=5):
    """One workflow_dispatch for the whole batch; waits for the run to finish and reports how it ended."""
    # The workflow would fail on a wrong issue number too, but here it can name which one.
    resolve_issues(repo, payload["issues"])
    request_id = uuid.uuid4().hex[:12]
    base = rest("GET", f"repos/{repo}")["default_branch"]
    # Nothing is written before the dispatch, so running out of time here is safe to report and retry.
    if time.monotonic() > STARTED + BUDGET - 2 * CALL_TIMEOUT:
        raise Failure("checking the issues took too long, so nothing was dispatched or written; try again, or a smaller batch", "github")
    try:
        rest("POST", f"repos/{repo}/actions/workflows/{WORKFLOW}/dispatches",
             {"ref": base, "inputs": {"request_id": request_id, "payload": json.dumps(payload, separators=(",", ":"))}})
    except Failure as e:
        if e.status == 404:
            raise Failure(f".github/workflows/{WORKFLOW} is not on {base} in {repo}. Whether to add the sync workflow is the owner's decision, so do not add it yourself: tell the owner and ask. If the owner agrees, they add it (and the BHT_PROJECT_TOKEN secret) by following {GUIDE}, part E", "github", 404)
        raise
    project = f'{payload["project"]["owner"]}/{payload["project"]["number"]}'
    result = {"via": "workflow", "project": project, "issues": len(payload["issues"]), "requestId": request_id,
              "runId": None, "runUrl": None}
    deadline = min(time.monotonic() + wait_seconds, STARTED + BUDGET)
    wait_seconds = max(0, round(deadline - time.monotonic()))
    found = None
    while time.monotonic() < deadline:
        time.sleep(poll)
        if found is None:
            runs = rest("GET", f"repos/{repo}/actions/workflows/{WORKFLOW}/runs?event=workflow_dispatch&per_page=20") or {}
            found = next((r for r in runs.get("workflow_runs", []) if request_id in (r.get("display_title") or "")), None)
            if found is None:
                continue
            result["runId"], result["runUrl"] = found["id"], found.get("html_url")
        else:
            found = rest("GET", f"repos/{repo}/actions/runs/{found['id']}") or found
        if found.get("status") == "completed":
            break
    if found is None:
        result["note"] = f"not yet confirmed: dispatched, but the run did not show within {wait_seconds}s. Look for the run named 'project sync {request_id}'."
        return result
    if found.get("status") != "completed":
        result["note"] = f"not yet confirmed: the run was still {found.get('status') or 'queued'} after {wait_seconds}s."
        return result
    result["conclusion"] = found.get("conclusion")
    if result["conclusion"] == "success":
        result["added"] = len(payload["issues"])
        result["fieldsSet"] = list(payload["fields"])
        return result
    try:
        kind = run_failure_kind(repo, found["id"]) or "github"
    except Failure:
        kind = "github"  # the run's own result still stands when its annotations can't be read
    raise Failure(f"the Project sync run ended {result['conclusion']}: {KINDS[kind]}. Run: {result['runUrl']}", kind)


def parse_args(argv):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--repo", required=True, help="owner/name of the repo the issues are in")
    ap.add_argument("--project", help="OWNER/NUMBER of the Project, e.g. acme/3")
    ap.add_argument("--issue", type=int, action="append", default=[], help="an issue number; repeat for a batch")
    ap.add_argument("--fields-json", help='a JSON object of field name to value, set on every issue, e.g. {"Status":"Todo"}')
    ap.add_argument("--payload-env", help="read the whole request as JSON from this environment variable")
    ap.add_argument("--no-dispatch", action="store_true", help="never fall back to the workflow (the workflow's own call)")
    ap.add_argument("--quiet", action="store_true", help="print counts only, and errors as their category only (public logs)")
    return ap.parse_args(argv)


def build_payload(args):
    if args.payload_env:
        raw = os.environ.get(args.payload_env, "")
        try:
            return check_payload(json.loads(raw))
        except ValueError:
            raise Failure(f"${args.payload_env} is not valid JSON", "payload")
    m = re.fullmatch(r"([^/]+)/(\d+)", args.project or "")
    if not m:
        raise Failure("--project must be OWNER/NUMBER, e.g. acme/3 (the number is in the Project's address)", "payload")
    fields = {}
    if args.fields_json:
        try:
            fields = json.loads(args.fields_json)
        except ValueError:
            raise Failure("--fields-json is not valid JSON", "payload")
    return check_payload({"project": {"owner": m.group(1), "number": int(m.group(2))}, "issues": args.issue, "fields": fields})


def main(argv=None):
    args = parse_args(argv)
    try:
        if not SLUG.fullmatch(args.repo):
            raise Failure(f"--repo must be owner/name, not {args.repo!r}", "payload")
        payload = build_payload(args)
        if args.payload_env and not os.environ.get("GH_TOKEN"):
            raise Failure(f"GH_TOKEN is empty: the BHT_PROJECT_TOKEN repo secret is missing ({GUIDE}, part E)", "token")
        try:
            result = apply(args.repo, payload)
        except Blocked:
            if args.no_dispatch:
                raise Failure("GraphQL is refused here and --no-dispatch is set", "graphql")
            result = dispatch(args.repo, payload)
    except Failure as e:
        if args.quiet:
            # A workflow command, so the category becomes a check-run annotation the session can read.
            print(f"::error title=project-sync::project-sync: {e.kind}")
            print(f"project-sync: {e.kind}", file=sys.stderr)
        else:
            print(f"project-sync: {mask(e)}", file=sys.stderr)
        return 1
    if args.quiet:
        result = {"via": result["via"], "added": result.get("added", 0), "fields": len(payload["fields"])}
    print(json.dumps(result))
    return 0


if __name__ == "__main__":
    sys.exit(main())
