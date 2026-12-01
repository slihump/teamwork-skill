"""Stand-in for the agy CLI. FAKE_AGY_MODE picks the output; argv is logged."""
import json
import os
import sys
import tempfile
from pathlib import Path

Path(tempfile.gettempdir(), "model-team", "fake_agy_argv.json").write_text(json.dumps(sys.argv), encoding="utf-8")
mode = os.environ.get("FAKE_AGY_MODE", "ok")
ok = {"conversation_id": "c-123", "status": "SUCCESS", "response": "FINE", "usage": {"input_tokens": 1}}
out = {
    "ok": json.dumps(ok),
    "empty": json.dumps(dict(ok, response="  ")),
    "fail": json.dumps(dict(ok, status="ERROR")),
    "notjson": "Error: something broke",
}[mode]
print(out)
