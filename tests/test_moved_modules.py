#!/usr/bin/env python3
"""Check that the script tells a moved module (`fail`) from a package that isn't installed (`env`).

Builds small packages in a throwaway virtual environment.
Standard library only, no network. Run with: python3 tests/test_moved_modules.py
"""

import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import test_code_blocks as checker  # noqa: E402

FILES = {
    "shop/__init__.py": "",
    "shop/cart.py": "class Cart: pass\n",
    "shop/broken.py": "import shop.gone\n",             # the package itself is broken
    "shop/needs_extra.py": "import not_installed_extra\n",
    "cloud/plugins/base.py": "",                         # no __init__.py: a namespace package
    "legacy/__init__.py": "__path__ = __import__('pkgutil').extend_path(__path__, __name__)\n",
}


class MovedModules(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.folder = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.folder.cleanup)
        env = Path(cls.folder.name) / "env"
        subprocess.run([sys.executable, "-m", "venv", "--without-pip", str(env)], check=True)
        cls.python = str(env / ("Scripts/python.exe" if os.name == "nt" else "bin/python"))
        site = subprocess.run([cls.python, "-c", "import sysconfig; print(sysconfig.get_path('purelib'))"],
                              capture_output=True, text=True, check=True).stdout.strip()
        for name, text in FILES.items():
            path = Path(site) / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(text, encoding="utf-8")

    def status(self, code):
        results = checker.check_python({"code": code + "\n"}, self.python, set(), False)
        found = [r for r in results if r["check"] == "import"]
        self.detail = found[0]["detail"] if found else ""
        return found[0]["status"] if found else "pass"

    def test_module_that_exists(self):
        self.assertEqual(self.status("from shop.cart import Cart"), "pass")

    def test_moved_module(self):
        self.assertEqual(self.status("from shop.basket import Cart"), "fail")
        self.assertIn("`shop` is installed but has no module `shop.basket`", self.detail)

    def test_moved_module_with_import_statement(self):
        self.assertEqual(self.status("import shop.basket as basket"), "fail")

    def test_moved_parent_of_a_deeper_module(self):
        self.assertEqual(self.status("from shop.old.place import Cart"), "fail")

    def test_module_inside_a_single_file_module(self):
        self.assertEqual(self.status("from shop.cart.old import Cart"), "fail")

    def test_module_inside_a_built_in_module(self):
        self.assertEqual(self.status("from sys.old import path"), "fail")

    def test_package_that_is_not_installed(self):
        self.assertEqual(self.status("from not_installed import x"), "env")
        self.assertEqual(self.status("from not_installed.sub import x"), "env")

    def test_plugin_missing_from_a_namespace_package(self):
        self.assertEqual(self.status("from cloud.plugins.speech import x"), "env")
        self.assertEqual(self.status("from cloud.plugins import speech"), "env")

    def test_plugin_missing_from_an_older_style_namespace_package(self):
        self.assertEqual(self.status("from legacy.plugin import x"), "env")

    def test_installed_module_that_needs_an_extra(self):
        self.assertEqual(self.status("import shop.needs_extra"), "env")

    def test_installed_module_that_is_broken_itself(self):
        # The sample names a module that exists, so the sample isn't at fault.
        self.assertEqual(self.status("import shop.broken"), "env")


if __name__ == "__main__":
    unittest.main()
