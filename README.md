# Foreign Master Monster Compendium

**A research and data resource for no-breeding runs of _Dragon Warrior Monsters_ (Game Boy Color).**

This project documents the monsters, skills, and mechanics relevant to recruiting and using Foreign Master monsters without relying on breeding. It is intended as a practical reference for players planning a no-breeding challenge and as a structured data foundation for reproducible calculations and analysis.

The project combines curated game data, in-game research, calculations, and documentation. The goal is to make the underlying data consistent, inspectable, and useful for the player-facing compendium and future tools.

## Project scope

The research covers monster attributes, skill acquisition and upgrade requirements, Foreign Master records, personality data, resistances, and mechanics affecting monster development. This is a no-breeding resource; breeding outcomes and breeding-based development are outside its central scope.

## Repository contents

### Structured data

The `data/` directory contains curated CSV datasets. Game-dependent datasets are separated by game; unsuffixed files are shared where appropriate.

| File | Contents |
| --- | --- |
| `monsters_dwm1.csv`, `monsters_dwm2.csv` | Game-specific monster reference data. |
| `skills_dwm1.csv`, `skills_dwm2.csv` | Game-specific skill acquisition requirements. |
| `foreign_master_monsters_dwm1.csv` | DWM1 Foreign Master records, including pool, recruitment level, stats, and starting skills. |
| `growths_by_level_dwm1.csv` | DWM1 level-by-level stat growth reference. |
| `monster_stat_growth_analysis.csv` | Per-monster stat growth parameters and derived DWM1 growth-to-maximum-level analysis; DWM2 derived growth awaits a complete verified increment table. |
| `monster_resistance_profiles.csv` | Bot-friendly resistance profiles keyed by game and native monster ID. |
| `monster_resistance_valuations.csv` | Per-game and shared resistance means, percentiles, profile counts, and full cross-game profile data. |
| `upgrades_dwm1.csv` | DWM1 skill-upgrade relationships, validated against the DWM1 ROM extraction. |
| `upgrades_dwm2.csv` | Currently confirmed DWM2 MPass upgrade links; the complete DWM2 upgrade table remains to be audited. |
| `combo_recipes_dwm1.csv`, `combo_recipes_dwm2.csv` | Game-specific combo-skill prerequisites. |
| `resistances_dwm1.csv`, `resistances_dwm2.csv` | Game-specific resistance identifiers and associated skills. |
| `personalities.csv` | Shared personality names and coded attributes. |

DWM2 growth data remains incomplete and requires further research. DWM2 Foreign Master records are outside the current scope. DWM2 monster starting-skill references have not yet been fully normalized against `skills_dwm2.csv`: several names differ only in capitalization, while `Beserker` and `SealPray` have no exact skill-table entry. Treat DWM2 cross-references as preliminary until that audit is complete. The CSV files are maintained as curated, formatted datasets rather than unprocessed source transcriptions.

### Code, analysis, and documentation

- `monster_block_generator.py` contains the monster progression, skill-acquisition, and Bard Boost calculation logic.
- `scripts/` contains reproducible diagnostic and analysis exporters. These are research tools, not player-facing compendium content.
- `tests/` contains automated regression and mechanics tests.
- `docs/bard_level_up_sequence.md` documents the Bard-assisted level-up and threshold-update sequence.
- The five-scenario actual-ML Bard analysis and recruitment-boundary calculations have been completed and validated locally. Their results are being integrated into the player-facing monster blocks; no replacement companion report is currently planned.
- `archive/` contains archived project material and earlier compendium versions.
- `reference/` contains credited reference material and in-game screenshots.
- `TODO.md`, `MILESTONES.md`, and `CHANGELOG.md` track planned work, completed phases, and notable changes.
- `SOURCES.md` contains source references and attribution.

## Foreign Master pools

DWM1 Foreign Master encounters are organized into pools according to the party's level:

| Pool | Party-level range |
| ---: | ---: |
| 0 | 1–18 |
| 1 | 19–38 |
| 2 | 39–58 |
| 3 | 59–78 |
| 4 | 79–98 |
| 5 | 99–118 |
| 6 | 119–138 |
| 7 | 139+ |

The pool is recorded in `foreign_master_monsters_dwm1.csv`. A monster may have multiple records when it appears in multiple pools or has distinct recorded encounters.

## Bard Boost analysis

The generator models Bard-assisted skill acquisition using effective stats (natural stats plus accumulated Bard bonuses) for skill checks, without modifying the monster's natural stat values. The analysis engine evaluates five actual-maximum-level scenarios from ML−2 through ML+2, at both 80% and 100% stat-variance endpoints.

The earlier full-roster Bard report and its published figures have been withdrawn because subsequent mechanics and analysis changes made those results unsuitable as the current reference. The updated five-scenario actual-ML analysis and recruitment-boundary calculations have been completed and validated locally. PR #7 contains the implementation and supporting outputs; the findings are being prepared for integration into the player-facing monster blocks as part of v1.3. No replacement companion report is currently published; the primary goal is to incorporate the relevant findings into the player-facing monster blocks.

## In-game DWM Library screenshots

The project's own in-game DWM Library screenshot collection in `reference/in_game_screenshots/` is incomplete and will be updated as additional captures are made. Treat these images as supplementary visual references, not as a complete visual index of the game's Library. The separately sourced RSlickback screenshots are credited and covered by the permission described in `SOURCES.md`.

## Research approach and guide development

Data is standardized within each game. In-game observations are used to investigate mechanics and validate calculations. Unresolved mechanics remain research questions rather than being presented as settled facts.

The monster block generator is being used to prepare and validate the next guide revision (v1.3). Generated data and research outputs are not automatically player-facing content: the v1.3 format will be decided after reviewing the full analysis and determining which information is useful to players.

See `TODO.md` for current work and deferred research.

## References, acknowledgments, and attribution

This project builds on the work of Dragon Warrior Monsters fans who documented the game and shared their research. We are grateful to Jimeous, AJackson, LestTheseTitans, and RSlickback. Original work is credited in `SOURCES.md`.

Special thanks to RSlickback for granting permission to use screenshots from his in-game monster reference guide. The screenshots are preserved in `reference/rslickback/` with attribution.

The repository also contains original research: in-game testing, calculations, data analysis, standardization, and the organization and presentation of the compendium.

## Licensing and permissions

This repository uses separate terms for project-original software and project-original research materials:

- **Software source code:** PolyForm Noncommercial License 1.0.0 (`LICENSE`). It permits noncommercial use, modification, and redistribution under its terms. Commercial use requires a separate license or prior written permission from the copyright holder.
- **Original documentation and research materials:** Creative Commons Attribution-NonCommercial 4.0 International (`LICENSE-DOCS`). Noncommercial sharing and adaptation are permitted with attribution; commercial use requires separate permission.

These licenses apply only to material the project has the right to license. They do not cover Dragon Warrior Monsters or other third-party game content, third-party guides, screenshots, or other reference material. Those materials remain subject to their respective owners' rights and the permissions described in `SOURCES.md`. Permission to use RSlickback's screenshots does not transfer ownership of his guide or the game's content. No license or permission is granted here for third-party material.

For commercial licensing inquiries concerning project-original material, contact the project maintainer through the repository.

### Licensing history

This repository has been maintained as a private development repository and has not been publicly distributed under the earlier GNU General Public License, version 3 (GPL-3.0), which appeared in an earlier development version. That license was superseded before public release by the separate licenses identified above. The current licenses govern the project-original material distributed in this repository's public release. The earlier GPL-3.0 file in the private development history does not represent the terms of the current public release.

## Contributing

When proposing a correction, identify the affected game, monster, or skill and provide supporting evidence or calculations where possible. Preserve established names and field conventions so downstream scripts can consume the data reliably. Contributions should be submitted with the understanding that they may be incorporated into the project under the applicable license; contributors should only submit material they have the right to contribute.

---

_This is an independent fan research project. Dragon Warrior Monsters and its related names and content belong to their respective rights holders._
