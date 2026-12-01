#!/usr/bin/env python3
"""Local-only git setup and per-worker worktrees outside the project folder.

  worktree.py ensure --project DIR                       git init + baseline commit if needed
  worktree.py add    --project DIR --mode M --job J      branch mt/<M>/<J> at <root>/<project>/<J>
  worktree.py remove --project DIR --mode M --job J
  worktree.py list   --project DIR
Never adds a remote and never pushes. Default root: <user data>/model-team/wt
"""
import argparse
import os
import shutil
import stat
import sys
from pathlib import Path

import _common as c

ID = ["-c", "user.name=model-team", "-c", "user.email=model-team@localhost"]


def default_root():
    base = os.environ.get("LOCALAPPDATA") or os.environ.get("XDG_DATA_HOME") or str(Path.home() / ".local" / "share")
    return Path(base) / "model-team" / "wt"


def git(project, *args, check=True):
    r = c.run(["git", "-C", str(project)] + list(args))
    if check and r.returncode != 0:
        sys.exit(f"git {' '.join(args)} failed:\n{r.stdout}{r.stderr}")
    return r


def force_rmtree(path):
    def retry(func, p, _exc):
        os.chmod(p, stat.S_IWRITE)
        func(p)
    shutil.rmtree(path, onerror=retry)


def commit(project, message):
    # Use the repo's own identity when set, else a local placeholder.
    has_id = git(project, "config", "user.email", check=False).stdout.strip()
    git(project, *([] if has_id else ID), "commit", "-q", "-m", message)


def main(argv=None):
    p = argparse.ArgumentParser()
    p.add_argument("action", choices=["ensure", "add", "remove", "list"])
    p.add_argument("--project", required=True)
    p.add_argument("--mode", choices=["review", "build", "hillclimb"])
    p.add_argument("--job")
    p.add_argument("--root")
    p.add_argument("--base", default="HEAD", help="branch or commit the worktree starts from")
    a = p.parse_args(argv)
    project = Path(a.project).resolve()
    root = Path(a.root) if a.root else default_root()

    is_repo = git(project, "rev-parse", "--is-inside-work-tree", check=False).returncode == 0
    if a.action == "ensure":
        if is_repo:
            print("REPO: existing")
        else:
            git(project, "init", "-q")
            git(project, "add", "-A")
            commit(project, "model-team: baseline")
            print("REPO: created")
        remotes = git(project, "remote").stdout.split()
        print("REMOTE: " + (", ".join(remotes) if remotes else "none"))
        return 0
    if not is_repo:
        print("error: not a git repository; run 'ensure' first")
        return 1
    if a.action == "list":
        print(git(project, "branch", "--list", "mt/*").stdout.rstrip())
        print(git(project, "worktree", "list").stdout.rstrip())
        return 0
    if not (a.mode and a.job):
        print("error: --mode and --job are required")
        return 1
    branch = f"mt/{a.mode}/{a.job}"
    path = root / project.name / a.job

    if a.action == "remove":
        if path.exists():
            git(project, "worktree", "remove", "--force", str(path), check=False)
        # Windows: read-only files can make git's own delete fail, so finish the job here.
        for leftover in (path, project / ".git" / "worktrees" / path.name):
            if leftover.exists():
                force_rmtree(leftover)
        git(project, "worktree", "prune")
        git(project, "branch", "-D", branch, check=False)
        print(f"REMOVED: {branch}")
        return 0

    exists = git(project, "rev-parse", "--verify", "--quiet", branch, check=False).returncode == 0
    if exists or path.exists():
        print(f"error: {branch} or {path} already exists; run 'remove' with the same --mode/--job first")
        return 1
    if git(project, "status", "--porcelain").stdout.strip():
        if git(project, "remote").stdout.strip():
            print("error: uncommitted changes in a repository with a remote; commit or stash them yourself")
            return 1
        git(project, "add", "-A")
        commit(project, "model-team: snapshot")
        print("SNAPSHOT: committed")
    path.parent.mkdir(parents=True, exist_ok=True)
    git(project, "worktree", "add", "-q", "-b", branch, str(path), a.base)
    print(f"WORKTREE: {path}\nBRANCH: {branch}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
