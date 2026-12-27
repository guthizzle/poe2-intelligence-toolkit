const say = (id, text) => { document.getElementById(id).textContent = text; };
browser.runtime.sendMessage({ ask: true }).then((s) => {
  say("saved", `${s.saved} listings and ${s.sales} of your sales saved since Firefox started${s.waiting ? `, ${s.waiting} waiting` : ""}.`);
  say("seen", `${s.seen} more were already saved.`);
  say("own", s.signedIn ? `Your own listings are left out (${s.own} so far).` : "No signed-in account seen yet, so your own listings can't be told apart.");
  say("error", [s.error && `Not saving right now: ${s.error}. Nothing is lost.`, s.unreadable && `${s.unreadable} could not be read.`].filter(Boolean).join(" "));
});
