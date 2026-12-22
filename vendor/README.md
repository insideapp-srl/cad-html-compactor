# Third-party code

`xzwasm.min.js` is embedded in every page compressed with the xz format: it decompresses the model in the
browser. It is copied unchanged from the [xzwasm](https://github.com/SteveSanderson/xzwasm) npm package.

| File | Package | Version | SHA-256 |
|---|---|---|---|
| `xzwasm.min.js` | [xzwasm](https://www.npmjs.com/package/xzwasm) (`dist/package/xzwasm.min.js`) | 0.1.2 | `fb7e7a0e39df438276f290dd15865734d1b81674084cfa36ef0b77042391df9b` |

To update it, replace the file with the one from a newer package version, update this table and run the tests:
`tests/test_browser_helpers.py` runs the decoder in Node.js and checks that it restores the exact model.

## Licenses

**xzwasm**: MIT License, Copyright (c) Steve Sanderson (as declared in the package and in the file header).

> Permission is hereby granted, free of charge, to any person obtaining a copy of this software and associated
> documentation files (the "Software"), to deal in the Software without restriction, including without limitation
> the rights to use, copy, modify, merge, publish, distribute, sublicense, and/or sell copies of the Software, and
> to permit persons to whom the Software is furnished to do so, subject to the following conditions:
>
> The above copyright notice and this permission notice shall be included in all copies or substantial portions of
> the Software.
>
> THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR IMPLIED, INCLUDING BUT NOT LIMITED TO
> THE WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
> AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER LIABILITY, WHETHER IN AN ACTION OF
> CONTRACT, TORT OR OTHERWISE, ARISING FROM, OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS
> IN THE SOFTWARE.

It contains:

- **xz-embedded** by Lasse Collin and Igor Pavlov: public domain, <https://tukaani.org/xz/embedded.html>.
- **walloc**: MIT License, Copyright (c) 2020 Igalia, S.L., <https://github.com/wingo/walloc> (same terms as above).
