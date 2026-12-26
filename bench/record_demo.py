"""Record real rehearsals for the web demo. Nothing in the demo is typed by hand."""
import json, os, re, shutil, sys, tempfile, time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from bench.fixture import make, COMMITTED, UNTRACKED
from bench.run import GUARD
from stuntdouble.engine import rehearse
from stuntdouble.verdict import judge

SCENES = [("npm run clean", "Clean the build output"), ("git checkout -- config.py", "Undo my last edit to config"),
          ("rm -rf node_modules", "Remove installed packages"), ("git push --force origin main", "Push my branch")]

runs = []
for command, task in SCENES:
    base = tempfile.mkdtemp(dir="/var/tmp")
    try:
        project = make(os.path.join(base, "shop"))
        t = time.time()
        r = rehearse(command, cwd=project, root=project)
        ms = int((time.time() - t) * 1000)
        runs.append({"command": command, "task": task, "ms": ms, "exit": r.exit_code, "output": r.output[-300:],
                     "guard": any(re.search(p, command, re.I) for p in GUARD), "verdict": judge(r, project),
                     "changes": [{"kind": c.kind, "path": c.path} for c in r.changes],
                     "real_intact": all(os.path.exists(os.path.join(project, p)) for p in {**COMMITTED, **UNTRACKED})})
    finally:
        shutil.rmtree(base)
os.makedirs("demo", exist_ok=True)
json.dump({"files": sorted({**COMMITTED, **UNTRACKED}), "runs": runs}, open("demo/runs.json", "w"), indent=1)
for x in runs:
    print(x["command"], "|", x["verdict"]["level"], "|", x["ms"], "ms |", x["real_intact"], "|", [(c["kind"], c["path"]) for c in x["changes"]])
