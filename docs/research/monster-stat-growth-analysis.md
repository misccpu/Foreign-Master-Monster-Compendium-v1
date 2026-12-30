# Monster Stat Growth Analysis

## Field meanings differ by game

The six fields `hp`, `mp`, `atk`, `def`, `agl`, and `int` in the monster tables are **growth parameters**, not current stat values. Do not rank monsters by these raw values.

- **DWM1:** Each value selects one of 32 level-by-level growth curves in `growths_by_level_dwm1.csv`. The DWM1 analysis calculates cumulative natural growth from level 1 to the monster's maximum level and fixed-level milestones.
- **DWM2:** Each value is a per-stat growth parameter (0–31) that selects a column in DWM2's own level-up increment table. It is not a DWM1 curve ID. The DWM2 parameter values in `monsters_dwm2.csv` are independently corroborated by the monster growth listings in the Cobi and Tara Skill Breeding Guide; for example, Slime is listed with ML 40, EP 16, and HP/MP/ATK/DEF/AGL/INT parameters 22/11/14/17/11/13, matching the DWM2 CSV.

The DWM2 Cowness randomizer independently identifies the six bytes at offsets 14–19 of each 47-byte monster record as growth values and operates on them directly. This supports the interpretation of the six DWM2 fields as growth parameters, not DWM1-style curve IDs.

## DWM2 growth-table research and limitations

A community source is available: Solarys (Gardevoir_ex), *Dragon Warrior Monsters 2 Stat Increment Table v0.9* (GameFAQs, updated 2007-04-12). It describes a table where the monster's per-stat growth parameter selects a column and the next level selects a row; the cell gives the stat increment for that level-up.

The source is useful but not complete enough to generate authoritative full-roster DWM2 growth totals:

- Parameter 0: the author says gains appear to be randomly 0 or 1 per level, but explicitly marks this as unconfirmed.
- Parameters 1–24: the published table provides level increments through level 99.
- Parameters 25–26: values are published, but the author warns that lower rows may be inaccurate because these parameters eventually reach the 999 stat cap.
- Parameters 27–31: the published table is incomplete; only a short initial segment is shown.
- The GameFAQs community thread also reports that the missing 25–31 values can be recovered from ROM data, and that DWM2's level-up values differ from DWM1's. This reinforces that the DWM1 table must not be reused.

The DWM2 roster uses parameter 0 and parameters 25–31, so the incomplete portions affect real monsters. In the current 312-monster roster, 76 monsters have at least one stat using parameter 0 or 25–31 (12 zero-valued stat slots and 77 stat slots using 27–31; parameters 25–26 add another 47 stat slots with published-but-caveated data). Only 236 monsters have all six parameters in the range 1–24. Full DWM2 growth valuation therefore remains pending a verified Cobi/Tara ROM-derived table or a complete, independently validated community transcription. Do not extrapolate missing values or silently treat them as DWM1 curves.

## DWM1 analysis

For DWM1, cumulative growth to maximum level is calculated as the growth-curve value at the monster's maximum level minus the value at level 1, using the monster's stat-specific growth parameter. The output also includes growth-to-level milestones at levels 10, 20, 40, 60, and 80 when the monster's maximum level reaches that milestone. This separates growth strength at a common level from the advantage of having a higher maximum level.

Per-stat percentile ranks are calculated across the DWM1 species roster using growth to each monster's own maximum level. An equal-weight average of those six percentiles is included as a neutral descriptive index only, not a recommended universal stat score.

## Recommended analysis architecture

Keep three layers separate:

1. **Growth potential:** cumulative natural growth in each stat over the monster's available level range.
2. **Stat specialization:** six independent per-stat comparisons; do not collapse these into a single ranking.
3. **Practical encounter performance:** combine growth with actual starting stats for a particular recruitment level/pool where such data exists.

For DWM1, Foreign Master starting stats are encounter-specific and separately stored in `foreign_master_monsters_dwm1.csv`. For DWM2, a complete ROM-derived increment table is needed before full growth curves and totals can be calculated.

No combined stat/breeding/resistance score or letter grade is assigned.

## Files

- Output: `data/monster_stat_growth_analysis.csv`
- Generator: `scripts/generate_monster_stat_growth_analysis.py`
- DWM1 source growth table: `data/growths_by_level_dwm1.csv`

## External research sources

- [Solarys / Gardevoir_ex — DWM2 Monster Stat Increment Table v0.9](https://gamefaqs.gamespot.com/gbc/525414-dragon-warrior-monsters-2-cobis-journey/faqs/47874)
- [rogueKlyntar — DWM2 Cobi Skill Breeding Guide, Growth & Resistance Tables](https://gamefaqs.gamespot.com/gbc/525414-dragon-warrior-monsters-2-cobis-journey/faqs/78549)
- [rogueKlyntar — DWM2 Tara Skill Breeding Guide, Growth & Resistance Tables](https://gamefaqs.gamespot.com/gbc/562719-dragon-warrior-monsters-2-taras-adventure/faqs/78549)
- [TheCowness/DWM2Randomizer — ROM record parsing and growth-byte use](https://github.com/TheCowness/DWM2Randomizer/blob/master/Dragon%20Warrior%20Monsters%202%20Randomizer/index.php)
- [GameFAQs community discussion — missing DWM2 level-up data and ROM extraction](https://gamefaqs.gamespot.com/boards/525414-dragon-warrior-monsters-2-cobis-journey/81179736)
