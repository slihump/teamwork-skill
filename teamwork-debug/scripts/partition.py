#!/usr/bin/env python3
"""Split a project into sections for bug hunting, or make a throwaway copy for repro runs.

  partition.py sections --project DIR [--paths SUB ...] [--max-tokens 60000] [--out manifest.json]
  partition.py copy     --project DIR --dest DIR

Sections keep files of one directory together, in path order, up to --max-tokens each
(estimated as characters / 4). Binary, generated and very large files are skipped and listed.
Read-only for the project: nothing inside it is written.
"""
import argparse
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

SKIP_DIRS = {".git", "node_modules", "__pycache__", ".model-team", "dist", "build", ".venv", "venv", ".idea", ".vscode"}
SKIP_EXT = {".mat", ".pdf", ".png", ".jpg", ".jpeg", ".gif", ".svg", ".ico", ".zip", ".gz", ".7z", ".exe", ".dll",
            ".so", ".dylib", ".bin", ".docx", ".pptx", ".xlsx", ".slx", ".slxc", ".mp4", ".wav", ".lock", ".min.js"}
DOC_EXT = {".md", ".txt", ".rst", ".csv", ".tsv", ".log"}  # context for humans, not code to scan; --include-docs keeps them
MAX_FILE_BYTES = 2_000_000


def candidate_files(project, paths):
    # -z and quotepath=false: otherwise git escapes non-ASCII file names and they silently go missing
    r = subprocess.run(["git", "-c", "core.quotepath=false", "-C", str(project), "ls-files", "-z",
                        "--cached", "--others", "--exclude-standard"], capture_output=True, text=True, encoding="utf-8")
    if r.returncode == 0:
        files = [project / f for f in r.stdout.split("\0") if f]
    else:  # not a git repo: walk the tree, pruning skipped dirs
        files = []
        for d, dirs, fs in os.walk(project):
            dirs[:] = [x for x in dirs if x not in SKIP_DIRS]
            files += [Path(d) / f for f in fs]
    roots = [(project / p).resolve() for p in paths] if paths else [project.resolve()]
    return sorted({f.resolve() for f in files if f.is_file() and any(_under(f.resolve(), r) for r in roots)})


def _under(f, root):
    return f == root or root in f.parents


def skip_reason(f, project, include_docs=False):
    rel = f.relative_to(project)
    if set(rel.parts[:-1]) & SKIP_DIRS:
        return "generated-or-vendored dir"
    if not include_docs and f.suffix.lower() in DOC_EXT:
        return "document or data file (use --include-docs to scan)"
    if any(f.name.lower().endswith(e) for e in SKIP_EXT):
        return "binary or generated extension"
    if f.stat().st_size > MAX_FILE_BYTES:
        return "larger than 2 MB"
    with open(f, "rb") as fh:
        if b"\0" in fh.read(8192):
            return "binary content"
    return None


def sections(project, paths, max_tokens, include_docs=False):
    out, skipped, cur, cur_tok, cur_dir = [], [], [], 0, None
    for f in candidate_files(project, paths):
        rel = f.relative_to(project).as_posix()
        why = skip_reason(f, project, include_docs)
        if why:
            skipped.append({"file": rel, "reason": why})
            continue
        tok = max(1, len(f.read_text(encoding="utf-8", errors="replace")) // 4)
        d = str(Path(rel).parent)
        if cur and (cur_tok + tok > max_tokens or (d != cur_dir and cur_tok > max_tokens // 2)):
            out.append({"files": cur, "tokens": cur_tok})
            cur, cur_tok = [], 0
        cur.append(rel)
        cur_tok += tok
        cur_dir = d
    if cur:
        out.append({"files": cur, "tokens": cur_tok})
    for i, s in enumerate(out, 1):
        s["id"] = f"S{i:02d}"
        s["oversized"] = s["tokens"] > max_tokens
    return {"project": str(project), "max_tokens": max_tokens, "sections": out, "skipped": skipped,
            "total_files": sum(len(s["files"]) for s in out), "total_tokens": sum(s["tokens"] for s in out)}


def main(argv=None):
    p = argparse.ArgumentParser()
    p.add_argument("action", choices=["sections", "copy"])
    p.add_argument("--project", required=True)
    p.add_argument("--paths", nargs="*", default=[])
    p.add_argument("--max-tokens", type=int, default=60000)
    p.add_argument("--include-docs", action="store_true", help="also scan .md/.txt/.rst/.csv/.tsv/.log files")
    p.add_argument("--out")
    p.add_argument("--dest")
    a = p.parse_args(argv)
    project = Path(a.project).resolve()

    if a.action == "copy":
        if not a.dest:
            sys.exit("error: --dest is required")
        dest = Path(a.dest).resolve()
        if _under(dest, project):
            sys.exit("error: --dest must be outside the project")
        if dest.exists():
            shutil.rmtree(dest)
        # keep dependencies (node_modules, venvs, build output) so repro scripts can run in the copy
        shutil.copytree(project, dest, ignore=shutil.ignore_patterns(".git", "__pycache__", ".model-team"))
        print(f"COPY: {dest}")
        return 0

    m = sections(project, a.paths, a.max_tokens, a.include_docs)
    text = json.dumps(m, indent=2, ensure_ascii=False)
    if a.out:
        Path(a.out).write_text(text, encoding="utf-8")
    print(f"SECTIONS: {len(m['sections'])} | FILES: {m['total_files']} | ~TOKENS: {m['total_tokens']} | SKIPPED: {len(m['skipped'])}")
    for s in m["sections"]:
        print(f"  {s['id']}: {len(s['files'])} files, ~{s['tokens']} tokens{' (OVERSIZED)' if s['oversized'] else ''}"
              f" - {s['files'][0]} .. {s['files'][-1]}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
