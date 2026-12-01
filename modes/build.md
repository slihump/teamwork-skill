# build mode

Goal: code that matches a spec, proven by checks Claude runs, cross-checked against an independent implementation.

## Verification ladder

Claude runs `config.verify` entries in this order. The project defines what each layer contains; skip layers that do not apply, never reorder.

| Layer | Meaning |
|---|---|
| invariant | properties that must always hold (shapes, ranges, symmetry, conservation, monotonicity) |
| reference | inputs with known answers give those answers |
| equivalence | agrees with a known other method or special case |
| statistical | random outputs stay inside theoretical bounds or distributions |
| nversion | matches the independent implementation on the same inputs |
| policy | the project's rule files checked mechanically, plus `config.expected` regressions |

If the project has no tests for a needed layer, Claude writes them first in the project's own test framework (ask first if project rules forbid new files).

## Steps

1. **Spec.** If interfaces, equations, units, or edge cases are missing, Claude fills them in and gets the user's OK. Give every function the ladder tests its own file and signature (tests must call the implementation, not re-implement it). Write the eval (which layers, which data, pass conditions) before any worker starts. If the spec changes mid-build, send the change with `resume` (Codex) and `--continue` (Neon, same task) and copy the new spec into the worktree.
2. **Open critique rows.** If a `/teamwork-critique` report for this spec is in the conversation, settle its blocker rows with the user first.
3. **Implement.** `worktree.py add --mode build --job sol1`, then Sol (medium) implements in that worktree from the brief. Hard derivations or algorithms: Astra (high) as a separate job.
4. **Independent version, in parallel.** Neon (medium) gets **only the spec** and AGENTS.md (copy them into a temp folder and `--include` the copies, never the implementation). It returns its reference implementation or derivation as text in its answer; Claude saves it under the project's test folder.
5. **Cross-check.** Claude runs both on identical inputs and compares element-wise. On a mismatch, decide who is wrong with small hand-checkable cases or numerical differentiation; send the disagreement back to the author with `resume`.
6. **Ladder.** Claude runs the full ladder. Everything must pass before the user reviews.
7. **Merge** the worktree branch into the main folder with the user's OK; `worktree.py remove`.
8. Append to `.model-team/log.md`.
