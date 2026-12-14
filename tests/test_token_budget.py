import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from token_budget.cli import main  # noqa: E402
from token_budget.estimator import analyze_budget, estimate_costs, estimate_text_tokens, generate_aiignore  # noqa: E402


class TestTokenBudget(unittest.TestCase):
    def test_token_estimation(self) -> None:
        self.assertGreater(estimate_text_tokens("def hello(): return 42", ".py"), 0)
        self.assertEqual(estimate_text_tokens("", ".py"), 0)

    def test_analyze_detects_context_hogs_and_generates_ignore(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "src").mkdir()
            (root / "src" / "main.py").write_text("print('hello')\n" * 50, encoding="utf-8")
            (root / "package-lock.json").write_text('{"a": 1}\n' * 1000, encoding="utf-8")
            (root / "bundle.min.js").write_text("var x=1;" * 500, encoding="utf-8")

            report = analyze_budget(root)
            self.assertEqual(report.total_files, 3)
            self.assertGreater(report.total_tokens, 1000)
            hog_paths = {h.path for h in report.hogs}
            self.assertIn("package-lock.json", hog_paths)
            self.assertIn("bundle.min.js", hog_paths)

            costs = estimate_costs(report.total_tokens)
            self.assertGreaterEqual(len(costs), 5)

            ignore_txt = generate_aiignore(report)
            self.assertIn("package-lock.json", ignore_txt)
            self.assertEqual(main(["analyze", str(root), "--json"]), 0)


if __name__ == "__main__":
    unittest.main()
