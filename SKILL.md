---
name: teamwork
description: Use when the user wants Codex CLI (GPT, Sol, Astra) or Antigravity CLI (agy, Gemini, Neon) to take part in the work - a second-opinion or cross-model code review, building code or an algorithm from a spec with an independent cross-check, delegating implementation to GPT, or pushing a measurable score up (hillclimb, moonshot, eval-driven optimisation) - while Claude stays the orchestrator and judge.
---

# teamwork

Invoke with `/teamwork`. (Per-project files keep the folder name `.model-team/` and branches keep the prefix `mt/`.)

**Claude orchestrates and judges. Workers produce; only commands Claude runs decide.** The user talks only to Claude. Claude calls each worker one level deep; workers never call other agents.

Requirements (Windows, macOS, Linux): Python 3.8+ (`python` or `python3`), git, `codex` (logged in), `agy` (logged in). Check with `python scripts/codex_worker.py status` and `agy models`. Self-test the scripts with `python tests/test_scripts.py`.

## Roles

| Model | Use for | Default effort | Never |
|---|---|---|---|
| Claude (this session) | spec and eval, small edits itself, **running every verification**, merging the best result, reporting | session | — |
| GPT-6.2 Sol (`codex_worker.py --tier sol`) | default implementer, cross-family reviewer | medium (review: low) | judged by its own explanation |
| GPT-6.2 Astra (`--tier astra` / `moonshot`) | high-risk adversarial review, hard derivations/algorithms, hillclimb workers | high, at most xhigh (`max` is blocked) | long solo builds |
| Gemini 4 Neon (`agy_worker.py`) | blind re-derivation, independent reference implementation, eval red-team, extra hold-out cases, cross-family review | medium (low for quick checks, high for eval audits) | orchestrating, judging, editing files |

Rules
- Small change (one file, tens of lines): do it yourself, no delegation.
- Review goes to a model family **different from the author's**.
- Concurrency: start with 2 workers; at most 3 Codex writers + 1 Neon.
- Run long workers in the background and wait for the completion notice. Never poll.
- At most 3 review / cross-check rounds, then hand to the user.
- Workers get no chat history: every delegation uses `templates/brief.md` with everything they need.
- Codex sandboxes often cannot launch heavy verification tools. Workers write code; **Claude runs `config.verify`** and reports only what it ran.

## Pick a mode, then read its file

| The user wants | Mode | Read |
|---|---|---|
| a review of a diff, file, or design | review | `modes/review.md` |
| new code or an algorithm from a spec, verified | build | `modes/build.md` |
| a measurable score pushed up | hillclimb | `modes/hillclimb.md` |

## Project setup (first use in a project)

1. Read the project's spec and rule files (AGENTS.md, Agent.md, CLAUDE.md, README). Draft `<project>/.model-team/config.json` from `templates/config.json`; show it to the user and get OK. Project-specific facts live only there, never in this skill.
   - No spec? Write a short one at `.model-team/spec.md` (goal, interfaces, pass conditions) and get OK; `config.spec` points to it.
   - `verify` lists only the ladder layers this project needs (a single `"policy": "<test command>"` is fine).
   - **Shared rules for all three models:** stable project rules (forbidden actions, intended behaviour, protected files, verify commands) live in `<project>/AGENTS.md`. Codex reads it automatically in a worktree; `agy` reads an `AGENTS.md` in its workspace, so always pass it with `--include`; Claude reads it through a `CLAUDE.md` containing the line `@AGENTS.md` (create that one-line file if there is no CLAUDE.md, or add the line). If the project already has a rules file under another name, merge into it or point `config.rules` at it instead of creating a second one. What to build this time goes in the spec, not in AGENTS.md.
2. If the project rules forbid adding files, ask before creating `.model-team/`, `AGENTS.md`, or test folders.
3. For build/hillclimb isolation: `python scripts/worktree.py ensure --project <dir>`. It reuses an existing repo (with or without a remote) and only initialises one if missing; the skill itself never adds a remote or pushes.
4. Uncommitted changes: worktrees start from a commit, so workers would not see them. In a repo with a remote, ask the user to commit or stash first (`worktree.py add` refuses otherwise). In a local-only repo, `add` commits a `model-team: snapshot` automatically.
5. Whenever the user mentions Gemini, Neon or agy, tell them up front: Neon contributes reviews, red-teaming and independent reference versions, never edits.

## Plan gate (before any implementation)

Runs at the start of build and hillclimb whenever a plan or spec exists: `config.spec`, `PLAN.md`, `spec.md`, or `docs/superpowers/plans/*.md`.

1. **Skip** if the change is small, or if `git hash-object <plan>` equals the hash recorded on the last plan-gate line of `.model-team/log.md` (already critiqued, unchanged).
2. **Critique.** Copy `templates/plan-critique.md` to a temp prompt file, replace `<PLAN FILE>` with the plan's file name, and run `agy_worker.py --job plan-critique --effort high --prompt-file <it> --include <plan> <project>/AGENTS.md <files the plan names>`. New conversation, one call. Do not include Claude's reasoning or earlier drafts.
3. **Triage** every row: *apply* (edit the plan), *reject* (one-line reason), or *ask the user* (only rows that change what gets built). Append a "Review log" table (row #, decision, reason) to the end of the plan.
4. **Gate.** No worker is dispatched while a blocker row is unresolved. If any blocker was applied, critique the revised plan once more in a new conversation (at most 2 rounds).
5. Log: `plan-gate | <plan path> | <git hash-object> | blockers/major/minor | applied/rejected/asked`.

## Scripts (Python 3 stdlib)

Commands below say `python`; on macOS/Linux use `python3`. Always pass absolute paths: `<skill>` = this folder, `--project`/`--workdir` = the repo or worktree. Outputs go to `<tmp>/model-team/<job>.state.json`, `<job>.last.md`, `<job>.log` (`<tmp>` = the system temp dir: `%TEMP%` on Windows, `$TMPDIR` on macOS, `/tmp` on Linux). Worktrees and hold-out data live under `<data>/model-team/` where `<data>` = `%LOCALAPPDATA%`, else `$XDG_DATA_HOME`, else `~/.local/share`.

| Script | Purpose |
|---|---|
| `scripts/codex_worker.py run\|resume\|review\|status` | Codex worker. `--job --tier sol\|astra\|moonshot [--reasoning low..xhigh] --workdir DIR --prompt-file F [--sandbox read-only] [--skip-git-check]`. `resume` continues the job's saved session; pass the same `--workdir` again. `--skip-git-check` only when the workdir is not a git repo. `moonshot` = same model and effort as `astra`; only the brief differs. |
| `scripts/agy_worker.py` | Gemini, read-only by construction: runs `--sandbox` in a temp workspace holding only the prompt and copies of `--include` paths. `--job --effort low\|medium\|high --prompt-file F [--include PATH ...] [--continue]`. Exit 1 on empty/failed answers. |
| `scripts/worktree.py ensure\|add\|remove\|list` | `--project DIR [--mode M --job J] [--base REF]`. Worktrees live outside the project; branches are `mt/<mode>/<job>`; `--base` starts from another branch (default HEAD). |
| `scripts/seal.py seal\|check` | `--project DIR`. Hashes `config.protected`; `check` before every scoring. |

## Conversations

- Neon: **new conversation by default** (keeps it blind and avoids long-context decay). Use `--continue` only for a follow-up inside the same task, e.g. answering a rebuttal.
- Codex: the same worker's next round uses `resume` (cache hits save quota).

## Common mistakes

| Mistake | Effect | Do instead |
|---|---|---|
| Changing the spec or eval in the main folder after creating a worktree | worker reads the stale copy | commit first, or copy the current spec/eval files into the worktree before dispatch |
| A test that re-implements the rule instead of calling the code under test | nversion/reference layers prove nothing | in the spec, give every function under test its own file and signature; tests call it |
| Asking a worker to "run the tests" | it cannot launch heavy tools in its sandbox and reports pending | workers return code; Claude runs `config.verify` |
| Keeping the old nversion reference after a winner changes a verified function | cross-check silently compares against outdated math | ask Neon in a **new** conversation to re-derive the changed function from the updated spec |
| Tuning a free choice (weights, thresholds) by looking at the reporting set | optimistic numbers | prefer a parameter-free standard rule, or tune on the tuning set and confirm on a fresh hold-out |
| Passing the project folder to `agy` directly | Gemini can and does write files | always go through `agy_worker.py --include` copies |
| Treating a 0.01-level constraint pass as robust | likely a tie | report the margin and the hold-out result next to it |

Windows note: inside the Claude desktop app `%LOCALAPPDATA%` may be redirected to the app's package folder; use the path `worktree.py` prints.

## Never

- Report "done" from a worker's claim. Re-run the check yourself.
- Let a worker edit `config.protected`, the eval, or behaviour listed in `config.expected`.
- Drop failed runs from an average to make a score look better.
- Use `max` effort, add a git remote, or push.

## Log

Append one line per run to `<project>/.model-team/log.md`: date, mode, models and efforts, findings accepted/rejected, scores per round, and token usage where available (agy: `usage` in `<job>.state.json`; Codex: its `<job>.log` if it printed usage).
