import sys
from pathlib import Path as _Path
sys.path.insert(0, str(_Path(__file__).resolve().parent.parent / "src"))

import tempfile
import unittest
from pathlib import Path
from token_budget.estimator import analyze_budget, generate_aiignore


class ScanLimits(unittest.TestCase):
    def test_single_file_and_ignore_rules(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            path = root / "large data.json"
            path.write_text("x" * 20000)
            with self.assertRaises(ValueError):
                analyze_budget(path, 100)
            rules = generate_aiignore(analyze_budget(root)).splitlines()
            self.assertIn(r"/large\ data.json", rules)

    def test_links_not_counted(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "repo"
            root.mkdir()
            outside = Path(tmp) / "other.txt"
            outside.write_text("hello")
            try:
                (root / "link.txt").symlink_to(outside)
            except (OSError, NotImplementedError):
                self.skipTest("symlinks unavailable")
            self.assertEqual(analyze_budget(root).total_files, 0)
