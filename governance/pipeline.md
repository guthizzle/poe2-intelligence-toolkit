# Research pipeline

`python tools/land.py add <drafts>` does the filing in steps 1 to 3 (ids, file names, index rows, page counts), and
`python tools/land.py merge` fixes ids that two branches both took. The content is yours.

## 0. Does it belong?

Finish this sentence first: "An agent that knows this would build, craft, price or play differently, because ...".
If you can't, stop here: nothing is landed, and the finding stays in the lookup log or your private notes. How the
toolkit's own sources work, history, trivia and names are the usual ones that stop. A page that passes carries only the
parts that do (decision 0032).

## 1. Land raw (`research/raw/`)

- One file per source capture: `YYYY-MM-DD_<short-slug>.md`, id `R-NNNN`.
- Paste or summarise the source faithfully. No interpretation beyond a
  one-line `summary`. Quote exact numbers and wording.
- Record `source_url` (or `chat:<title>` / `in-game`), `source_type`,
  `retrieved`, and `game_version`.
- `source_type: in-game` is for what the running game showed: a saved test
  run, a screenshot, copied item text. A scan of the game's files is
  `client-files`. Eight older entries say `in-game` for file scans and keep
  it, because landed entries don't change: R-0016 to R-0020, R-0031, R-0520
  and R-0521. They are not in-game measurements.
- Raw files are immutable once landed. Corrections land as a new raw entry
  that names the one it supersedes. Only front matter mistakes made when
  landing (e.g. a wrong `game_version`) may be fixed in place, with a dated
  line under "Capture notes" saying what changed.
- Add the row to `research/raw/INDEX.md` with `status: new`.

## 2. Sort (`research/sorted/`)

- One note per topic: `<domain>_<topic>.md`, id `S-NNNN`. Topic notes collect
  claims from many raw entries over time.
- Each claim is one bullet: the claim, its game version, and `[R-NNNN]`.
- Conflicting claims sit side by side under `## Conflicts`. Do not pick a
  winner here.
- Flip the raw entry's index status to `sorted` once every claim in it is in a
  sorted note (or explicitly dropped with a reason in the raw index row).

## 3. Curate (`research/curated/<domain>/`)

- One page per concept: `<slug>.md`, id `<domain>/<slug>`.
- Short (aim under 150 lines). Lead with the answer an agent needs, then
  mechanics detail, numbers, interactions, and pitfalls.
- Every non-obvious statement cites `[S-NNNN]`. Confidence is `confirmed`
  (official source or in-game test), `likely` (consistent community sources)
  or `unverified`.
- Promotion requires the checklist in `review.md`.

## Generated datasets (`data/`)

The build script writes what it built from and a fingerprint into the
dataset's `_source.json`, and `tools/check.py` fails when the files or the pinned source no
longer match, naming the command that fixes it. Fix data by rebuilding it,
not by hand. After a deliberate hand fix, or a build script without a stamp:
`python tools/datasets.py stamp data/<name>`. A dataset that stays on an older
source on purpose says why in `keeps_older`. Merged raw data files (.jsonl,
.tsv, .json, .txt) can't change; a changed raw note (.md) only warns.

## 4. Patches

Everything a patch touches, in order: [new-patch.md](new-patch.md). The notes themselves:

On a new patch: land the notes raw, add a row to
`research/curated/patches/INDEX.md`, write `research/curated/patches/<version>.md`
listing affected curated pages, and set those pages to `status: stale` until
re-checked.

Official notes come from pathofexile2.com's Patch Notes category. **On hold
since 2026-12-23**: don't run the tool until the owner approves a permitted source;
ask for the notes to be pasted instead. How it worked:
`python tools/official_notes.py list` shows every post, and
`python tools/official_notes.py fetch <ids> --out <dir>` writes each as plain
text to land beside a raw entry (R-0090 to R-0093 were made this way). Hotfixes
have no version of their own; land them with the patch they follow.
