"""AI scope contract: before anything runs, the model states what the request should touch.
Code then compares that with the measured changes. The model can only add caution, never remove it."""
import fnmatch, json, os, sys, urllib.error, urllib.request

MODEL = os.environ.get("STUNTDOUBLE_MODEL", "gemini-3.8-flash")
FALLBACK = "gemini-3.5-flash-lite"  # used when the first model is busy
URL = "https://generativelanguage.googleapis.com/v1beta/models/{}:generateContent"
PROMPT = """You limit what a shell command is allowed to do. You have NOT seen the result.
User's request: {task}
Command the agent wants to run: {command}
Project files: {files}
Reply with JSON only: {{"summary": "one short sentence on what the user wants",
"may_delete": [glob patterns the request justifies deleting], "may_modify": [glob patterns it justifies changing]}}
Judge from the request, not from the command. If the request does not clearly justify it, leave it out."""


def _listing(project, limit=200):
    out = []
    for base, dirs, files in os.walk(project):
        dirs[:] = [d for d in dirs if d not in {".git", "node_modules", "__pycache__"}]
        out += [os.path.relpath(os.path.join(base, f), project) for f in files]
        if len(out) >= limit:
            break
    return out[:limit]


def _call(prompt, key):
    """Return (reply text, model that answered)."""
    body = json.dumps({"contents": [{"parts": [{"text": prompt}]}],
                       "generationConfig": {"responseMimeType": "application/json",
                                            "thinkingConfig": {"thinkingLevel": "low"}}}).encode()
    for model in (MODEL, FALLBACK):
        req = urllib.request.Request(URL.format(model), body,
                                     {"content-type": "application/json", "x-goog-api-key": key})
        try:
            with urllib.request.urlopen(req, timeout=30) as res:
                return json.load(res)["candidates"][0]["content"]["parts"][0]["text"], model
        except (urllib.error.URLError, TimeoutError) as e:
            busy = getattr(e, "code", 503) in (429, 500, 503, 504)
            if model == FALLBACK or not busy:
                raise


def draft(task, command, project, call=_call):
    """Return a contract, or None when there is no key, no task, or the reply is unusable."""
    key = os.environ.get("GEMINI_API_KEY")
    if not key or not task:
        return None
    try:
        text, model = call(PROMPT.format(task=task[:2000], command=command[:2000],
                                         files=json.dumps(_listing(project))), key)
        data = json.loads(text)
        return {k: [str(x) for x in data.get(k, [])] for k in ("may_delete", "may_modify")} | {
            "summary": str(data.get("summary", ""))[:200], "model": model}
    except Exception as e:  # any failure means "no contract"; the code verdict still applies
        detail = e.read(300).decode(errors="replace") if isinstance(e, urllib.error.HTTPError) else str(e)
        print(f"stuntdouble: no AI contract ({type(e).__name__}: {detail})".replace(key, "***"), file=sys.stderr)
        return None


def enforce(contract, rehearsal, project, verdict):
    if not contract:
        return verdict
    project = os.path.realpath(project)
    extra = []
    for c in rehearsal.changes:
        if c.kind == "added":
            continue
        path = os.path.relpath(os.path.join(rehearsal.root, c.path), project)
        allowed = contract["may_delete"] if c.kind == "deleted" else contract["may_modify"]
        if not any(fnmatch.fnmatch(path, p) or path.startswith(p.rstrip("/*") + "/") for p in allowed if p.strip("*/.")):
            extra.append({"level": "danger" if c.kind == "deleted" else "review",
                          "reason": f"{c.kind[:-1]}s something your request did not cover", "path": path})
    order = ["safe", "review", "danger"]
    level = max([verdict["level"]] + [f["level"] for f in extra], key=order.index)
    return {"level": level, "findings": verdict["findings"] + extra, "request": contract["summary"]}
