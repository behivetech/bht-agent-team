"""Detect a repo's profile and compare it with `.claude/bht-profile.json`.

Usage: repo-profile.py <check|write> [<repo dir>]
  check  prints JSON: the stored profile, what detection found, keys missing from the profile,
         drift (stored value differs from detection), and suggestions for the owner to confirm.
  write  fills in only the missing keys of a version 1 profile. It never creates a profile (the
         setup-project skill writes one, version 2, on the owner's yes), never touches a version 2
         one, and never overwrites a stored value: the owner's answers win, and drift is reported, not "fixed".
Repo-agnostic: everything comes from the repo's own files and git remote.
"""
import json, os, re, subprocess, sys

PROFILE = ".claude/bht-profile.json"
VENDOR_PACKAGES = [
    (r"^@clerk/", "Clerk"), (r"^@neondatabase/|^@prisma/adapter-neon$", "Neon"), (r"^@vercel/(analytics|speed-insights)", "Vercel Analytics"),
    (r"^@sentry/", "Sentry"), (r"^stripe$|^@stripe/", "Stripe"), (r"^@sendgrid/", "SendGrid"), (r"^resend$", "Resend"),
    (r"^postmark$", "Postmark"), (r"^twilio$", "Twilio"), (r"^posthog-|^@posthog/", "PostHog"),
    (r"^@segment/", "Segment"), (r"^mixpanel", "Mixpanel"), (r"^openai$|^@openai/", "OpenAI"),
    (r"^@anthropic-ai/", "Anthropic"), (r"^@supabase/", "Supabase"), (r"^firebase", "Firebase"),
    (r"^@aws-sdk/", "AWS"), (r"^@google-cloud/", "Google Cloud"), (r"^@upstash/", "Upstash"),
]
FIELD_LINE = re.compile(r"^\s+(\w+)\s+\w")
# Matched against the field name's camelCase/snake_case words, so "description" never hits "ip".
PERSONAL_WORDS = {"email", "phone", "mobile", "first", "last", "full", "address", "street", "city", "zip",
                  "postal", "birth", "dob", "birthday", "ssn", "passport", "license", "ip", "location", "lat",
                  "lng", "latitude", "longitude", "notes", "avatar", "photo", "gender", "health", "diagnosis",
                  "insurance", "medical", "guest", "contact"}
SCRIPT_KEYS = {
    "dev": ["dev"], "test": ["test"], "lint": ["lint"], "typecheck": ["check-types", "typecheck", "type-check"],
    "format": ["format:check", "check:format", "prettier:check"],
    "e2e": ["test:e2e", "e2e"], "verify": ["verify"], "build": ["build"],
}


SKIP_DIRS = {"node_modules", ".git", ".next", ".turbo", ".astro", ".vercel", ".svelte-kit", "dist", "build",
             "coverage", "out", ".cache", ".pnpm-store", "vendor", ".venv", "__pycache__"}


def walk(root, match):
    """Repo files whose name satisfies `match`, never descending into dependencies or build output."""
    found = []
    for current, dirs, files in os.walk(root):
        dirs[:] = [d for d in dirs if d not in SKIP_DIRS]
        found.extend(os.path.join(current, f) for f in files if match(f))
    return found


def git(root, *args):
    r = subprocess.run(["git", "-C", root, *args], capture_output=True, text=True)
    return r.stdout.strip() if r.returncode == 0 else ""


def read_json(path, strict=False):
    """None when the file is absent or, unless `strict`, malformed. The profile is read strictly:
    a malformed profile stops the run so `write` never replaces owner answers with defaults."""
    try:
        with open(path) as f:
            return json.load(f)
    except OSError:
        return None
    except ValueError as e:
        if strict:
            sys.exit(f"{path} is not valid JSON ({e}); fix it by hand, nothing was written")
        return None


def package_manager(root, pkg):
    declared = (pkg or {}).get("packageManager", "")
    for pm in ("pnpm", "yarn", "npm", "bun"):
        if declared.startswith(pm):
            return pm
    locks = {"pnpm-lock.yaml": "pnpm", "yarn.lock": "yarn", "bun.lockb": "bun", "package-lock.json": "npm"}
    found = next((pm for lock, pm in locks.items() if os.path.exists(os.path.join(root, lock))), None)
    # A repo with neither a manifest nor a lockfile is not a Node repo; inventing `npm install` misleads.
    return found or ("npm" if pkg is not None else None)


def one_package_test(pm, is_workspace):
    patterns = {"pnpm": "pnpm --filter {pkg} test", "yarn": "yarn workspace {pkg} test",
                "npm": "npm test -w {pkg}", "bun": "bun --filter {pkg} test"}
    return patterns.get(pm) if is_workspace else None


def detect_commands(root, pkg, pm):
    if not pm:
        return {}
    scripts = (pkg or {}).get("scripts", {})
    run = "npm run" if pm == "npm" else pm
    commands = {"install": f"{pm} install"}
    for key, names in SCRIPT_KEYS.items():
        name = next((n for n in names if n in scripts), None)
        if name:
            commands[key] = f"{pm} test" if name == "test" and pm != "npm" else f"{run} {name}"
    is_workspace = os.path.exists(os.path.join(root, "pnpm-workspace.yaml")) or "workspaces" in (pkg or {})
    test_one = one_package_test(pm, is_workspace)
    if test_one and "test" in scripts:
        commands["testOne"] = test_one
    return commands


def detect_branches(root):
    head = git(root, "symbolic-ref", "--short", "refs/remotes/origin/HEAD")
    default = head.split("/", 1)[1] if "/" in head else "main"
    return {"base": default, "production": default}


def detect_e2e(root):
    configs = walk(root, lambda f: f.startswith("playwright.config."))
    if not configs:
        return None
    text = "".join(open(c, errors="replace").read() for c in configs[:5])
    envs = re.findall(r"process\.env\.([A-Z0-9_]*URL[A-Z0-9_]*)", text)
    return {"baseUrlEnv": envs[0]} if envs else None


PLOPFILES = ("plopfile.js", "plopfile.cjs", "plopfile.mjs", "plopfile.ts", "plopfile.cts", "plopfile.mts")
# Where plop generators are registered when the plopfile loads them from folders instead of naming them itself.
GENERATOR_DIRS = (("scripts", "generators"), ("generators",), ("plop", "generators"), ("turbo", "generators"))
SET_GENERATOR = re.compile(r"""setGenerator\(\s*["'`]([A-Za-z0-9_:.-]+)["'`]""")


def plop_generator_names(root):
    """Generator names from a root plopfile: every `setGenerator("<name>", ...)` in it and in the generator
    folders beside it. Sorted, no duplicates; empty when the repo has no plopfile."""
    plopfile = next((os.path.join(root, f) for f in PLOPFILES if os.path.isfile(os.path.join(root, f))), None)
    names = set()
    if plopfile:
        sources = [plopfile]
        for parts in GENERATOR_DIRS:
            folder = os.path.join(root, *parts)
            if os.path.isdir(folder):
                sources.extend(walk(folder, lambda f: f.rsplit(".", 1)[-1] in ("js", "cjs", "mjs", "ts", "cts", "mts")))
        for path in sources:
            try:
                with open(path, errors="replace") as f:
                    names.update(SET_GENERATOR.findall(f.read()))
            except OSError:
                pass
    return sorted(names)


def detect_generators(root, pkg, pm):
    scripts = (pkg or {}).get("scripts", {})
    run = "npm run" if pm == "npm" else pm
    named = [name for name in scripts if name.startswith("gen:")]
    gens = [{"creates": name.split(":", 1)[-1], "command": f"{run} {name}"} for name in named]
    if not named:
        # No `gen:*` scripts: read the plop config's own generator names, run through the `gen` script
        # when there is one and through plop directly otherwise.
        if "gen" in scripts:
            prefix = "npm run gen --" if pm == "npm" else f"{pm} gen"
        else:
            prefix = "npx plop" if pm in ("npm", None) else f"{pm} exec plop"
        gens = [{"creates": name, "command": f"{prefix} {name}"} for name in plop_generator_names(root)]
        if not gens and "gen" in scripts:
            gens = [{"creates": "see the generator list", "command": f"{run} gen"}]
    return gens or None


def all_dependencies(root):
    deps = set()
    for path in walk(root, lambda f: f == "package.json"):
        pkg = read_json(path) or {}
        for key in ("dependencies", "devDependencies", "peerDependencies"):
            deps.update((pkg.get(key) or {}).keys())
    return deps


def suggest_vendors(root):
    deps = all_dependencies(root)
    found = {name for pattern, name in VENDOR_PACKAGES for d in deps if re.search(pattern, d)}
    if walk(root, lambda f: f == "vercel.json"):
        found.add("Vercel")
    return sorted(found)


def suggest_personal_fields(root):
    fields = []
    for path in walk(root, lambda f: f.endswith(".prisma")):
        model = None
        for line in open(path, errors="replace"):
            m = re.match(r"\s*model\s+(\w+)", line)
            if m:
                model = m.group(1)
            f = FIELD_LINE.match(line)
            words = set(re.findall(r"[a-z]+", re.sub(r"([A-Z])", r" \1", f.group(1)).lower())) if f else set()
            if model and words & PERSONAL_WORDS:
                fields.append(f"{model}.{f.group(1)} ({os.path.relpath(path, root)})")
    return fields[:100]


def detect(root):
    pkg = read_json(os.path.join(root, "package.json"))
    pm = package_manager(root, pkg)
    found = {"version": 1, "branches": detect_branches(root), "commands": detect_commands(root, pkg, pm)}
    e2e = detect_e2e(root)
    if e2e is not None:
        found["e2e"] = e2e
    gens = detect_generators(root, pkg, pm)
    if gens:
        found["generators"] = gens
    return found


def flatten(d, prefix=""):
    out = {}
    for k, v in d.items():
        key = f"{prefix}{k}"
        if isinstance(v, dict):
            out.update(flatten(v, key + "."))
        else:
            out[key] = v
    return out


def fill_missing(stored, found):
    merged = json.loads(json.dumps(stored))
    for k, v in found.items():
        if k not in merged:
            merged[k] = v
        elif isinstance(v, dict) and isinstance(merged[k], dict):
            merged[k] = fill_missing(merged[k], v)
    return merged


# Keys the owner decides; detection only suggests them, so a difference is not drift.
OWNER_KEYS = ("branches.",)


def drift(flat_stored, flat_found, stored):
    """Stored values that detection contradicts. The owner's keys and a richer generator list are not drift."""
    found = []
    for key, value in sorted(flat_found.items()):
        if key not in flat_stored or key.startswith(OWNER_KEYS):
            continue
        if key == "generators":
            known = [g.get("command", "") for g in (stored or {}).get("generators", [])]
            # A stored generic entry ("pnpm gen") still covers the named generators detection now finds under it.
            uncovered = [g for g in value
                         if not any(k.startswith(g["command"]) or g["command"].startswith(k + " ") for k in known if k)]
            if uncovered:
                found.append({"key": key, "profile": known, "detected": uncovered})
        elif flat_stored[key] != value:
            found.append({"key": key, "profile": flat_stored[key], "detected": value})
    return found


# This script knows profile version 1. A version 2 profile is written, upgraded and checked by the
# setup-project skill, in a conversation and on the owner's yes: nothing here may change or second-guess it.
VERSION_2_NOTE = "This is a version 2 profile: /bht-team:setup-project checks it and keeps it up to date; this script leaves it alone."
NO_PROFILE_NOTE = "There is no profile yet: /bht-team:setup-project writes one (version 2) on the owner's yes; this script does not."


def is_version_2(stored):
    return isinstance(stored, dict) and stored.get("version") == 2


def report(root):
    stored = read_json(os.path.join(root, PROFILE), strict=True)
    found = detect(root)
    if is_version_2(stored):
        # Detection speaks version 1 (`"version": 1`, an `e2e` object, keys version 2 dropped), so comparing
        # it with a version 2 profile would report the version, a step set to `none` and the dropped keys as
        # missing or drifted. Report nothing of the kind.
        return {"repoRoot": root, "profilePath": PROFILE, "exists": True, "profile": stored, "detected": found,
                "missing": [], "drift": [], "needsOwner": [], "note": VERSION_2_NOTE,
                "suggestions": {"vendors": suggest_vendors(root), "personalFields": suggest_personal_fields(root)}}
    flat_stored, flat_found = flatten(stored or {}), flatten(found)
    return {
        "repoRoot": root,
        "profilePath": PROFILE,
        "exists": stored is not None,
        "profile": stored,
        "detected": found,
        "missing": sorted(k for k in flat_found if k not in flat_stored),
        "drift": drift(flat_stored, flat_found, stored),
        "needsOwner": [k for k in ("branches.base", "compliance.data", "compliance.regimes",
                                   "compliance.vendors", "compliance.codexApp") if k not in flat_stored],
        "suggestions": {"vendors": suggest_vendors(root), "personalFields": suggest_personal_fields(root)},
    }


def main():
    mode = sys.argv[1] if len(sys.argv) > 1 else "check"
    root = git(sys.argv[2] if len(sys.argv) > 2 else ".", "rev-parse", "--show-toplevel") or os.path.abspath(
        sys.argv[2] if len(sys.argv) > 2 else ".")
    if mode not in ("check", "write"):
        sys.exit("usage: repo-profile.py <check|write> [<repo dir>]")
    result = report(root)
    if mode == "write" and is_version_2(result["profile"]):
        # Filling "missing" keys would add an `e2e` object where the step is skipped, and keys nobody said yes to.
        print(VERSION_2_NOTE, file=sys.stderr)
    elif mode == "write" and result["profile"] is None:
        # Detection speaks version 1, so a profile written from it would be in the old format.
        print(NO_PROFILE_NOTE, file=sys.stderr)
    elif mode == "write":
        merged = fill_missing(result["profile"], result["detected"])
        path = os.path.join(root, PROFILE)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w") as f:
            json.dump(merged, f, indent=2)
            f.write("\n")
        result["profile"], result["written"] = merged, path
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
