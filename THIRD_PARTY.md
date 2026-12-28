# Third-party material

The original code and text here are under the [MIT licence](LICENSE) (owner, 2026-12-23). That licence covers nothing that belongs
to others: game names, text, numbers and data, and what is quoted or summed up from other sites, stay under their owners' terms,
and MIT gives you no right to them. They are listed below. Checked 2026-12-23; read the linked terms again before you republish
any of it. This is a reading of the terms, not legal advice.

**What is in this repository**

| Material | Where | Owner and terms |
|---|---|---|
| Names, short quotes and numbers from Path of Exile 2 | the library (`research/`), `ledgers/`, `data/passive-weights/`, tests | Grinding Gear Games. [Terms of use](https://www.pathofexile.com/legal/terms-of-use-and-privacy-policy): personal, non-commercial use (6); no reproducing or publishing beyond that (7.1). Fan sites quote game text and are tolerated; GGG can ask for removal |
| Notes on Path of Building (PoE2) code and numbers | raw entries with `source_type: pob-data`, `data/skill-gems-1_0/lineage-levels.tsv`, parts of `tools/` that read its files | MIT, [licence text](licenses/PathOfBuilding-PoE2-MIT.txt). The game data inside it is GGG's |
| Method notes on RePoE's table layout | `tools/item_catalogue_build.py`, `research/` | RePoE's code is MIT ([text](licenses/RePoE-MIT.txt)); it says its data is GGG's |
| Facts learned from wikis, guides, videos and posts | `research/`, each with its source | Their authors. Only short quotes and summaries are here, never copies. poe2db.tw wiki content is [CC BY-NC-SA 3.0](https://poe2db.tw/us/General_disclaimer) unless noted |
| Counts and shares from poe.ninja | `research/curated/meta/`, `research/sorted/` | [API page](https://poe.ninja/docs/api). Summaries only |
| Inferred sales of seven item bases on one day, read by hand | `projects/profit-crafting/sale-pace.json` | poe2fun.com, whose terms bar bots |
| The app's font, Hanken Grotesk | `projects/app/page/hanken.woff2` | The Hanken Grotesk Project Authors, SIL Open Font License 1.1, [text](licenses/HankenGrotesk-OFL.txt) |
| A few dated prices quoted as examples | `research/curated/crafting/`, `projects/profit-crafting/` | Player listings and poe.ninja; no names |

**What is not, and stays on your machine**

| Material | How it gets there | Before you share it |
|---|---|---|
| Game tables in `data/` | `tools/get.py` builds them from Path of Building, RePoE and dat-export; `weights` from poe2db, only when you ask | GGG's data: don't publish it. Git ignores it |
| Prices, listings | you fetch them (`tools/prices_capture.py`, the trade service) | poe.ninja asks that its site isn't replicated; its builds and profiles API is "not available for third-party use" |
| Captures of pages, client files and chats | left out of `research/raw/`, listed there by title and source | They belong to their owners |

Fetched on demand and never committed: the checkouts of Path of Building, RePoE and dat-export in `vendor/`. Python packages used
by the optional test lab: numpy (BSD-3-Clause), opencv-python (MIT; bundles OpenCV, Apache-2.0), and the tesseract
program (Apache-2.0).

This product isn't affiliated with or endorsed by Grinding Gear Games in any way.
