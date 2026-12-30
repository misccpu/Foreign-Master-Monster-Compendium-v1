# Monster Resistance Valuation

## Purpose

This dataset gives each monster a transparent resistance summary for bot decision-making while preserving the complete resistance profile. It is separate from breeding difficulty and stat valuation.

## Source scale

Every resistance is an integer from 0 to 3:

- 0: weakness
- 1: lower protection
- 2: higher protection
- 3: immunity

No letter tier is assigned at this stage. The output includes continuous mean scores and within-game percentile ranks so cutoffs can be considered after reviewing the actual distribution.

## Scores and profile summaries

- DWM1 mean: arithmetic mean of its 26 resistance categories A–Z.
- DWM2 mean: arithmetic mean of its 27 categories A–Z plus Water.
- DWM2 common mean: arithmetic mean of A–Z only, used for fair cross-game comparison.
- Shared mean: for a monster present in both games, the arithmetic mean of its DWM1 mean and DWM2 common mean. For a monster present in one game only, use that game's available mean (DWM2-only records use the 26-category common mean).
- Percentile: midrank percentile within the relevant game's population or the combined shared-valuation population. Higher means better average resistance.

The Water resistance is retained separately. It contributes to DWM2's standalone 27-category mean but not to the shared cross-game score, avoiding a category-count mismatch.

The output also retains counts of weaknesses (0), strong protections (2 or 3), and immunities (3), plus every raw category value for both games. These summaries do not replace the vector: equal means can conceal very different vulnerability profiles.

## Files

- Bot-facing native-ID profiles: `data/monster_resistance_profiles.csv` (one row per game/monster ID, with A–Z and Water where applicable).
- Shared summary and full cross-game comparison: `data/monster_resistance_valuations.csv`
- Generator: `scripts/generate_monster_resistance_valuations.py`

## Interpretation cautions

The arithmetic mean treats each resistance category equally. That is a useful first-pass summary, not a claim that every attack or ailment is equally important in every battle. Bot strategies should inspect the individual profile and may apply situation-specific weights later. No letter cutoffs or combined stat/breeding score are defined here.

## Initial distribution findings

The first generated dataset contains 312 valuation rows (215 DWM1 records and 312 DWM2 records represented through 312 cross-game identities).

- DWM1 26-category mean: minimum 0.307692, median 0.923077, maximum 2.692308.
- DWM2 27-category mean: minimum 0.333333, median 0.925926, maximum 2.777778.
- DWM2 26-category common mean: minimum 0.307692, median 0.961538, maximum 2.769231.
- Shared mean (DWM1 mean averaged with DWM2's common 26-category mean for matched identities): minimum 0.307692, median 0.923077, maximum 2.692308.

The overall distributions are concentrated around 1, with a long upper tail. There are no compelling, broad natural gaps that justify letter-grade cutoffs at this stage. Continuous scores and percentile ranks are retained instead.

The strongest shared mean scores in this initial output include GoldSlime (2.692308), AsuraZoma (2.653846), DeathMore (2.634615), GranSlime (2.615385), Darkdrium and Zoma (2.576923). The weakest include Goopi (0.307692), Brushead (0.384615), Drygon and Gismo (0.461538).

These are descriptive results from the current CSVs, not claims that every resistance category has equal tactical importance. The full vectors and counts should remain available to bot logic.
