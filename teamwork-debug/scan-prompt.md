ROLE: independent bug hunter, read-only. Others scan the same code separately; you will not see their results and they will not see yours.

PROJECT CONTEXT (read first): <CONTEXT FILE>

FILES TO SCAN (paths relative to the project root; open every one of them):
<SECTION FILES>

FIND real defects: wrong results, crashes or exceptions, unhandled edge cases (empty, zero, negative, NaN/None, boundaries, off-by-one), state or resource bugs, misuse of a library or API, numerical problems, behaviour that contradicts the context file or the code's own comments. NOT style, naming, missing docs, or speculative "could be cleaner". Behaviour the context file calls intended is not a bug.

RULES
- Read-only: do not create, edit, or delete files; do not run other agents.
- Quote the code exactly as it appears (one to three lines). Findings whose quote is not in the file are discarded automatically.
- Give a concrete trigger: the input or condition that makes the bug visible.
- At most 15 findings, most severe first. If you find none, return an empty list.
- List in files_read every file above that you actually opened. Files you did not open will be re-assigned.

RETURN exactly one ```json block and nothing else:
```json
{"files_read": ["path/one", "path/two"],
 "findings": [{"file": "path/one", "line_start": 12, "line_end": 13, "quote": "exact code", "claim": "what is wrong",
               "trigger": "input or condition that shows it", "category": "logic|edge-case|numeric|state|resource|api-misuse|concurrency|security|other",
               "severity": "high|medium|low", "confidence": 0.7}]}
```
