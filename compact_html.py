#!/usr/bin/env python3
"""Shrink eDrawings Web HTML exports by compressing the embedded 3D model.

The model stays inside the HTML file and the browser decompresses it on open,
so the result still opens with a double click and needs no server or plugin.
Two formats are available:

* xz (default): smallest file. A 20 KB WebAssembly xz decoder (vendor/xzwasm.min.js)
  is embedded in the page.
* gzip: about 50% larger than xz but faster to open, decoded by the browser's
  native DecompressionStream API.
"""
from __future__ import annotations

import argparse
import base64
import binascii
import functools
import gzip
import lzma
import sys
from pathlib import Path

__version__ = "0.2.0"

MODEL_MARKER = b'var modelContents="'
DECODE_CALL = b"Utils.getUint8Array(modelContents)"
HEAD_TAG = b"<head>"

FORMATS = ("xz", "gzip")
DEFAULT_FORMAT = "xz"
# xz preset 9 (and 9e) saves under 2% over 6 and takes about 40% longer.
DEFAULT_LEVEL = {"xz": 6, "gzip": 9}

# The viewer awaits the value of the decode call, so a function returning a
# Promise<Uint8Array> can replace the synchronous Utils.getUint8Array.
PATCHED_CALLS = {
    "gzip": b"window.__edwGunzip(modelContents)",
    "xz": b"window.__edwUnxz(modelContents)",
}

_BASE64_TO_BYTES = (
    b"var s=atob(b64),n=s.length,u=new Uint8Array(n);"
    b"for(var i=0;i<n;i++)u[i]=s.charCodeAt(i);"
)

GUNZIP_HELPER = (
    b"<script>window.__edwGunzip=function(b64){" + _BASE64_TO_BYTES +
    b"return new Response(new Blob([u]).stream().pipeThrough("
    b"new DecompressionStream('gzip'))).arrayBuffer()"
    b".then(function(b){return new Uint8Array(b)})};</script>"
)

# xzwasm hands out every chunk as a view on the same WebAssembly buffer, which the
# next read overwrites: each chunk must be copied before reading on, or the model
# comes out with the right size and the wrong bytes.
UNXZ_HELPER = (
    b"<script>window.__edwUnxz=function(b64){" + _BASE64_TO_BYTES +
    b"var r=new xzwasm.XzReadableStream(new Blob([u]).stream()).getReader(),parts=[],size=0;"
    b"return(function pump(){return r.read().then(function(c){"
    b"if(!c.done){parts.push(c.value.slice());size+=c.value.length;return pump()}"
    b"var o=new Uint8Array(size),p=0;"
    b"for(var k=0;k<parts.length;k++){o.set(parts[k],p);p+=parts[k].length}"
    b"return o})})()};</script>"
)

# PyInstaller unpacks bundled files under sys._MEIPASS; from source they sit next to this file.
XZWASM_PATH = Path(getattr(sys, "_MEIPASS", Path(__file__).parent)) / "vendor" / "xzwasm.min.js"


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


@functools.lru_cache(maxsize=1)
def _xzwasm() -> bytes:
    lib = XZWASM_PATH.read_bytes()
    if b"</script" in lib.lower():
        raise ValueError(f"{XZWASM_PATH} cannot be inlined in a <script> element")
    return lib


def helper(fmt: str) -> bytes:
    """Return the <script> elements that decompress the model in the browser."""
    if fmt == "gzip":
        return GUNZIP_HELPER
    if fmt == "xz":
        return b"<script>" + _xzwasm() + b"</script>" + UNXZ_HELPER
    raise ValueError(f"unknown format: {fmt}")


def _check_format(fmt: str, level: int | None) -> int:
    if fmt not in FORMATS:
        raise ValueError(f"unknown format: {fmt}")
    level = DEFAULT_LEVEL[fmt] if level is None else level
    if not 1 <= level <= 9:
        raise ValueError(f"compression level must be 1-9, not {level}")
    return level


def _pack(raw: bytes, fmt: str, level: int) -> bytes:
    if fmt == "gzip":
        return gzip.compress(raw, compresslevel=level)
    # xz-embedded, the decoder inside xzwasm, always supports CRC32 but not every build has CRC64.
    return lzma.compress(raw, format=lzma.FORMAT_XZ, check=lzma.CHECK_CRC32, preset=level)


def _unpack(packed: bytes, fmt: str) -> bytes:
    if fmt == "gzip":
        return gzip.decompress(packed)
    return lzma.decompress(packed, format=lzma.FORMAT_XZ)


def _model_span(data: bytes) -> tuple[int, int]:
    start = data.find(MODEL_MARKER)
    if start < 0:
        raise CompactError("not_edrawings", "embedded model not found: not an eDrawings HTML export")
    start += len(MODEL_MARKER)
    end = data.find(b'"', start)
    if end < 0:
        raise CompactError("corrupt_model", "embedded model is not terminated")
    return start, end


def compacted_format(data: bytes) -> str | None:
    """Return the format of a file produced by this tool, or None for any other file."""
    for fmt, call in PATCHED_CALLS.items():
        if call in data:
            return fmt
    return None


def compact(data: bytes, fmt: str = DEFAULT_FORMAT, level: int | None = None) -> bytes:
    """Return the compacted HTML for the given eDrawings export bytes."""
    level = _check_format(fmt, level)
    if compacted_format(data):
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

    packed = base64.b64encode(_pack(raw, fmt, level))
    out = data[:start] + packed + data[end:]
    out = out.replace(DECODE_CALL, PATCHED_CALLS[fmt], 1)
    head = out.find(HEAD_TAG) + len(HEAD_TAG)
    return out[:head] + helper(fmt) + out[head:]


def verify(original: bytes, compacted: bytes) -> None:
    """Check that the compacted file carries the exact same model bytes."""
    fmt = compacted_format(compacted)
    if fmt is None:
        raise CompactError("verify_failed", "verification failed: viewer patch not applied")
    o_start, o_end = _model_span(original)
    c_start, c_end = _model_span(compacted)
    model = base64.b64decode(original[o_start:o_end])
    try:
        restored = _unpack(base64.b64decode(compacted[c_start:c_end]), fmt)
    except (binascii.Error, OSError, EOFError, lzma.LZMAError) as exc:
        raise CompactError("verify_failed", f"verification failed: {exc}") from exc
    if restored != model:
        raise CompactError("verify_failed", "verification failed: restored model differs")
    if compacted.count(PATCHED_CALLS[fmt]) != 1 or DECODE_CALL in compacted:
        raise CompactError("verify_failed", "verification failed: viewer patch not applied")
    if compacted.count(helper(fmt)) != 1:
        raise CompactError("verify_failed", f"verification failed: {fmt} decoder missing")


def default_output(src: Path) -> Path:
    return src.with_name(f"{src.stem}.compressed{src.suffix}")


def compact_file(src: Path, dst: Path | None = None, fmt: str = DEFAULT_FORMAT,
                 level: int | None = None, check: bool = True) -> tuple[Path, int, int]:
    """Compact ``src`` into ``dst`` (default: next to it).

    Returns the output path and the sizes before and after. Raises OSError or
    CompactError; nothing is written when compacting or verification fails.
    """
    dst = dst or default_output(src)
    data = src.read_bytes()
    out = compact(data, fmt, level)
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
    parser.add_argument("-f", "--format", choices=FORMATS, default=DEFAULT_FORMAT,
                        help="xz: smallest file (default); gzip: faster to open")
    parser.add_argument("--verify", action="store_true", help="check the output after writing it")
    parser.add_argument("--level", type=int, choices=range(1, 10), metavar="1-9",
                        help="compression level (default: 6 for xz, 9 for gzip)")
    args = parser.parse_args(argv)

    if args.output and len(args.inputs) > 1:
        parser.error("--output can be used with a single input only")

    failures = 0
    for src in args.inputs:
        try:
            dst, before, after = compact_file(src, args.output, args.format, args.level, args.verify)
        except (OSError, CompactError) as exc:
            print(f"{src}: error: {exc}", file=sys.stderr)
            failures += 1
            continue
        print(f"{src} -> {dst}: {before / 1e6:.1f} MB -> {after / 1e6:.1f} MB")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
