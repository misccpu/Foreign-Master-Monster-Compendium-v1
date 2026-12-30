#!/usr/bin/env python3
"""Analyze monster stat-growth parameters without confusing them with actual stat values."""
from __future__ import annotations

import argparse
import csv
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
OUTPUT = DATA / "monster_stat_growth_analysis.csv"
STATS = ("hp", "mp", "atk", "def", "agl", "int")
MILESTONE_LEVELS = (10, 20, 40, 60, 80)
FIELDS = [
    "game", "monster_id", "name", "family", "max_level", "exp_growth",
    *[f"{stat}_growth_parameter" for stat in STATS],
    *[f"{stat}_growth_to_max_level" for stat in STATS],
    *[f"{stat}_growth_to_level_{level}" for level in MILESTONE_LEVELS for stat in STATS],
    *[f"{stat}_growth_percentile" for stat in STATS],
    "equal_weight_growth_percentile_mean", "growth_data_status",
]


def read_csv(path: Path) -> list[dict[str, str]]:
    with path.open(encoding="utf-8-sig", newline="") as handle:
        return list(csv.DictReader(handle))


def percentile_ranks(values: list[float]) -> list[float]:
    ordered = sorted(values)
    if len(ordered) < 2:
        return [0.5] * len(values)
    result = []
    for value in values:
        less = sum(item < value for item in ordered)
        equal = sum(item == value for item in ordered)
        result.append((less + (equal - 1) / 2) / (len(ordered) - 1))
    return result


def fmt(value: float | None) -> str:
    return "" if value is None else f"{value:.6f}".rstrip("0").rstrip(".")


def build_analysis(
    dwm1: list[dict[str, str]],
    dwm2: list[dict[str, str]],
    growth_rows: list[dict[str, str]],
) -> list[dict[str, str]]:
    growth_by_level = {int(row["level"]): row for row in growth_rows}
    if not growth_by_level:
        raise ValueError("DWM1 growth table is empty")
    if min(growth_by_level) != 1:
        raise ValueError("DWM1 growth table must include level 1")

    output = []
    dwm1_rows = []
    for monster in dwm1:
        max_level = int(monster["maxlevel"])
        if max_level not in growth_by_level:
            raise ValueError(f"Missing DWM1 growth curve for max level {max_level}")
        level_one = growth_by_level[1]
        at_max = growth_by_level[max_level]
        growth = {}
        for stat in STATS:
            growth_parameter = int(monster[stat])
            if str(growth_parameter) not in at_max or str(growth_parameter) not in level_one:
                raise ValueError(f"Unknown DWM1 growth-curve parameter {growth_parameter} for {monster['name']} {stat}")
            growth[stat] = int(at_max[str(growth_parameter)]) - int(level_one[str(growth_parameter)])
        dwm1_rows.append((monster, growth))

    ranks = {
        stat: dict(zip(
            (monster["monster_id"] for monster, _ in dwm1_rows),
            percentile_ranks([growth[stat] for _, growth in dwm1_rows]),
        ))
        for stat in STATS
    }

    for game, monsters in (("DWM1", dwm1), ("DWM2", dwm2)):
        for monster in monsters:
            row = {field: "" for field in FIELDS}
            row.update({
                "game": game,
                "monster_id": monster["monster_id"],
                "name": monster["name"],
                "family": monster["family"],
                "max_level": monster["maxlevel"],
                "exp_growth": monster["exp"],
            })
            for stat in STATS:
                row[f"{stat}_growth_parameter"] = monster[stat]
            if game == "DWM1":
                growth = next(values for source, values in dwm1_rows if source["monster_id"] == monster["monster_id"])
                stat_ranks = []
                for stat in STATS:
                    row[f"{stat}_growth_to_max_level"] = str(growth[stat])
                    rank = ranks[stat][monster["monster_id"]]
                    row[f"{stat}_growth_percentile"] = fmt(rank)
                    stat_ranks.append(rank)
                for level in MILESTONE_LEVELS:
                    if max_level >= level:
                        milestone = growth_by_level[level]
                        for stat in STATS:
                            growth_parameter = monster[stat]
                            row[f"{stat}_growth_to_level_{level}"] = str(
                                int(milestone[growth_parameter]) - int(level_one[growth_parameter])
                            )
                row["equal_weight_growth_percentile_mean"] = fmt(sum(stat_ranks) / len(stat_ranks))
                row["growth_data_status"] = "derived_from_dwm1_growth_table"
            else:
                row["growth_data_status"] = "community_growth_parameters_only_increment_table_incomplete"
            output.append(row)
    output.sort(key=lambda row: (row["game"], int(row["monster_id"])))
    return output


def write_csv(path: Path, rows: list[dict[str, str]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=FIELDS, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data-dir", type=Path, default=DATA)
    parser.add_argument("--output", type=Path, default=OUTPUT)
    args = parser.parse_args()
    rows = build_analysis(
        read_csv(args.data_dir / "monsters_dwm1.csv"),
        read_csv(args.data_dir / "monsters_dwm2.csv"),
        read_csv(args.data_dir / "growths_by_level_dwm1.csv"),
    )
    write_csv(args.output, rows)
    print(f"Wrote {len(rows)} monster stat-growth analysis rows to {args.output}")


if __name__ == "__main__":
    main()
