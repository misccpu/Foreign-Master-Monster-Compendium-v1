# Monster Stat Growth Analysis

## Important field interpretation

The `hp`, `mp`, `atk`, `def`, `agl`, and `int` columns in both `monsters_dwm1.csv` and `monsters_dwm2.csv` are growth-profile identifiers, not literal stat values. Each value selects one of the 32 growth curves in the game's growth table. Never rank monsters by the raw profile ID.

The DWM1 monster block generator confirms this interpretation: these six fields are loaded as `growth_values`, then used as column indexes into `growths_by_level_dwm1.csv`. DWM1 Foreign Master starting stats are separately stored in `foreign_master_monsters_dwm1.csv` and vary by encounter/pool.

## Recommended analysis

Keep three layers separate:

1. **Growth potential:** cumulative natural growth in each stat over the monster's available level range.
2. **Stat specialization:** six independent per-stat comparisons; do not collapse these into a single ranking.
3. **Practical encounter performance:** combine growth with actual starting stats for a particular recruitment level/pool where such data exists.

For DWM1, cumulative growth to maximum level is calculated as the growth-curve value at the monster's maximum level minus the value at level 1, using the monster's stat-specific growth-profile ID. Per-stat percentile ranks are calculated across the DWM1 species roster. The output also includes growth-to-level milestones at levels 10, 20, 40, 60, and 80 when the monster's maximum level reaches that milestone. This separates growth strength at a common level from the advantage of having a higher maximum level. An equal-weight average of those six percentiles is included as a neutral descriptive index only, not a recommended universal stat score.

DWM2's six profile IDs are retained, but no DWM2 growth curve is currently present in the curated data. Its derived growth and percentile fields therefore remain blank. Do not apply the DWM1 growth table to DWM2 unless the games' growth mechanics are independently verified to match.

## Files

- Output: `data/monster_stat_growth_analysis.csv`
- Generator: `scripts/generate_monster_stat_growth_analysis.py`
- Source growth table: `data/growths_by_level_dwm1.csv`

## Interpretation

A high growth percentile in one stat does not imply high overall battle value. Bots should be able to weight the six stats according to their current objective. Max-level growth also does not, by itself, represent a monster's actual stats at recruitment; that requires its encounter-specific starting stats and growth from that level onward.

No combined stat/breeding/resistance score or letter grade is assigned.

## Initial DWM1 findings

The DWM1 roster contains 215 monsters, with maximum levels ranging up to 80. The median cumulative growth-to-maximum-level values are:

| Stat | Median growth |
| --- | ---: |
| HP | 237 |
| MP | 202 |
| ATK | 249 |
| DEF | 237 |
| AGL | 232 |
| INT | 218 |

The maximum value in each stat is 999 in the current growth table. Examples of the highest cumulative growth include Darkdrium in HP and ATK, GoldSlime in DEF and AGL, and Watabou in INT. These values reflect each monster's own maximum level, so the milestone columns should be used when comparing monsters at a common level.

DWM2's profile IDs cover the same numeric range, 0–31, but that alone does not establish that its growth curves match DWM1. No DWM2 growth scores are inferred.
