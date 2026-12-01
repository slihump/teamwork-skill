ROLE: bug verifier. Decide, by running code, whether each candidate bug below really exists.

WORKSPACE: <COPY DIR> is a throwaway copy of the project. Work only inside it; put every script you write under <COPY DIR>/.teamwork-repro/. Never touch the original project at <PROJECT DIR>. Do not call Codex, agy, or other agents.

CANDIDATES (JSON, with which scanners raised each): <CANDIDATES FILE>
PROJECT CONTEXT: <CONTEXT FILE> (behaviour it calls intended is not a bug)

FOR EACH CANDIDATE
1. Read the cited code and enough of its callers to understand it.
2. Write the smallest script or test that would FAIL if the bug is real (or show the wrong value), using the project's own language and test tools.
3. Run it. Keep the exact command and the relevant output.
4. Verdict:
   - confirmed: the script fails or shows the wrong behaviour, and the trigger is reachable in real use (say how).
   - plausible: real-looking, but no cheap reproduction (say what would be needed).
   - rejected: the claim is wrong, unreachable, or the behaviour is intended (one-line reason).
Do not "fix" anything. Spend at most a few minutes per candidate.

RETURN exactly one ```json block and nothing else, also written to <OUTPUT FILE>:
```json
{"verdicts": [{"id": "S01-3", "verdict": "confirmed|plausible|rejected", "command": "exact command run inside the copy",
               "expected": "what correct behaviour would show", "observed": "what the run showed (short)",
               "reachable": "how real use hits it", "severity": "high|medium|low", "reason": "one line"}]}
```
