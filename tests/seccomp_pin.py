"""How `plugins/bht-team-extras/scripts/codex-seccomp.json` is made, so a test can check it without the network.

The file is Docker's default syscall filter with a few calls Codex's own sandbox needs to build its user and mount
namespaces. Docker's default is pinned in `tests/fixtures/docker-default-seccomp.json` (the profile of the moby
release below, the one Docker 29.10.x ships). `derive(pin)` turns the pin into the file: the calls in REMOVED are
taken out of every group of the default, and ADDITIONS are put at the end. The test in test_second_opinion.py asserts the
file equals `derive(pin)`, so a hand edit of the file, or of the pin, fails it.

Refresh the pin on purpose when Docker's default moves (this fetches from GitHub, which no test does):

    python3 -I tests/seccomp_pin.py docker-v29.10.2

That rewrites the pin and the file; run the probe (`codex-review.sh`'s container check, or the steps in the guide)
and `npm run test:all` before committing.
"""
import hashlib, json, pathlib, sys, urllib.request

HERE = pathlib.Path(__file__).resolve().parent
PIN = HERE / "fixtures" / "docker-default-seccomp.json"
TARGET = HERE.parent / "plugins" / "bht-team-extras" / "scripts" / "codex-seccomp.json"
MOBY_TAG = "docker-v29.10.1"
PIN_SHA256 = "6416b47770785a41ac59073cdc77d9fe98517df2799dc83ef207e622de3053f6"
SOURCE = "https://raw.githubusercontent.com/moby/moby/{tag}/vendor/github.com/moby/profiles/seccomp/default.json"

# Namespace flags (linux/sched.h). The flags Codex's sandbox was seen to use on Docker Desktop for Mac (aarch64, 29.10.1),
# by running `codex sandbox` under strace: clone(CLONE_NEWNS|CLONE_NEWIPC|CLONE_NEWUSER|CLONE_NEWPID|CLONE_NEWNET) for
# bubblewrap's namespaces, unshare(CLONE_NEWUSER), umount2(..., MNT_DETACH), mount and pivot_root.
CLONE_NEWNS, CLONE_NEWTIME, CLONE_NEWCGROUP, CLONE_NEWUTS = 0x00020000, 0x00000080, 0x02000000, 0x04000000
CLONE_NEWIPC, CLONE_NEWUSER, CLONE_NEWPID, CLONE_NEWNET = 0x08000000, 0x10000000, 0x20000000, 0x40000000
MNT_DETACH = 2
# A masked-equal argument rule allows the call only when `(argument & value) == 0`: these are the flags it refuses.
CLONE_REFUSED = CLONE_NEWCGROUP | CLONE_NEWUTS
UNSHARE_REFUSED = CLONE_NEWNS | CLONE_NEWTIME | CLONE_NEWCGROUP | CLONE_NEWUTS | CLONE_NEWIPC | CLONE_NEWPID | CLONE_NEWNET


def masked(index, value):
    return {"index": index, "value": value, "op": "SCMP_CMP_MASKED_EQ"}


# Every call Docker's default gates behind CAP_SYS_ADMIN (or filters by flags) that the sandbox needs; each leaves the default
# groups it is in and comes back below with what could be stated and verified.
REMOVED = ["clone", "clone3", "mount", "pivot_root", "setns", "umount", "umount2", "unshare"]
ADDITIONS = [
    # clone: with the namespaces the sandbox uses allowed, and CLONE_NEWUTS and CLONE_NEWCGROUP refused. s390 passes the flags second.
    {"names": ["clone"], "action": "SCMP_ACT_ALLOW", "args": [masked(0, CLONE_REFUSED)], "excludes": {"arches": ["s390", "s390x"]}},
    {"names": ["clone"], "action": "SCMP_ACT_ALLOW", "args": [masked(1, CLONE_REFUSED)], "includes": {"arches": ["s390", "s390x"]}},
    # clone3 keeps Docker's own answer (ENOSYS): its flags sit in a struct in memory, which a filter cannot read, so it could not
    # be narrowed, and an open clone3 would make the clone rule above no rule at all. The C library falls back to clone.
    {"names": ["clone3"], "action": "SCMP_ACT_ERRNO", "errnoRet": 38},
    # unshare: a user namespace only (the one call seen was unshare(CLONE_NEWUSER)).
    {"names": ["unshare"], "action": "SCMP_ACT_ALLOW", "args": [masked(0, UNSHARE_REFUSED)]},
    # umount2: only with MNT_DETACH, the one flag seen (bubblewrap detaches the old root with it).
    {"names": ["umount2"], "action": "SCMP_ACT_ALLOW", "args": [{"index": 1, "value": MNT_DETACH, "op": "SCMP_CMP_EQ"}]},
    # Left without an argument filter, each for a reason a test holds (UNFILTERED).
    {"names": ["mount", "pivot_root", "setns", "umount"], "action": "SCMP_ACT_ALLOW"},
]
UNFILTERED = {
    "mount": "its flags differ from one mount to the next (bind, remount, slave, tmpfs and devpts all appear in one run), and the paths and file system type are pointers a filter cannot read",
    "pivot_root": "both arguments are paths, which are pointers a filter cannot read",
    "umount": "the sandbox was not seen to call it (it uses umount2); it stays open only as a pair of mount, and has no flag argument to filter",
    "setns": "the sandbox was not seen to call it, so no argument values could be stated from what it needs; it stays as Docker's default allows it with CAP_SYS_ADMIN",
}


def derive(default):
    """The file's content as a dict, from Docker's default profile as a dict."""
    groups = []
    for group in default["syscalls"]:
        names = [name for name in group["names"] if name not in REMOVED]
        if names:
            groups.append({**group, "names": names})
    return {**{key: value for key, value in default.items() if key != "syscalls"}, "syscalls": groups + json.loads(json.dumps(ADDITIONS))}


def render(profile):
    """The file's exact text: one-space indent, no final newline (how it has always been written)."""
    return json.dumps(profile, indent=1)


def refresh(tag):
    raw = urllib.request.urlopen(SOURCE.format(tag=tag), timeout=30).read()
    PIN.write_bytes(raw)
    TARGET.write_text(render(derive(json.loads(raw))))
    print(f"pinned {tag}: sha256 {hashlib.sha256(raw).hexdigest()}")
    print(f"now set MOBY_TAG = {tag!r} and PIN_SHA256 to that hash in tests/seccomp_pin.py")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("usage: python3 -I tests/seccomp_pin.py <moby tag, for example docker-v29.10.2>")
    refresh(sys.argv[1])
