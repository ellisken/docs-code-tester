#!/usr/bin/env python3
"""Check the script's exit codes: 0 all clear, 1 a sample failed, 2 the script couldn't check a page.

Standard library only, no network. Run with: python3 tests/test_exit_codes.py
"""

import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parent.parent / "scripts" / "test_code_blocks.py"
GOOD = "```json\n{\"a\": 1}\n```\n"
BAD = "```json\n{\"a\": 1,}\n```\n"
UNREACHABLE = "http://127.0.0.1:1/page.md"  # nothing listens on port 1


class ExitCodes(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)

    def page(self, name, text):
        path = self.folder / name
        path.write_text(text, encoding="utf-8")
        return str(path)

    def run_script(self, *args):
        return subprocess.run([sys.executable, str(SCRIPT), *args], capture_output=True, text=True, timeout=60)

    def test_all_samples_pass(self):
        self.assertEqual(self.run_script(self.page("good.md", GOOD)).returncode, 0)

    def test_page_without_samples_passes(self):
        self.assertEqual(self.run_script(self.page("prose.md", "Just words.\n")).returncode, 0)

    def test_failing_sample(self):
        self.assertEqual(self.run_script(self.page("bad.md", BAD)).returncode, 1)

    def test_missing_page(self):
        p = self.run_script(str(self.folder / "missing.md"))
        self.assertEqual(p.returncode, 2)
        self.assertIn("missing.md", p.stderr)

    def test_missing_page_among_good_pages(self):
        p = self.run_script(self.page("good.md", GOOD), str(self.folder / "missing.md"))
        self.assertEqual(p.returncode, 2)

    def test_failing_sample_outranks_missing_page(self):
        p = self.run_script(self.page("bad.md", BAD), str(self.folder / "missing.md"))
        self.assertEqual(p.returncode, 1)

    def test_index_without_links(self):
        p = self.run_script(self.page("llms.txt", "No links here.\n"), "--index")
        self.assertEqual(p.returncode, 2)
        self.assertIn("no links", p.stderr)

    def test_missing_index(self):
        p = self.run_script(str(self.folder / "llms.txt"), "--index")
        self.assertEqual(p.returncode, 2)
        self.assertNotIn("Traceback", p.stderr)

    def test_index_links_to_unreachable_page(self):
        p = self.run_script(self.page("llms.txt", "- [Page](%s)\n" % UNREACHABLE), "--index")
        self.assertEqual(p.returncode, 2)
        self.assertIn(UNREACHABLE, p.stderr)

    def test_json_report_names_the_problem(self):
        p = self.run_script(str(self.folder / "missing.md"), "--format", "json")
        self.assertEqual(p.returncode, 2)
        self.assertIn('"error"', p.stdout)


if __name__ == "__main__":
    unittest.main()
