# Project Milestones

A record of major completed phases and the current direction of the Foreign Master Monster Compendium.

## Completed

### Data audit and standardization
- Audited project datasets for completeness.
- Added missing monster records, including ArmyAnt, and corrected data errors, spelling, and capitalization.
- Standardized resistance and skill-upgrade datasets.
- Adopted curated, formatted datasets as the project's maintained data rather than retaining separate raw-source copies.

### DWM2 core-data integration
- Added the core DWM2 monster and skill datasets.
- Established game-specific data files where DWM1 and DWM2 differ, while retaining shared datasets where appropriate.
- Deferred incomplete DWM2 growth data and DWM2 Foreign Master records for later research.
- DWM2 monster starting-skill references still require normalization and cross-reference validation against the DWM2 skill table; this is explicitly deferred.

### Monster block generator
- Designed the generator around a reusable calculation process and a separate presentation/formatting layer.
- Implemented monster progression and skill simulation for the five maximum-level scenarios: ML−2, ML−1, normal ML, ML+1, and ML+2.
- Implemented Section 4 monster-block output, including the header and skill progression chart.
- Successfully generated new monster-block data for every monster entry in Section 4.
- Completed the generator maintenance and regression-test cleanup associated with the current release baseline.

### Bard-assisted skill acquisition and full-dataset validation
- Implemented Bard-assisted skill checks using effective stats (natural stats plus accumulated Bard bonuses) without mutating natural stats.
- Implemented threshold management across pending skills and remaining upgrade chains, including X recalculation and rewind/retry behavior.
- Fixed level-down restoration so consumed upgrade prerequisites are not resurrected as pending skills.
- Added regression tests for the Bard algorithm and innate upgrade-chain state restoration.
- Generated an earlier full-roster Bard analysis and companion report during development. Those results were subsequently superseded by mechanics and analysis changes; the old report package has been withdrawn and is not a current project reference.
- Completed the five-scenario actual-ML Bard analysis across the full DWM1 Foreign Master roster at both 80% and 100% stat-variance endpoints.
- Completed recruitment-boundary calculations and replay validation for the actual-ML scenarios.
- Extracted the Bard simulation and recruitment-boundary analysis into `bard_analysis.py`, separating it from monster-block generation.
- Generated and committed compact Bard data for integration into the player-facing monster blocks.

### Generator edge cases and combo mechanics
- Resolved Metaly and EvilArmor overlevel recruitment cases, preserving dagger notation and avoiding unsupported natural level-up scenarios beyond recruitment.
- Verified that upgrading a skill used as a combo ingredient blocks access to the combo skill requiring the base ingredient.
- Completed missing DWM1 monster-data additions to CSV datasets, including ArmyAnt.

### Reference material and attribution
- Added RSlickback's in-game monster reference screenshots.
- Received explicit permission from RSlickback on December 18, 2026, to use the screenshots with credit.
- Documented permission and attribution in the reference folder README, project README, and SOURCES.md.

### Release documentation and licensing
- Removed the superseded Bard report package and obsolete result claims from the public-facing README.
- Reconciled TODO, milestone, changelog, and source acknowledgment documentation.
- Established PolyForm Noncommercial 1.0.0 for project software and CC BY-NC 4.0 for original documentation and research materials, with third-party content excluded from those grants.

## Current milestone: Public release preparation

The five-scenario actual-ML Bard analysis and recruitment-boundary calculations have been completed and validated locally. PR #7 contains the implementation and supporting outputs. The remaining Bard work is to review how the findings should be presented in the player-facing monster blocks as part of v1.3.

The current workflows are intentionally limited to the Python test workflow and the actual-ML Bard analysis workflow. The latter supports both manual execution and automatic execution when relevant files are pushed to main.

The remaining release work is a final content and repository review, then preparing this existing repository for public release under the current licensing structure while preserving its commit history. The repository was maintained privately during development; the earlier GPL-3.0 file was superseded before public distribution and was not used for a public release.

See [TODO.md](TODO.md) for the active task list.

## Future direction

The calculation engine is intentionally separate from data loading and formatting. This may allow reuse of progression calculations with wild-monster data for a future breeding-partner skill-planning tool. That extension is a design opportunity, not a requirement for the v1.3 release.
