from __future__ import annotations

import os
import unittest
from pathlib import Path


class InstallScriptTests(unittest.TestCase):
    def test_install_script_installs_with_pipx_or_user_pip_fallback(self) -> None:
        script = Path("install.sh")

        self.assertTrue(script.exists())
        self.assertTrue(os.access(script, os.X_OK))

        text = script.read_text()
        self.assertIn("pipx install", text)
        self.assertIn("python3 -m pip install --user", text)
        self.assertIn("python3 -m site --user-base", text)
        self.assertIn('export PATH=\\"$user_bin:\\$PATH\\"', text)
        self.assertIn("gitsync --help", text)


if __name__ == "__main__":
    unittest.main()
