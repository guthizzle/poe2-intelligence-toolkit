# Protocols: how to run one

Every protocol follows [governance/testing.md](../../../governance/testing.md)
and the [template](../../../governance/templates/test-protocol.md). The list is
in [INDEX.md](INDEX.md).

## What the owner does for every run

The owner opens the test pool app, picks the test and follows it
([app/README.md](../app/README.md)). For a test with a file in `app/pool/`,
that file replaces the protocol's "Steps (owner)", its run labels and its
capture settings: the app's take labels name the runs, the strip `mana`,
`life`, `boss` or `buffs` replaces the region, and the beep (`go_tick_ms`)
replaces the F8 marker. Hypotheses, conditions and thresholds stay here.

A new protocol gets its pool file in the same change.

A test for a picked build also goes on the Questions tab of the owner's app, and its result too: `python tools/owner_tests.py example`.

## What goes in the pool

The owner, 2026-12-22, on the first pool of 31: many were already answered, and some were not descriptive enough. So a test is in the pool only when

- the library has no firm answer (check status.md, the curated page, the sorted note, the
  official patch notes R-0090 to R-0093 and the ledgers first), and
- its result would change a build, a number or a decision, named in the pool file, and
- the file makes sense to someone who has read nothing else: the question as the title, why
  it matters, exactly what is needed, what the owner does, and what each result would mean.

The owner, 2026-12-22, on the eight that were left: most of these do not matter enough to run. So the build must also be one the owner has picked. A test for any other build is parked: its
file waits in `app/pool/parked/`, its protocol says `status: parked`, and the best answer is
used until the owner picks the build. Then move the file back up.

An optional confirmation of a known answer does not go in. Each protocol section says why it
is out ("Pool check 2026-12-22"). T-0032 parts A2, A3, B and C run after part A.

## What Claude does

Fetches `PoE2 tests\results\T<id>_<time>\` from the owner's harness folder, runs
`python testlab.py session <folder>` and the protocol's analysis, checks the
fixed conditions, and reports the verdict with the numbers. The owner judges
nothing by eye. Then the pool file is deleted, here and on their PC.
