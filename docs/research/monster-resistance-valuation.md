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

- Generated output: `data/monster_resistance_valuations.csv`
- Generator: `scripts/generate_monster_resistance_valuations.py`

## Interpretation cautions

The arithmetic mean treats each resistance category equally. That is a useful first-pass summary, not a claim that every attack or ailment is equally important in every battle. Bot strategies should inspect the individual profile and may apply situation-specific weights later. No letter cutoffs or combined stat/breeding score are defined here.
