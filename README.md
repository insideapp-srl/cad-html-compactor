<p align="center">
  <img src="assets/icon.svg" width="72" height="72" alt="CAD HTML Compactor logo" />
</p>

<h1 align="center">CAD HTML Compactor</h1>

<p align="center">
  <strong>Halve the size of eDrawings HTML 3D exports</strong>, while keeping them a single HTML file
  that opens with a double click.
</p>

<p align="center">
  <a href="https://github.com/insideapp-srl/cad-html-compactor/releases/latest"><img alt="Download for Windows" src="https://img.shields.io/badge/download-Windows-335eea" /></a>
  <img alt="License: MIT" src="https://img.shields.io/badge/license-MIT-42ba96" />
  <a href="https://ko-fi.com/insideappsrl"><img alt="Support on Ko-fi" src="https://img.shields.io/badge/support-Ko--fi-ff5e5b?logo=kofi&logoColor=white" /></a>
</p>

> Not affiliated with or endorsed by Dassault Systèmes. eDrawings and SOLIDWORKS
> are trademarks of their respective owners.

## Why

An eDrawings HTML export (SOLIDWORKS / eDrawings "Save as HTML") embeds the whole
3D model as a base64 string inside the page. The viewer code is only a few MB and
already minified, so minifying the HTML barely helps: almost all the weight is the
model, plus the 33% base64 overhead.

This tool gzips the model before re-encoding it, and patches the single line of
the viewer that decodes it so the browser inflates it on open with the native
[`DecompressionStream`](https://developer.mozilla.org/docs/Web/API/DecompressionStream)
API. No server, plugin or third-party library is involved.

Example: a 248 MB assembly export became 124 MB.

## Windows app

Download `CadHtmlCompactor-<version>-x64.exe` from
[Releases](https://github.com/insideapp-srl/cad-html-compactor/releases/latest): it is
portable, needs no installation and no Python. Then either:

- drag one or more `.html` files onto the `.exe` icon, or
- open it and drop the files on the window, or pick them with **Browse…**

Each file is saved next to the original as `<name>.compressed.html`; every output is
verified before it is written and the original is never modified. The interface
follows the Windows display language (English or Italian).

Releases are signed with the InsideApp S.r.l. code-signing certificate.

## Command line

Requires Python 3.10+, no dependencies.

```sh
python compact_html.py model.html                 # writes model.compressed.html
python compact_html.py model.html -o small.html   # custom output name
python compact_html.py *.html --verify            # batch, with output check
```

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

Build the Windows executable (PowerShell):

```powershell
python -m pip install -r requirements-build.txt
./build/build_exe.ps1            # dist/CadHtmlCompactor.exe
./build/build_exe.ps1 -OneDir    # dist/CadHtmlCompactor/ (folder build)
```

On machines where Microsoft Defender's ASR rule *"Block executable files from running
unless they meet a prevalence, age, or trusted list criterion"* is enabled, new
unsigned single-file builds are blocked: test with `-OneDir`.

To publish a release, bump `__version__` in `compact_html.py` and push a `vX.Y.Z`
tag: the [release workflow](.github/workflows/release.yml) builds the executable,
signs it on the InsideApp runner and attaches it to the GitHub release.

## Support

CAD HTML Compactor is free and open source. If it saves you time, you can support
our open-source work on [Ko-fi](https://ko-fi.com/insideappsrl). A ⭐ on GitHub helps too!

## License

[MIT](LICENSE)

---

<p align="center">A project by <a href="https://www.insideapp.it">InsideApp</a></p>
