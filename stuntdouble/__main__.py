import argparse, json, sys
from .contract import draft, enforce
from .engine import rehearse, SandboxUnavailable
from .verdict import judge


def main():
    ap = argparse.ArgumentParser(prog="stuntdouble", description="Rehearse a command before it touches your files.")
    ap.add_argument("command")
    ap.add_argument("--cwd", default=".")
    ap.add_argument("--task", default="", help="what you asked for; enables the AI scope contract (needs GEMINI_API_KEY)")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--timeout", type=int, default=60)
    a = ap.parse_args()
    contract = draft(a.task, a.command, a.cwd)  # written before the command has run
    try:
        r = rehearse(a.command, cwd=a.cwd, timeout=a.timeout)
    except SandboxUnavailable as e:
        print(f"Cannot rehearse: {e}", file=sys.stderr)
        return 3
    v = enforce(contract, r, a.cwd, judge(r, a.cwd))
    if a.json:
        print(json.dumps({"rehearsal": r.to_dict(), "verdict": v, "contract": contract}, indent=2))
    else:
        count = {k: sum(c.kind == k for c in r.changes) for k in ("deleted", "modified", "added")}
        print(f"{v['level'].upper()}  |  " + ", ".join(f"{n} {k}" for k, n in count.items()) + "  (real files untouched)")
        if a.task and not contract:
            print("  (AI scope contract unavailable: code checks only)")
        for f in v["findings"][:20]:
            print(f"  [{f['level']}] {f['reason']}: {f['path']}")
    return {"safe": 0, "review": 1, "danger": 2}[v["level"]]


sys.exit(main())
