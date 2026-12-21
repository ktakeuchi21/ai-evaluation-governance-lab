import { build } from "esbuild";
import { createHash } from "node:crypto";
import { mkdir, copyFile, readFile, writeFile } from "node:fs/promises";
import { resolve, join } from "node:path";
const out = resolve(process.argv[2] || "output/demo/pharma");
await mkdir(out, { recursive: true });
await build({
  entryPoints: ["apps/web/src/pharma/standalone.tsx"],
  outfile: join(out, "lab.js"),
  bundle: true,
  platform: "browser",
  target: "es2021",
  minify: true,
  jsx: "automatic",
  define: { "process.env.NODE_ENV": '"production"' },
});
await copyFile("apps/web/public/pharma/tour.mp3", join(out, "tour.mp3"));
await copyFile("apps/web/src/app/icon.svg", join(out, "icon.svg"));
async function version(name) {
  return createHash("sha256")
    .update(await readFile(join(out, name)))
    .digest("hex")
    .slice(0, 16);
}
await writeFile(
  join(out, "index.html"),
  `<!doctype html>
<html lang="en"><head>
<meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Pharma lab · AI Evaluation &amp; Governance Lab</title>
<meta name="description" content="Replay patient support decisions, compare Foundry evidence and decide whether to pilot an AI capability.">
<link rel="icon" href="./icon.svg"><link rel="stylesheet" href="./lab.css?v=${await version("lab.css")}">
<script defer src="./lab.js?v=${await version("lab.js")}"></script></head>
<body class="ph-standalone"><main id="main"><noscript>Enable JavaScript to explore the evaluation lab.</noscript></main></body></html>`,
);
console.log("Pharma lab built in", out);
