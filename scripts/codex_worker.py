#!/usr/bin/env python3
"""Run a Codex CLI worker non-interactively and keep its session for resume.

  codex_worker.py run    --job J --tier sol|astra|moonshot --workdir DIR (--prompt-file F | --prompt T)
  codex_worker.py resume --job J [--session-id ID] --workdir DIR --prompt-file F
  codex_worker.py review --job J --workdir DIR          (read-only review of uncommitted changes)
  codex_worker.py status
State: <tmp>/model-team/<job>.state.json, last message: <job>.last.md
"""
import argparse
import re
import sys
from datetime import datetime

import _common as c

TIERS = {"sol": ("gpt-6.2-sol", "medium"), "astra": ("gpt-6.2-astra", "high"),
         "moonshot": ("gpt-6.2-astra", "high")}
EFFORTS = ["low", "medium", "high", "xhigh"]  # 'max' is deliberately not allowed


def main(argv=None):
    p = argparse.ArgumentParser()
    p.add_argument("action", choices=["run", "resume", "review", "status"])
    p.add_argument("--job", default="codex-worker")
    p.add_argument("--tier", choices=list(TIERS), default="sol")
    p.add_argument("--model")
    p.add_argument("--reasoning", choices=EFFORTS)
    p.add_argument("--sandbox", choices=["read-only", "workspace-write"], default="workspace-write")
    p.add_argument("--workdir")
    p.add_argument("--session-id")
    p.add_argument("--prompt")
    p.add_argument("--prompt-file")
    p.add_argument("--skip-git-check", action="store_true")
    p.add_argument("--codex-exe")
    a = p.parse_args(argv)

    exe = c.exe_cmd(a.codex_exe or c.find_exe("codex"))
    if a.action == "status":
        for args in (["--version"], ["login", "status"]):
            r = c.run(exe + args)
            print((r.stdout + r.stderr).strip())
        return 0

    model = a.model or TIERS[a.tier][0]
    effort = a.reasoning or TIERS[a.tier][1]
    paths = c.state_paths(a.job)
    common = ["-m", model, "-c", f"model_reasoning_effort={effort}"]

    if a.action == "review":
        cmd = exe + ["exec"] + (["-C", a.workdir] if a.workdir else []) + ["review"] + common
        r = c.run(cmd)
        out = r.stdout + r.stderr
        paths["log"].write_text(out, encoding="utf-8")
        print(out)
        return r.returncode

    prompt = c.read_prompt(a)
    cwd = None
    if a.action == "run":
        cmd = exe + ["exec"] + common + ["-s", a.sandbox, "-o", str(paths["last.md"]), "--color", "never"]
        if a.workdir:
            cmd += ["-C", a.workdir]
        if a.skip_git_check:
            cmd.append("--skip-git-repo-check")
        cmd.append("-")
    else:  # resume
        sid = a.session_id
        if not sid and paths["state.json"].exists():
            sid = c.read_json(paths["state.json"]).get("session_id")
        if not sid:
            sys.exit(f"error: no --session-id and none saved for job '{a.job}'")
        # resume has no -s flag; without this it falls back to a read-only sandbox.
        cmd = exe + ["exec", "resume"] + common + ["-c", f'sandbox_mode="{a.sandbox}"', "-o", str(paths["last.md"])]
        if a.skip_git_check:
            cmd.append("--skip-git-repo-check")
        cmd += [sid, "-"]
        cwd = a.workdir

    started = datetime.now().isoformat()
    if paths["last.md"].exists():
        paths["last.md"].unlink()
    r = c.run(cmd, stdin_text=prompt, cwd=cwd)
    out = r.stdout + r.stderr
    paths["log"].write_text(out, encoding="utf-8")
    m = re.search(r"session id:\s*([0-9a-fA-F-]+)", out)
    sid = m.group(1) if m else (a.session_id or "")
    state = {"job": a.job, "action": a.action, "tier": a.tier, "model": model, "reasoning": effort,
             "sandbox": a.sandbox, "workdir": a.workdir, "session_id": sid, "started_at": started,
             "finished_at": datetime.now().isoformat(), "exit_code": r.returncode,
             "output_file": str(paths["last.md"]), "log_file": str(paths["log"])}
    c.write_json(paths["state.json"], state)

    print("=== CODEX WORKER SUMMARY ===")
    print(f"JOB: {a.job} | TIER: {a.tier} | MODEL: {model} | REASONING: {effort}")
    print(f"SESSION_ID: {sid}\nEXIT_CODE: {r.returncode}\nSTATE_FILE: {paths['state.json']}")
    print("=== LAST MESSAGE ===")
    if paths["last.md"].exists():
        print(paths["last.md"].read_text(encoding="utf-8"))
    else:
        print("\n".join(out.splitlines()[-30:]))
    return r.returncode


if __name__ == "__main__":
    sys.exit(main())
