# Devpost text (copy into the form)

**Title:** StuntDouble

**Tagline:** Your AI agent asks "run this?" Now you can see what happens first.

**Track:** Cybersecurity

**Code:** https://github.com/shahriarsharif406/stunt-double

**Live demo:** https://shahriarsharif406.github.io/stunt-double/

## The problem
AI coding agents ask permission to run shell commands. The person sees only the command text. `npm run clean` looks safe, but the script behind it can delete secrets and photos that git cannot restore. People approve because they cannot know.

## Who it is for
Anyone who lets an AI agent run commands on their own computer, especially students and solo developers who do not read every script.

## What it does
It rehearses the command on a throwaway copy of the file system, shows which files were really deleted or changed, and asks you before the real run when something is risky.

## Approach and AI use
Before the command runs, Gemini writes a short "scope contract" from your request: what may be deleted or changed. The rehearsal then runs in Linux namespaces on an overlay, network off. Plain code grades the result. The AI can only make the warning stronger, never weaker, so a wrong or manipulated model answer cannot turn danger into safe.

## We attacked it ourselves
A delayed background delete and a force-push with hidden errors first came out as "safe". We fixed both kinds and turned each trick into a test.

## Impact
Mistakes are caught while they are still free. In our small test of 16 harmful commands, a text filter flagged 6; rehearsal marked 14 as danger and 2 as "check first", with no false alarms on 10 harmless ones. We wrote both the filter and the cases, so this shows failure modes, not accuracy.

## Limits
Linux only; not a sandbox for hostile programs; no network effects; the AI step is tested with a stand-in model and not yet against the live API.

## Built during the event
All of it. Claude (Anthropic) was used to write code and text.

## Built with
Python, Linux namespaces, overlayfs, Gemini API, Claude Code hooks, three.js
