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

## Cross-check against the expanded DWM2 breeding guide (pending full reconciliation)

The expanded community guide is now hosted by Dragon's Den/Woodus as [`DWM2_Breeding_1.3.txt`](https://www.woodus.com/den/games/dwm2gbc/DWM2_Breeding_1.3.txt). In the [2015–2016 project thread](https://www.woodus.com/forums/topic/32810-dwm2-breeding-guide-project-finished/), its author says they sifted through **145,924 possible combinations** and estimated the resulting guide to be 99.9% accurate. The thread discussion makes clear that the number refers to combinations examined, not necessarily 145,924 independent recipe rows: the guide groups multiple eligible mates under a single parent-pair entry.

Woodus also publishes the expanded guide as [family-by-family breeding tables](https://www.woodus.com/den/games/dwm2gbc/breeding.php). Those pages are useful for a readable cross-check, but the raw TXT could not be retrieved in this pass, so a complete machine comparison has **not** been performed.

A preliminary comparison of the accessible Boss Family table against the current 1,270-row CSV shows a material naming/identity discrepancy that must be resolved before treating the CSV as complete:
- The Woodus table uses result labels such as `DracoLord3`, `Mirudraas3`, `DeathMore4` through `DeathMore7`, and `Orgodemir3`.
- The current monster roster contains two DracoLord records plus LordDraco, two Mirudraas records, three DeathMore records, and two Orgodemir records. The 1,270-row recipe source instead uses the shorter form sequence (`DracoLord1/2`, `Mirudraas1/2`, `DeathMore1/2/3`, `Orgodemir1/2`).
- Specific pairs are assigned to differently numbered results between the two presentations. For example, the Woodus table lists `Mirudraas1 + Spikerous -> Mirudraas3`, while the current source lists the same pair as the second Mirudraas form; it lists `Mirudraas2 + Zoma -> DeathMore3`, while the current source labels that result DeathMore1. The Woodus table also lists additional numbered DeathMore and Orgodemir result labels.

These may be alternate naming conventions for the same native species IDs, or they may indicate recipe/result differences. Do not blindly append these rows or infer new monster IDs from the suffixes. Resolve each result against the DWM2 native species table and, ultimately, the ROM. Preserve the original source result label in an audit field if the datasets are reconciled.

The current `breeding_recipes_dwm2.csv` remains the 1,270-row community-rule extraction from Mitch Hymel's `dwm2l` project. It is a useful structured baseline, not yet a verified complete transcription of the expanded v1.3 guide.

