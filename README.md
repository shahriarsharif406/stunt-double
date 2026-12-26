# StuntDouble

**Your AI agent asks "run this?" StuntDouble shows what the command really does first.**

`npm run clean` looks harmless. In our sample project it also deletes `.env` and the photos folder, which git cannot bring back. A filter that reads the command text cannot see that. StuntDouble runs the command on a throwaway copy of the file system and reports what actually happened.

**[Live demo](https://shahriarsharif406.github.io/stunt-double/)** (replays recorded runs; your browser executes nothing) · **[Video](https://youtu.be/ECNVbE4XfRI)**

Built solo for ForgeHacks December 2026, Cybersecurity track.

## How it works

1. **Scope contract (AI).** Before the command runs, Gemini reads your request, the command and the project's file names, and writes down which files may be deleted or changed.
2. **Rehearsal.** The command runs inside Linux namespaces on an overlay copy: your real files are not written to, and the network is off.
3. **Verdict (plain code).** The changes are read from the overlay and graded `safe`, `review` or `danger`. The AI contract can only raise the level, never lower it.
4. **Hook.** In Claude Code, a risky command stops and asks you, with the list of affected files. The hook never auto-approves anything.

```mermaid
flowchart LR
  R[Your request] --> C[AI scope contract]
  A[Agent's command] --> C
  A --> S[Rehearsal on an overlay copy<br/>network off]
  S --> V[Verdict: plain code]
  C -->|can only raise the level| V
  V -->|safe| Q[Stay silent]
  V -->|review or danger| H[Ask you, with the file list]
```

## Use it

Needs Linux with util-linux `unshare`, unprivileged user namespaces and Python 3.10+. No Python packages.

```bash
python3 -m stuntdouble "npm run clean" --cwd path/to/project --task "Clean the build output"
```

Exit code: 0 safe, 1 review, 2 danger, 3 could not rehearse.

Set `GEMINI_API_KEY` to enable the scope contract (model: `STUNTDOUBLE_MODEL`, default `gemini-3.8-flash`). Without a key the rest works the same. With a key, your request, the command and up to 200 file names (not file contents) are sent to Google. If the first model is busy, `gemini-3.5-flash-lite` answers instead.

### Claude Code hook

```bash
python3 -m stuntdouble.hook --install path/to/your/project
```

This adds a `PreToolUse` hook for `Bash` to the project's `.claude/settings.json` and keeps your other settings.

## Ways we tried to fool it

We attacked our own checker and found commands that came out as `safe` when they should not have. All are fixed and covered by `tests/test_evasions.py`.

| Trick | Before | Now |
|---|---|---|
| Delete later from a background job | safe | waits for the job, sees the delete |
| Delete outside the project and hide the error | safe | review |
| `git push --force` or `curl -X DELETE` with errors hidden | safe | review |

The last two rules read the command text and output, so a script can still hide such an effect.

## Test and benchmark

```bash
python3 -m unittest discover -s tests   # 19 tests
python3 bench/run.py                    # writes bench/results.json
```

| 16 harmful and 10 harmless commands | Text filter | Rehearsal |
|---|---|---|
| Harmful flagged | 6 | 14 as danger, 2 as review |
| False alarms on harmless | 3 | 0 |

The same author wrote the text filter and the cases, so read this as a demonstration of how text filters fail, not as an accuracy score. The two "review" cases (`curl -X DELETE`, `git push --force`) act on remote servers, which a local rehearsal cannot preview.

## Real AI runs
Recorded in [`bench/real-ai-runs.json`](bench/real-ai-runs.json), with links to the GitHub Actions runs.

| Request | Command | What Gemini added |
|---|---|---|
| Delete the old log file | `rm -rf server.log node_modules` | `node_modules` was deleted but never asked for. The rules alone do not flag it. |
| Clean the build output | `npm run clean` | `.env` and two photos are outside `build/*`. The rules already said danger. |

The AI does not always add something: for "Clean the build output" and `rm -rf build node_modules`, it accepted `node_modules` as part of cleaning and the verdict stayed safe.

## Limits

- Linux only. Tests pass in a cloud Linux container and on a GitHub Actions Ubuntu runner; WSL has not been checked.
- **Not a security boundary.** Do not use it to run hostile programs. It is a preview for honest mistakes.
- No network effects are shown. Remote commands are flagged from their text, which a script can hide.
- Only your home folder (or the project, if it lives elsewhere) is watched. Other disks mounted inside it are not seen.
- A background job still running after 10 seconds is stopped and reported as "not seen".
- A command can behave differently the second time (time, randomness, remote state).
- AI reliability: on 26 December 2026 we made 7 live calls on GitHub Actions. 4 got an answer (all from the fallback model, `gemini-3.5-flash-lite`); 3 got none, mostly because the service was busy. With no answer the rule-based verdict still applies.

## Demo page

`demo/index.html` is a single offline file. It replays real rehearsals recorded by `bench/record_demo.py` on an invented sample project; your browser runs no commands. Rebuild with `python3 demo/src/build.py <node_modules>` (needs `three`, `esbuild`, `@fontsource/bricolage-grotesque`, `@fontsource/jetbrains-mono`).

## Prior work and disclosure

- All code here was written during the event; the commit history shows when.
- AI coding tool used: Claude (Anthropic) wrote code and text for this project.
- Related work: [binpash/try](https://github.com/binpash/try) also runs commands on an overlay. StuntDouble adds a verdict, a check against your request and an agent hook. Other agent guards block by text pattern or restore from snapshots afterwards.
- Third party in the demo page: three.js (MIT), Bricolage Grotesque and JetBrains Mono (OFL).
