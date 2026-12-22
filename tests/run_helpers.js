// Runs the decompression helpers of a compacted page the way a browser does, then writes
// the model they return. Usage: node run_helpers.js <compacted.html> <model.bin>
// Needs Node 18+ (atob, Blob streams, Response, DecompressionStream, WebAssembly).
"use strict";
const fs = require("fs");
const vm = require("vm");

const [htmlPath, outPath] = process.argv.slice(2);
const html = fs.readFileSync(htmlPath, "latin1");

globalThis.window = globalThis;
globalThis.self = globalThis; // the xzwasm UMD wrapper attaches itself to `self`

const head = html.slice(html.indexOf("<head>") + 6, html.indexOf("<style>"));
const scripts = [...head.matchAll(/<script>([\s\S]*?)<\/script>/g)].map((m) => m[1]);
if (scripts.length === 0) throw new Error("no helper script found");
for (const code of scripts) vm.runInThisContext(code);

const call = html.match(/window\.(__edw\w+)\(modelContents\)/);
if (!call) throw new Error("patched decode call not found");
const marker = 'var modelContents="';
const start = html.indexOf(marker) + marker.length;
const b64 = html.slice(start, html.indexOf('"', start));

Promise.resolve(window[call[1]](b64))
  .then((bytes) => fs.writeFileSync(outPath, bytes))
  .catch((err) => {
    console.error(err);
    process.exit(1);
  });
