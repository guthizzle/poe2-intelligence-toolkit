// Read one character from its poe.ninja profile page, as lines that `characters.py save` takes.
//
// `python tools/characters.py open <name>` prints the page to open and this script. Run it in the browser on that page; it returns text.
// It only reads what the page itself offers under "Copy PoB code". It asks poe.ninja for nothing new: that is the page's "Refresh character"
// button, which only the signed-in player sees.
// Numbers PoB works out itself, unique ids and empty slots are left out, so that a character is short. Each line carries its Adler-32 sum.
(async () => {
  const sleep = ms => new Promise(r => setTimeout(r, ms));
  const asked = () => performance.getEntriesByType("resource").map(e => e.name).filter(n => /\/profile\/characters\/[^?]*\/model\//.test(n));
  const link = () => document.querySelector('a[href^="pob2://poeninja/"]');
  for (let i = 0; i < 40 && !(link() && asked().length); i++) await sleep(500);
  if (!asked().length) return "FAILED: this page shows no character. Is it the profile page of one?";
  for (let last = 0; last !== asked().length;) { last = asked().length; await sleep(4000); }  // a refresh arrives as one more request
  if (!link()) return document.body.innerText.includes("Character not fetched")
    ? "FAILED: poe.ninja hasn't read this character yet. The player opens this page signed in and presses Refresh character, then run this again"
    : "FAILED: this character has no PoB code on its page (a private or empty profile, or the page still loads)";
  const model = (await (await fetch(asked().pop(), {cache: "force-cache"})).json()).charModel;
  const got = await fetch(link().href.replace("pob2://poeninja/", "https://poe.ninja/poe2/pob/raw/"));
  if (!got.ok) return "FAILED: poe.ninja answered " + got.status + " for the PoB code. Stop, and don't try again now";
  const raw = Uint8Array.from(atob((await got.text()).trim().replace(/-/g, "+").replace(/_/g, "/")), c => c.charCodeAt(0));
  const xml = (await new Response(new Blob([raw]).stream().pipeThrough(new DecompressionStream("deflate"))).text())
    .replace(/\s*<(PlayerStat|MinionStat|FullDPSSkill|Placeholder) [^>]*\/>/g, "").replace(/\nUnique ID: [0-9a-f]+/g, "")
    .replace(/(<Spec [^>]*\bnodes="[^>]*>)\s*<URL>[\s\S]*?<\/URL>/g, "$1")
    .replace(/\s*<Slot itemId="0" itemPbURL="" name="[^"]*"\/>/g, "").replace(/ itemPbURL=""/g, "").replace(/>\s+</g, "><");
  const packed = new Uint8Array(await new Response(new Blob([xml]).stream().pipeThrough(new CompressionStream("deflate"))).arrayBuffer());
  let code = "";
  for (const b of packed) code += String.fromCharCode(b);
  code = btoa(code).replace(/\+/g, "-").replace(/\//g, "_").replace(/=+$/, "");
  const sum = s => { let a = 1, b = 0; for (const c of s) { a = (a + c.charCodeAt(0)) % 65521; b = (b + a) % 65521; } return (b * 65536 + a).toString(16); };
  const head = JSON.stringify({name: model.name, level: model.level, class: model.class, league: model.league, updated: model.updatedUtc, sum: sum(code)});
  return [head, ...code.match(/.{1,80}/g).map((l, i) => i + " " + sum(l) + " " + l)].join("\n");
})()
