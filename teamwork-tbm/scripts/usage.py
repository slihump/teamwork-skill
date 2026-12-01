#!/usr/bin/env python3
"""How much Codex (GPT) and Antigravity (Gemini) usage is left. Read-only, no model calls by default.

  usage.py [--json] [--refresh-codex]

Codex: newest `rate_limits` event in ~/.codex/sessions (or $CODEX_HOME/sessions); it is as fresh as the
last Codex request, so its age is reported. --refresh-codex first sends one tiny Sol request (uses quota).
agy:   `agy --output-format json -p /usage` (a local slash command; no model tokens).
API keys: only reports which key variables are set; providers expose no remaining-balance API.
Claude plan limits are not readable from a script; the skill reads them in the session.
"""
import argparse
import json
import os
import subprocess
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path

API_KEYS = {
    "OPENAI_API_KEY": "https://platform.openai.com/settings/organization/billing",
    "ANTHROPIC_API_KEY": "https://console.anthropic.com/settings/billing",
    "GEMINI_API_KEY": "https://aistudio.google.com/",
    "GOOGLE_API_KEY": "https://console.cloud.google.com/billing",
}


def exe_cmd(exe):
    return [sys.executable, exe] if str(exe).endswith(".py") else [exe]


def run(cmd, **kw):
    try:
        return subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", **kw)
    except (FileNotFoundError, subprocess.TimeoutExpired) as e:
        return subprocess.CompletedProcess(cmd, 1, "", str(e))


def when(epoch_or_iso, now):
    """-> (local time string, 'in Xh Ym') ; None for a missing or epoch-0 reset."""
    if epoch_or_iso in (None, "", 0):
        return None
    t = (datetime.fromtimestamp(epoch_or_iso, timezone.utc) if isinstance(epoch_or_iso, (int, float))
         else datetime.fromisoformat(str(epoch_or_iso).replace("Z", "+00:00")))
    if t.year < 2000:
        return None
    mins = max(0, int((t - now).total_seconds() // 60))
    return t.astimezone().strftime("%m-%d %H:%M"), (f"{mins // 1440}d {mins % 1440 // 60}h" if mins >= 1440
                                                    else f"{mins // 60}h {mins % 60}m")


def codex_usage(home, now, codex_exe=None):
    auth = run(exe_cmd(codex_exe or "codex") + ["login", "status"])
    out = {"tool": "codex", "auth": (auth.stdout + auth.stderr).strip() or "unknown", "windows": []}
    files = sorted((home / "sessions").rglob("*.jsonl"), key=lambda f: f.stat().st_mtime, reverse=True)
    for f in files[:20]:
        for line in reversed(f.read_text(encoding="utf-8", errors="replace").splitlines()):
            if '"rate_limits"' not in line:
                continue
            ev = json.loads(line)
            rl = (ev.get("payload") or {}).get("rate_limits") or {}
            if not rl.get("primary"):
                continue
            out["plan"] = rl.get("plan_type")
            for key in ("primary", "secondary"):
                w = rl.get(key) or {}
                if w:
                    minutes = w.get("window_minutes")
                    out["windows"].append({"name": "5h" if minutes == 300 else "weekly" if minutes == 10080 else f"{minutes}m",
                                           "left_percent": round(100 - float(w.get("used_percent", 0)), 1),
                                           "resets": when(w.get("resets_at"), now)})
            cr = rl.get("credits") or {}
            if cr.get("has_credits") or cr.get("unlimited"):
                out["credits"] = "unlimited" if cr.get("unlimited") else cr.get("balance")
            ts = datetime.fromisoformat(ev["timestamp"].replace("Z", "+00:00"))
            out["as_of"] = ts.astimezone().strftime("%m-%d %H:%M")
            out["age_minutes"] = int((now - ts).total_seconds() // 60)
            return out
    out["note"] = "no Codex rate-limit event found yet; run any Codex request or use --refresh-codex"
    return out


def refresh_codex(codex_exe=None):
    with tempfile.TemporaryDirectory() as d:
        run(exe_cmd(codex_exe or "codex") + ["exec", "-m", "gpt-6.2-sol", "-c", "model_reasoning_effort=low",
                                             "-s", "read-only", "--skip-git-repo-check", "-C", d, "-"],
            input="Reply with exactly: OK", timeout=180)


def agy_usage(now, agy_exe=None):
    r = run(exe_cmd(agy_exe or "agy") + ["--output-format", "json", "-p", "/usage"], timeout=60)
    out = {"tool": "agy", "groups": []}
    try:
        data = json.loads(r.stdout[r.stdout.find("{"):])["command"]["data"]
    except (ValueError, KeyError, TypeError):
        out["note"] = "could not read agy /usage: " + (r.stdout + r.stderr).strip()[:200]
        return out
    for g in data.get("groups", []):
        ws = [{"name": b.get("window"), "left_percent": round(100 * float(b.get("remaining_fraction", 0)), 1),
               "resets": when(b.get("reset_time"), now)} for b in g.get("buckets", [])]
        out["groups"].append({"name": g.get("name"), "windows": ws})
    return out


def text_report(rep):
    lines = []

    def win(w):
        r = w["resets"]
        return f"{w['name']}: {w['left_percent']}% left" + (f" (resets {r[0]}, in {r[1]})" if r else " (full / unused)")

    c = rep["codex"]
    lines.append(f"Codex [{c.get('plan') or '?'}; {c['auth']}]" +
                 (f" as of {c['as_of']} ({c['age_minutes']} min ago)" if "as_of" in c else ""))
    lines += ["  " + win(w) for w in c["windows"]] or [f"  {c.get('note')}"]
    if c.get("credits") is not None:
        lines.append(f"  credits: {c['credits']}")
    a = rep["agy"]
    lines.append("Antigravity (agy)")
    for g in a["groups"]:
        lines.append(f"  {g['name']}: " + "; ".join(win(w) for w in g["windows"]))
    if a.get("note"):
        lines.append(f"  {a['note']}")
    if rep["api_keys"]:
        lines.append("API keys set: " + ", ".join(rep["api_keys"]) + " (remaining balance is only shown in each console)")
    return "\n".join(lines)


def main(argv=None):
    p = argparse.ArgumentParser()
    p.add_argument("--json", action="store_true")
    p.add_argument("--refresh-codex", action="store_true", help="send one tiny Sol request first (uses quota)")
    p.add_argument("--codex-home", default=os.environ.get("CODEX_HOME") or str(Path.home() / ".codex"))
    p.add_argument("--codex-exe")
    p.add_argument("--agy-exe")
    a = p.parse_args(argv)
    now = datetime.now(timezone.utc)
    if a.refresh_codex:
        refresh_codex(a.codex_exe)
    rep = {"codex": codex_usage(Path(a.codex_home), now, a.codex_exe), "agy": agy_usage(now, a.agy_exe),
           "api_keys": {k: v for k, v in API_KEYS.items() if os.environ.get(k)}}
    print(json.dumps(rep, indent=2, ensure_ascii=False) if a.json else text_report(rep))
    return 0


if __name__ == "__main__":
    sys.exit(main())
