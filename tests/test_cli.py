import os
import unittest
from contextlib import redirect_stdout, redirect_stderr
from io import StringIO
from unittest.mock import patch

from cli import main


class CliTests(unittest.TestCase):
    def test_dry_run_exits_successfully(self):
        stdout = StringIO()
        stderr = StringIO()

        with redirect_stdout(stdout), redirect_stderr(stderr):
            exit_code = main(
                [
                    "--symbol",
                    "BTCUSDT",
                    "--side",
                    "BUY",
                    "--type",
                    "MARKET",
                    "--quantity",
                    "0.001",
                    "--dry-run",
                ]
            )

        self.assertEqual(exit_code, 0)
        self.assertIn("Dry run", stdout.getvalue())
        self.assertEqual(stderr.getvalue(), "")

    def test_missing_credentials_returns_error(self):
        stdout = StringIO()
        stderr = StringIO()

        with patch.dict(os.environ, {}, clear=True):
            with redirect_stdout(stdout), redirect_stderr(stderr):
                exit_code = main(
                    [
                        "--symbol",
                        "BTCUSDT",
                        "--side",
                        "BUY",
                        "--type",
                        "MARKET",
                        "--quantity",
                        "0.001",
                    ]
                )

        self.assertEqual(exit_code, 1)
        self.assertIn("API credentials not found", stderr.getvalue())


if __name__ == "__main__":
    unittest.main()