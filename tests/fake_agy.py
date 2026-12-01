"""Stand-in for the agy CLI. FAKE_AGY_MODE picks the output; argv is logged."""
import json
import os
import sys
import tempfile
from pathlib import Path

Path(tempfile.gettempdir(), "model-team").mkdir(parents=True, exist_ok=True)
Path(tempfile.gettempdir(), "model-team", "fake_agy_argv.json").write_text(json.dumps(sys.argv), encoding="utf-8")
mode = "usage" if "/usage" in sys.argv else os.environ.get("FAKE_AGY_MODE", "ok")
ok = {"conversation_id": "c-123", "status": "SUCCESS", "response": "FINE", "usage": {"input_tokens": 1}}
usage = {"status": "SUCCESS", "command": {"name": "usage", "data": {"groups": [
    {"name": "Gemini Models", "buckets": [
        {"window": "weekly", "remaining_fraction": 0.9162, "reset_time": "2099-12-08T06:09:58Z"},
        {"window": "5h", "remaining_fraction": 0.1, "reset_time": "2099-12-01T19:12:34Z"}]},
    {"name": "Claude and GPT models", "buckets": [
        {"window": "weekly", "remaining_fraction": 1, "reset_time": "1970-01-01T00:00:00Z"}]}]}}}
out = {
    "ok": json.dumps(ok),
    "empty": json.dumps(dict(ok, response="  ")),
    "fail": json.dumps(dict(ok, status="ERROR")),
    "notjson": "Error: something broke",
    "usage": json.dumps(usage),
}[mode]
print(out)
