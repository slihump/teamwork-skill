---
name: teamwork-tbm
description: Use when the user invokes /teamwork-tbm or asks how much usage is left on Claude, Codex (GPT) or Antigravity (agy, Gemini) - 5-hour and weekly limits, reset times, credits, or API keys. Read-only; makes no model calls unless the user asks to refresh Codex.
---

# teamwork-tbm

A quick check of remaining usage before starting team work. Read-only.

## Steps

1. **Codex and agy:** `python <this skill>/scripts/usage.py --json` (`python3` on macOS/Linux). It makes no model calls:
   - Codex limits come from the newest event in its local session logs, so they are as fresh as the last Codex request (`age_minutes`). If that is older than about 60 minutes, say so and offer a refresh: `usage.py --json --refresh-codex` sends one tiny Sol request and costs a little quota. Run it only if the user agrees.
   - agy limits come from its local `/usage` command, which is current. "Claude and GPT models" inside agy is Antigravity's own pool for third-party models, not your Claude or ChatGPT plan.
2. **Claude:** if the session has the Claude app's usage tool (`get_usage`), call it and take `plan.windows` (5-hour, weekly; `percentUsed`, `resetsIn`) and `extraUsage`. Remaining = 100 - percentUsed. Without that tool, say the user can see it with `/usage` in an interactive Claude Code prompt (headless `claude -p /usage` only shows session cost, not plan limits). If it reports `not_applicable`, Claude runs on an API key.
3. **API keys:** `usage.py` lists which key variables are set (names only, never values). OpenAI, Anthropic and Google expose no API for the remaining prepaid balance, so give the console link it returns and do not guess an amount.
4. **Report** one table in the user's language:

| Tool | Plan / auth | 5h left | resets | Weekly left | resets | Credits / note |
|---|---|---|---|---|---|---|

   Add "as of" for Codex. Mark any window under 20% left. Add one line on which model to lean on for the next task, by the room left (for example: "Codex weekly 91% left; Gemini 5-hour 10% left, so hold Neon calls until it resets").

## Never

- Print or log API key values.
- Run `--refresh-codex` or any model call without the user's OK.
