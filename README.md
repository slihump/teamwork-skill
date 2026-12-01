# teamwork — Claude Code skills

Two skills:

- **`/teamwork`** — Claude orchestrates and judges; **Codex CLI** (GPT Sol / Astra) implements and optimises; **Antigravity CLI** (`agy`, Gemini Neon) gives independent read-only reviews and reference implementations. Every "done" is decided by verification commands Claude runs itself. Modes: **review** (cross-model review with rebuttal round), **build** (spec → implementation + blind independent version + verification ladder), **hillclimb** (sealed eval, main + moonshot workers, hold-out check).
- **`/teamwork-critique`** — read-only. Gemini critiques a `PLAN.md` / `spec.md` blind (fixed table: quote, kind, severity, fix, how to check) and Claude adds its own verdict per row. It changes no files; `/teamwork` never runs it on its own.

Optional shared rules: one `AGENTS.md` that Codex and `agy` read natively and Claude reads via `@AGENTS.md` in `CLAUDE.md` — created only with the user's OK.

## Install

macOS / Linux:

```sh
git clone https://github.com/slihump/teamwork-skill ~/.claude/skills/teamwork
ln -s ~/.claude/skills/teamwork/teamwork-critique ~/.claude/skills/teamwork-critique
```

Windows (PowerShell):

```powershell
git clone https://github.com/slihump/teamwork-skill "$HOME\.claude\skills\teamwork"
New-Item -ItemType Junction -Path "$HOME\.claude\skills\teamwork-critique" -Target "$HOME\.claude\skills\teamwork\teamwork-critique"
```

Requirements: Python 3.8+ (stdlib only), git, `codex` and `agy` CLIs logged in.

Self-test: `python3 ~/.claude/skills/teamwork/tests/test_scripts.py`

## Layout

| Path | What |
|---|---|
| `SKILL.md` | `/teamwork`: roles, routing, setup, common mistakes |
| `modes/*.md` | review, build, hillclimb procedures |
| `templates/` | delegation brief, per-project `config.json` |
| `scripts/` | `codex_worker.py`, `agy_worker.py`, `worktree.py`, `seal.py` |
| `teamwork-critique/` | `/teamwork-critique` skill and its prompt |
| `tests/` | unit tests with fake CLIs |

## License

[MIT](LICENSE)
