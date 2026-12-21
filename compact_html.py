#!/usr/bin/env python3
"""Shrink eDrawings Web HTML exports by gzipping the embedded 3D model.

The model stays inside the HTML file: the browser inflates it on open with the
native DecompressionStream API, so the result still opens with a double click
and needs no server, plugin or external library.
"""
from __future__ import annotations

import argparse
import base64
import binascii
import gzip
import sys
from pathlib import Path

__version__ = "0.1.0"

MODEL_MARKER = b'var modelContents="'
DECODE_CALL = b"Utils.getUint8Array(modelContents)"
PATCHED_CALL = b"window.__edwGunzip(modelContents)"
HEAD_TAG = b"<head>"

# Returns a Promise<Uint8Array>; the viewer awaits the value it is given,
# so a Promise can replace the synchronous decode call.
GUNZIP_HELPER = (
    b"<script>window.__edwGunzip=function(b64){var s=atob(b64),n=s.length,"
    b"u=new Uint8Array(n);for(var i=0;i<n;i++)u[i]=s.charCodeAt(i);"
    b"return new Response(new Blob([u]).stream().pipeThrough("
    b"new DecompressionStream('gzip'))).arrayBuffer()"
    b".then(function(b){return new Uint8Array(b)})};</script>"
)


class CompactError(Exception):
    """The input is not a supported export, or the output failed verification.

    ``code`` is a stable identifier (see ERROR_CODES) that a UI can translate.
    """

    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code


ERROR_CODES = (
    "not_edrawings",       # no embedded eDrawings model
    "already_compacted",   # the file was produced by this tool
    "unsupported_viewer",  # eDrawings export whose viewer code does not match the patch
    "corrupt_model",       # the embedded model is truncated or not valid base64
    "verify_failed",       # the output does not restore the exact same model
)


def _model_span(data: bytes) -> tuple[int, int]:
    start = data.find(MODEL_MARKER)
    if start < 0:
        raise CompactError("not_edrawings", "embedded model not found: not an eDrawings HTML export")
    start += len(MODEL_MARKER)
    end = data.find(b'"', start)
    if end < 0:
        raise CompactError("corrupt_model", "embedded model is not terminated")
    return start, end


def compact(data: bytes, level: int = 9) -> bytes:
    """Return the compacted HTML for the given eDrawings export bytes."""
    if PATCHED_CALL in data:
        raise CompactError("already_compacted", "file is already compacted")
    start, end = _model_span(data)
    if data.count(DECODE_CALL) != 1:
        raise CompactError("unsupported_viewer", "unsupported viewer version: model decode call not found")
    if data.find(HEAD_TAG) < 0:
        raise CompactError("unsupported_viewer", "<head> tag not found")

    try:
        raw = base64.b64decode(data[start:end], validate=True)
    except binascii.Error as exc:
        raise CompactError("corrupt_model", f"embedded model is not valid base64: {exc}") from exc

    packed = base64.b64encode(gzip.compress(raw, compresslevel=level))
    out = data[:start] + packed + data[end:]
    out = out.replace(DECODE_CALL, PATCHED_CALL, 1)
    head = out.find(HEAD_TAG) + len(HEAD_TAG)
    return out[:head] + GUNZIP_HELPER + out[head:]


def verify(original: bytes, compacted: bytes) -> None:
    """Check that the compacted file carries the exact same model bytes."""
    o_start, o_end = _model_span(original)
    c_start, c_end = _model_span(compacted)
    model = base64.b64decode(original[o_start:o_end])
    restored = gzip.decompress(base64.b64decode(compacted[c_start:c_end]))
    if restored != model:
        raise CompactError("verify_failed", "verification failed: restored model differs")
    if compacted.count(PATCHED_CALL) != 1 or DECODE_CALL in compacted:
        raise CompactError("verify_failed", "verification failed: viewer patch not applied")
    if compacted.count(GUNZIP_HELPER) != 1:
        raise CompactError("verify_failed", "verification failed: gunzip helper missing")


def default_output(src: Path) -> Path:
    return src.with_name(f"{src.stem}.compressed{src.suffix}")


def compact_file(src: Path, dst: Path | None = None, level: int = 9,
                 check: bool = True) -> tuple[Path, int, int]:
    """Compact ``src`` into ``dst`` (default: next to it).

    Returns the output path and the sizes before and after. Raises OSError or
    CompactError; nothing is written when compacting or verification fails.
    """
    dst = dst or default_output(src)
    data = src.read_bytes()
    out = compact(data, level)
    if check:
        verify(data, out)
    dst.write_bytes(out)
    return dst, len(data), len(out)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("inputs", nargs="+", type=Path, help="eDrawings HTML export(s)")
    parser.add_argument(
        "-o", "--output", type=Path,
        help="output file (single input only; default: <name>.compressed.html)",
    )
    parser.add_argument("--verify", action="store_true", help="check the output after writing it")
    parser.add_argument("--level", type=int, default=9, choices=range(1, 10), metavar="1-9",
                        help="gzip level (default: 9)")
    args = parser.parse_args(argv)

    if args.output and len(args.inputs) > 1:
        parser.error("--output can be used with a single input only")

    failures = 0
    for src in args.inputs:
        try:
            dst, before, after = compact_file(src, args.output, args.level, args.verify)
        except (OSError, CompactError) as exc:
            print(f"{src}: error: {exc}", file=sys.stderr)
            failures += 1
            continue
        print(f"{src} -> {dst}: {before / 1e6:.1f} MB -> {after / 1e6:.1f} MB")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
