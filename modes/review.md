# review mode

1. **Size it.** A small change gets a Claude-only review. Stop here.
2. **Prepare inputs.** Write the diff to a file (`git diff > <tmp>/review.diff`, or the files under review). Note spec and rule paths from `config.json`.
3. **Independent parallel reviews** (background, neither sees the other):
   - Sol: `codex_worker.py run --job rv-sol --tier sol --reasoning low --sandbox read-only --workdir <project> --prompt-file <brief>`
   - Neon: `agy_worker.py --job rv-neon --effort medium --prompt-file <brief> --include <diff> <spec> <rules> <files under review>`
   - High-risk code (core math, statistics, security, data loss): add Astra `--tier astra --reasoning high`.
   - Brief (templates/brief.md) asks for **7–10 findings, or "none"**, each as:
     `file · function · quoted code · claim · failure scenario · severity · confidence`
4. **Merge.** Deduplicate by meaning; keep which model(s) raised each. Keep single-model findings: that is where most unique bugs are.
5. **Cross-examine.** Send each finding, anonymised and without agreement counts, to a model that did not raise it: "refute it, or write a failing test that proves it". Use `--continue` / `resume` only within the same reviewer's thread.
6. **Judge.** Claude runs every proposed test. Record accepted/rejected with the reason. Report by severity, capped to what matters.
7. **Fixes** only with the user's OK, and only when the failing test then passes. Reviewers never edit code.
8. Append to `.model-team/log.md`.
