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
- **Closing:** `python tools/gaps.py close T-<id> --pr <number>` when a merged pull request fixed it, or `--why "<reason>"`. If
  it comes back, a new report opens it again. A tool's lasting limits also belong in its row in `governance/jobs/`.

## When data is missing

The harness should answer PoE2 questions from local data. Each time an agent
has to go to the web for data, that is a gap. Gaps are logged so that
repeated trips turn into work items instead of being repeated forever.

### Rule

1. **Local first.** Before any web lookup, search the library and datasets with
   `python tools/find.py "<question>"`, then the indexes (`INDEX.md` -> section index -> page).
2. **Log every web lookup of game data**, in the same session:

   ```
   python tools/gaps.py log G-<slug> --what "Edyrn's Tusks 1.0 mods" \
       --source https://poe2db.tw/us/Edyrns_Tusks --had incomplete \
       --by "Find a cool PoE2 1.0 build"
   ```

   Reuse an existing gap id from [INDEX.md](INDEX.md) where one fits. A new
   gap also needs `--target` (where the data should live locally) and
   `--summary`. One row per kind of data per task, not per URL: ten poe2db
   unique pages in one task are one `G-unique-item-text` row naming them.
3. **`--had`** says what the harness had:
   `missing` (nothing local), `incomplete` (local data lacks this item or
   field), `stale` (local data is older than the game version), `not-used`
   (it was local, the agent didn't find it: fix the index or the summary that
   hid it), `unknown`.
4. The tool recounts the register and, once an open gap reaches **2 lookups**,
   adds a `[web-gap]` line to `status.md`. `tools/check.py` fails if counts
   are out of date or a repeated gap is missing from `status.md`.
5. **Closing a gap:** build the data (land raw first, per
   `governance/pipeline.md`), then set the gap's status to `filled` and run
   `python tools/gaps.py tally`, which drops its status line. If it is
   looked up again later, set it back to `open`.

Not gaps: looking up news, guides or opinions for one-off context, or
fetching a source to land it raw (that is the pipeline working). Still log a
guide or ladder lookup if it was standing in for data the harness should keep.

### Statuses of a data gap

`open` (no plan), `planned` (someone is building it), `filled` (local data
exists), `wontfix` (deliberately not held locally; say why in the summary).
