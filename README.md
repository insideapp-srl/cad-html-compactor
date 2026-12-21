# cad-html-compactor

Shrink 3D model HTML exports produced by **eDrawings Web** (SOLIDWORKS / eDrawings
"Save as HTML") to roughly half their size, while keeping them a single HTML file
that opens with a double click.

> Not affiliated with or endorsed by Dassault Systèmes. eDrawings and SOLIDWORKS
> are trademarks of their respective owners.

## Why

An eDrawings HTML export embeds the whole 3D model as a base64 string inside the
page. The viewer code is only a few MB and already minified, so minifying the
HTML barely helps: almost all the weight is the model, plus the 33% base64
overhead.

This tool gzips the model before re-encoding it, and patches the single line of
the viewer that decodes it so the browser inflates it on open with the native
[`DecompressionStream`](https://developer.mozilla.org/docs/Web/API/DecompressionStream)
API. No server, plugin or third-party library is involved.

Example: a 248 MB assembly export became 124 MB.

## Usage

Requires Python 3.8+, no dependencies.

```sh
python compact_html.py model.html                 # writes model.compressed.html
python compact_html.py model.html -o small.html   # custom output name
python compact_html.py *.html --verify            # batch, with output check
```

Options:

| Option | Description |
| --- | --- |
| `-o`, `--output` | Output path (single input only). Default: `<name>.compressed.html` next to the input. |
| `--verify` | After compacting, check that the restored model is byte-identical and the viewer patch is in place. |
| `--level` | gzip level 1–9 (default 9). |

The input file is never modified. The exit code is non-zero if any input fails.

## Compatibility

- **Inputs:** HTML exports of the eDrawings Web viewer (parts, assemblies,
  drawings). The tool refuses — without writing anything — files that are not
  eDrawings exports, already compacted files, and viewer versions whose code does
  not match what it patches. Tested with viewer 32.5.
- **Browsers:** Chrome / Edge 80+, Firefox 113+, Safari 16.4+.
- **Memory:** the tool loads the whole file in memory (about 3–4× its size); the
  browser needs some extra memory and a few seconds to inflate the model on open.

## Development

```sh
python -m unittest discover tests
```

## License

[MIT](LICENSE)
