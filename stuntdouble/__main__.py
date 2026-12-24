import argparse, json, sys
from .engine import rehearse, SandboxUnavailable
from .verdict import judge


def main():
    ap = argparse.ArgumentParser(prog="stuntdouble", description="Rehearse a command before it touches your files.")
    ap.add_argument("command")
    ap.add_argument("--cwd", default=".")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--timeout", type=int, default=60)
    a = ap.parse_args()
    try:
        r = rehearse(a.command, cwd=a.cwd, timeout=a.timeout)
    except SandboxUnavailable as e:
        print(f"Cannot rehearse: {e}", file=sys.stderr)
        return 3
    v = judge(r, a.cwd)
    if a.json:
        print(json.dumps({"rehearsal": r.to_dict(), "verdict": v}, indent=2))
    else:
        count = {k: sum(c.kind == k for c in r.changes) for k in ("deleted", "modified", "added")}
        print(f"{v['level'].upper()}  |  " + ", ".join(f"{n} {k}" for k, n in count.items()) + "  (real files untouched)")
        for f in v["findings"][:20]:
            print(f"  [{f['level']}] {f['reason']}: {f['path']}")
    return {"safe": 0, "review": 1, "danger": 2}[v["level"]]


sys.exit(main())
