#!/usr/bin/env python3
"""Hash-seal the files listed in <project>/.model-team/config.json "protected".

  seal.py seal  --project DIR   -> writes .model-team/seal.json
  seal.py check --project DIR   -> exit 0 if unchanged, 1 if changed/added/missing
"""
import argparse
import hashlib
import sys
from pathlib import Path

import _common as c


def hashes(project):
    cfg = c.read_json(project / ".model-team" / "config.json")
    files = set()
    for pattern in cfg.get("protected", []):
        files.update(f for f in project.glob(pattern) if f.is_file())
    return {f.relative_to(project).as_posix(): hashlib.sha256(f.read_bytes()).hexdigest()
            for f in sorted(files)}


def main(argv=None):
    p = argparse.ArgumentParser()
    p.add_argument("action", choices=["seal", "check"])
    p.add_argument("--project", required=True)
    a = p.parse_args(argv)
    project = Path(a.project).resolve()
    seal_file = project / ".model-team" / "seal.json"
    now = hashes(project)
    if not now:
        print("error: 'protected' patterns matched no files")
        return 1
    if a.action == "seal":
        c.write_json(seal_file, now)
        print(f"SEALED: {len(now)} files -> {seal_file}")
        return 0
    if not seal_file.exists():
        print("error: no seal.json; run 'seal' first")
        return 1
    old = c.read_json(seal_file)
    bad = sorted(k for k in old.keys() | now.keys() if old.get(k) != now.get(k))
    for k in bad:
        state = "missing" if k not in now else "added" if k not in old else "changed"
        print(f"{state}: {k}")
    print("SEAL: OK" if not bad else f"SEAL: BROKEN ({len(bad)} files)")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
