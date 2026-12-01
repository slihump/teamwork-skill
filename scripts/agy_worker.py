#!/usr/bin/env python3
"""Ask Gemini (Antigravity CLI) for an independent, read-only answer.

  agy_worker.py --job J --effort low|medium|high --prompt-file F [--include PATH ...] [--continue]

Read-only is structural, not just a prompt instruction: agy runs with --sandbox
inside a fresh temp workspace that holds only the prompt and copies of --include
paths, so it cannot touch the originals. Exit code 1 on any failed or empty answer.
"""
import argparse
import json
import shutil
import sys
from pathlib import Path

import _common as c

TIMEOUT = {"low": 120, "medium": 240, "high": 600}  # a high-effort plan critique took 311 s
HEADER = ("READ-ONLY TASK. Do not create, edit, or delete files. Do not run Codex, Claude, "
          "or any other agent. Do not delegate. Files you need are in this folder.\n\n")


def main(argv=None):
    p = argparse.ArgumentParser()
    p.add_argument("--job", required=True)
    p.add_argument("--effort", choices=list(TIMEOUT), default="medium")
    p.add_argument("--prompt-file", required=True)
    p.add_argument("--include", nargs="*", default=[])
    p.add_argument("--include-root", help="keep each --include path relative to this folder instead of flattening to its name")
    p.add_argument("--continue", dest="cont", action="store_true")
    p.add_argument("--agy-exe")
    a = p.parse_args(argv)

    paths = c.state_paths(a.job)
    ws = c.STATE_DIR / f"{paths['state.json'].name.split('.')[0]}.ws"
    if ws.exists():
        shutil.rmtree(ws)
    ws.mkdir(parents=True)
    root = Path(a.include_root).resolve() if a.include_root else None
    for src in map(Path, a.include):
        dst = ws / src.name
        if root:  # relative paths are taken from root; files under root keep their relative path
            src = src if src.is_absolute() else root / src
            if root in src.resolve().parents:
                dst = ws / src.resolve().relative_to(root)
        dst.parent.mkdir(parents=True, exist_ok=True)
        (shutil.copytree if src.is_dir() else shutil.copy2)(src, dst)
    prompt = ws / "PROMPT.md"
    prompt.write_text(HEADER + Path(a.prompt_file).read_text(encoding="utf-8"), encoding="utf-8")

    cmd = c.exe_cmd(a.agy_exe or c.find_exe("agy")) + [
        "--model", f"gemini-4-neon-{a.effort}", "--output-format", "json",
        "--print-timeout", f"{TIMEOUT[a.effort]}s", "--sandbox", "--add-dir", str(ws)]
    if a.cont:
        if not paths["state.json"].exists():
            sys.exit(f"error: --continue but no saved conversation for job '{a.job}'")
        cmd += ["--conversation", c.read_json(paths["state.json"])["conversation_id"]]
    # agy ignores stdin and -p eats the next token, so -p must be last.
    cmd += ["-p", f"Read the file {prompt} and follow its instructions exactly."]

    code, data, reason = 1, {}, ""
    try:
        r = c.run(cmd, cwd=ws, timeout=TIMEOUT[a.effort] + 30)
        raw = r.stdout.strip()
        paths["raw.json"].write_text(raw + "\n" + r.stderr, encoding="utf-8")
        data = json.loads(raw[raw.find("{"):]) if "{" in raw else {}
        if not data:
            reason = "no JSON in output"
        elif data.get("status") != "SUCCESS":
            reason = f"status={data.get('status')}"
        elif not str(data.get("response") or "").strip():
            reason = "empty response"
        else:
            code = 0
    except json.JSONDecodeError:
        reason = "output is not JSON"
    except Exception as e:  # timeout or launch failure
        reason = f"{type(e).__name__}: {e}"

    response = str(data.get("response") or "")
    paths["last.md"].write_text(response, encoding="utf-8")
    state = {"job": a.job, "effort": a.effort, "conversation_id": data.get("conversation_id", ""),
             "exit_code": code, "reason": reason, "usage": data.get("usage", {}), "workspace": str(ws)}
    c.write_json(paths["state.json"], state)

    print("=== AGY WORKER SUMMARY ===")
    print(f"JOB: {a.job} | EFFORT: {a.effort}\nCONVERSATION_ID: {state['conversation_id']}")
    print(f"EXIT_CODE: {code}" + (f" ({reason})" if reason else ""))
    print("=== RESPONSE ===")
    print(response)
    return code


if __name__ == "__main__":
    sys.exit(main())
