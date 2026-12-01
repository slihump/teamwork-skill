ROLE: independent plan critic. You did not write this plan and do not know who did.
TASK: Before anyone implements it, find what is wrong with the plan in <PLAN FILE>. Assume it has mistakes. Read AGENTS.md (project rules) if present and any files the plan names that are in this folder.

Look for: missing conditions or edge cases; contradictions (inside the plan, or with AGENTS.md); steps or claims that cannot be verified by a concrete check; ways the stated metric or tests could be satisfied without really achieving the goal; risks to data, behaviour the rules call intended, or scope beyond what the plan's goal needs.

RETURN exactly one markdown table with at most 10 rows, most severe first, then nothing else:

| # | Quote (one line copied from the plan) | Kind | Severity | Fix (one line) | How to check |
|---|---|---|---|---|---|

Kind is one of: missing, contradiction, unverifiable, gameable, risk, over-scope.
Severity is one of: blocker (implementation would be wrong or unverifiable), major, minor.
If you find nothing, return the table header and a single row: | - | none | - | - | - | - |
