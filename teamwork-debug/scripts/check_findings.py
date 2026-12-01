#!/usr/bin/env python3
"""Mechanical checks on bug-hunt findings before anyone spends time verifying them.

  check_findings.py --project DIR --manifest manifest.json --section S01 \
                    --input sol=<file> neon=<file> claude=<file> [astra=<file>] --out S01.checked.json

Each input file holds (or contains a ```json block with) {"files_read": [...], "findings": [...]}.
Per finding: the quoted code must exist in the cited file near the cited lines (else dropped as
"quote_not_found"; if it exists elsewhere in the file the lines are corrected and it is kept).
Per source: files of the section missing from files_read are reported (re-run that source).
"""
import argparse
import json
import re
import sys
from pathlib import Path

SLACK = 5  # lines of tolerance around the cited range


def norm(s):
    return re.sub(r"\s+", " ", s).strip()


def load_report(path):
    text = Path(path).read_text(encoding="utf-8", errors="replace")
    m = re.search(r"```json\s*(\{.*?\})\s*```", text, re.S)
    try:
        return json.loads(m.group(1) if m else text)
    except (json.JSONDecodeError, AttributeError):
        return None


def locate(lines, quote, start, end):
    """Return (line_start, line_end) where the quote occurs, preferring the cited window, else None."""
    q = norm(quote)
    if not q:
        return None
    n_q = max(1, len(quote.strip().splitlines()))
    windows = [range(max(0, start - 1 - SLACK), min(len(lines), end + SLACK)), range(len(lines))]
    # exact line count first so the reported start is the real one; one extra line tolerates rewrapping
    for width in (n_q, n_q + 1):
        for w in windows:
            for i in w:
                if q in norm(" ".join(lines[i:i + width])):
                    return i + 1, i + width
    return None


def main(argv=None):
    p = argparse.ArgumentParser()
    p.add_argument("--project", required=True)
    p.add_argument("--manifest", required=True)
    p.add_argument("--section", required=True)
    p.add_argument("--input", nargs="+", required=True, help="label=path")
    p.add_argument("--out", required=True)
    a = p.parse_args(argv)
    project = Path(a.project).resolve()
    man = json.loads(Path(a.manifest).read_text(encoding="utf-8"))
    sec = next((s for s in man["sections"] if s["id"] == a.section), None)
    if sec is None:
        sys.exit(f"error: section {a.section} not in manifest")
    in_section = set(sec["files"])

    kept, dropped, coverage, broken = [], [], {}, []
    for item in a.input:
        label, _, path = item.partition("=")
        rep = load_report(path)
        if not isinstance(rep, dict) or not isinstance(rep.get("findings"), list):
            broken.append(label)
            continue
        read = {str(f).replace("\\", "/") for f in rep.get("files_read", [])}
        coverage[label] = sorted(in_section - read)
        for f in rep["findings"]:
            f = dict(f, source=label)
            rel = str(f.get("file", "")).replace("\\", "/")
            if rel not in in_section:
                dropped.append(dict(f, reason="file_not_in_section"))
                continue
            lines = (project / rel).read_text(encoding="utf-8", errors="replace").splitlines()
            hit = locate(lines, str(f.get("quote", "")), int(f.get("line_start") or 1), int(f.get("line_end") or f.get("line_start") or 1))
            if hit is None:
                dropped.append(dict(f, reason="quote_not_found"))
                continue
            if hit[0] != f.get("line_start"):
                f["line_note"] = f"cited {f.get('line_start')}, quote found at {hit[0]}"
                f["line_start"], f["line_end"] = hit
            kept.append(f)

    result = {"section": a.section, "kept": kept, "dropped": dropped, "missing_coverage": coverage,
              "unparseable_sources": broken}
    Path(a.out).write_text(json.dumps(result, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"{a.section}: kept {len(kept)}, dropped {len(dropped)}, unparseable {broken or 'none'}")
    for label, miss in coverage.items():
        if miss:
            print(f"  {label} did not read {len(miss)} file(s): {', '.join(miss[:5])}{' ...' if len(miss) > 5 else ''}")
    return 1 if broken or any(coverage.values()) else 0


if __name__ == "__main__":
    sys.exit(main())
