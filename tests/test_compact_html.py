import base64
import gzip
import lzma
import os
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from compact_html import (  # noqa: E402
    DECODE_CALL,
    DEFAULT_FORMAT,
    ERROR_CODES,
    FORMATS,
    PATCHED_CALLS,
    CompactError,
    compact,
    compact_file,
    compacted_format,
    helper,
    main,
    verify,
)

MODEL = bytes(range(256)) * 400
UNPACK = {"gzip": gzip.decompress, "xz": lzma.decompress}


def make_export(model: bytes = MODEL) -> bytes:
    b64 = base64.b64encode(model)
    return (
        b"<!DOCTYPE html><html><head><style></style></head><body><script>"
        b'function l_init(){var modelContents="' + b64 + b'";'
        b"viewFile(" + DECODE_CALL + b")}</script></body></html>"
    )


def embedded_model(html: bytes) -> bytes:
    start = html.find(b'modelContents="') + len(b'modelContents="')
    return base64.b64decode(html[start:html.find(b'"', start)])


class CompactTest(unittest.TestCase):
    def assertCode(self, code, func, *args):
        with self.assertRaises(CompactError) as ctx:
            func(*args)
        self.assertEqual(ctx.exception.code, code)
        self.assertIn(code, ERROR_CODES)

    def test_default_format_is_xz(self):
        self.assertEqual(DEFAULT_FORMAT, "xz")
        self.assertEqual(compacted_format(compact(make_export())), "xz")

    def test_round_trip(self):
        for fmt in FORMATS:
            with self.subTest(fmt=fmt):
                src = make_export()
                out = compact(src, fmt)
                verify(src, out)
                self.assertLess(len(out), len(src))
                self.assertEqual(compacted_format(out), fmt)
                self.assertNotIn(DECODE_CALL, out)
                self.assertTrue(out.startswith(b"<!DOCTYPE html><html><head>" + helper(fmt)))

    def test_model_restored_exactly(self):
        for fmt in FORMATS:
            with self.subTest(fmt=fmt):
                self.assertEqual(UNPACK[fmt](embedded_model(compact(make_export(), fmt))), MODEL)

    def test_xz_uses_crc32_check(self):
        # The xz-embedded decoder in the page may lack CRC64, the xz default; byte 7 is the check type.
        packed = embedded_model(compact(make_export(), "xz"))
        self.assertEqual(packed[:6], b"\xfd7zXZ\x00")
        self.assertEqual(packed[7], 0x01)

    def test_xz_decoder_is_embedded(self):
        out = compact(make_export(), "xz")
        self.assertIn(b"XzReadableStream", out)
        self.assertEqual(out.lower().count(b"</script>"), 3)  # decoder, helper, viewer

    def test_rejects_already_compacted(self):
        for first in FORMATS:
            for second in FORMATS:
                with self.subTest(first=first, second=second):
                    self.assertCode("already_compacted", compact, compact(make_export(), first), second)

    def test_rejects_unknown_format(self):
        with self.assertRaises(ValueError):
            compact(make_export(), "zip")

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
        for fmt in FORMATS:
            with self.subTest(fmt=fmt):
                other = compact(make_export(MODEL[::-1]), fmt)
                self.assertCode("verify_failed", verify, make_export(), other)

    def test_verify_detects_damaged_stream(self):
        out = compact(make_export(), "xz")
        pos = out.find(b'modelContents="') + len(b'modelContents="') + 40
        damaged = out[:pos] + (b"B" if out[pos:pos + 1] == b"A" else b"A") + out[pos + 1:]
        self.assertCode("verify_failed", verify, make_export(), damaged)

    def test_verify_rejects_uncompacted_output(self):
        self.assertCode("verify_failed", verify, make_export(), make_export())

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

    def test_cli_format_option(self):
        with tempfile.TemporaryDirectory() as tmp:
            src = Path(tmp, "model.html")
            src.write_bytes(make_export())
            for fmt in FORMATS:
                with self.subTest(fmt=fmt):
                    dst = Path(tmp, f"out-{fmt}.html")
                    self.assertEqual(main([str(src), "-o", str(dst), "--format", fmt, "--verify"]), 0)
                    self.assertIn(PATCHED_CALLS[fmt], dst.read_bytes())


if __name__ == "__main__":
    unittest.main()
