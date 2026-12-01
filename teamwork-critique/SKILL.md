---
name: teamwork-critique
description: Use only when the user invokes /teamwork-critique or explicitly asks for Gemini (agy, Neon) to critique a plan or spec before implementation. Read-only - produces a report and changes no files.
---

# teamwork-critique

Gemini critiques a plan blind; Claude adds its own verdict per row; the user decides. **Read-only: never create, edit, or delete any project file, never run Codex, never start implementation.** Changes happen only later, when the user asks for them in their own words.

Requires the `teamwork` skill next to this one (`<skills>/teamwork/scripts/agy_worker.py`) and a logged-in `agy`. Use `python3` on macOS/Linux.

## Steps

1. **Find the plan.** The file the user named; otherwise the first that exists: `.model-team/config.json` → `spec`, `PLAN.md`, `spec.md`, newest `docs/superpowers/plans/*.md`. Several candidates or none → ask which file.
2. **Prompt.** Copy `critique-prompt.md` (this folder) to a temp file outside the project and replace `<PLAN FILE>` with the plan's file name.
3. **Run** in the background, new conversation, one call (high effort can take up to 10 minutes):
   `python <skills>/teamwork/scripts/agy_worker.py --job plan-critique --effort high --prompt-file <temp prompt> --include <plan> [<project>/AGENTS.md] [files the plan names that exist]`
   Include nothing else: no chat history, no Claude reasoning, no earlier drafts. `agy_worker` copies the files into a temp workspace, so the project itself is never exposed to Gemini.
4. **Check the answer.** Exit code 1, or no table in `<tmp>/model-team/plan-critique.last.md` → report the failure; do not retry more than once.
5. **Report** in chat: Gemini's table, plus a Claude column per row — `agree`, `disagree` (one-line reason), or `unsure` — checked against the plan and the named files by reading only. Then list the blocker rows Claude agrees with.
6. **Stop.** Ask what the user wants done; do not edit the plan, write a log, or save a file unless they say so (and then only where they say).
