---
name: teamwork-debug
description: Use only when the user invokes /teamwork-debug or asks Codex/GPT (Sol, Astra) and Gemini (agy, Neon) to hunt for bugs in existing code - a whole project or a folder. Read-only for the project - reports bugs that were reproduced, changes no project files.
---

# teamwork-debug

Several independent scanners hunt bugs section by section; scripts discard invented findings; Claude reproduces what is left in a throwaway copy; the main Claude re-runs every reproduction before calling a bug confirmed. **Read-only: never create, edit, or delete a file in the project, never commit or push.** Fixes happen later, only when the user asks (e.g. `/teamwork` build).

Needs the sibling `teamwork` skill (`<skills>/teamwork/scripts/codex_worker.py`, `agy_worker.py`), git, logged-in `codex` and `agy`. Use `python3` on macOS/Linux. Work files go to `<tmp>/teamwork-debug/<project>/` (`<tmp>` = system temp dir); `<D>` below means that folder, `<S>` this skill's folder.

## Who does what

| Scanner | Where | Why |
|---|---|---|
| Sol (`--tier sol --reasoning medium --sandbox read-only`) | every section | cheap, high-precision bug finder |
| Neon (`agy_worker --effort medium`) | every section | highest recall, noisy; its findings still need reproduction |
| Claude scan sub-agent (Agent tool, fresh context) | every section | best precision on a narrow scope; a fresh look finds what others miss |
| Astra (`--tier astra --reasoning high --sandbox read-only`) | risky sections only | strongest bug finder, costly |
| Claude verify sub-agent | every section with candidates | writes and runs repro scripts in the copy |
| Main Claude | everything else | partitions, merges, re-runs repros, judges, reports; does not bulk-read code |

Sub-agents never call Codex, agy, or other agents; only the main Claude does. Scanners never see each other's output.

## Steps

1. **Scope.** The folder the user named, else the project root. `python <S>/scripts/partition.py sections --project <project> [--paths <folders>] --out <D>/manifest.json`.
   - Small scope (one section under ~15k tokens): skip sub-agents; the main Claude scans that section itself alongside Sol and Neon, then verifies.
   - Otherwise show the user: sections, files, skipped files, and the call count (per section: Sol 1, Neon 1, Claude scan 1, Claude verify 1, plus Astra 1 for each risky section). Start only after OK.
2. **Context file.** Write `<D>/context.md` (one page): what the project does, entry points, which module calls which, intended behaviour from AGENTS.md / spec / README, known quirks. Every scanner gets the same file.
3. **Risky sections.** Mark sections with core math, parsing/I/O, concurrency, security or state machines (or those the user names) for Astra.
4. **Scan** (2-3 sections at a time, all in the background). Fill `<S>/scan-prompt.md` (`<CONTEXT FILE>` = absolute path of `<D>/context.md`, `<SECTION FILES>` = one `- path` per line) into `<D>/<sec>/prompt.md`, and a Neon copy `<D>/<sec>/prompt-neon.md` with `<CONTEXT FILE>` = `context.md (in this folder)` because Neon only sees its temp workspace. Then:
   - Sol: `python <skills>/teamwork/scripts/codex_worker.py run --job dbg-<sec>-sol --tier sol --reasoning medium --sandbox read-only --workdir <project> --prompt-file <D>/<sec>/prompt.md`; copy its `<tmp>/model-team/dbg-<sec>-sol.last.md` to `<D>/<sec>/sol.md`.
   - Neon: `python <skills>/teamwork/scripts/agy_worker.py --job dbg-<sec>-neon --effort medium --prompt-file <D>/<sec>/prompt-neon.md --include-root <project> --include <section files> <D>/context.md` (files under the project keep their relative paths; the context file lands by name); copy `.last.md` to `<D>/<sec>/neon.md`.
   - Claude scan sub-agent: the same prompt text plus "Write your json block to `<D>/<sec>/claude.md` and reply only with its path."
   - Astra on risky sections, like Sol with `--tier astra --reasoning high`, to `<D>/<sec>/astra.md`.
5. **Check.** `python <S>/scripts/check_findings.py --project <project> --manifest <D>/manifest.json --section <sec> --input sol=<D>/<sec>/sol.md neon=... claude=... [astra=...] --out <D>/<sec>/checked.json`. It drops findings whose quote is not in the file and reports, per source, files it did not read. Re-run a source once for its unread files or an unparseable answer; still missing → record the coverage gap.
6. **Merge** each section's kept findings by meaning into `<D>/<sec>/candidates.json` with ids `<sec>-<n>` and the list of sources per candidate. Do not drop single-source findings.
7. **Copy once.** `python <S>/scripts/partition.py copy --project <project> --dest <D>/copy`.
8. **Verify.** Per section with candidates, a Claude verify sub-agent gets `<S>/verify-prompt.md` filled in (`<COPY DIR>`, `<PROJECT DIR>`, `<CANDIDATES FILE>`, `<CONTEXT FILE>`, `<OUTPUT FILE>` = `<D>/<sec>/verdicts.json`).
9. **Re-run.** The main Claude runs every `confirmed` command itself inside `<D>/copy`. Output that does not show the bug → downgrade to `plausible` with the reason. Re-rate severity yourself (scanners over- or under-rate).
10. **Report** in chat:
    - Coverage: sections and files scanned / total, skipped files, coverage gaps.
    - Per source: raw findings → kept after checks → confirmed.
    - Confirmed bugs, most severe first: `file:line`, quoted code, what is wrong, trigger, repro command and observed output, which scanners found it.
    - Plausible ones with what would confirm them; rejected count with the main reasons; findings the sources disagreed on.
    - Time and usage. Raw scanner precision is typically 30-50%; say what it was here.
11. **Stop.** Ask what to do next. Do not fix, write into the project, or save the report anywhere unless the user says so (and only where they say).

## Never

- Edit, add, or delete project files, or run repro scripts outside `<D>/copy`.
- Call a bug confirmed from a scanner's or sub-agent's word; only a repro the main Claude re-ran counts.
- Drop a finding because only one scanner raised it, or because scanners disagreed.
- Use `max` effort or more than 3 sections in flight at once.
