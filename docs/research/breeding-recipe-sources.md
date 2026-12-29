# Breeding Recipe Data Sources

This note documents the source, interpretation, and validation of the two breeding recipe datasets.

## DWM1

Dataset: `data/breeding_recipes_dwm1.csv`

Source: [Ketsuban's DWM1 disassembly](https://github.com/ketsuban/dwm1), specifically [`data/breeding_table.asm`](https://github.com/ketsuban/dwm1/blob/trunk/data/breeding_table.asm).

The disassembly documents two distinct mechanisms:

1. `gBreedingList`: explicit parent-pair recipes. The game checks this list first.
2. `gBreedingTable`: the default species-indexed table used when no explicit-list match is found.

The CSV preserves both mechanisms using `rule_type`:
- `explicit_list`: 825 entries from `gBreedingList`.
- `default_table`: 197 non-sentinel entries from `gBreedingTable`.

Total: **1,022 source entries**.

Family selectors are represented as names such as `SlimeFamily` and have blank parent IDs. Specific monster parents and offspring have their native DWM1 IDs. The explicit-list `minimum_level` and `unknown` bytes are retained as source values. `source_line` points to the line in the disassembly file.

The default table contains `$FFFF` sentinel entries for species without a direct entry; these are not recipes and are omitted. Entries that appear in both mechanisms are intentionally retained: the game has both layers, and the explicit list has precedence.

Boss forms share canonical display names in the monster CSV, so their separate native IDs are essential to distinguish them in this file.

## DWM2

Dataset: `data/breeding_recipes_dwm2.csv`

Source: [Mitch Hymel's DWM2 breeding tool repository](https://github.com/mitchhymel/dwm2l), specifically [`databaseprep/recipes.txt`](https://github.com/mitchhymel/dwm2l/blob/main/databaseprep/recipes.txt). Its README credits the community's [GameFAQs breeding information](https://gamefaqs.gamespot.com/gbc/525414-dragon-warrior-monsters-2-cobis-journey/faqs/19460) and the [Woodus DWM2 guide](https://www.woodus.com/den/gallery/graphics/dwm2gbc/guide/Dragon_Warrior_Monsters_2.pdf). The related [DWM2 Breed database](https://darksair.org/dwm2-breed/) also describes its data as scraped from Jimeous's and Ambios's guides.

The source contributes **1,270 recipe entries**. Family selectors are preserved as source labels (for example, `SlimeFamily`, `DemonFamily`, and `WaterFamily`). Specific monsters are normalized to the canonical names in `monsters_dwm2.csv` and paired with their current candidate native IDs. DWM2 IDs remain provisional pending direct ROM verification.

The optional fourth source field is retained in `requirement`; observed values include `PlusFive`, `PlusTen`, and `Link`. `source_line` points to the original `recipes.txt` line.

A separate Dragon's Den community project reports an expanded compilation of 145,924 combinations and estimates it to be 99.9% accurate ([discussion and download reference](https://www.woodus.com/forums/topic/32810-dwm2-breeding-guide-project-finished/)). That expanded list has not been imported here. It is a valuable independent completeness/cross-check source for a later pass.

## Shared CSV schema

Both files use the same columns:

- `game`
- `parent1`, `parent1_id`
- `parent2`, `parent2_id`
- `offspring`, `offspring_id`
- `rule_type`
- `requirement`
- `minimum_level`
- `unknown`
- `source`
- `source_line`

A blank parent ID means the parent is a family selector or other non-species rule token, not that a monster ID is missing. For cross-game identity, use `(game, monster_id)`.

## Validation performed

- DWM1: 1,022 entries extracted; every specific parent and offspring resolved to a DWM1 monster ID or a family selector.
- DWM2: 1,270 entries extracted; every specific parent and offspring resolved to a DWM2 candidate ID or a family/special selector.
- Source order and duplicate entries are preserved; no deduplication was applied.
- No changes were made to the authoritative monster records as part of this extraction.
