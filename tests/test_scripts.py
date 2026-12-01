"""Run: python tests/test_scripts.py   (stdlib unittest; needs git on PATH)"""
import contextlib
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "scripts"))
import agy_worker, codex_worker, seal, worktree  # noqa: E402
import _common  # noqa: E402

FAKE_AGY = str(HERE / "fake_agy.py")


def call(fn, *argv):
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        try:
            code = fn(list(argv))
        except SystemExit as e:
            code = e.code if isinstance(e.code, int) else 1
            buf.write(str(e.code))
    return code, buf.getvalue()


def git(d, *a):
    return subprocess.run(["git", "-C", str(d)] + list(a), capture_output=True, text=True, encoding="utf-8").stdout


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="mt 테스트 "))  # space + Korean on purpose
        self.proj = self.tmp / "mt 프로젝트"
        (self.proj / "harness").mkdir(parents=True)
        (self.proj / "harness" / "a.m").write_text("a", encoding="utf-8")
        (self.proj / "harness" / "b.m").write_text("b", encoding="utf-8")
        (self.proj / "main.m").write_text("main", encoding="utf-8")

    def tearDown(self):
        subprocess.run(["git", "-C", str(self.proj), "worktree", "prune"], capture_output=True)
        shutil.rmtree(self.tmp, ignore_errors=True)


class AgyWorker(Base):
    def run_mode(self, mode, *extra):
        os.environ["FAKE_AGY_MODE"] = mode
        pf = self.tmp / "p.md"
        pf.write_text("question", encoding="utf-8")
        return call(agy_worker.main, "--job", "t-agy", "--prompt-file", str(pf), "--agy-exe", FAKE_AGY,
                    "--include", str(self.proj / "main.m"), *extra)

    def test_ok_saves_conversation_and_isolates_workspace(self):
        code, out = self.run_mode("ok")
        self.assertEqual(code, 0, out)
        state = _common.read_json(_common.state_paths("t-agy")["state.json"])
        self.assertEqual(state["conversation_id"], "c-123")
        ws = Path(state["workspace"])
        self.assertTrue((ws / "main.m").exists())
        self.assertNotIn(str(self.proj), str(ws))
        argv = json.loads((_common.STATE_DIR / "fake_agy_argv.json").read_text(encoding="utf-8"))
        self.assertIn("--sandbox", argv)
        self.assertEqual(argv[-2], "-p")
        self.assertTrue((ws / "PROMPT.md").read_text(encoding="utf-8").startswith("READ-ONLY TASK"))

    def test_failures_exit_1(self):
        for mode in ("empty", "fail", "notjson"):
            code, out = self.run_mode(mode)
            self.assertEqual(code, 1, f"{mode}: {out}")

    def test_continue_passes_saved_conversation(self):
        self.run_mode("ok")
        code, _ = self.run_mode("ok", "--continue")
        argv = json.loads((_common.STATE_DIR / "fake_agy_argv.json").read_text(encoding="utf-8"))
        self.assertEqual(code, 0)
        self.assertEqual(argv[argv.index("--conversation") + 1], "c-123")


class CodexWorker(unittest.TestCase):
    def test_resume_keeps_write_sandbox_and_session(self):
        fake = str(HERE / "fake_codex.py")
        code, _ = call(codex_worker.main, "run", "--job", "t-codex", "--prompt", "x", "--codex-exe", fake)
        self.assertEqual(code, 0)
        call(codex_worker.main, "resume", "--job", "t-codex", "--prompt", "y", "--codex-exe", fake)
        argv = json.loads((_common.STATE_DIR / "fake_codex_argv.json").read_text(encoding="utf-8"))
        self.assertIn('sandbox_mode="workspace-write"', argv)
        self.assertEqual(argv[-2:], ["0000aaaa-1111", "-"])

    def test_max_effort_rejected(self):
        code, _ = call(codex_worker.main, "run", "--reasoning", "max", "--prompt", "x")
        self.assertNotEqual(code, 0)


class Seal(Base):
    def cfg(self, patterns):
        (self.proj / ".model-team").mkdir(exist_ok=True)
        (self.proj / ".model-team" / "config.json").write_text(json.dumps({"protected": patterns}), encoding="utf-8")

    def test_seal_detects_change_and_addition(self):
        self.cfg(["harness/*.m"])
        p = str(self.proj)
        self.assertEqual(call(seal.main, "seal", "--project", p)[0], 0)
        self.assertEqual(call(seal.main, "check", "--project", p)[0], 0)
        (self.proj / "harness" / "a.m").write_text("A", encoding="utf-8")
        code, out = call(seal.main, "check", "--project", p)
        self.assertEqual(code, 1)
        self.assertIn("changed: harness/a.m", out)
        (self.proj / "harness" / "a.m").write_text("a", encoding="utf-8")
        (self.proj / "harness" / "new.m").write_text("n", encoding="utf-8")
        code, out = call(seal.main, "check", "--project", p)
        self.assertEqual(code, 1)
        self.assertIn("added: harness/new.m", out)

    def test_no_match_is_error(self):
        self.cfg(["nothing/*"])
        self.assertEqual(call(seal.main, "seal", "--project", str(self.proj))[0], 1)


class Worktree(Base):
    def wt(self, *a):
        return call(worktree.main, *a, "--project", str(self.proj), "--root", str(self.tmp / "wt"))

    def test_full_cycle(self):
        code, out = self.wt("ensure")
        self.assertEqual(code, 0)
        self.assertIn("REPO: created", out)
        self.assertIn("REMOTE: none", out)
        self.assertIn("model-team: baseline", git(self.proj, "log", "--oneline"))
        self.assertIn("REPO: existing", self.wt("ensure")[1])

        code, out = self.wt("add", "--mode", "build", "--job", "sol1")
        self.assertEqual(code, 0, out)
        wt1 = self.tmp / "wt" / self.proj.name / "sol1"
        self.assertTrue((wt1 / "main.m").exists())
        self.assertIn("mt/build/sol1", git(self.proj, "branch"))
        self.assertEqual(self.wt("add", "--mode", "build", "--job", "sol1")[0], 1)

        (self.proj / "main.m").write_text("edited", encoding="utf-8")
        code, out = self.wt("add", "--mode", "build", "--job", "sol2")
        self.assertEqual(code, 0, out)
        self.assertIn("SNAPSHOT", out)
        self.assertEqual((self.tmp / "wt" / self.proj.name / "sol2" / "main.m").read_text(encoding="utf-8"), "edited")

        bare = self.tmp / "remote.git"
        subprocess.run(["git", "init", "-q", "--bare", str(bare)], check=True)
        git(self.proj, "remote", "add", "origin", str(bare))
        (self.proj / "main.m").write_text("edited again", encoding="utf-8")
        before = git(self.proj, "rev-list", "--count", "HEAD")
        self.assertEqual(self.wt("add", "--mode", "build", "--job", "sol3")[0], 1)
        self.assertEqual(git(self.proj, "rev-list", "--count", "HEAD"), before)

        git(self.proj, "checkout", "--", "main.m")  # undo the dirty state left for the sol3 check
        wt1_file = wt1 / "only_on_sol1.m"
        wt1_file.write_text("x", encoding="utf-8")
        git(wt1, "add", "-A")
        git(wt1, "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-q", "-m", "sol1 work")
        code, out = self.wt("add", "--mode", "hillclimb", "--job", "hc1", "--base", "mt/build/sol1")
        self.assertEqual(code, 0, out)
        hc1 = self.tmp / "wt" / self.proj.name / "hc1"
        self.assertTrue((hc1 / "only_on_sol1.m").exists())
        os.chmod(hc1 / "only_on_sol1.m", 0o444)  # read-only file must not block removal
        os.chmod(self.proj / ".git" / "worktrees" / "hc1" / "HEAD", 0o444)
        self.assertEqual(self.wt("remove", "--mode", "hillclimb", "--job", "hc1")[0], 0)
        self.assertFalse(hc1.exists())
        self.assertFalse((self.proj / ".git" / "worktrees" / "hc1").exists())

        self.assertEqual(self.wt("remove", "--mode", "build", "--job", "sol1")[0], 0)
        self.assertFalse(wt1.exists())
        self.assertNotIn("mt/build/sol1", git(self.proj, "branch"))
        self.assertEqual(git(self.proj, "remote").split(), ["origin"])


class Docs(unittest.TestCase):
    SKILL = HERE.parent

    def texts(self):
        for f in self.SKILL.rglob("*"):
            if f.is_file() and not {"tests", "__pycache__", ".git"} & set(f.parts):
                yield f, f.read_text(encoding="utf-8")

    def test_no_project_or_domain_terms(self):
        import re
        bad = re.compile(r"\b(EKF|Kalman|FIR|EFIR|UFIR|NEES|NIS|MATLAB|Matlab|Mahalanobis|UWB)\b")
        hits = [f.name for f, t in self.texts() if bad.search(t)]
        self.assertEqual(hits, [])

    def test_referenced_scripts_exist_and_config_parses(self):
        import re
        skill = (self.SKILL / "SKILL.md").read_text(encoding="utf-8")
        self.assertTrue(skill.startswith("---\nname: teamwork\ndescription: "))
        for name in set(re.findall(r"scripts/(\w+\.py)", skill)):
            self.assertTrue((self.SKILL / "scripts" / name).exists(), name)
        cfg = json.loads((self.SKILL / "templates" / "config.json").read_text(encoding="utf-8"))
        for key in ("spec", "rules", "verify", "protected", "editable", "expected", "metric", "holdout"):
            self.assertIn(key, cfg)
        for name in set(re.findall(r"templates/([\w-]+\.\w+)", skill)):
            self.assertTrue((self.SKILL / "templates" / name).exists(), name)

    def test_critique_is_a_separate_read_only_skill(self):
        crit = self.SKILL / "teamwork-critique"
        t = (crit / "critique-prompt.md").read_text(encoding="utf-8")
        self.assertIn("<PLAN FILE>", t)  # the critique SKILL.md tells Claude to replace this placeholder
        self.assertIn("| # | Quote (one line copied from the plan) | Kind | Severity | Fix (one line) | How to check |", t)
        for word in ("missing", "contradiction", "unverifiable", "gameable", "risk", "over-scope", "blocker"):
            self.assertIn(word, t)
        cs = (crit / "SKILL.md").read_text(encoding="utf-8")
        self.assertTrue(cs.startswith("---\nname: teamwork-critique\ndescription: "))
        self.assertIn("critique-prompt.md", cs)
        self.assertIn("Read-only", cs)
        self.assertIn("agy_worker.py", cs)
        # teamwork itself must never run the critique automatically
        for f in ("SKILL.md", "modes/build.md", "modes/hillclimb.md", "modes/review.md"):
            self.assertNotIn("plan gate", (self.SKILL / f).read_text(encoding="utf-8").lower(), f)
        skill = (self.SKILL / "SKILL.md").read_text(encoding="utf-8")
        self.assertIn("/teamwork-critique", skill)
        self.assertIn("only after the user says yes", skill)  # AGENTS.md / CLAUDE.md need approval


if __name__ == "__main__":
    unittest.main(verbosity=2)
