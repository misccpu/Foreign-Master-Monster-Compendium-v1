# Foreign Master Monster Compendium

**A research and data resource for no-breeding runs of _Dragon Warrior Monsters_ (Game Boy Color).**

This project documents the monsters, skills, and mechanics relevant to recruiting and using Foreign Master monsters without relying on breeding. It is intended as a practical reference for players planning a no-breeding challenge and as a structured data foundation for reproducible calculations and analysis.

The project combines curated game data, in-game research, calculations, and documentation. The goal is to make the underlying data consistent, inspectable, and useful for the player-facing compendium and future tools.

## Project scope

The primary guide focuses on DWM1 Foreign Master encounters and the monsters, skills, and mechanics relevant to no-breeding runs. Supporting research also covers DWM2 monster data, breeding-recipe datasets, monster growth, resistance profiles, and valuations. These adjacent datasets support comparative research and future tools; they do not change the no-breeding focus of the player-facing compendium.

## Repository contents

### Structured data

The `data/` directory contains curated CSV datasets. Game-dependent datasets are separated by game; unsuffixed files are shared where appropriate.

| File | Contents |
| --- | --- |
| `monsters_dwm1.csv`, `monsters_dwm2.csv` | Game-specific monster reference data, including native monster IDs. |
| `skills_dwm1.csv`, `skills_dwm2.csv` | Game-specific skill acquisition requirements. |
| `foreign_master_monsters_dwm1.csv` | DWM1 Foreign Master records, including pool, recruitment level, stats, and starting skills. |
| `growths_by_level_dwm1.csv` | DWM1 level-by-level stat growth reference. |
| `monster_stat_growth_analysis.csv` | Per-monster stat growth parameters and derived DWM1 growth-to-maximum-level analysis; DWM2 derived growth awaits a complete verified increment table. |
| `monster_resistance_profiles.csv` | Bot-friendly resistance profiles keyed by game and native monster ID. |
| `monster_resistance_valuations.csv` | Per-game and shared resistance means, percentiles, profile counts, and full cross-game profile data. |
| `monster_shared_valuations.csv` | Cross-game monster identity and shared breeding-tier valuations. |
| `monster_tiers_dwm1.csv`, `monster_tiers_dwm2.csv` | Game-specific minimum breeding tiers and supporting recipe counts. |
| `breeding_recipes_dwm1.csv`, `breeding_recipes_dwm2.csv` | Structured game-specific breeding recipe records, retained as supporting research data. |
| `breeding_recipe_tiers_dwm1.csv`, `breeding_recipe_tiers_dwm2.csv` | Recipe-level tier and eligibility analysis. |
| `upgrades_dwm1.csv` | DWM1 skill-upgrade relationships, validated against the DWM1 ROM extraction. |
| `upgrades_dwm2.csv` | Currently confirmed DWM2 MPass upgrade links; the complete DWM2 upgrade table remains to be audited. |
| `combo_recipes_dwm1.csv`, `combo_recipes_dwm2.csv` | Game-specific combo-skill prerequisites. |
| `resistances_dwm1.csv`, `resistances_dwm2.csv` | Game-specific resistance identifiers and associated skills. |
| `personalities.csv` | Shared personality names and coded attributes. |

DWM2 growth data remains incomplete and requires further research. DWM2 Foreign Master records are outside the current scope. DWM2 monster starting-skill references have not yet been fully normalized against `skills_dwm2.csv`: several names differ only in capitalization, while `Beserker` and `SealPray` have no exact skill-table entry. Treat DWM2 cross-references as preliminary until that audit is complete. The CSV files are maintained as curated, formatted datasets rather than unprocessed source transcriptions.

### Code, analysis, and documentation

- `monster_block_generator.py` contains the DWM1 monster progression, skill-acquisition, and monster-block generation logic.
- `bard_analysis.py` contains the extracted Bard simulation and recruitment-boundary analysis used by the generator and research exporters.
- `scripts/` contains reproducible diagnostic, audit, and analysis exporters. These are research tools, not player-facing compendium content.
- `tests/` contains automated regression and mechanics tests.
- `docs/bard_level_up_sequence.md` documents the Bard-assisted level-up and threshold-update sequence.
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

The five-scenario actual-ML analysis and recruitment-boundary calculations have been completed and integrated into the compact Bard data consumed by the monster-block generator. The 80% and 100% endpoints are deterministic growth endpoints, not exhaustive coverage of every possible mixed growth history. Internal validation and replay checks support the calculations; they should not be described as independent ROM verification. The earlier full-roster Bard report and its obsolete figures were withdrawn and are not current reference material. The findings are being incorporated into the player-facing monster blocks for v1.3; no replacement companion report is currently planned.

## Generating and validating the monster blocks

The full DWM1 report is generated from the current repository data and code with:

```bash
python monster_block_generator.py > out.txt
```

The GitHub Actions **Python tests** workflow runs the unit tests, focused Bard validation, and full generator. It can be started manually or runs for pull requests targeting `main`; it does not run automatically on ordinary pushes to `main`. The generated full compendium is uploaded as the `dwm1-generated-compendium` workflow artifact, with separate artifacts for Bard-only blocks and the focused Bard pilot. Review the generated artifact rather than treating the committed `out/out.txt` as current unless it has been regenerated from the current source.

The **Actual-ML Bard analysis** workflow is separately manually dispatched. It regenerates the full actual-ML Bard analysis, recruitment-boundary data, compact Bard data, and Bard-only preview. It may update `out/bard.txt` on `main`; it is not the workflow used to generate the complete report.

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

This repository was maintained privately during development and has not been publicly distributed under the earlier GNU General Public License, version 3 (GPL-3.0), which appeared in an earlier development version. That license was superseded before public release by the separate licenses identified above. The current licenses govern the project-original material distributed in this repository's public release. The earlier GPL-3.0 file in the private development history does not represent the terms of the current public release.

## Contributing

When proposing a correction, identify the affected game, monster, or skill and provide supporting evidence or calculations where possible. Preserve established names and field conventions so downstream scripts can consume the data reliably. Contributions should be submitted with the understanding that they may be incorporated into the project under the applicable license; contributors should only submit material they have the right to contribute.

---

_This is an independent fan research project. Dragon Warrior Monsters and its related names and content belong to their respective rights holders._
