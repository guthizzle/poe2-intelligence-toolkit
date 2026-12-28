// Fetch files of the game client from GGG's patch server, for datasets that no export covers (first use: tools/monsters.py).
//
//   npm install --ignore-scripts pathofexile-dat     in a scratch folder outside this repository; run the script from there
//   node <repo>/tools/client_files.mjs <patch, e.g. 1.0.0.5.3> <out folder> data/balance/monstertypes.datc64 [more files]
//
// Only the newest patch folder is online. The index is about 140 MB and is kept in the out folder; nothing else is fetched but the
// bundles that hold the files you name. A file that can't be had is named at the end (exit code 1) and the others are still written. curl does the downloads, because Node's own fetch ignores a proxy.
import {execFileSync} from "node:child_process";
import {existsSync, mkdirSync, readFileSync, writeFileSync} from "node:fs";
import {createRequire} from "node:module";
import {basename, join} from "node:path";
import {pathToFileURL} from "node:url";

const [patch, out, ...files] = process.argv.slice(2);
if (!files.length) {
  console.error("usage: node client_files.mjs <patch> <out folder> <file> [more files]");
  process.exit(2);
}
const here = createRequire(join(process.cwd(), "package.json"));  // the package lives where you installed it, not beside this file
const {FileLoader} = await import(pathToFileURL(here.resolve("pathofexile-dat/bundles.js")));
const cache = join(out, "bundles", patch);
mkdirSync(cache, {recursive: true});
const loader = await FileLoader.create({
  async fetchFile(name) {
    const kept = join(cache, name.replaceAll("/", "@"));
    if (!existsSync(kept)) {
      const part = kept + ".part";
      execFileSync("curl", ["-sSf", "-o", part, encodeURI(`https://patch-poe2.poecdn.com/${patch}/Bundles2/${name}`)]);
      execFileSync("mv", [part, kept]);
    }
    return new Uint8Array(readFileSync(kept));
  },
});
const STAR = 42;  // a picture kept elsewhere is only "*" and the place of the real one
let missed = 0;
for (const f of files) {
  try {
    let data = await loader.getFileContents(f);
    for (let hops = 0; data[0] === STAR && data.length < 1000 && hops < 4; hops++) {
      data = await loader.getFileContents(new TextDecoder().decode(data.slice(1)).trim().toLowerCase());
    }
    writeFileSync(join(out, basename(f)), data);
    console.log(`${f}: ${data.length} bytes`);
  } catch (e) {
    missed++;
    console.error(`missed ${f}: ${String(e?.message || e).slice(0, 200)}`);
  }
}
if (missed) process.exit(1);
