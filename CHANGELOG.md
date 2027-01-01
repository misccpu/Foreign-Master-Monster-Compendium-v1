## Unreleased

### Guide v1.3 editorial refinement

- Verified the multiple-pool roster counts against the 128-record DWM1 Foreign Master dataset: 19 monsters appear in multiple pools (15 twice, 3 three times, and 1 four times).
- Added Monster Farm Trumpeter guidance so players can identify each recruited monster's actual maximum-level scenario.
- Added tilde search markers to the Section 4 pool index and to skill names and combo ingredients in Appendices A and B.
- Corrected DWM1 monster and skill spellings against the in-game Library transcriptions, including Copycat, Berserker, and Numboff.

### Milestone: Bard-assisted skill acquisition and full-dataset validation

- Corrected Bard-assisted skill checks to use natural stats plus accumulated Bard bonuses without changing natural stats.
- Implemented threshold initialization across pending skills and remaining upgrade chains, with X recalculation after all four skill-state changes and rewind/retry when requirements increase.
- Fixed level-down restoration to restore the exact pending-skill snapshot, preventing consumed upgrade prerequisites from reappearing as pending.
- Added regression coverage for Bard rewinds, retries, threshold updates, retained bonuses, natural-stat preservation, and innate upgrade-chain restoration.
- Generated an earlier full-roster Bard analysis during development. Its results were later superseded by mechanics and analysis changes and are not current reference figures.
- Added reproducible full-dataset and focused diagnostic exporters under `scripts/`.
- Completed the five-scenario actual-ML Bard analysis across the full DWM1 Foreign Master roster, including both 80% and 100% stat-variance endpoints.
- Completed recruitment-boundary calculations and replay validation for the updated actual-ML scenarios.
- Added a natural-progression audit trail to the full exporter, recording stats before and after level-ups, gains, known/pending skill state, learned/unavailable skills, and combo warnings.
- Removed the superseded Bard companion report package and its obsolete result figures from the current project tree.
- Documented the scope limitation: 80% and 100% are deterministic growth endpoints, not exhaustive coverage of all mixed growth histories; passing internal validation is not independent ROM verification.

### Milestone: DWM2 core data integration complete

- Added and standardized the DWM2 monster and skill datasets as game-specific files.
- Split monster and skill data by game; shared records are represented in each applicable game file.
- Kept personalities, resistances, and skill-upgrade relationships in shared files where appropriate.
- Added the DWM2 MPass → MPassmore → MPassmost upgrade chain. Confirmed MagicBack → Bounce in DWM1.
- Documented that DWM2 growth data remains incomplete and deferred, DWM2 Foreign Master records are out of scope for this milestone, and bonus monsters remain on hold.
- Identified an outstanding DWM2 starting-skill cross-reference audit: six capitalization mismatches and two skill labels without exact entries in the current DWM2 skill table.

### Added

- Added initial monster datasets, including monster attributes, Foreign Master monster data, resistances, and skill upgrades.
- Added Bard sequence documentation and automated regression tests for skill acquisition and upgrade behavior.

### Changed

- Removed the superseded per-chain Bard target and visit helpers and their legacy-only tests; the active six-stat threshold workflow remains unchanged.
- Audited all 128 generated monster blocks for ASCII-safe output and fixed-width alignment. Corrected skill-chart borders to match enclosed rows, added a regression test, and regenerated `out/out.txt`; all 326 chart tables now have matching widths.
- Updated the v1.2 working compendium by removing Section 5 (Personal Observations) and renumbering subsequent sections and references.
- Separated game-dependent monster and skill datasets into DWM1 and DWM2 files.
- Updated repository documentation to describe the current data layout, research scope, verified Bard analysis baseline, and separate software/documentation licensing.

### Notes

- CSV datasets are curated, formatted references rather than unprocessed source transcriptions.
- DWM1 growth and Foreign Master datasets are named explicitly by game. DWM2 equivalents have not been established.
- The updated Bard analysis is research infrastructure for the player-facing monster blocks. No replacement companion report is currently planned.
