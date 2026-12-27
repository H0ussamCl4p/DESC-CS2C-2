import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).parent.parent
EXAMPLE = ROOT / "libs" / "features-rs" / "tests" / "example"


class FeaturesTest(unittest.TestCase):
    def test_python_matches_hand_checked_example(self):
        with tempfile.TemporaryDirectory() as folder:
            output = Path(folder) / "features.csv"
            script = ROOT / "libs" / "common" / "features.py"
            subprocess.run(
                [sys.executable, script, EXAMPLE / "events.jsonl", EXAMPLE / "rbac.json", output],
                check=True, capture_output=True,
            )
            expected = (EXAMPLE / "expected.csv").read_text(encoding="utf-8")
            self.assertEqual(output.read_text(encoding="utf-8"), expected)


if __name__ == "__main__":
    unittest.main()
