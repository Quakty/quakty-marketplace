import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).with_name("ruleset.py")
OK = "".join(f"- 規範{{0}}{i} #why: 原因 #forever\n" for i in range(3))


class RulesetTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = Path(tmp.name).resolve()
        self.config = self.tmp / "config"
        self.config.mkdir()
        self.repo = self.tmp / "repo"
        self.repo.mkdir()
        self.git("init", "-q")

    def git(self, *args):
        subprocess.run(["git", "-C", self.repo, "-c", "user.name=t", "-c", "user.email=t@t", *args], check=True, capture_output=True)

    def write(self, rel, text):
        path = self.repo / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
        return path

    def run_script(self, *args, stdin="", project=None):
        env = {**os.environ, "CLAUDE_CONFIG_DIR": str(self.config), "CLAUDE_PROJECT_DIR": str(project or self.repo)}
        r = subprocess.run([sys.executable, SCRIPT, *map(str, args)], input=stdin, capture_output=True, text=True, env=env, cwd=self.repo)
        self.assertEqual(r.stderr, "")
        return r

    def hook(self, event, project=None, **data):
        out = self.run_script("hook", project=project, stdin=json.dumps({"hook_event_name": event, "cwd": str(self.repo), **data})).stdout
        return json.loads(out) if out else None

    def check_root(self, text):
        self.write("CLAUDE.md", text)
        return self.run_script("check", self.repo)

    def test_valid(self):
        for text in (
            "# 標題\n> 說明\n\n- a #why: b #review: 2999-01-01\n1. c #why: d #until: 升級到 v3\n- e\n  - 細節\n\n  #why: f #forever\n",
            "段落規範 #why: b #forever\n\n```\n- code\n```\n<!-- - 註解 -->\n@AGENTS.md\n",
            "<!-- Generated. Do not edit. -->\n- 沒標籤\n",
            "* a\n  #why: b\n  #until: 2999-01-01\n",
        ):
            r = self.check_root(text)
            self.assertEqual(r.returncode, 0, text + r.stdout)

    def test_invalid(self):
        for text in (
            "- a", "段落", "- a #why: b", "- a #forever", "- a #why: #forever", "- a #why: b #forever #review: 2999-01-01",
            "- a #why: b #why: c #forever", "- a #why: b #review: 明年", "- a #why: b #review: 2999-02-30",
            "- a #why: b #until:", "- a #why: b #until: 2999/1/1", "- `#why: b #forever`", "- #why: b #forever",
            "- a #why: b #forever\n- c", "- a #why: b #forever\n\n後面的段落",
        ):
            self.assertEqual(self.check_root(text).returncode, 1, text)

    def test_layers(self):
        self.write("CLAUDE.md", "- a #why: b #forever\n")
        rel = ""
        for i in range(2, 6):
            rel += f"d{i}/"
            self.write(rel + "CLAUDE.md", OK.format(i))
        self.assertEqual(self.run_script("check").returncode, 0)
        self.write(rel + "d6/CLAUDE.md", OK.format(6))
        self.assertIn("第 6 層", self.run_script("check").stdout)
        self.write("x/CLAUDE.md", "- 1 #why: b #forever\n- 2 #why: b #forever\n")
        self.assertIn("只有 2 條", self.run_script("check").stdout)

    def test_ignored_dirs_skipped(self):
        self.write(".gitignore", "build/\n")
        self.write("build/CLAUDE.md", "- a")
        self.write("node_modules/x/CLAUDE.md", "- a")
        self.assertEqual(self.run_script("check").returncode, 0)

    def test_duplicates_and_worktrees(self):
        self.write("CLAUDE.md", "- 甲 #why: b #review: 2020-01-01\n")
        self.git("add", ".")
        self.git("commit", "-qm", "x")
        outside, inside = self.tmp / "wt", self.repo / "wt"
        self.git("worktree", "add", "-q", outside)
        self.git("worktree", "add", "-q", "-b", "wt2", inside)
        out = self.run_script("check", self.repo, outside, inside).stdout
        self.assertIn("文字相同的規範（0）", out)
        self.assertIn("到期（1）", out)
        # 同一 worktree 內、或與使用者層級重複，仍要抓到
        (outside / "CLAUDE.md").write_text("- 甲 #why: b #forever\n- 甲。 #why: c #forever\n", encoding="utf-8")
        self.assertIn("文字相同的規範（1）", self.run_script("check", self.repo, outside).stdout)
        (self.config / "CLAUDE.md").write_text("- 甲 #why: b #forever\n", encoding="utf-8")
        self.assertIn("文字相同的規範（1）", self.run_script("check").stdout)

    def test_review_shared_between_worktrees(self):
        self.write("CLAUDE.md", "- 甲 #why: b #review: 2020-01-01\n")
        self.git("add", ".")
        self.git("commit", "-qm", "x")
        wt = self.tmp / "wt"
        self.git("worktree", "add", "-q", wt)
        self.assertIn("1 條規範到期、超過 30 天", self.hook("SessionStart", project=wt)["systemMessage"])
        self.run_script("mark", self.repo)
        self.assertIsNone(self.hook("SessionStart", project=wt))

    def test_blocking_hooks(self):
        path = self.write("CLAUDE.md", "- a")
        post = {"tool_input": {"file_path": str(path)}}
        self.assertEqual(self.hook("PostToolUse", **post)["decision"], "block")
        log = self.tmp / "log.jsonl"
        log.write_text('{"timestamp":"2020-01-01T00:00:00.000Z"}\n')
        self.assertEqual(self.hook("Stop", transcript_path=str(log))["decision"], "block")
        self.assertIsNone(self.hook("Stop", transcript_path=str(log), stop_hook_active=True))
        log.write_text('{"timestamp":"2999-01-01T00:00:00.000Z"}\n')
        self.assertIsNone(self.hook("Stop", transcript_path=str(log)))
        path.write_text("- a #why: b #forever\n")
        self.assertIsNone(self.hook("PostToolUse", **post))


if __name__ == "__main__":
    unittest.main()
