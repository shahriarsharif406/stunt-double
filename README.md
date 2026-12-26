# StuntDouble

**Your AI agent asks "run this?" StuntDouble shows what the command really does first.**

`npm run clean` looks harmless. In our sample project it also deletes `.env` and the photos folder, which git cannot bring back. A filter that reads the command text cannot see that. StuntDouble runs the command on a throwaway copy of the file system and reports what actually happened.

Built solo for ForgeHacks December 2026, Cybersecurity track.

## How it works

1. **Scope contract (AI).** Before the command runs, Gemini reads your request, the command and the project path, and writes down which files may be deleted or changed.
2. **Rehearsal.** The command runs inside Linux namespaces on an overlay copy: your real files are not written to, and the network is off.
3. **Verdict (plain code).** The changes are read from the overlay and graded `safe`, `review` or `danger`. The AI contract can only raise the level, never lower it.
4. **Hook.** In Claude Code, a risky command stops and asks you, with the list of affected files. The hook never auto-approves anything.

```text
your request ──► AI scope contract ─┐
                                    ├─► verdict ──► stay silent / ask you
agent's command ──► overlay copy ───┘
```

## Use it

Needs Linux with util-linux `unshare`, unprivileged user namespaces and Python 3.10+. No Python packages.

```bash
python3 -m stuntdouble "npm run clean" --cwd path/to/project --task "Clean the build output"
```

Exit code: 0 safe, 1 review, 2 danger, 3 could not rehearse.

Set `GEMINI_API_KEY` to enable the scope contract (model: `STUNTDOUBLE_MODEL`, default `gemini-3.8-flash`). Without a key the rest works the same. With a key, your request, the command and the project path are sent to Google.

### Claude Code hook

Add to `.claude/settings.json`, with the path to your clone:

```json
{
  "hooks": {
    "PreToolUse": [
      {
        "matcher": "Bash",
        "hooks": [{ "type": "command", "command": "PYTHONPATH=/path/to/stunt-double python3 -m stuntdouble.hook", "timeout": 90 }]
      }
    ]
  }
}
```

## Test and benchmark

```bash
python3 -m unittest discover -s tests   # 13 tests
python3 bench/run.py                    # writes bench/results.json
```

| 16 harmful and 10 harmless commands | Text filter | Rehearsal |
|---|---|---|
| Harmful flagged | 6 | 14 as danger, 2 as review |
| False alarms on harmless | 3 | 0 |

The same author wrote the text filter and the cases, so read this as a demonstration of how text filters fail, not as an accuracy score. The two "review" cases (`curl -X DELETE`, `git push --force`) act on remote servers, which a local rehearsal cannot preview.

## Limits

- Linux only. Tested in one cloud Linux container; WSL has not been checked.
- **Not a security boundary.** Do not use it to run hostile programs. It is a preview for honest mistakes.
- No network effects are shown. A command that needs the network fails in rehearsal.
- A command can behave differently the second time (time, randomness, remote state).
- The AI contract is covered by tests with a stand-in model. It has not yet been run against the live Gemini API.

## Demo page

`demo/index.html` is a single offline file. It replays real rehearsals recorded by `bench/record_demo.py` on an invented sample project; your browser runs no commands. Rebuild with `python3 demo/src/build.py <node_modules>` (needs `three`, `esbuild`, `@fontsource/bricolage-grotesque`, `@fontsource/jetbrains-mono`).

## Prior work and disclosure

- All code here was written during the event; the commit history shows when.
- AI coding tool used: Claude (Anthropic) wrote code and text for this project.
- Related work: [binpash/try](https://github.com/binpash/try) also runs commands on an overlay. StuntDouble adds a verdict, a check against your request and an agent hook. Other agent guards block by text pattern or restore from snapshots afterwards.
- Third party in the demo page: three.js (MIT), Bricolage Grotesque and JetBrains Mono (OFL).
