# Shared Monster Valuations

Generated dataset: [`data/monster_shared_valuations.csv`](../../data/monster_shared_valuations.csv)

Generator: [`scripts/generate_shared_monster_valuations.py`](../../scripts/generate_shared_monster_valuations.py)

## Purpose

This file provides one cross-game valuation identity for each monster record represented in DWM1 and/or DWM2. It is intended as a reusable layer for future bot logic, including Terry's cross-game planning. It does not replace the game-specific monster or breeding datasets.

## Shared breeding tier rule

The game-specific numerical tiers remain unchanged. For a monster matched across both games, `shared_tier` is the higher (more demanding) of its DWM1 and DWM2 numerical breeding tiers. Its letter is calculated using the project's shared letter bands:

- F: 0–0.5
- D: 1–1.5
- C: 2–2.5
- B: 3–3.5
- A: 4–4.5
- S: 5–5.5
- X: 6–6.5

For a monster found in only one game, the shared tier is currently its available game-specific tier. This is a provisional policy and can be revised without changing the source tiers.

## Identity matching

- Names are matched case-insensitively.
- `Anteater` (DWM1) and `Antbear` (DWM2) are explicitly treated as one identity. Their original names remain in the game-specific columns.
- `Putrepup` and `PutrePup` match case-insensitively. Their different source spellings are preserved.
- Repeated names are paired by ascending monster ID and occurrence number. This correctly keeps the successive DracoLord, Mirudraas, and DeathMore forms separate.
- Extra same-name records without a counterpart are retained and marked for review rather than silently merged.

## Current coverage

- 215 matched cross-game identities.
- 0 DWM1-only records.
- 95 ordinary DWM2-only identities, including Roboster2.
- 2 DWM2 Orgodemir forms with no DWM1 counterpart; they are retained as known distinct forms, not treated as ambiguous duplicates.

Orgodemir IDs 370 and 371 remain separate numbered records because they are distinct monster forms. The generator explicitly recognizes Orgodemir, Mirudraas, DracoLord, and DeathMore as multi-form names. Their forms are paired across games by ascending native monster ID and occurrence number where both games contain them. DWM2 Roboster ID 298 is named **Roboster2** in the Library and is treated as its own monster identity, separate from DWM1 Roboster / DWM2 Roboster ID 297. Breeding recipe references to monster ID 298 use the name Roboster2; references to ID 297 remain Roboster.

## Future valuation dimensions

Breeding difficulty is only one dimension. Resistance and stat rankings should be developed independently from the authoritative monster datasets, then joined to this identity layer by `valuation_id` or game-specific monster IDs. Do not combine breeding, resistance, and stat scores into one composite value until bot objectives and weighting rules are explicitly designed.
