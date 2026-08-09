from __future__ import annotations

import json
import os
import subprocess
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parent
EXE = ROOT / "build" / "Release" / "glitchscribe_native_benchmark.exe"


class NativeBenchmarkSmokeTests(unittest.TestCase):
    def test_native_benchmark_reports_json_help(self):
        self.assertTrue(EXE.exists(), f"native benchmark is missing: {EXE}")
        env = os.environ.copy()
        env["PATH"] = os.pathsep.join(
            [
                str(EXE.parent),
                r"C:\ct2-build\Release",
                r"C:\Program Files\NVIDIA GPU Computing Toolkit\CUDA\v12.8\bin",
                env.get("PATH", ""),
            ]
        )
        result = subprocess.run(
            [str(EXE), "--help"],
            capture_output=True,
            text=True,
            timeout=10,
            check=True,
            env=env,
        )
        payload = json.loads(result.stdout)
        self.assertEqual(payload["status"], "ok")
        self.assertEqual(payload["language"], "c++")


if __name__ == "__main__":
    unittest.main()
