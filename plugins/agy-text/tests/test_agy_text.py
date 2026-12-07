"""Tests for scripts/agy_text.py using a fake agy binary (set through AGY_BIN).

Run: python3 -m unittest discover -s tests   (from plugins/agy-text)
"""
import json
import os
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
SKILL_DIR = os.path.join(HERE, "..", "skills", "agy-text")
SCRIPT = os.path.join(SKILL_DIR, "scripts", "agy_text.py")
SKILL_MD = os.path.join(SKILL_DIR, "SKILL.md")

FAKE_AGY = r'''#!/usr/bin/env python3
import json, os, sys
with open(os.environ["FAKE_ARGV"], "w") as f:
    json.dump(sys.argv[1:], f)
print(json.dumps({"status": "SUCCESS", "response": open(os.environ["FAKE_RESPONSE"]).read(),
                  "usage": {"input_tokens": 1, "output_tokens": 1}}))
'''

SOURCE = "23時15分に遅延が出た。12%のリクエストが遅れた。\n\n```sh\necho hi\n```\n"
GOOD = "## 再構成後の本文\n12%のリクエストが遅れた。23時15分に遅延が出た。\n\n```sh\necho hi\n```\n## 構成の変更点\n- 結論を先にした\n"


class AgyTextTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.agy = os.path.join(self.tmp, "agy")
        with open(self.agy, "w") as f:
            f.write(FAKE_AGY)
        os.chmod(self.agy, 0o755)
        self.src = self.write("src.md", SOURCE)
        self.argv_file = os.path.join(self.tmp, "argv.json")

    def write(self, name, text):
        path = os.path.join(self.tmp, name)
        with open(path, "w", encoding="utf-8") as f:
            f.write(text)
        return path

    def run_script(self, *args, response=GOOD):
        env = dict(os.environ, AGY_BIN=self.agy, FAKE_ARGV=self.argv_file,
                   FAKE_RESPONSE=self.write("resp.txt", response))
        return subprocess.run([sys.executable, SCRIPT, *args], capture_output=True, text=True, env=env)

    def agy_argv(self):
        with open(self.argv_file) as f:
            return json.load(f)

    def test_default_uses_agy_settings(self):
        r = self.run_script(self.src)
        self.assertNotIn("--model", self.agy_argv())
        self.assertNotIn("--effort", self.agy_argv())
        self.assertIn("model=agy-setting effort=agy-setting", r.stderr)

    def test_model_and_effort_passed_when_given(self):
        self.run_script(self.src, "--model", "m1", "--effort", "high")
        argv = self.agy_argv()
        self.assertEqual(argv[argv.index("--model") + 1], "m1")
        self.assertEqual(argv[argv.index("--effort") + 1], "high")

    def test_good_output_passes_check(self):
        r = self.run_script(self.src)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertRegex(r.stderr, r"\[agy-text\] check: (ok|textlint_skipped) \(checked: numbers,code_blocks,causal_connectives")

    def test_refuses_to_overwrite_source(self):
        r = self.run_script(self.src, "--out", self.src)
        self.assertNotEqual(r.returncode, 0)
        with open(self.src, encoding="utf-8") as f:
            self.assertEqual(f.read(), SOURCE)

    def test_refuses_oversized_input(self):
        big = self.write("big.md", "あ" * 300_000)
        r = self.run_script(big)
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("too large", r.stderr)
        self.assertFalse(os.path.exists(self.argv_file))  # agy never called

    def test_strips_preface(self):
        r = self.run_script(self.src, response="以下が再構成した文章です。\n" + GOOD)
        self.assertTrue(r.stdout.startswith("## 再構成後の本文"))

    def test_body_only_and_out(self):
        out = os.path.join(self.tmp, "o", "out.md")
        r = self.run_script(self.src, "--body-only", "--out", out)
        self.assertNotIn("## 構成の変更点", r.stdout)
        with open(out, encoding="utf-8") as f:
            self.assertEqual(f.read(), r.stdout)

    def test_check_flags_missing_number_and_code_change(self):
        bad = "## 再構成後の本文\n23時15分に遅延が出た。\n```sh\necho bye\n```\n## 構成の変更点\n- x\n"
        r = self.run_script(self.src, response=bad)
        self.assertEqual(r.returncode, 5)
        self.assertIn("missing_numbers=12", r.stderr)
        self.assertIn("code_blocks_changed", r.stderr)

    def test_check_flags_new_number_causal_and_missing_heading(self):
        bad = "12%のリクエストが遅れた。そのため23時15分と99件。\n```sh\necho hi\n```\n"
        r = self.run_script(self.src, response=bad)
        self.assertEqual(r.returncode, 5)
        self.assertIn("new_numbers=99", r.stderr)
        self.assertIn("new_causal=そのため", r.stderr)
        self.assertIn("missing_heading", r.stderr)


class SkillMdTest(unittest.TestCase):
    """Lint SKILL.md for rules that would otherwise live in prose."""

    def setUp(self):
        with open(SKILL_MD, encoding="utf-8") as f:
            self.text = f.read()

    def test_frontmatter(self):
        self.assertTrue(self.text.startswith("---\nname: agy-text\n"))
        self.assertIn("allowed-tools: Bash(python3 ${CLAUDE_SKILL_DIR}/scripts/*)", self.text)

    def test_no_hardcoded_model_id(self):
        # The skill must follow agy's configured model; no model ids in the skill text.
        for word in ("gemini-", "hydrogen", "flash", "claude-opus", "claude-sonnet"):
            self.assertNotIn(word, self.text.lower())

    def test_script_commands_in_skill_md_parse(self):
        # Every option the skill mentions must exist in the script's --help.
        import re
        helptext = subprocess.run([sys.executable, SCRIPT, "--help"], capture_output=True, text=True).stdout
        for opt in set(re.findall(r"(?<![\w-])--[a-z][a-z-]+", self.text)):
            self.assertIn(opt, helptext, f"{opt} is in SKILL.md but not in --help")


if __name__ == "__main__":
    unittest.main()
