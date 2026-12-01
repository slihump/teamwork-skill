"""Shared helpers for model-team scripts (stdlib only, Windows/macOS/Linux)."""
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

STATE_DIR = Path(tempfile.gettempdir()) / "model-team"


def state_paths(job):
    STATE_DIR.mkdir(parents=True, exist_ok=True)
    safe = re.sub(r"[^A-Za-z0-9_-]", "_", job)
    return {k: STATE_DIR / f"{safe}.{k}" for k in ("state.json", "last.md", "log", "prompt.md", "raw.json")}


def read_prompt(args):
    if getattr(args, "prompt_file", None):
        return Path(args.prompt_file).read_text(encoding="utf-8")
    if getattr(args, "prompt", None):
        return args.prompt
    sys.exit("error: --prompt or --prompt-file is required")


def find_exe(name):
    exe = shutil.which(name)
    if not exe:
        sys.exit(f"error: '{name}' not found on PATH")
    return exe


def exe_cmd(exe):
    # A .py path runs with this interpreter (used by tests to fake a CLI).
    return [sys.executable, exe] if str(exe).endswith(".py") else [exe]


def run(cmd, stdin_text=None, cwd=None, timeout=None):
    return subprocess.run(cmd, input=stdin_text, cwd=cwd, timeout=timeout,
                          capture_output=True, text=True, encoding="utf-8", errors="replace")


def write_json(path, obj):
    Path(path).write_text(json.dumps(obj, indent=2, ensure_ascii=False), encoding="utf-8")


def read_json(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))
