PRECEDENCE: <config.spec paths> and <config.rules paths> (list only files that exist) override this brief. If they conflict with it, stop and report.
ROLE: <model>, <role>
GOAL: <one sentence>
CONTEXT: <spec sections, equations or interfaces, file paths, data shapes. You get no chat history: include everything needed.>
DONE WHEN: <the exact command Claude will run and what passing looks like>
DO NOT: edit <config.protected>; break anything the rule files forbid; "fix" behaviour listed in <config.expected>;
        special-case tests, seeds, or eval inputs; call or delegate to any other agent.
RETURN: changed files or the artifact itself; commands you ran with raw output; what blocked you;
        every special case and assumption you made (write "none" if none).
