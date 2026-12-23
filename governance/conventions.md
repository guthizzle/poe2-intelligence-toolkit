# Conventions

## Ids

| Kind | Id | File name |
|---|---|---|
| Raw entry | `R-0001` (`tools/land.py` picks the next free number) | `research/raw/YYYY-MM-DD_<slug>.md` |
| Sorted note | `S-0001` | `research/sorted/<domain>_<topic>.md` |
| Curated page | `<domain>/<slug>` | `research/curated/<domain>/<slug>.md` |
| Dataset | `D-<slug>` | `data/<slug>/` |
| Decision | `0001` | `decisions/NNNN-<slug>.md` |
| Sub-project | `P-<slug>` | `projects/<slug>/` |

Ids never change and are never reused. Slugs are lowercase, hyphenated.

## Front matter

Every file in `research/`, `decisions/` and every dataset README starts with
YAML front matter between `---` lines. Required keys per kind are in the
templates and enforced by `tools/check.py`. Common keys:

- `id`, `title`, `summary` (one line, under 120 characters; this is what
  indexes show)
- `game_version` (e.g. `1.0.0`; `pre-1.0` or `unknown` if not known)
- `status` (per kind, see templates)

## Domains

`mechanics`, `skills`, `classes`, `items`, `crafting`, `endgame`, `patches`.
Add a domain only by decision record.

## Game terms

Use the in-game spelling and capitalisation (Plague Bearer, Necrotic Poison,
Spirit). Write numbers as the game shows them.
