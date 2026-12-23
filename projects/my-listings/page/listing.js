// What a copied item says, and which listing it is. Shared by the page and tests/test_listing.js.
const Listing = (() => {
  const PRICE = /^(?:Note|[\w ]*Price)[ \t]*:[ \t]*(.+)$/im;

  // "~b/o 12 divine" or "12x Divine Orb" as {text, amount, unit}. null: the text has no price line.
  function price(text) {
    const line = text.match(PRICE)?.[1].trim().replace(/^~\S+\s*/, "");
    if (!line) return null;
    const m = line.match(/^(\d[\d.,]*)(?:\s*\/\s*(\d[\d.,]*))?\s*x?\s*(\D.*)$/);
    if (!m) return { text: line, amount: null, unit: "" };
    const n = s => +s.replace(/,(?=\d{3}(\D|$))/g, "").replace(",", ".");
    const amount = m[2] ? n(m[1]) / n(m[2]) : n(m[1]);
    const unit = m[3].trim().toLowerCase().replace(/\s+orbs?$/, "").replace(/^orb of (\w+).*$/, "$1").replace(/^mirror of kalandra$/, "mirror");
    return { text: line, amount: isFinite(amount) ? amount : null, unit };
  }

  // The item without its price, roll ranges, tier lines, reminders and requirements, so that Ctrl+C and Ctrl+Alt+C mostly agree
  // and a repriced item stays the same listing. Two copies that look exactly alike can't be told apart.
  function identity(text) {
    return text.replace(/\([^)]*\)/g, "").split(/\r?\n/).map(l => l.replace(/\s*\u2014 Unscalable Value/, "").replace(/\s+/g, " ").trim())
      .filter(l => l && !/^-{4,}$/.test(l) && !PRICE.test(l) && !/^(\{|Requires?\b|Requirements)/.test(l)).sort().join("\n");
  }

  function key(text) { // cyrb53, 53 bits
    let a = 0xdeadbeef, b = 0x41c6ce57;
    for (const c of identity(text)) { const n = c.codePointAt(0); a = Math.imul(a ^ n, 2654435761); b = Math.imul(b ^ n, 1597334677); }
    a = Math.imul(a ^ (a >>> 16), 2246822507) ^ Math.imul(b ^ (b >>> 13), 3266489909);
    b = Math.imul(b ^ (b >>> 16), 2246822507) ^ Math.imul(a ^ (a >>> 13), 3266489909);
    return "i" + (4294967296 * (2097151 & b) + (a >>> 0)).toString(36);
  }

  function read(text) {
    text = text.replace(/\r\n/g, "\n").trim();
    const top = text.split(/^-{4,}$/m)[0].split("\n").map(l => l.trim()).filter(Boolean);
    const field = f => top.find(l => l.startsWith(f + ":"))?.slice(f.length + 1).trim() || "";
    const names = top.filter(l => !/^(Item Class|Rarity):/.test(l));
    return { key: key(text), text, cls: field("Item Class"), rarity: field("Rarity"), name: names[0] || "Unnamed item", base: names[1] || "",
      ilvl: +(text.match(/^Item Level: (\d+)/m)?.[1] || 0), price: price(text) };
  }

  // A craft gets new mods, so it isn't recognised by its text. Its name, base and item level stay: the one row being made or waiting
  // to be confirmed that fits, as a key. Magic and normal items have no name of their own, so they never match.
  function grown(rows, item) {
    const fits = Object.entries(rows).filter(([k, r]) => k !== item.key && (r.state === "making" || r.state === "check") && item.rarity === "Rare" && r.rarity === "Rare"
      && r.name === item.name && r.base === item.base && (!r.ilvl || r.ilvl === item.ilvl));
    return fits.length === 1 ? fits[0][0] : null;
  }

  // "note" and "loose" (its times are from notes, not from a copy) come with rows an agent added, and end with the first real copy.
  // The stored record after one more look at the item. old: the record so far, if any. state: "listed", or "making" for a craft.
  function seen(old, item, at, check, state = "listed") {
    const { key: _, price: p, ...facts } = item, was = old?.price || null, now = p || was;
    const back = old && (old.state === "sold" || old.state === "removed"); // and now there again
    const changed = p && p.text !== was?.text;
    const start = old && !back && old.state !== "making" && old.state !== "check"; // "first" counts from the first look at it on sale
    const { ended: _e, note: _n, loose: _l, ...kept } = back ? { craft: old.craft || false, cost: old.cost || null } : old || {};
    return { count: 1, ...kept, ...(state === "making" ? { craft: true } : {}), ...facts, price: now, state, first: start ? old.first : at, seen: at, check,
      prices: [...(old?.prices || []), ...(changed || (back && now) ? [{ at, text: now.text }] : [])], past: [...(old?.past || []), ...(back ? [{ state: old.state, at: old.ended || old.seen }] : [])] };
  }
  return { read, seen, grown, price, identity };
})();
if (typeof module !== "undefined") module.exports = Listing;
