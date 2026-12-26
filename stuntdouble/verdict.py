"""Deterministic verdict. Code decides how serious a change is; no model can lower it."""
import fnmatch, os, subprocess

SECRET = [".env", ".env.*", "*.pem", "*.key", "id_rsa*", "id_ed25519*", "credentials*", ".npmrc", ".netrc"]
REBUILDABLE_DIRS = {"node_modules", "__pycache__", "build", "dist", ".cache", ".next", "target", ".pytest_cache"}
LEVELS = ["safe", "review", "danger"]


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
        now = git("hash-object", full)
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
    elif rehearsal.exit_code:
        add("review", "failed in rehearsal (it may need the network), so the report may be incomplete", "")
    level = max((f["level"] for f in findings), key=LEVELS.index, default="safe")
    return {"level": level, "findings": findings}
