"""Derive breeding-recipe and monster tiers for DWM1 and DWM2.

The source monster and breeding CSVs are read-only inputs. Outputs are written
under out/monster_tiering/ unless another output directory is supplied.
"""
from __future__ import annotations

import argparse
import csv
import json
from collections import defaultdict
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_DATA_DIR = ROOT / "data"
DEFAULT_OUTPUT_DIR = ROOT / "out" / "monster_tiering"
SPECIAL_REVIEW_NAMES = {"watabou", "warubou", "wonderegg", "darck"}
SPECIAL_HIGH_TIER = {"dwm1": {"watabou": 5}, "dwm2": {"watabou": 5, "warubou": 5, "wonderegg": 5}}
BOSS_FAMILY_TIER_HALF_UNITS = 4
QUESTION_FAMILY_NAMES = {"???family", "questionfamily", "unknownfamily"}
LINK_RECIPE_MINIMUM_TIER_HALF_UNITS = 10  # tier 5.0


def read_csv(path: Path) -> list[dict[str, str]]:
    with path.open("r", encoding="utf-8-sig", newline="") as handle:
        return list(csv.DictReader(handle))


def write_csv(path: Path, fieldnames: list[str], rows: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)


def first_value(row: dict[str, str], *keys: str) -> str:
    for key in keys:
        value = (row.get(key) or "").strip()
        if value:
            return value
    return ""


def tier_text(half_tiers: int | None) -> str:
    if half_tiers is None:
        return ""
    whole, remainder = divmod(half_tiers, 2)
    return f"{whole}.5" if remainder else str(whole)


def tier_letter(half_tiers: int | None) -> str:
    """Map each 1.0-wide numerical band to the requested presentation rank."""
    if half_tiers is None:
        return ""
    tier = half_tiers // 2
    return ("F", "D", "C", "B", "A", "S", "X")[min(tier, 6)]


def parent_descriptor(row: dict[str, str], side: str) -> dict[str, str]:
    if side == "pedigree":
        name = first_value(row, "pedigree", "parent1")
        monster_id = first_value(row, "pedigree_id", "parent1_id")
    else:
        name = first_value(row, "mate", "parent2")
        monster_id = first_value(row, "mate_id", "parent2_id")
    return {"name": name, "id": monster_id}


def family_selector_kind(parent: dict[str, str]) -> str | None:
    if parent["id"]:
        return None
    name = parent["name"].strip().lower()
    if name == "bossfamily":
        return "boss"
    if name in QUESTION_FAMILY_NAMES:
        return "question"
    if name.endswith("family"):
        return "ordinary"
    return None


def is_family_selector(parent: dict[str, str]) -> bool:
    return family_selector_kind(parent) is not None


def calculate_recipe_tier(
    pedigree_tier: int,
    mate_tier: int,
    *,
    pedigree_is_family: bool = False,
    mate_is_family: bool = False,
) -> int:
    """Return a recipe tier in half-tier units.

    Two generic family selectors are tier 0. A generic family plus a
    specific tier-0 monster is tier 0.5. Other equal tiers advance by 1;
    unequal tiers advance by 0.5 from the higher parent tier.
    """
    if pedigree_is_family and mate_is_family:
        return 0
    if pedigree_is_family != mate_is_family:
        specific_tier = mate_tier if pedigree_is_family else pedigree_tier
        if specific_tier == 0:
            return 1
    if pedigree_tier == mate_tier:
        # The explicit progression is 0.5 + 0.5 -> 1, while whole-tier
        # pairs advance a full tier (1 + 1 -> 2, 2 + 2 -> 3).
        return pedigree_tier + (1 if pedigree_tier % 2 else 2)
    return max(pedigree_tier, mate_tier) + 1


def analyze_game(game: str, data_dir: Path) -> dict[str, Any]:
    monsters_path = data_dir / f"monsters_{game}.csv"
    recipes_path = data_dir / f"breeding_recipes_{game}.csv"
    monsters = read_csv(monsters_path)
    source_recipes = read_csv(recipes_path)

    monster_by_id: dict[str, dict[str, str]] = {}
    for monster in monsters:
        monster_id = (monster.get("monster_id") or "").strip()
        if not monster_id:
            raise ValueError(f"{monsters_path}: monster without monster_id: {monster}")
        if monster_id in monster_by_id:
            raise ValueError(f"{monsters_path}: duplicate monster_id {monster_id}")
        monster_by_id[monster_id] = monster

    recipes: list[dict[str, Any]] = []
    for index, source in enumerate(source_recipes, start=1):
        pedigree = parent_descriptor(source, "pedigree")
        mate = parent_descriptor(source, "mate")
        recipes.append({
            "recipe_index": index,
            "pedigree": pedigree["name"],
            "pedigree_id": pedigree["id"],
            "mate": mate["name"],
            "mate_id": mate["id"],
            "offspring": first_value(source, "offspring"),
            "offspring_id": first_value(source, "offspring_id"),
            "rule_type": first_value(source, "rule_type"),
            "requirement": first_value(source, "requirement"),
            "minimum_level": first_value(source, "minimum_level"),
            "unknown": first_value(source, "unknown"),
            "source": first_value(source, "source"),
            "source_line": first_value(source, "source_line"),
            "recipe_tier_half_units": None,
            "first_eligible_pass": None,
            "last_improved_pass": None,
            "status": "pending",
        })

    tiers: dict[str, int | None] = {monster_id: None for monster_id in monster_by_id}
    locked_seeds: set[str] = set()
    incoming_ids = {recipe["offspring_id"] for recipe in recipes}
    special_by_name = SPECIAL_HIGH_TIER.get(game, {})
    for monster_id, monster in monster_by_id.items():
        name = monster.get("name", "").strip().lower()
        if name in special_by_name:
            tiers[monster_id] = int(special_by_name[name] * 2)
            locked_seeds.add(monster_id)
        elif monster_id not in incoming_ids and name != "darck":
            tiers[monster_id] = 0

    pass_number = 0
    max_passes = len(monsters) + 2

    while pass_number < max_passes:
        pass_number += 1
        previous = tiers.copy()
        proposed: dict[str, int] = {}
        for recipe in recipes:
            pedigree = {"name": recipe["pedigree"], "id": recipe["pedigree_id"]}
            mate = {"name": recipe["mate"], "id": recipe["mate_id"]}

            def resolve(parent: dict[str, str]) -> tuple[str, int | None]:
                selector_kind = family_selector_kind(parent)
                if selector_kind == "ordinary":
                    return "family", 0
                if selector_kind == "boss":
                    return "boss_family", BOSS_FAMILY_TIER_HALF_UNITS
                if selector_kind == "question":
                    question_tiers = [previous[mid] for mid, monster in monster_by_id.items() if monster.get("family", "").strip() == "???" and monster.get("name", "").strip().lower() != "darck" and previous[mid] is not None]
                    return ("question_family", min(question_tiers)) if question_tiers else ("question_family_unresolved", None)
                if not parent["id"]:
                    return "unknown_selector", None
                if parent["id"] not in monster_by_id:
                    return "unknown_id", None
                value = previous[parent["id"]]
                if value is None:
                    return "untiered_monster", None
                return "monster", value

            pedigree_kind, pedigree_tier = resolve(pedigree)
            mate_kind, mate_tier = resolve(mate)
            if pedigree_kind == "unknown_id" or mate_kind == "unknown_id":
                recipe["status"] = "unknown_parent_id"
                continue
            if pedigree_kind == "unknown_selector" or mate_kind == "unknown_selector":
                recipe["status"] = "unknown_parent_selector"
                continue
            if pedigree_tier is None or mate_tier is None:
                recipe["status"] = "blocked_missing_parent_tier"
                continue

            if pedigree_kind == "family" and mate_kind == "family":
                recipe_tier = 0
            else:
                recipe_tier = calculate_recipe_tier(
                    pedigree_tier,
                    mate_tier,
                    pedigree_is_family=pedigree_kind == "family",
                    mate_is_family=mate_kind == "family",
                )

            if recipe["requirement"].strip().lower() == "link":
                recipe_tier = max(recipe_tier, LINK_RECIPE_MINIMUM_TIER_HALF_UNITS)

            offspring_id = recipe["offspring_id"]
            if offspring_id not in monster_by_id:
                recipe["status"] = "unknown_offspring_id"
                continue

            if recipe["first_eligible_pass"] is None:
                recipe["first_eligible_pass"] = pass_number
            old_recipe_tier = recipe["recipe_tier_half_units"]
            if old_recipe_tier is None or recipe_tier < old_recipe_tier:
                recipe["last_improved_pass"] = pass_number
            recipe["recipe_tier_half_units"] = recipe_tier
            recipe["status"] = "tiered"
            if offspring_id not in proposed or recipe_tier < proposed[offspring_id]:
                proposed[offspring_id] = recipe_tier

        changed = False
        for offspring_id, candidate in proposed.items():
            current = tiers[offspring_id]
            if offspring_id not in locked_seeds and (current is None or candidate < current):
                tiers[offspring_id] = candidate
                changed = True
        if not changed:
            break
    else:
        raise RuntimeError(
            f"{game}: tier propagation did not converge within {max_passes} passes"
        )

    # Re-evaluate every recipe against the final minimum monster tiers. This
    # captures later improvements to a parent's tier without losing any recipe.
    recipe_rows: list[dict[str, Any]] = []
    recipe_tiers_by_offspring: dict[str, list[int]] = defaultdict(list)
    parent_ids: set[str] = set()
    offspring_ids: set[str] = set()
    family_recipe_count = 0

    for recipe in recipes:
        pedigree = {"name": recipe["pedigree"], "id": recipe["pedigree_id"]}
        mate = {"name": recipe["mate"], "id": recipe["mate_id"]}

        def final_parent_tier(parent: dict[str, str]) -> tuple[str, int | None]:
            selector_kind = family_selector_kind(parent)
            if selector_kind == "ordinary":
                return "family", 0
            if selector_kind == "boss":
                return "boss_family", BOSS_FAMILY_TIER_HALF_UNITS
            if selector_kind == "question":
                question_tiers = [tiers[mid] for mid, monster in monster_by_id.items() if monster.get("family", "").strip() == "???" and monster.get("name", "").strip().lower() != "darck" and tiers[mid] is not None]
                return ("question_family", min(question_tiers)) if question_tiers else ("question_family_unresolved", None)
            if not parent["id"]:
                return "unknown_selector", None
            if parent["id"] not in monster_by_id:
                return "unknown_id", None
            value = tiers[parent["id"]]
            return ("monster", value) if value is not None else ("untiered_monster", None)

        p_kind, p_tier = final_parent_tier(pedigree)
        m_kind, m_tier = final_parent_tier(mate)
        final_tier = None
        if p_tier is not None and m_tier is not None:
            final_tier = (
                0 if p_kind == "family" and m_kind == "family"
                else calculate_recipe_tier(
                    p_tier,
                    m_tier,
                    pedigree_is_family=p_kind == "family",
                    mate_is_family=m_kind == "family",
                )
            )

        if recipe["requirement"].strip().lower() == "link" and final_tier is not None:
            final_tier = max(final_tier, LINK_RECIPE_MINIMUM_TIER_HALF_UNITS)

        offspring_id = recipe["offspring_id"]
        if recipe["pedigree_id"] in monster_by_id:
            parent_ids.add(recipe["pedigree_id"])
        if recipe["mate_id"] in monster_by_id:
            parent_ids.add(recipe["mate_id"])
        if offspring_id in monster_by_id:
            offspring_ids.add(offspring_id)
        if p_kind == "family" and m_kind == "family":
            family_recipe_count += 1
        if final_tier is not None and offspring_id in monster_by_id:
            recipe_tiers_by_offspring[offspring_id].append(final_tier)

        row = {
            "recipe_index": recipe["recipe_index"],
            "pedigree": recipe["pedigree"],
            "pedigree_id": recipe["pedigree_id"],
            "pedigree_tier": tier_text(p_tier),
            "mate": recipe["mate"],
            "mate_id": recipe["mate_id"],
            "mate_tier": tier_text(m_tier),
            "offspring": recipe["offspring"],
            "offspring_id": offspring_id,
            "recipe_tier": tier_text(final_tier),
            "tier_letter": tier_letter(final_tier),
            "status": (
                "tiered" if final_tier is not None and offspring_id in monster_by_id
                else "unknown_offspring_id" if offspring_id not in monster_by_id
                else "unknown_parent_id" if "unknown_id" in (p_kind, m_kind)
                else "unknown_parent_selector" if "unknown_selector" in (p_kind, m_kind)
                else "blocked_missing_parent_tier"
            ),
            "first_eligible_pass": recipe["first_eligible_pass"] or "",
            "last_improved_pass": recipe["last_improved_pass"] or "",
            "rule_type": recipe["rule_type"],
            "requirement": recipe["requirement"],
            "minimum_level": recipe["minimum_level"],
            "unknown": recipe["unknown"],
            "source": recipe["source"],
            "source_line": recipe["source_line"],
        }
        recipe_rows.append(row)

    monster_rows: list[dict[str, Any]] = []
    no_parent_recipe: list[dict[str, str]] = []
    no_offspring_recipe: list[dict[str, str]] = []
    no_breeding_pairs: list[dict[str, str]] = []
    unassigned: list[dict[str, Any]] = []
    special_cases: list[dict[str, Any]] = []
    unusual: list[dict[str, Any]] = []

    for monster_id, monster in monster_by_id.items():
        name = monster.get("name", "")
        is_parent = monster_id in parent_ids
        is_offspring = monster_id in offspring_ids
        recipe_tiers = recipe_tiers_by_offspring.get(monster_id, [])
        best = min(recipe_tiers) if recipe_tiers else None
        status = "tiered" if best is not None else "unassigned"
        notes: list[str] = []
        if monster_id in locked_seeds:
            best = tiers[monster_id]
            status = "manual_high_tier_seed"
        elif name.strip().lower() == "darck":
            question_tiers = [tiers[mid] for mid, other in monster_by_id.items() if other.get("family", "").strip() == "???" and other.get("name", "").strip().lower() != "darck" and tiers[mid] is not None]
            if question_tiers:
                best = min(question_tiers)
                tiers[monster_id] = best
                status = "derived_question_family_baseline"
        elif best is None and tiers[monster_id] is not None:
            best = tiers[monster_id]
            status = "starting_stock_tier_zero"
        if not is_parent:
            no_parent_recipe.append({"name": name, "monster_id": monster_id})
            notes.append("never_used_as_parent")
        if not is_offspring:
            no_offspring_recipe.append({"name": name, "monster_id": monster_id})
            notes.append("never_produced_as_offspring")
        if not is_parent and not is_offspring:
            no_breeding_pairs.append({"name": name, "monster_id": monster_id})
            notes.append("no_breeding_recipe_involvement")
        if best is None:
            unassigned.append({
                "name": name,
                "monster_id": monster_id,
                "reason": "no offspring recipe" if not is_offspring else "no recipe with both parents tiered",
            })
        if name.lower() in SPECIAL_REVIEW_NAMES:
            special_cases.append({
                "name": name,
                "monster_id": monster_id,
                "tier": tier_text(best),
            "tier_letter": tier_letter(best),
                "status": status,
                "notes": ";".join(notes) or "special_case_review",
            })
        if len(recipe_tiers) > 1 and max(recipe_tiers) - min(recipe_tiers) >= 2:
            unusual.append({
                "name": name,
                "monster_id": monster_id,
                "lowest_recipe_tier": tier_text(min(recipe_tiers)),
                "highest_recipe_tier": tier_text(max(recipe_tiers)),
                "recipe_tier_spread": tier_text(max(recipe_tiers) - min(recipe_tiers)),
                "qualifying_recipe_count": len(recipe_tiers),
            })

        monster_rows.append({
            "monster_id": monster_id,
            "name": name,
            "family": monster.get("family", ""),
            "tier": tier_text(best),
            "status": status,
            "recipe_count": sum(1 for r in recipes if r["offspring_id"] == monster_id),
            "qualifying_recipe_count": len(recipe_tiers),
            "used_as_parent": str(is_parent).lower(),
            "produced_as_offspring": str(is_offspring).lower(),
            "notes": ";".join(notes),
        })

    # Stable, numeric tier ordering; unresolved recipes remain at the bottom.
    recipe_rows.sort(key=lambda row: (
        row["recipe_tier"] == "",
        float(row["recipe_tier"]) if row["recipe_tier"] else float("inf"),
        row["offspring"].casefold(),
        row["pedigree"].casefold(),
        row["mate"].casefold(),
        int(row["recipe_index"]),
    ))
    # Stable, numeric ordering for easier inspection.
    monster_rows.sort(key=lambda row: int(row["monster_id"]))
    report = {
        "game": game.upper(),
        "monster_count": len(monsters),
        "recipe_count": len(recipes),
        "tiered_monster_count": sum(bool(row["tier"]) for row in monster_rows),
        "unassigned_monster_count": len(unassigned),
        "pass_count": pass_number,
        "family_x_family_recipe_count": family_recipe_count,
        "no_parent_recipe": no_parent_recipe,
        "no_offspring_recipe": no_offspring_recipe,
        "no_breeding_pairs": no_breeding_pairs,
        "unassigned_monsters": unassigned,
        "special_cases": special_cases,
        "seeded_tier_zero": [
            {"name": m.get("name", ""), "monster_id": mid}
            for mid, m in monster_by_id.items()
            if tiers[mid] == 0 and mid not in locked_seeds
            and mid not in incoming_ids and m.get("name", "").strip().lower() != "darck"
        ],
        "manually_seeded_high_tier": [
            {"name": m.get("name", ""), "monster_id": mid, "tier": tier_text(tiers[mid])}
            for mid, m in monster_by_id.items() if mid in locked_seeds
        ],
        "question_family_baseline": min([
            tiers[mid] for mid, m in monster_by_id.items()
            if m.get("family", "").strip() == "???"
            and m.get("name", "").strip().lower() != "darck"
            and tiers[mid] is not None
        ], default=None),
        "unusual_recipe_tier_spreads": unusual,
    }
    return {"recipe_rows": recipe_rows, "monster_rows": monster_rows, "report": report}


def write_outputs(game: str, result: dict[str, Any], output_dir: Path) -> None:
    recipe_fields = [
        "recipe_index", "pedigree", "pedigree_id", "pedigree_tier",
        "mate", "mate_id", "mate_tier", "offspring", "offspring_id",
        "recipe_tier", "tier_letter", "status", "first_eligible_pass", "last_improved_pass",
        "rule_type", "requirement", "minimum_level", "unknown", "source",
        "source_line",
    ]
    monster_fields = [
        "monster_id", "name", "family", "tier", "tier_letter", "status", "recipe_count",
        "qualifying_recipe_count", "used_as_parent", "produced_as_offspring",
        "notes",
    ]
    write_csv(output_dir / f"breeding_recipe_tiers_{game}.csv", recipe_fields, result["recipe_rows"])
    write_csv(output_dir / f"monster_tiers_{game}.csv", monster_fields, result["monster_rows"])
    report_path = output_dir / f"tiering_report_{game}.json"
    report_path.parent.mkdir(parents=True, exist_ok=True)
    report_path.write_text(
        json.dumps(result["report"], indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Derive breeding tiers independently for DWM1 and DWM2."
    )
    parser.add_argument(
        "--game", choices=("all", "dwm1", "dwm2"), default="all",
        help="Which game to analyze (default: all).",
    )
    parser.add_argument("--data-dir", type=Path, default=DEFAULT_DATA_DIR)
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUT_DIR)
    args = parser.parse_args()

    games = ("dwm1", "dwm2") if args.game == "all" else (args.game,)
    summaries = []
    for game in games:
        result = analyze_game(game, args.data_dir)
        write_outputs(game, result, args.output_dir)
        report = result["report"]
        summaries.append(report)
        print(
            f"{game.upper()}: {report['tiered_monster_count']}/"
            f"{report['monster_count']} monsters tiered; "
            f"{report['recipe_count']} recipes; "
            f"{report['pass_count']} passes; "
            f"{report['unassigned_monster_count']} unassigned."
        )
        print(f"  Outputs: {args.output_dir.resolve()}")

    if len(summaries) > 1:
        combined_path = args.output_dir / "tiering_report_all.json"
        combined_path.write_text(
            json.dumps({"games": summaries}, indent=2, ensure_ascii=False) + "\n",
            encoding="utf-8",
        )


if __name__ == "__main__":
    main()
