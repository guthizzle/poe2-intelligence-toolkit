# Gaps: what the toolkit lacks, in data and in tools

The owner (2026-12-23): agents should report every tool that falls short, because that is how the toolkit gets better. `python tools/gaps.py list` shows both kinds, the most costly tool gaps first. Work them from the top.

## When a tool falls short

A tool that couldn't do what the job needed, gave a wrong answer, crashed, was too slow, or doesn't exist: say so while you
still know why, in one line, and carry on.

```
python tools/gaps.py tool mana_fix.py --needed "count the mana a crossbow shot costs" --instead "worked it out by hand" --minutes 4
```

- Reports go to the private folder, not Git, so a job that changes nothing in Git can file one. Name no person in them.
- The same gap reported again adds to its count and cost. `python tools/task.py own-method` files one by itself.
- `python tools/task.py finish` asks for them. "None" is refused while the job's log shows a tool that crashed, a tool that was
  looked at and never run, or a search of your own.
- **Closing:** `python tools/gaps.py close T-<id> --fixed "<the command or function that does it now>"` once that is on main, or `--why "<reason>"`. If
  it comes back, a new report opens it again. A tool's lasting limits also belong in its row in `governance/jobs/`.

## When data is missing

Each time an agent has to go to the web for game data, it logs the lookup. The
log is private and costs nothing. It doesn't mean the data belongs in the
library: that takes data that changes what an agent would build, craft, price
or play (`governance/pipeline.md`, step 0).

### Rule

1. **Local first.** Before any web lookup, search the library and datasets with
   `python tools/find.py "<question>"`, then the indexes (`INDEX.md` -> section index -> page).
2. **Log every web lookup of game data**, in the same session:

   ```
   python tools/gaps.py log G-<slug> --what "Edyrn's Tusks 1.0 mods" \
       --source https://poe2db.tw/us/Edyrns_Tusks --had incomplete
   ```

   Reuse an existing gap id from `python tools/gaps.py list` where one fits. A new
   gap also needs `--summary` and `--target`: where the data should live locally, or
   `private` when no build, craft, price or play depends on it. One row per kind of data per task, not per URL: ten poe2db
   unique pages in one task are one `G-unique-item-text` row naming them.
   `task.py finish` holds a job until its visits are logged. `tools/job_watch.py` notes them where Claude Code runs this repository's hooks. Elsewhere
   nothing sees a browser, so `finish` asks: log them, or say `--web none`, and the receipt says that this is the agent's word.
3. **`--had`** says what the harness had:
   `missing` (nothing local), `incomplete` (local data lacks this item or
   field), `stale` (local data is older than the game version), `not-used`
   (it was local, the agent didn't find it: fix the index or the summary that
   hid it), `unknown`.
4. Like tool gaps, lookups go to the private folder, not Git. A gap with **2 or more lookups** is marked `FILL OR CLOSE` in
   `python tools/gaps.py list`: fill it if it passes that test, close it with the reason if not. One marked `private` is left alone.
5. **Closing a gap:** fill it (land raw first, per `governance/pipeline.md`), then
   `python tools/gaps.py close G-<slug> --fixed "<where it is now>"`, or `--why "<reason>"` when it won't be held here. A later lookup opens it
   again. `list --closed` shows what was built or decided.

Not gaps: looking up news, guides or opinions for one-off context, or
fetching a source to land it raw (that is the pipeline working). Still log a
guide or ladder lookup if it was standing in for data the harness should keep.
