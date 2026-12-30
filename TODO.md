# Foreign Master Monster Compendium — TODO

## 1. Immediate public-release work

- [x] Review GitHub Actions workflows. Retain the main-branch/PR test workflow and the actual-ML Bard analysis workflow, which supports manual execution and automatic runs on relevant pushes to main; remove obsolete development workflows.
- [x] Withdraw the superseded Bard report and its obsolete figures from the public-facing project tree.
- [x] Remove obsolete Bard report references and figures from the README.
- [x] Review and update documentation and source attributions.
- [x] Establish separate noncommercial licensing for project software and original documentation/research materials; document third-party exclusions.
- [x] Complete the five-scenario actual-ML Bard analysis across the full DWM1 Foreign Master roster.
- [x] Complete actual-ML recruitment-boundary calculations and replay validation.
- [ ] Review and integrate the relevant Bard findings into the player-facing monster blocks.
- [ ] Complete the remaining public-release preparation and publish the repository under the current licensing structure.

## 2. Guide v1.3 completion

These items are actively being refined and are expected to be resolved as the guide takes shape.

- [ ] Refine the player-facing Bard Boost information using the completed analysis.
- [ ] Finalize the revised monster-block structure.
- [ ] Generate final Section 4 and compare it against v1.2; investigate any remaining discrepancies.
- [ ] Review generated monster blocks for correctness and consistency.
- [ ] Decide whether complete Bard data belongs in a proposed **Appendix C** or should remain in a separate companion resource.
- [ ] **Ctrl+F indicators:** Prefix every monster name in Section 4 and every skill name in the appendixes with a tilde (`~`) so readers can quickly find monster and skill entries using Find/Search.
- [ ] **Monster Farm Trumpeter:** Explain that the Trumpeter beside Pulio reports each party monster's actual maximum level, including its random ±2 modifier, and how to use that information to identify the applicable ML scenario.
- [ ] **Pool-frequency statement:** Correct the v1.2 roster summary: 19 monsters appear in multiple pools—14 appear twice, 4 appear three times, and 1 appears four times.
- [ ] **Monster-name capitalization:** Resolve the generator's `Copycat` versus v1.2's `CopyCat` spelling using canonical project data.
- [ ] Review prose, formatting, section numbering, and table of contents.
- [ ] Update version history and changelog for v1.3.

## 3. Deferred research and mechanics

These items are outside the immediate public-release work unless explicitly brought back into scope.

- [ ] **DWM2 dataset validation:** Audit monster starting-skill references against `skills_dwm2.csv`. Current data has six capitalization-only mismatches (`ChargeUp`/`ChargeUP`, `HellBlast`/`Hellblast`, `Icebolt`/`IceBolt`, `Watershot`/`WaterShot`, `Dechaos`/`DeChaos`, and `Mpass`/`MPass`) plus two names requiring further cross-reference review (`Beserker` and `SealPray`). Determine canonical names and whether any skill records are missing before treating DWM2 cross-references as validated.
- [ ] **DWM2 growth data:** Recover and validate the complete per-level increment table for growth parameters 0–31 from Cobi/Tara ROM data. Community table v0.9 documents parameters 1–24, has caveats for 25–26, is incomplete for 27–31, and leaves parameter 0 unconfirmed.
- [ ] **DWM2 Foreign Master records:** A separate, substantial research task that may be revisited in the future.
- [ ] **Special and otherwise unavailable monsters:** Consolidated research covering summoned monsters/helpers (including those associated with TatsuCall, DiagoCall, SamsiCall, and BazooCall), boss monsters (such as TERRY? and Butch), and event-only/promotional monsters (including Dimensaur, Kagebou, and Lamia). Investigate identities, availability, and recoverable data such as stats, skills, and resistances.
- [ ] **Bard boundary neighborhood diagnostic:** If useful, conduct a bounded exhaustive neighborhood diagnostic around selected successful six-stat profiles to test coordinated stat changes. Keep separate from the validated production calculator; this is not a release requirement.
- [ ] **DWM2 breeding tier list:** Create a visual monster tier list using the DWM2 minimum breeding tiers, with monster sprites and the X/S/A/B/C/D/F letter scale.
- [x] **Resistance valuation baseline:** Generate continuous per-game and shared resistance means, percentile ranks, weakness/protection/immunity counts, and retain every raw resistance value. Letter bands are intentionally deferred; use the continuous scores unless a practical bot-facing need for coarse categories emerges.
- [x] **Stat growth baseline:** Preserve each monster’s six game-specific growth parameters and calculate DWM1 cumulative growth to maximum level plus independent per-stat percentiles. Do not combine stats with breeding or resistance scores. DWM2 growth parameters are retained, but derived DWM2 growth valuation remains pending a complete verified DWM2 increment table.

## Completed

- [x] **GitHub Actions cleanup:** Reduced the workflow lineup to the main-branch/PR Python test workflow and the actual-ML Bard analysis workflow, which supports manual execution and automatic runs on relevant pushes to main. Removed obsolete Bard pre-growth validation, LizardFly diagnostics, and duplicate pre-growth audit workflows.
- [x] **Earlier Bard analysis:** A prior full-roster analysis and companion report were generated during development. They have been withdrawn from the current project tree because subsequent mechanics and analysis changes superseded their results; their figures must not be treated as current.
- [x] **Bard-assisted skill acquisition:** Use natural stats plus accumulated Bard bonuses for skill checks without mutating natural stats.
- [x] **Bard threshold management:** Initialize thresholds from pending skills and remaining upgrade chains; recalculate X after base/upgrade acquisition or misses; rewind and retry when requirements increase.
- [x] **Bard level-down state restoration:** Restore the exact pending-skill snapshot from level-up history so consumed upgrade prerequisites are not resurrected.
- [x] **Combo prerequisite upgrades:** Verified that upgrading a combo ingredient blocks access to the combo skill requiring the base ingredient. Tested SnowStorm → Blizzard / IceSlash, BiAttack → QuadHits / RainSlash, Blazemore → Blazemost / FireSlash, and WindBeast → Vacuum / VacuSlash.
- [x] **Monster-block formatting audit:** Audited all 128 generated blocks for ASCII-only characters and fixed-width alignment. All 326 skill-chart tables have matching border/row widths; corrected the one-character border-width defect and added a regression test.
- [x] **Overlevel recruitment handling:** Resolved the Metaly and EvilArmor overlevel cases and dagger notation.
- [x] **Missing DWM1 monster data:** Added ArmyAnt and other previously missing monster records/data to the CSV datasets.
- [x] **Release documentation and licensing pass:** Updated README, source acknowledgments, milestones, changelog, and this task list to reflect the current report and licensing structure.
