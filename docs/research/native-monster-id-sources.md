# Native Monster ID Sources

This note records the provenance and validation performed when adding `monster_id` to the authoritative monster CSVs.

## DWM1

Source: [ketsuban/dwm1 disassembly](https://github.com/ketsuban/dwm1), file [`data/species_info.asm`](https://github.com/ketsuban/dwm1/blob/trunk/data/species_info.asm).

The species table labels each record with an explicit hexadecimal index and monster name (for example, `00: DrakSlime`). The repository also defines the species-record layout in [`structures/species.asm`](https://github.com/ketsuban/dwm1/blob/trunk/structures/species.asm).

- Matched all 215 rows in `data/monsters_dwm1.csv`.
- Assigned IDs 0–214; no missing IDs and no duplicate IDs in the CSV.
- The source table continues with NPC/summoned-only entries after the 215 regular species records; those were not added as monster CSV rows.
- Boss forms retain separate native IDs while sharing a canonical display name:
  - DracoLord: 200, 201
  - Mirudraas: 208, 209
  - DeathMore: 211, 212, 213

## DWM2

Sources:
- [TheCowness/DWM2Randomizer](https://github.com/TheCowness/DWM2Randomizer), which provides ROM-aware randomizer code and monster data.
- [Community reverse-engineering notes: “Hacking everything”](https://gamefaqs.gamespot.com/boards/525414-dragon-warrior-monsters-2-cobis-journey/68535803), which documents species IDs, species records, and related ROM structures.

The current mapping was accumulated from the randomizer's species database and record-index logic. It matches all 312 rows in `data/monsters_dwm2.csv`, with no missing mappings or duplicate IDs. The IDs are sparse (1–372); gaps are expected and must not be renumbered.

Boss-form names were normalized while preserving their individual IDs, including DracoLord (351, 352), Mirudraas (363, 364), DeathMore (366–368), Orgodemir (370, 371), and Roboster (297, 298).

**Verification status:** DWM2 mappings are community-source-derived, not yet independently checked against the ROM. The record-start offset and field-layout disagreement documented in the DWM2 research notes remains unresolved. Treat the IDs as provisional pending ROM inspection.

## CSV identity convention

The game-specific monster CSVs now place `monster_id` immediately after `name`. Names identify the species/form for readers; the native numeric ID is the stable identity within that game. For cross-game references, use the pair `(game, monster_id)`.

Artificial tiers belong in a separate derived CSV keyed by `game` and `monster_id`, not in the authoritative monster data.
