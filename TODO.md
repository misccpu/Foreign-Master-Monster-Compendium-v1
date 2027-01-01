# Foreign Master Monster Compendium — TODO

## 1. Final verification and release housekeeping

- [x] Publish the repository under the current licensing structure while preserving its development history.
- [x] Establish separate noncommercial licensing for project software and original documentation/research materials; document third-party exclusions.
- [x] Review repository organization, data layout, source attribution, and the current workflow lineup.
- [x] Retain only the Python tests workflow and the manually dispatched actual-ML Bard analysis workflow.
- [x] Withdraw the superseded Bard report and its obsolete figures from the current project tree and public-facing documentation.
- [ ] Complete the current Python tests workflow run and review its generated full-compendium artifact.
- [ ] Resolve any failures or report-generation issues found in that run.
- [ ] Confirm that the final generated report reflects the current generator and authoritative DWM1 datasets.

## 2. Guide v1.3 completion

These items are the remaining player-facing work. Generated output is a review baseline; it is not automatically final guide content.

- [ ] Review and integrate the relevant Bard Boost findings into the player-facing monster blocks.
- [ ] Finalize the revised monster-block structure and the three-row stat header.
- [ ] Review the generated skill charts: ML scenario charts should not repeat a separate pre-branch table, while monsters without valid ML scenarios should retain the compact innate-skill chart.
- [ ] Generate final Section 4 from the current Monster Block Generator and compare it against v1.2; investigate any remaining discrepancies.
- [ ] Review generated monster blocks for correctness, consistency, and player usefulness.
- [ ] Decide whether complete Bard data belongs in a proposed **Appendix C** or should remain outside the player-facing guide.
- [x] **Ctrl+F indicators:** Prefixed the Section 4 pool index and monster headings, plus skill names and combo ingredients in Appendices A and B, with a tilde (`~`) for Find/Search.
- [x] **Monster Farm Trumpeter:** Added guidance in Section 4.1 explaining that the Trumpeter beside Pulio reports each party monster's actual maximum level, including its random ±2 modifier, and how to use it to select the applicable ML scenario.
- [x] **Pool-frequency statement:** Verified against the current 128-record dataset: 19 monsters appear in multiple pools—15 appear twice, 3 appear three times, and 1 appears four times. The existing v1.3 figures are correct.
- [x] **Monster-name capitalization:** Standardized the v1.3 pool index to `Copycat`, matching the DWM1 Library transcription and canonical monster data.
- [x] **DWM1 skill spellings:** Corrected `Beserker` to `Berserker` in the DWM1 skill and monster data copies, and corrected `NumbOff` to `Numboff` in the guide, using the DWM1 Library skill-name transcription.
- [ ] **Sections 3.1.3 and 4.1:** Clarify that a `?Minimums` entry can require multiple recruitment stats simultaneously, and that all listed thresholds must be met.
- [ ] **Section 3.5.3:** Replace the outdated 80%/100% visit-count description with an explanation of the current actual-ML Bard table. Define `ML`, `VISITS`, `PREP`, `SIGN`, and the stat columns; verify and explain how multiple rows act as alternative preparation/stat conditions.
- [ ] **Section 4.1:** Explain the plus notation used in overlevel maximum-level entries.
- [ ] Review prose, formatting, section numbering, cross-references, and table of contents.
- [x] Update the v1.3 version history and changelog.
- [ ] Perform a final consistency and proofreading pass on the complete guide.

## 3. Deferred research and mechanics

These items are outside the immediate v1.3 release unless explicitly brought back into scope.

- [ ] **DWM2 dataset validation:** Audit monster starting-skill references against `skills_dwm2.csv`. Current data has six capitalization-only mismatches (`ChargeUp`/`ChargeUP`, `HellBlast`/`Hellblast`, `Icebolt`/`IceBolt`, `Watershot`/`WaterShot`, `Dechaos`/`DeChaos`, and `Mpass`/`MPass`) plus two names requiring further cross-reference review (`Beserker` and `SealPray`). Determine canonical names and whether any skill records are missing before treating DWM2 cross-references as validated.
- [ ] **DWM2 growth data:** Recover and validate the complete per-level increment table for growth parameters 0–31 from Cobi/Tara ROM data. Community table v0.9 documents parameters 1–24, has caveats for 25–26, is incomplete for 27–31, and leaves parameter 0 unconfirmed.
- [ ] **DWM2 Foreign Master records:** A separate, substantial research task that may be revisited in the future.
- [ ] **Special and otherwise unavailable monsters:** Consolidated research covering summoned monsters/helpers (including those associated with TatsuCall, DiagoCall, SamsiCall, and BazooCall), boss monsters (such as TERRY? and Butch), and event-only/promotional monsters (including Dimensaur, Kagebou, and Lamia). Investigate identities, availability, and recoverable data such as stats, skills, and resistances.
- [ ] **Bard boundary neighborhood diagnostic:** If useful, conduct a bounded exhaustive neighborhood diagnostic around selected successful six-stat profiles to test coordinated stat changes. Keep separate from the validated production calculator; this is not a release requirement.
- [ ] **DWM2 breeding tier list:** Create a visual monster tier list using the DWM2 minimum breeding tiers, with monster sprites and the X/S/A/B/C/D/F letter scale.
- [ ] **DWM2 complete skill-upgrade table:** Audit and document upgrade relationships beyond the currently confirmed MPass chain.

## Completed

- [x] **Five-scenario actual-ML Bard analysis:** Completed across the full DWM1 Foreign Master roster at both 80% and 100% stat-variance endpoints.
- [x] **Actual-ML recruitment boundaries:** Calculated and replay-validated recruitment-boundary profiles for the five-scenario analysis.
- [x] **Bard-assisted skill acquisition:** Use natural stats plus accumulated Bard bonuses for skill checks without mutating natural stats.
- [x] **Bard threshold management:** Initialize thresholds from pending skills and remaining upgrade chains; recalculate X after base/upgrade acquisition or misses; rewind and retry when requirements increase.
- [x] **Bard level-down state restoration:** Restore the exact pending-skill snapshot from level-up history so consumed upgrade prerequisites are not resurrected.
- [x] **Combo prerequisite upgrades:** Verified that upgrading a combo ingredient blocks access to the combo skill requiring the base ingredient. Tested SnowStorm → Blizzard / IceSlash, BiAttack → QuadHits / RainSlash, Blazemore → Blazemost / FireSlash, and WindBeast → Vacuum / VacuSlash.
- [x] **Monster-block formatting audit:** Audited all 128 generated blocks for ASCII-only characters and fixed-width alignment. All 326 skill-chart tables have matching border/row widths; corrected the one-character border-width defect and added a regression test.
- [x] **Overlevel recruitment handling:** Resolved the Metaly and EvilArmor overlevel cases and dagger notation.
- [x] **Missing DWM1 monster data:** Added ArmyAnt and other previously missing monster records/data to the CSV datasets.
- [x] **Resistance valuation baseline:** Generated continuous per-game and shared resistance means, percentile ranks, weakness/protection/immunity counts, and retained every raw resistance value. Letter bands are intentionally deferred; use continuous scores unless a practical bot-facing need for coarse categories emerges.
- [x] **Stat growth baseline:** Preserved each monster's six game-specific growth parameters and calculated DWM1 cumulative growth to maximum level plus independent per-stat percentiles. DWM2 growth parameters are retained, but derived DWM2 growth valuation remains pending a complete verified DWM2 increment table.
- [x] **Repository documentation and attribution:** Updated README, source acknowledgments, milestones, changelog, and release notes to reflect the current project scope and licensing structure.
