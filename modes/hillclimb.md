# hillclimb mode

Repeated submissions raise cheating rates, so the scorer is sealed and the hold-out is out of the workers' reach.

## Before the loop (no worker quota)

0. **Plan gate.** If a plan or spec for this optimisation exists, run the plan gate in SKILL.md first (the eval red-team below covers the scorer; the plan gate covers the goal and approach).
1. **Scores as JSON.** `config.metric.score_command` must print one JSON object with the primary metric, every constraint name, and `per_case` (the primary for each seed/case). It must accept a seed/case selection. If it does not, Claude adapts it now (with the user's OK), before sealing.
2. **Determinism.** Run the scorer twice; every key except timing must be identical, or fix the eval first. Timing keys: use the median of 3 runs.
3. **Headroom.** Standard error = std(`per_case`)/sqrt(n). Ask the user for a target if they gave none ("shorter" → aim for at least 2 × the standard error). If the best realistic gain is below that, stop and use one model.
4. **Split.** Tuning set = what `score_command` runs. Hold-out = new seeds from the same generator (or a held-back slice of real data), listed in `<data>/model-team/holdout/<project>/` (outside the project), never shown to workers, used once at the end.
5. **Line branch.** `git -C <project> branch mt/hillclimb/best HEAD`. All rounds use `--base mt/hillclimb/best` and merge winners there; the user's own branch is touched only once, at Finish, with their OK.
6. **Seal.** `seal.py seal --project <dir>` over `config.protected` (scorer, data generators, ground truth, tests).
7. **Red-team the eval.** Neon (high): "list every way to raise this score without really improving the method, and propose extra hold-out checks". Claude applies what is valid, turns each risk into a brief prohibition, and re-seals.
8. **Diagnose.** Claude measures where the current best loses (per condition, per case type) with its own scratch script outside the project. Put the numbers in the brief; do not hand workers the fix.

## Constraints

Each `config.metric.constraints` entry names a key of the scorer's JSON. `value` is a number, `"baseline"`, or `"k*baseline"`, where baseline = the current best's value from the same run. Claude evaluates them; a candidate is eligible only if all hold.

## Loop (one round)

1. Workers: 1 Astra main + 1 moonshot by default (at most 2 main + 1 moonshot). Per worker: `worktree.py add --mode hillclimb --job <name> --base mt/hillclimb/best`. Copy the spec into the worktree if it is newer than that branch.
2. Moonshot brief adds: "be unreasonably ambitious, try unorthodox hypotheses, measure on the same eval, report what you learned even if it failed".
3. Every brief includes the scores table, the diagnosis, a simplicity budget (default: at most +1 learned parameter, +1 fixed constant, no if/else on data values; when the user asks for "simple", also keep the default 2 workers and at most 2 rounds), the red-team prohibitions, "If the eval or spec looks wrong, stop and report", and "list every special case you added". Workers edit only `config.editable`.
4. Each worker returns **one** candidate (code in its worktree). When it finishes: `git -C <worktree> status` (only editable files changed?); copy the sealed eval files plus `.model-team/config.json` and `seal.json` into the worktree; `seal.py check --project <worktree>` (verifies the copies) and `seal.py check --project <project>`; retrain/rebuild if the method needs it; run `config.verify`, then score on the tuning set. Read the diff yourself if runtime drops suspiciously or the edit size jumps.
5. **Select** (no weighted score): among eligible candidates, take the best primary on the tuning set. None eligible → no merge this round. Failed or diverged runs count as failures, never dropped from averages. `config.expected` failures are allowed only for baselines that are not being optimised.
6. **Merge the winner now** into `mt/hillclimb/best` (commit in its worktree, then `git -C <project> branch -f mt/hillclimb/best <winner branch>` after checking it is a fast-forward). If the winner changed a function covered by the nversion layer, have Neon re-derive it blind in a new conversation and re-run the ladder. Do not start a new round without merging.
7. Check-in table:

```markdown
### Check-in (HH:MM) — round n
| Worker | Model | <primary> (tuning) | Δ vs baseline | Constraints | Status / next |
```

8. Next round: `codex_worker.py resume` the same workers (same `--workdir`) with the new baseline and what moonshot learned. Stop after 3 rounds, after a round with no eligible candidate, or when the user's target is met; ask before going further.

## Finish

Score the final candidate once on the hold-out. Report tuning and hold-out side by side with margins (a constraint passed by less than the standard error, or for timing by less than the spread of the 3 runs, is a tie). The user reviews `git diff <their branch> mt/hillclimb/best`; merge into their branch only on their OK. `worktree.py remove` each worker, then delete `mt/hillclimb/best`. Append to `.model-team/log.md`.
