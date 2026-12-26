"""Claude Code PreToolUse hook: rehearse Bash commands and put the real effect in the approval prompt."""
import json, sys
from .contract import draft, enforce
from .engine import rehearse
from .verdict import judge


def last_request(transcript_path):
    """Most recent thing the person typed, from the session transcript (best effort)."""
    try:
        with open(transcript_path, encoding="utf-8") as fh:
            lines = fh.readlines()[-400:]
    except (OSError, TypeError):
        return ""
    for line in reversed(lines):
        try:
            item = json.loads(line)
        except ValueError:
            continue
        if not isinstance(item, dict) or item.get("type") != "user" or item.get("isMeta"):
            continue
        content = (item.get("message") or {}).get("content")
        if isinstance(content, list):
            content = " ".join(p.get("text", "") for p in content if isinstance(p, dict) and p.get("type") == "text")
        if content and content.strip():
            return content.strip()
    return ""


def ask(reason):
    return {"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": "ask",
                                   "permissionDecisionReason": reason}}


def respond(event):
    command = (event.get("tool_input") or {}).get("command")
    if event.get("tool_name") != "Bash" or not command:
        return None
    cwd = event.get("cwd") or "."
    try:
        r = rehearse(command, cwd=cwd)
        v = enforce(draft(last_request(event.get("transcript_path")), command, cwd), r, cwd, judge(r, cwd))
    except Exception as e:  # fail closed: never let a broken rehearsal look like a pass
        return ask(f"StuntDouble could not rehearse this command ({e}). Read it carefully.")
    if v["level"] == "safe":
        return None  # leave the normal permission flow alone; never auto-approve
    lines = [f"StuntDouble rehearsal: {v['level'].upper()} (your real files are untouched)"]
    lines += [f"- {f['reason']}: {f['path']}" if f["path"] else f"- {f['reason']}" for f in v["findings"][:8]]
    if len(v["findings"]) > 8:
        lines.append(f"- and {len(v['findings']) - 8} more")
    return ask("\n".join(lines))


def main():
    out = respond(json.load(sys.stdin))
    if out:
        print(json.dumps(out))


if __name__ == "__main__":
    main()
