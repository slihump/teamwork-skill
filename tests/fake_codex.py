"""Stand-in for the codex CLI: logs argv and prints a session id."""
import json
import sys
import tempfile
from pathlib import Path

Path(tempfile.gettempdir(), "model-team", "fake_codex_argv.json").write_text(json.dumps(sys.argv), encoding="utf-8")
sys.stdin.read()
print("session id: 0000aaaa-1111")
