// Python in the browser, which runs tools/price_page.py on the pack that tool wrote. It keeps the page free while it works. In: { n, job, ... }, a job below. Out: { n, out } | { n, error }.
import { loadPyodide } from "./pyodide/pyodide.mjs";
let py, page;
const LOCK = { info: { abi_version: "2026_0", arch: "wasm32", platform: "emscripten", python: "3.14.2", version: "314.0.8" }, packages: {} }; // no other Python packages
const jobs = {
  async start({ python, pack }) {
    const library = URL.createObjectURL(new Blob([python]));
    py = await loadPyodide({ stdLibURL: library, lockFileContents: JSON.stringify(LOCK) }); URL.revokeObjectURL(library);
    py.unpackArchive(pack, "tar", { extractDir: "/" });
    page = py.runPython(`import json, os, sys
from pathlib import Path
os.environ["POE2_DATA_DIR"] = "/data"
sys.path.insert(0, "/kit/tools")
import price_page
price_page.opened(Path("/pack"))
price_page`);
  },
  slot: ({ text }) => page.slot_of(text) ?? null,
  near({ slot, bytes }) { py.FS.writeFile("/pack/near-" + slot, bytes); },
  ask({ text }) { return JSON.parse(page.said(text)); },
};
let turn = Promise.resolve();
onmessage = ({ data }) => { turn = turn.then(async () => { try { postMessage({ n: data.n, out: await jobs[data.job](data) }); } catch (e) { postMessage({ n: data.n, error: String(e?.message || e).trim().split("\n").pop().slice(0, 300) }); } }); };
