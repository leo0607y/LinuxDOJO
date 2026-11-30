# Copyright (c) 2026 leo0607y
"""The coprocess may exit before its output has been completely consumed."""
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

from engine import runner


class CoprocessSolutionTests(unittest.TestCase):
    def test_fast_coprocess_exit_does_not_close_the_reading_descriptor(self):
        with tempfile.TemporaryDirectory(prefix="dojo-coproc-") as directory:
            workspace = Path(directory) / "workspace"
            with patch.object(runner, "WORKSPACE", workspace), patch.object(runner, "STATE", workspace / ".lq_state"):
                mission = runner.get_mission("24-17")
                token = runner.new_token()
                try:
                    ctx = runner.prepare(mission, token)
                    script = mission.render(mission.solution, ctx.data)
                    subprocess.run(["bash", "-c", script], cwd=ctx.work, check=True, timeout=10)
                    for attempt in range(100):
                        process = subprocess.run(["bash", "coproc.sh"], cwd=ctx.work,
                                                 capture_output=True, text=True, timeout=10)
                        self.assertEqual(process.returncode, 0, process.stderr)
                        self.assertEqual(process.stdout.strip(), ctx.data["wn"], f"attempt {attempt}: {process.stderr}")
                        self.assertEqual(process.stderr, "")
                finally:
                    runner.kill_session(token)


if __name__ == "__main__":
    unittest.main()
