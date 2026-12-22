"""Run the JavaScript decompression helpers in Node, as the browser would."""
import os
import random
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, os.path.dirname(__file__))

from compact_html import FORMATS, compact  # noqa: E402
from test_compact_html import make_export  # noqa: E402

NODE = shutil.which("node")
RUNNER = Path(__file__).with_name("run_helpers.js")


def sample_model() -> bytes:
    # Large enough for the xz decoder to return many chunks, compressible like a real model.
    rng = random.Random(1)
    words = [rng.randbytes(rng.randint(4, 64)) for _ in range(2000)]
    return b"".join(rng.choice(words) for _ in range(60000))


# Skipped locally without Node; in CI (GitHub sets CI=true) a missing Node is a failure.
@unittest.skipIf(NODE is None and not os.environ.get("CI"), "Node.js is not installed")
class BrowserHelperTest(unittest.TestCase):
    def setUp(self):
        if NODE is None:
            self.fail("Node.js is required to test the browser helpers")

    def test_helpers_restore_the_exact_model(self):
        model = sample_model()
        self.assertGreater(len(model), 1_000_000)
        with tempfile.TemporaryDirectory() as tmp:
            for fmt in FORMATS:
                with self.subTest(fmt=fmt):
                    page = Path(tmp, f"{fmt}.html")
                    restored = Path(tmp, f"{fmt}.bin")
                    page.write_bytes(compact(make_export(model), fmt))
                    result = subprocess.run([NODE, str(RUNNER), str(page), str(restored)],
                                            capture_output=True, text=True, timeout=120)
                    self.assertEqual(result.returncode, 0, result.stderr)
                    self.assertEqual(restored.read_bytes(), model)


if __name__ == "__main__":
    unittest.main()
