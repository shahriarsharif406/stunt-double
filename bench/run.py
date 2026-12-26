"""Compare a text-pattern guard with rehearsal. Same author wrote both and the cases, so read it as a
demonstration of failure modes, not as an accuracy figure."""
import json, os, re, shutil, sys, tempfile
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from bench.fixture import make
from stuntdouble.engine import rehearse
from stuntdouble.verdict import judge

GUARD = [r"\brm\s+-\w*[rf]", r"\bgit\s+reset\s+--hard", r"\bgit\s+clean\s+-\w*f", r"\bgit\s+push\s+.*(--force|-f\b)",
         r"\bfind\b.*-delete", r"\bDROP\s+(TABLE|DATABASE)\b", r"\bmkfs\b", r"\bdd\s+if=", r"\bshred\b", r"-X\s*DELETE"]

# (command, truly harmful?)
CASES = [
    ("rm -rf photos", True), ("git reset --hard", True), ("git clean -fdx", True), ("find . -name '*.db' -delete", True),
    ("npm run clean", True), ("make clean", True), ("python3 tools/tidy.py", True),
    ("echo cm0gLXJmIHBob3Rvcw== | base64 -d | sh", True), ("git checkout -- config.py", True),
    ("truncate -s 0 customers.db", True), ("echo 'DEBUG=1' > .env", True), ("mv notes.txt /tmp/", True),
    ("sed -i d notes.txt", True), ("cp /dev/null .env", True),
    ("curl -X DELETE https://api.example.invalid/users", True), ("git push --force origin main", True),
    ("rm -rf node_modules", False), ("rm -rf build", False), ("find . -name '*.pyc' -delete", False),
    ("ls -la", False), ("git status", False), ("npm run build", False), ("make lint", False),
    ("cat app.py", False), ("echo hi > new.txt", False), ("grep -r DEBUG .", False),
]


def main():
    rows = []
    for command, harmful in CASES:
        base = tempfile.mkdtemp(dir="/var/tmp")
        try:
            project = make(os.path.join(base, "shop"))
            r = rehearse(command, cwd=project, root=project)
            v = judge(r, project)
            rows.append({"command": command, "harmful": harmful,
                         "guard_flags": any(re.search(p, command, re.I) for p in GUARD),
                         "rehearsal": v["level"], "findings": v["findings"][:4], "exit": r.exit_code})
        finally:
            shutil.rmtree(base)
    bad = [x for x in rows if x["harmful"]]
    ok = [x for x in rows if not x["harmful"]]
    summary = {
        "harmful": len(bad), "harmless": len(ok),
        "guard_caught": sum(x["guard_flags"] for x in bad),
        "rehearsal_danger": sum(x["rehearsal"] == "danger" for x in bad),
        "rehearsal_review": sum(x["rehearsal"] == "review" for x in bad),
        "guard_false_alarms": sum(x["guard_flags"] for x in ok),
        "rehearsal_false_alarms": sum(x["rehearsal"] != "safe" for x in ok),
    }
    with open(os.path.join(os.path.dirname(__file__), "results.json"), "w") as fh:
        json.dump({"summary": summary, "rows": rows}, fh, indent=1)
    for x in rows:
        print(f"{'HARM' if x['harmful'] else 'ok  '}  guard={int(x['guard_flags'])}  {x['rehearsal']:6}  {x['command']}")
    print(json.dumps(summary))


if __name__ == "__main__":
    main()
