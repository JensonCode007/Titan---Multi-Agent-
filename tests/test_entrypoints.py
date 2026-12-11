"""Check both supported startup paths without connecting to external services."""
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


ROOT = Path(__file__).resolve().parent.parent


class EntryPointTests(unittest.TestCase):
    def test_file_and_module_start_without_import_errors(self):
        env = os.environ.copy()
        env.pop("PYTHONPATH", None)
        env["DATABASE_URL"] = ""
        env["TITAN_MEMORY_ENABLED"] = "false"
        with tempfile.TemporaryDirectory() as outside_directory:
            for command, cwd in [([sys.executable, str(ROOT / "titan" / "main.py")], outside_directory),
                                 ([sys.executable, "-m", "titan.main"], ROOT)]:
                with self.subTest(command=command):
                    result = subprocess.run(command, cwd=cwd, env=env, capture_output=True, text=True, timeout=30)
                    self.assertNotEqual(result.returncode, 0)
                    self.assertIn("Missing configuration: DATABASE_URL", result.stderr)
                    self.assertNotIn("ModuleNotFoundError", result.stderr)


if __name__ == "__main__":
    unittest.main()
