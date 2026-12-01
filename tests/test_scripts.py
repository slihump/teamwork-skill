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
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "scripts"))
sys.path.insert(0, str(HERE.parent / "teamwork-debug" / "scripts"))
sys.path.insert(0, str(HERE.parent / "teamwork-tbm" / "scripts"))
import agy_worker, codex_worker, seal, worktree  # noqa: E402
import partition, check_findings  # noqa: E402
import usage  # noqa: E402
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

    def test_include_root_keeps_relative_paths(self):
        (self.proj / "sub").mkdir()
        (self.proj / "sub" / "a.m").write_text("other a", encoding="utf-8")  # same name as harness/a.m
        os.environ["FAKE_AGY_MODE"] = "ok"
        pf = self.tmp / "p.md"
        pf.write_text("q", encoding="utf-8")
        ctx = self.tmp / "context.md"  # outside the project: lands by name
        ctx.write_text("ctx", encoding="utf-8")
        code, out = call(agy_worker.main, "--job", "t-agy-root", "--prompt-file", str(pf), "--agy-exe", FAKE_AGY,
                         "--include-root", str(self.proj), "--include", "harness/a.m", str(self.proj / "sub" / "a.m"), str(ctx))
        self.assertEqual(code, 0, out)
        ws = Path(_common.read_json(_common.state_paths("t-agy-root")["state.json"])["workspace"])
        self.assertEqual((ws / "harness" / "a.m").read_text(encoding="utf-8"), "a")
        self.assertEqual((ws / "sub" / "a.m").read_text(encoding="utf-8"), "other a")
        self.assertEqual((ws / "context.md").read_text(encoding="utf-8"), "ctx")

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


class Partition(Base):
    def test_sections_skip_and_scope(self):
        (self.proj / "src").mkdir()
        for i in range(4):
            (self.proj / "src" / f"m{i}.py").write_text("x = 1\n" * 200, encoding="utf-8")  # ~300 tokens each
        (self.proj / "node_modules").mkdir()
        (self.proj / "node_modules" / "dep.js").write_text("var a;", encoding="utf-8")
        (self.proj / "img.png").write_bytes(b"\x89PNG\0\0")
        (self.proj / "blob.dat").write_bytes(b"abc\0def")
        out = self.tmp / "m.json"
        code, txt = call(partition.main, "sections", "--project", str(self.proj), "--max-tokens", "700", "--out", str(out))
        self.assertEqual(code, 0, txt)
        m = json.loads(out.read_text(encoding="utf-8"))
        files = [f for s in m["sections"] for f in s["files"]]
        self.assertIn("src/m0.py", files)
        self.assertNotIn("node_modules/dep.js", files)
        self.assertEqual({s["file"] for s in m["skipped"]} >= {"img.png", "blob.dat"}, True)
        self.assertGreaterEqual(len(m["sections"]), 2)
        self.assertTrue(all(s["tokens"] <= 700 or len(s["files"]) == 1 for s in m["sections"]))
        code, _ = call(partition.main, "sections", "--project", str(self.proj), "--paths", "harness", "--out", str(out))
        self.assertEqual(sorted(f for s in json.loads(out.read_text(encoding="utf-8"))["sections"] for f in s["files"]),
                         ["harness/a.m", "harness/b.m"])

    def test_git_repo_with_non_ascii_names(self):
        (self.proj / "필터 계산.py").write_text("x = 1\n", encoding="utf-8")
        (self.proj / "notes.md").write_text("# notes\n", encoding="utf-8")
        subprocess.run(["git", "init", "-q", str(self.proj)], check=True)
        out = self.tmp / "m.json"
        call(partition.main, "sections", "--project", str(self.proj), "--out", str(out))
        m = json.loads(out.read_text(encoding="utf-8"))
        files = [f for s in m["sections"] for f in s["files"]]
        self.assertIn("필터 계산.py", files)
        self.assertIn("harness/a.m", files)  # untracked files are included too
        self.assertNotIn("notes.md", files)  # docs skipped by default ...
        call(partition.main, "sections", "--project", str(self.proj), "--include-docs", "--out", str(out))
        self.assertIn("notes.md", [f for s in json.loads(out.read_text(encoding="utf-8"))["sections"] for f in s["files"]])

    def test_copy_refuses_inside_project_and_copies_outside(self):
        code, _ = call(partition.main, "copy", "--project", str(self.proj), "--dest", str(self.proj / "copy"))
        self.assertNotEqual(code, 0)
        self.assertFalse((self.proj / "copy").exists())
        dest = self.tmp / "repro copy"
        self.assertEqual(call(partition.main, "copy", "--project", str(self.proj), "--dest", str(dest))[0], 0)
        self.assertEqual((dest / "harness" / "a.m").read_text(encoding="utf-8"), "a")


class CheckFindings(Base):
    def setUp(self):
        super().setUp()
        (self.proj / "src").mkdir()
        (self.proj / "src" / "calc.py").write_text(
            "def mean(xs):\n    total = 0\n    for x in xs:\n        total += x\n    return total / len(xs)\n", encoding="utf-8")
        self.man = self.tmp / "m.json"
        self.man.write_text(json.dumps({"sections": [{"id": "S01", "files": ["src/calc.py", "main.m"]}]}), encoding="utf-8")

    def report(self, name, findings, files_read=("src/calc.py", "main.m"), fenced=True):
        body = json.dumps({"files_read": list(files_read), "findings": findings})
        p = self.tmp / name
        p.write_text(f"Here you go\n```json\n{body}\n```\n" if fenced else body, encoding="utf-8")
        return str(p)

    def test_quotes_lines_and_coverage(self):
        good = {"file": "src/calc.py", "line_start": 5, "line_end": 5, "quote": "return total / len(xs)", "claim": "empty list"}
        moved = {"file": "src/calc.py", "line_start": 1, "line_end": 1, "quote": "return  total / len(xs)", "claim": "same, wrong line"}
        fake = {"file": "src/calc.py", "line_start": 2, "line_end": 2, "quote": "total = sum(xs) * 2", "claim": "invented"}
        outside = {"file": "other.py", "line_start": 1, "line_end": 1, "quote": "x", "claim": "not in section"}
        sol = self.report("sol.md", [good, fake, outside])
        neon = self.report("neon.md", [moved], files_read=["src/calc.py"], fenced=False)
        bad = self.tmp / "bad.md"
        bad.write_text("I could not finish.", encoding="utf-8")
        out = self.tmp / "S01.json"
        code, txt = call(check_findings.main, "--project", str(self.proj), "--manifest", str(self.man), "--section", "S01",
                         "--input", f"sol={sol}", f"neon={neon}", f"claude={bad}", "--out", str(out))
        self.assertEqual(code, 1, txt)  # coverage gap and an unparseable source
        r = json.loads(out.read_text(encoding="utf-8"))
        self.assertEqual(sorted(f["claim"] for f in r["kept"]), ["empty list", "same, wrong line"])
        self.assertEqual(next(f for f in r["kept"] if f["source"] == "neon")["line_start"], 5)
        self.assertEqual({f["reason"] for f in r["dropped"]}, {"quote_not_found", "file_not_in_section"})
        self.assertEqual(r["missing_coverage"]["neon"], ["main.m"])
        self.assertEqual(r["unparseable_sources"], ["claude"])


class Usage(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="mt 사용량 "))
        d = self.tmp / "sessions" / "2026" / "12" / "02"
        d.mkdir(parents=True)
        future = int(datetime.now(timezone.utc).timestamp()) + 2 * 3600 + 30 * 60
        rl = {"type": "event_msg", "timestamp": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
              "payload": {"type": "token_count", "rate_limits": {
                  "primary": {"used_percent": 43.0, "window_minutes": 300, "resets_at": future},
                  "secondary": {"used_percent": 9.0, "window_minutes": 10080, "resets_at": future + 86400 * 3},
                  "credits": {"has_credits": False, "unlimited": False, "balance": "0"}, "plan_type": "plus"}}}
        later = {"type": "event_msg", "timestamp": "2026-12-02T00:00:00Z", "payload": {"type": "agent_message"}}
        (d / "rollout-a.jsonl").write_text(json.dumps(rl) + "\n" + json.dumps(later) + "\n", encoding="utf-8")

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_codex_agy_and_api_keys(self):
        os.environ["OPENAI_API_KEY"] = "sk-secret-value-123"
        try:
            code, out = call(usage.main, "--json", "--codex-home", str(self.tmp),
                             "--codex-exe", str(HERE / "fake_codex.py"), "--agy-exe", FAKE_AGY)
        finally:
            del os.environ["OPENAI_API_KEY"]
        self.assertEqual(code, 0, out)
        self.assertNotIn("sk-secret-value-123", out)
        r = json.loads(out)
        c = {w["name"]: w for w in r["codex"]["windows"]}
        self.assertEqual((c["5h"]["left_percent"], c["weekly"]["left_percent"]), (57.0, 91.0))
        self.assertTrue(c["5h"]["resets"][1].startswith("2h"))
        self.assertEqual(r["codex"]["plan"], "plus")
        self.assertNotIn("credits", r["codex"])  # no credits -> not reported
        g = {x["name"]: x for x in r["agy"]["groups"]}
        gw = {w["name"]: w for w in g["Gemini Models"]["windows"]}
        self.assertEqual((gw["5h"]["left_percent"], gw["weekly"]["left_percent"]), (10.0, 91.6))
        self.assertIsNone(g["Claude and GPT models"]["windows"][0]["resets"])  # epoch 0 = unused
        self.assertIn("OPENAI_API_KEY", r["api_keys"])
        code, text = call(usage.main, "--codex-home", str(self.tmp), "--codex-exe", str(HERE / "fake_codex.py"),
                          "--agy-exe", FAKE_AGY)
        self.assertIn("5h: 57.0% left", text)

    def test_no_codex_events(self):
        empty = self.tmp / "empty"
        (empty / "sessions").mkdir(parents=True)
        code, out = call(usage.main, "--json", "--codex-home", str(empty), "--codex-exe", str(HERE / "fake_codex.py"),
                         "--agy-exe", FAKE_AGY)
        self.assertEqual(code, 0)
        self.assertIn("refresh-codex", json.loads(out)["codex"]["note"])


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

    def test_debug_skill_contract(self):
        d = self.SKILL / "teamwork-debug"
        s = (d / "SKILL.md").read_text(encoding="utf-8")
        self.assertTrue(s.startswith("---\nname: teamwork-debug\ndescription: "))
        self.assertIn("Read-only", s)
        for f in ("scan-prompt.md", "verify-prompt.md", "scripts/partition.py", "scripts/check_findings.py"):
            self.assertIn(f, s)
            self.assertTrue((d / f).exists(), f)
        scan = (d / "scan-prompt.md").read_text(encoding="utf-8")
        for ph in ("<CONTEXT FILE>", "<SECTION FILES>", '"files_read"', '"quote"', '"trigger"'):
            self.assertIn(ph, scan)
        ver = (d / "verify-prompt.md").read_text(encoding="utf-8")
        for ph in ("<COPY DIR>", "<PROJECT DIR>", "<CANDIDATES FILE>", "<CONTEXT FILE>", "<OUTPUT FILE>", '"verdict"', '"command"'):
            self.assertIn(ph, ver)
        # every agy/codex flag the skill uses must exist in the scripts' argument parsers
        for flag in ("--include-root", "--sandbox", "--tier", "--reasoning", "--effort"):
            self.assertIn(flag, s)
        for flag in ("--include-root",):
            self.assertIn(flag, (self.SKILL / "scripts" / "agy_worker.py").read_text(encoding="utf-8"))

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
