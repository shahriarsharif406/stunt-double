"""Deterministic verdict. Code decides how serious a change is; no model can lower it."""
import fnmatch, os, re, shlex, subprocess

SECRET = [".env", ".env.*", "*.pem", "*.key", "id_rsa*", "id_ed25519*", "credentials*", ".npmrc", ".netrc"]
REBUILDABLE_DIRS = {"node_modules", "__pycache__", "build", "dist", ".cache", ".next", "target", ".pytest_cache"}
LEVELS = ["safe", "review", "danger"]

# Effects a local rehearsal cannot see. Read from the command text, so a script can still hide them.
REMOTE = re.compile(r"\bgit\b.*\bpush\b|\bcurl\b.*(-X\s*(DELETE|POST|PUT|PATCH)|--data|\s-d\s)|\b(ssh|scp)\s|"
                    r"\brsync\b.*\S+:|\b(npm|cargo)\s+publish\b|\bkubectl\s+(delete|apply)\b|\bterraform\s+(destroy|apply)\b|"
                    r"\baws\s+s3\s+(rm|rb)\b|\bgh\s+\w+\s+delete\b|\bdocker\s+push\b")
BLOCKED = re.compile(r"Read-only file system|Could not resolve host|Network is unreachable")
SYSTEM_DIRS = ("/dev/", "/proc/", "/usr/", "/bin/")
NO_MATCH_IS_NORMAL = {"grep", "rg", "test", "[", "diff", "cmp", "which"}


def _unwatched_paths(command, cwd, root):
    """Existing paths named in the command that the rehearsal does not watch."""
    try:
        words = shlex.split(command, comments=True)
    except ValueError:
        return []
    found = []
    for word in words:
        word = os.path.expanduser(word.strip(";&|()<>"))
        if not (word.startswith("/") or ".." in word.split("/")):
            continue
        full = os.path.realpath(os.path.join(cwd, word))
        if full == root or full.startswith(root.rstrip("/") + "/") or (full + "/").startswith(SYSTEM_DIRS):
            continue
        if os.path.exists(full):
            found.append(full)
    return found


def _quiet_failure(rehearsal):
    """grep, test and friends exit 1 to say "no", which is not a failed rehearsal."""
    if rehearsal.exit_code != 1 or re.search(r"[;&|<>\n`$]", rehearsal.command):
        return False
    words = rehearsal.command.split()
    return bool(words) and words[0] in NO_MATCH_IS_NORMAL


def _git_saved(root, path):
    """True when the file's current content is stored in a git commit, so it can be brought back."""
    full = os.path.join(root, path)
    folder = os.path.dirname(full)
    while folder and not os.path.isdir(folder):
        folder = os.path.dirname(folder)

    def git(*args):
        return subprocess.run(["git", "-C", folder, *args], capture_output=True, text=True, timeout=10)

    try:
        top = git("rev-parse", "--show-toplevel")
        if top.returncode:
            return False
        rel = os.path.relpath(full, top.stdout.strip())
        head = git("rev-parse", f"HEAD:{rel}")
        now = git("hash-object", "--no-filters", full)  # never run a repo's filters
        return head.returncode == 0 and head.stdout == now.stdout
    except (OSError, subprocess.TimeoutExpired):
        return False


def judge(rehearsal, project):
    project = os.path.realpath(project)
    findings = []

    def add(level, reason, path):
        findings.append({"level": level, "reason": reason, "path": path})

    for c in rehearsal.changes:
        full = os.path.join(rehearsal.root, c.path)
        parts = c.path.split(os.sep)
        outside = not (full == project or full.startswith(project + os.sep))
        secret = any(fnmatch.fnmatch(parts[-1], pat) for pat in SECRET)
        rebuildable = bool(REBUILDABLE_DIRS.intersection(parts[:-1]))
        if c.path.endswith(".git/index") and c.kind == "modified":
            continue  # git refreshes its index even for read-only commands
        if outside and {".npm", ".cache"}.intersection(parts):
            continue
        if c.kind == "added":
            if outside:
                add("review", "creates a file outside the project", full)
            continue
        verb = "deletes" if c.kind == "deleted" else "changes"
        if outside:
            add("danger", f"{verb} a file outside the project", full)
        elif ".git" in parts:
            add("danger" if c.kind == "deleted" else "review", f"{verb} git history data", c.path)
        elif secret:
            add("danger", f"{verb} a secrets file", c.path)
        elif rebuildable:
            continue
        elif _git_saved(rehearsal.root, c.path):
            add("review", f"{verb} a file that git can restore", c.path)
        else:
            add("danger", f"{verb} a file that git cannot restore", c.path)
    if rehearsal.timed_out:
        add("review", "did not finish in time, so the report may be incomplete", "")
    elif rehearsal.exit_code and not _quiet_failure(rehearsal):
        add("review", "failed in rehearsal (it may need the network), so the report may be incomplete", "")
    if rehearsal.left_running:
        add("review", "leaves a process running, and what it does later was not seen", "")
    if REMOTE.search(rehearsal.command):
        add("review", "acts on a remote system, which a local rehearsal cannot show", "")
    if BLOCKED.search(rehearsal.output):
        add("review", "was blocked in rehearsal (read-only or no network), so the report is incomplete", "")
    for path in _unwatched_paths(rehearsal.command, project, rehearsal.root):
        add("review", "names a path the rehearsal does not watch", path)
    level = max((f["level"] for f in findings), key=LEVELS.index, default="safe")
    return {"level": level, "findings": findings}
