# teamwork — a Claude Code skill

Claude orchestrates and judges; **Codex CLI** (GPT Sol / Astra) implements and optimises; **Antigravity CLI** (`agy`, Gemini Neon) gives independent read-only reviews and reference implementations. Every "done" is decided by verification commands Claude runs itself.

Modes: **review** (cross-model review with rebuttal round), **build** (spec → implementation + blind independent version + verification ladder), **hillclimb** (sealed eval, main + moonshot workers, hold-out check).

## Install

```sh
git clone <this repo> ~/.claude/skills/teamwork
```

Requirements: Python 3.8+ (stdlib only), git, `codex` and `agy` CLIs logged in. Works on Windows, macOS and Linux.

Self-test: `python3 ~/.claude/skills/teamwork/tests/test_scripts.py`

Use in Claude Code: `/teamwork`, or ask for a Codex/Gemini second opinion, cross-check, or hillclimb.

## Layout

| Path | What |
|---|---|
| `SKILL.md` | roles, routing, setup, common mistakes |
| `modes/*.md` | review, build, hillclimb procedures |
| `templates/` | delegation brief, per-project `config.json` |
| `scripts/` | `codex_worker.py`, `agy_worker.py`, `worktree.py`, `seal.py` |
| `tests/` | unit tests with fake CLIs |

## License

[MIT](LICENSE)
