import base64
import gzip
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from compact_html import (  # noqa: E402
    DECODE_CALL,
    GUNZIP_HELPER,
    PATCHED_CALL,
    CompactError,
    compact,
    verify,
)

MODEL = bytes(range(256)) * 400


def make_export(model: bytes = MODEL) -> bytes:
    b64 = base64.b64encode(model)
    return (
        b"<!DOCTYPE html><html><head><style></style></head><body><script>"
        b'function l_init(){var modelContents="' + b64 + b'";'
        b"viewFile(" + DECODE_CALL + b")}</script></body></html>"
    )


class CompactTest(unittest.TestCase):
    def test_round_trip(self):
        src = make_export()
        out = compact(src)
        verify(src, out)
        self.assertLess(len(out), len(src))
        self.assertIn(PATCHED_CALL, out)
        self.assertNotIn(DECODE_CALL, out)
        self.assertTrue(out.startswith(b"<!DOCTYPE html><html><head>" + GUNZIP_HELPER))

    def test_model_restored_exactly(self):
        out = compact(make_export())
        start = out.find(b'modelContents="') + len(b'modelContents="')
        end = out.find(b'"', start)
        self.assertEqual(gzip.decompress(base64.b64decode(out[start:end])), MODEL)

    def test_rejects_already_compacted(self):
        with self.assertRaisesRegex(CompactError, "already compacted"):
            compact(compact(make_export()))

    def test_rejects_non_edrawings_html(self):
        with self.assertRaises(CompactError):
            compact(b"<!DOCTYPE html><html><head></head><body></body></html>")

    def test_rejects_unknown_viewer(self):
        src = make_export().replace(DECODE_CALL, b"decode(modelContents)")
        with self.assertRaisesRegex(CompactError, "unsupported viewer"):
            compact(src)

    def test_verify_detects_corruption(self):
        src = make_export()
        other = compact(make_export(MODEL[::-1]))
        with self.assertRaisesRegex(CompactError, "differs"):
            verify(src, other)


if __name__ == "__main__":
    unittest.main()
