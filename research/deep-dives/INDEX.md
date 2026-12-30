# Deep dives: one concept each, a last resort

`governance/how-to-build.md` and the tools should be enough. A page here is for an agent that is stuck on one concept, and
opening one is a sign that the prompt or a tool lacks something. So pages open only through
`python tools/deep_dive.py open <topic> --stuck "<on what>" --lacked "<what the prompt or tool didn't give>"`, which files the
lack as a tool gap, puts it on the job's receipt and tells the agent to announce it to the owner (decision 0060).
`find.py` doesn't show these pages. Don't read them by hand and don't link to them from a rule, prompt or library page.

What happens to an announcement: whoever keeps the toolkit fixes the prompt or tool when nothing else gets worse by it.
Otherwise, and always when it is critical, it goes to the owner. A page that keeps being opened means its core belongs in the prompt.

A new page: only after an announcement or the owner asks for one. One concept, under 7,000 characters, sources by id, a row here.

| Topic | Game version | Summary |
|---|---|---|
| [defensive-layers](defensive-layers.md) | 1.0.1 | Which defences hold together, what each one misses, and pairs that the current builds use. |
