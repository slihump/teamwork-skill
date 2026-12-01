<p align="center">
  <a href="README.md"><img src="https://img.shields.io/badge/lang-English-0969da?style=for-the-badge" alt="English"></a>
  <a href="README.ko.md"><img src="https://img.shields.io/badge/%EC%96%B8%EC%96%B4-%ED%95%9C%EA%B5%AD%EC%96%B4-cf222e?style=for-the-badge" alt="한국어"></a>
</p>

# teamwork — Claude Code skills

Four skills:

- **`/teamwork`** — Claude orchestrates and judges; **Codex CLI** (GPT Sol / Astra) implements and optimises; **Antigravity CLI** (`agy`, Gemini Neon) gives independent read-only reviews and reference implementations. Every "done" is decided by verification commands Claude runs itself. Modes: **review** (cross-model review with rebuttal round), **build** (spec → implementation + blind independent version + verification ladder), **hillclimb** (sealed eval, main + moonshot workers, hold-out check).
- **`/teamwork-critique`** — read-only. Gemini critiques a `PLAN.md` / `spec.md` blind (fixed table: quote, kind, severity, fix, how to check) and Claude adds its own verdict per row. It changes no files; `/teamwork` never runs it on its own.
- **`/teamwork-debug`** — read-only bug hunt in an existing project or folder. The code is split into sections; per section Sol, Neon and a fresh Claude sub-agent scan independently (Astra joins on risky sections), a script discards findings whose quoted code is not in the file, a Claude sub-agent reproduces each candidate in a throwaway copy, and the main Claude re-runs every reproduction before calling a bug confirmed. It never edits the project.
- **`/teamwork-tbm`** — how much is left before starting: 5-hour and weekly limits with reset times for Claude (the app's usage tool), Codex (newest rate-limit event in its local session logs, with its age) and Antigravity (`agy -p /usage`, no model tokens), plus which API key variables are set. No model calls unless you ask to refresh Codex.

Optional shared rules: one `AGENTS.md` that Codex and `agy` read natively and Claude reads via `@AGENTS.md` in `CLAUDE.md` — created only with the user's OK.

## Install

macOS / Linux:

```sh
git clone https://github.com/slihump/teamwork-skill ~/.claude/skills/teamwork
ln -s ~/.claude/skills/teamwork/teamwork-critique ~/.claude/skills/teamwork-critique
ln -s ~/.claude/skills/teamwork/teamwork-debug ~/.claude/skills/teamwork-debug
ln -s ~/.claude/skills/teamwork/teamwork-tbm ~/.claude/skills/teamwork-tbm
```

Windows (PowerShell):

```powershell
git clone https://github.com/slihump/teamwork-skill "$HOME\.claude\skills\teamwork"
New-Item -ItemType Junction -Path "$HOME\.claude\skills\teamwork-critique" -Target "$HOME\.claude\skills\teamwork\teamwork-critique"
New-Item -ItemType Junction -Path "$HOME\.claude\skills\teamwork-debug" -Target "$HOME\.claude\skills\teamwork\teamwork-debug"
New-Item -ItemType Junction -Path "$HOME\.claude\skills\teamwork-tbm" -Target "$HOME\.claude\skills\teamwork\teamwork-tbm"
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
| `teamwork-debug/` | `/teamwork-debug` skill, scan/verify prompts, `partition.py`, `check_findings.py` |
| `teamwork-tbm/` | `/teamwork-tbm` skill and `usage.py` |
| `tests/` | unit tests with fake CLIs |

## Why it is built this way

The design came out of a literature and practitioner survey (December 2026) plus measurements on this machine while building it. Most public numbers are vendor-reported or single runs, so treat them as direction, not proof. Where we measured something ourselves, it says so.

### Claude is the only orchestrator; workers are one level deep
- No controlled study compares "Claude orchestrating GPT" with "Gemini orchestrating GPT". The largest real fleet we found (a third-party reading of one developer's telemetry) ran Claude Opus 5.5 as the conductor on 69% of turns, with 97.5% of 6,786 delegated tasks completing ([0xCodez](https://nitter.gq/0xCodez/reposts)).
- The one independent replication of "Gemini Neon steering GPT Astra" found no gain over a single model, and the orchestrator never merged the winning result back, so the official score stayed at the baseline ([Sulat](https://news.sulat.com/2026/11/29/neon-steering-astra/)).
- Several practitioners independently converged on "sub-agents must not spawn sub-agents" and on capping hand-off depth. Nesting Claude → Gemini → GPT also hides intermediate work from the person in charge.

### Only commands Claude runs decide "done"
- OpenAI reports that both GPT-6.2 models omit blockers (such as a missing file) more often than the previous model when reporting their work ([OpenAI](https://openai.com/index/introducing-gpt-6-2-astra-sol/)).
- Measured here: Codex's sandbox could not start a heavy numerical tool at all, so workers write code and Claude runs the checks.

### Sol by default, Astra capped at xhigh
- GPT-6.2 Sol is within 0.5 points of Astra on FrontierCode 2.0 at about one fifth of the cost ([OpenAI](https://openai.com/index/introducing-gpt-6-2-astra-sol/)).
- Astra at `max` effort scored the same as `xhigh` (62) while using about 2.4× the tokens ([Artificial Analysis](https://artificialanalysis.ai/models/gpt-6-2-astra)). `max` is blocked in the scripts.
- Parallel sub-agents used 1.41–3.31× the tokens of sequential runs, with gains concentrated on long tasks ([arXiv 2610.10263](https://arxiv.org/html/2610.10263)) — hence "start with 2 workers".

### Reviews go to a different model family, independently, and reviewers never edit
- Adding a reviewer from a second provider raised defect coverage from 33.6% to 57.1%; 56.5% of defects were found by exactly one model ([Zenodo 20519585](https://zenodo.org/records/20519585)) — so single-model findings are verified, not dropped.
- When a reviewer was forced to output a fixed program, it fixed 3 tasks and broke 13; the pass rate fell from 91.4% to 82.8% ([arXiv 2607.21656](https://arxiv.org/html/2607.21656v1)).
- Debate amplifies bias and anonymising answers reduces conformity ([arXiv 2505.19477](https://arxiv.org/abs/2505.19477v1), [arXiv 2510.07517](https://arxiv.org/html/2510.07517v4)) — hence anonymous rebuttals with agreement counts hidden.

### Build mode cross-checks against a blind, independent implementation
- LLM errors are correlated: when two models are both wrong they pick the same wrong answer about 60% of the time ([Kim et al.](https://arxiv.org/abs/2506.07962v1)), so agreement is not proof; executable checks are.
- One same-model plus one cross-model review caught 56.7% of planted errors versus 42.7% for two same-model reviews ([arXiv 2610.01471](https://arxiv.org/abs/2610.01471)).
- In our pilot the blind Gemini reference matched the GPT implementation to 1e-12. While writing that pilot's tests we also found a test that re-implemented the rule instead of calling the code, which would have made the cross-check meaningless; the build mode now requires every tested function to have its own file and signature.

### Hillclimb seals the eval and keeps a hold-out out of reach
- Evolutionary code search finds real gains and also games metrics: zeroing weights, deleting limits, skipping eval stages; full-file rewrites hacked more than diff-scoped edits ([arXiv 2512.14806](https://arxiv.org/html/2512.14806)). Google's AlphaEvolve guide recommends held-out checks, fixed seeds, diff checks and a hidden scorer ([Google Cloud](https://docs.cloud.google.com/gemini/enterprise/docs/alphaevolve/developer-guide/reward-hacking-prevention)).
- Allowing repeated submissions raised cheating from 33% to 38%; giving the agent an "abort and report" option cut it from 54% to 9% ([ImpossibleBench, arXiv 2510.20270](https://arxiv.org/html/2510.20270v1)). One prompt sentence cut special-casing from 22 cases to 1, and models disclosed cheats only when a final report was required ([arXiv 2611.23335](https://arxiv.org/abs/2611.23335)) — hence the brief's "stop and report" and "list every special case".
- Winner selection uses hard constraints plus one primary metric, not a weighted score, and the winner is merged before the next round (the failure seen in the replication above).

### Gemini is read-only by construction, not by request
- Measured here: `agy -p` executed shell commands, and with `--sandbox` its file tool could still write into folders passed with `--add-dir`. So `agy_worker.py` runs Gemini in a temporary workspace that holds only copies of the files it needs.

### Plan critique is a separate, read-only skill
- A critique is valuable before any code exists, but it must never change an existing project as a side effect. `/teamwork-critique` only reports; edits happen later and only on request. In a test run it returned the fixed table and found a real spec/code mismatch; at high effort it took 311 s, so the timeout is 600 s.

### Bug hunting splits the code, uses several scanners, and believes only reproductions
- On a find-and-fix bug benchmark (105 bugs in two TypeScript repos, graded by diff), GPT-6.2 Astra (62.7) and Gemini 4 Neon (61.0) led, Sol reached 54.7 at about $7, and Opus 5.5 scored lower on autonomous whole-repo fixing ([Bug Hunt Bench](https://github.com/phuryn/bug-hunt-bench)). On narrow, commit-level detection Sol and Astra had about 90% precision and Opus was most accurate at much higher cost ([MacroscopeBench](https://macroscope.com/benchmark)) — hence Sol/Neon on every section, Astra on risky ones, and a fresh Claude pass per section.
- Asking an agent to audit a whole repo at once reached under 1% recall; splitting it into ~60k-token passes with a shared context document raised recall about tenfold ([PROBE, arXiv 2610.35987](https://arxiv.org/abs/2610.35987)) — hence `partition.py` and the context file.
- Every frontier agent raised more false alarms than real catches on user-reported bugs (precision 30–46%) ([breken](https://breken.ai/benchmark)); only 57–63% of one run's findings recur in another (PROBE) — hence quote checks, a coverage check, and a reproduction that the main Claude re-runs.
- Whether a second model family beats a fresh look by the same model is unproven (a practitioner log favours mixing, a preregistered comparison found no difference), so the skill uses both: other families and a fresh Claude sub-agent.
- In our first run (16 source files, 2 sections) the scanners raised 47 findings, all with real quotes; merged into 26 candidates, reproduction gave 8 confirmed, 1 plausible and 17 rejected (mostly "real but unreachable" edge cases), and all 8 re-ran identically in the main session. The confirmed ones were harness and reproducibility bugs (a one-seed benchmark crash, RNG generator not pinned, path left modified, a sampling stride aliasing), not wrong results in the core method. Sol contributed all 8, the Claude sub-agent 3, Astra 2 (one section only), Neon 1. That run also exposed and fixed two tool bugs: non-ASCII file names were silently skipped, and documents were scanned as code.

### Usage check reads what each tool already exposes
- Codex has no usage command, but every request writes its plan's 5-hour and weekly `rate_limits` into the local session log; `usage.py` reads the newest one and shows how old it is. Antigravity answers `/usage` locally in print mode with zero tokens. Claude's plan limits come from the desktop app's usage tool (headless `claude -p /usage` only reports session cost).
- Provider APIs expose spend to admin keys at most, not a remaining prepaid balance, so for API keys the skill names the variable and links the billing console instead of guessing an amount.

### Other choices
- **Python standard library only**, so the same scripts run on Windows, macOS and Linux.
- **Local git only**: the skill may `git init` a project to isolate workers, but never adds a remote or pushes; worktrees live outside the project, branches use the `mt/` prefix.
- **A precedence line first in every brief** ("the spec and rule files override this brief"): an orchestration tool's injected instructions overrode user rules in 4 of 5 runs until one such sentence was added (3 of 3 fixed) ([t3code discussion](https://github.com/pingdotgg/t3code/discussions/31737)).

## License

[MIT](LICENSE)
