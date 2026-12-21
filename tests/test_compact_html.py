import base64
import gzip
import os
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from compact_html import (  # noqa: E402
    DECODE_CALL,
    ERROR_CODES,
    GUNZIP_HELPER,
    PATCHED_CALL,
    CompactError,
    compact,
    compact_file,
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
        self.assertCode("already_compacted", compact, compact(make_export()))

    def assertCode(self, code, func, *args):
        with self.assertRaises(CompactError) as ctx:
            func(*args)
        self.assertEqual(ctx.exception.code, code)
        self.assertIn(code, ERROR_CODES)

    def test_rejects_non_edrawings_html(self):
        self.assertCode("not_edrawings", compact,
                        b"<!DOCTYPE html><html><head></head><body></body></html>")

    def test_rejects_unknown_viewer(self):
        src = make_export().replace(DECODE_CALL, b"decode(modelContents)")
        self.assertCode("unsupported_viewer", compact, src)

    def test_rejects_corrupt_model(self):
        src = make_export().replace(b'modelContents="', b'modelContents="!!', 1)
        self.assertCode("corrupt_model", compact, src)

    def test_verify_detects_corruption(self):
        src = make_export()
        other = compact(make_export(MODEL[::-1]))
        self.assertCode("verify_failed", verify, src, other)

    def test_compact_file_writes_next_to_input(self):
        with tempfile.TemporaryDirectory() as tmp:
            src = Path(tmp, "model.html")
            src.write_bytes(make_export())
            dst, before, after = compact_file(src)
            self.assertEqual(dst, Path(tmp, "model.compressed.html"))
            self.assertEqual(before, src.stat().st_size)
            self.assertEqual(after, dst.stat().st_size)

    def test_compact_file_writes_nothing_on_error(self):
        with tempfile.TemporaryDirectory() as tmp:
            src = Path(tmp, "page.html")
            src.write_bytes(b"<html><head></head></html>")
            with self.assertRaises(CompactError):
                compact_file(src)
            self.assertEqual(sorted(p.name for p in Path(tmp).iterdir()), ["page.html"])


if __name__ == "__main__":
    unittest.main()
