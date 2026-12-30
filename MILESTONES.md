# Project Milestones

A record of major completed phases and the current direction of the Foreign Master Monster Compendium.

## Completed

### Data audit and standardization
- Audited project datasets for completeness.
- Added missing monster records, including ArmyAnt, and corrected data errors, spelling, and capitalization.
- Standardized resistance and skill-upgrade datasets.
- Adopted curated, formatted datasets as the project's maintained data rather than retaining separate raw-source copies.
- Added native monster IDs and standardized game-specific monster, skill, and resistance datasets.
- Built shared and per-game resistance valuations, stat-growth analysis, and breeding-tier datasets as supporting research resources.

### DWM2 core-data integration
- Added the core DWM2 monster and skill datasets.
- Established game-specific data files where DWM1 and DWM2 differ, while retaining shared datasets where appropriate.
- Deferred incomplete DWM2 growth data and DWM2 Foreign Master records for later research.
- DWM2 monster starting-skill references still require normalization and cross-reference validation against the DWM2 skill table; this is explicitly deferred.

### Monster block generator
- Designed the generator around a reusable calculation process and a separate presentation/formatting layer.
- Implemented monster progression and skill simulation for the five maximum-level scenarios: ML−2, ML−1, normal ML, ML+1, and ML+2.
- Implemented Section 4 monster-block output, including the header and skill progression chart.
- Successfully generated monster-block data for all 128 DWM1 Foreign Master encounter records.
- Audited all generated blocks for ASCII-safe output and fixed-width chart alignment; all 326 skill-chart tables have matching border and row widths.
- Completed generator maintenance and regression-test cleanup associated with the current release baseline.

### Bard-assisted skill acquisition and full-dataset validation
- Implemented Bard-assisted skill checks using effective stats (natural stats plus accumulated Bard bonuses) without mutating natural stats.
- Implemented threshold management across pending skills and remaining upgrade chains, including X recalculation and rewind/retry behavior.
- Fixed level-down restoration so consumed upgrade prerequisites are not resurrected as pending skills.
- Added regression tests for Bard rewinds, retries, threshold updates, retained bonuses, natural-stat preservation, and innate upgrade-chain restoration.
- Completed the five-scenario actual-ML Bard analysis across the full DWM1 Foreign Master roster at both 80% and 100% stat-variance endpoints.
- Completed recruitment-boundary calculations and replay validation for the actual-ML scenarios.
- Extracted the Bard simulation and recruitment-boundary analysis into `bard_analysis.py`, separating it from monster-block generation.
- Generated compact Bard data for integration into the player-facing monster blocks.
- Documented the endpoint limitation: 80% and 100% are deterministic growth endpoints, not exhaustive coverage of all mixed growth histories; internal validation is not independent ROM verification.
- Withdrew the superseded earlier full-roster Bard report and obsolete result figures.

### Generator edge cases and combo mechanics
- Resolved Metaly and EvilArmor overlevel recruitment cases, preserving dagger notation and avoiding unsupported natural level-up scenarios beyond recruitment.
- Verified that upgrading a skill used as a combo ingredient blocks access to the combo skill requiring the base ingredient.
- Completed missing DWM1 monster-data additions to CSV datasets, including ArmyAnt.

### Reference material and attribution
- Added RSlickback's in-game monster reference screenshots.
- Received explicit permission from RSlickback on December 18, 2026, to use the screenshots with credit.
- Documented permission and attribution in the reference folder README, project README, and SOURCES.md.
- Added the project's own DWM2 Library screenshots, with the collection explicitly documented as incomplete.

### Public repository and release foundation
- Published the repository under the current licensing structure while preserving its development history.
- Established PolyForm Noncommercial 1.0.0 for project software and CC BY-NC 4.0 for original documentation and research materials, with third-party content excluded from those grants.
- Reviewed repository organization, data layout, source attribution, and the current workflow lineup.
- Reduced GitHub Actions to the Python tests workflow and the manually dispatched actual-ML Bard analysis workflow.

## Current milestone: Guide v1.3 completion and final verification

The core research, data, generator, and Bard-analysis foundations are in place. The remaining work is concentrated on the player-facing v1.3 content: reviewing a fresh full generator output, deciding how Bard information should appear in the monster blocks, finalizing Section 4, and reconciling the guide against v1.2.

The **Python tests** workflow is the full-report validation path. It runs on pull requests targeting `main` or by manual dispatch, runs the unit tests and focused Bard checks, generates the complete DWM1 report, and uploads it as the `dwm1-generated-compendium` artifact. It does not run automatically on ordinary pushes to `main`.

The **Actual-ML Bard analysis** workflow is separately manually dispatched. It regenerates the five-scenario Bard analysis and related data, and can update the Bard-only preview on `main`. It is not a full-compendium generation workflow.

See [TODO.md](TODO.md) for the active task list.

## Future direction

The calculation engine is intentionally separate from data loading and formatting. This may allow reuse of progression calculations with wild-monster data for a future breeding-partner skill-planning tool. That extension is a design opportunity, not a requirement for the v1.3 release.
