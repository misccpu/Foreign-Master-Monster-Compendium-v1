#!/usr/bin/env python3
"""Generate transparent per-game and shared monster resistance valuations."""
from __future__ import annotations

import argparse
import csv
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
OUTPUT = DATA / "monster_resistance_valuations.csv"
PROFILE_OUTPUT = DATA / "monster_resistance_profiles.csv"
CATEGORIES = tuple("ABCDEFGHIJKLMNOPQRSTUVWXYZ")
FIELDS = [
    "valuation_id", "canonical_name", "identity_status",
    "dwm1_name", "dwm1_monster_id",
    "dwm1_mean_resistance", "dwm1_weakness_count",
    "dwm1_strong_protection_count", "dwm1_immunity_count",
    "dwm1_percentile",
    "dwm2_name", "dwm2_monster_id",
    "dwm2_mean_resistance", "dwm2_common_mean_resistance",
    "dwm2_weakness_count", "dwm2_strong_protection_count",
    "dwm2_immunity_count", "dwm2_percentile",
    "shared_mean_resistance", "shared_percentile",
    *[f"dwm1_{key}" for key in CATEGORIES],
    *[f"dwm2_{key}" for key in CATEGORIES],
    "dwm2_water_resistance",
]


def read_csv(path: Path) -> list[dict[str, str]]:
    with path.open(encoding="utf-8-sig", newline="") as handle:
        return list(csv.DictReader(handle))


def write_csv(path: Path, rows: list[dict[str, str]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=FIELDS, lineterminator="\\n")
        writer.writeheader()
        writer.writerows(rows)


def resistance_values(row: dict[str, str], categories=CATEGORIES) -> list[int]:
    values = [int(row[key]) for key in categories]
    if any(value not in (0, 1, 2, 3) for value in values):
        raise ValueError(f"Resistance outside 0–3 for {row.get('name')}: {values}")
    return values


def mean(values: list[int]) -> float:
    return sum(values) / len(values)


def percentile_ranks(values: list[float]) -> list[float]:
    """Midrank percentile in [0, 1], so tied monsters receive equal ranks."""
    ordered = sorted(values)
    result = []
    for value in values:
        less = sum(item < value for item in ordered)
        equal = sum(item == value for item in ordered)
        result.append((less + (equal - 1) / 2) / (len(ordered) - 1) if len(ordered) > 1 else 0.5)
    return result


def fmt(value: float | None) -> str:
    return "" if value is None else f"{value:.6f}".rstrip("0").rstrip(".")


def metrics(row: dict[str, str], categories=CATEGORIES) -> dict[str, object]:
    values = resistance_values(row, categories)
    return {
        "mean": mean(values),
        "weakness": values.count(0),
        "strong": sum(value >= 2 for value in values),
        "immunity": values.count(3),
    }


def build_profiles(dwm1: list[dict[str, str]], dwm2: list[dict[str, str]]) -> list[dict[str, str]]:
    """Return one bot-friendly wide profile row per native game monster ID."""
    output = []
    fields = ["game", "monster_id", "name", "family", *CATEGORIES, "water"]
    for game, monsters, categories in (
        ("DWM1", dwm1, CATEGORIES),
        ("DWM2", dwm2, (*CATEGORIES, "~")),
    ):
        for monster in monsters:
            row = {field: "" for field in fields}
            row.update({
                "game": game,
                "monster_id": monster["monster_id"],
                "name": monster["name"],
                "family": monster["family"],
            })
            for category in CATEGORIES:
                row[category] = monster[category]
            if game == "DWM2":
                row["water"] = monster["~"]
            output.append(row)
    output.sort(key=lambda row: (row["game"], int(row["monster_id"])))
    return output


def write_profiles(path: Path, rows: list[dict[str, str]]) -> None:
    fields = ["game", "monster_id", "name", "family", *CATEGORIES, "water"]
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields, lineterminator="\\n")
        writer.writeheader()
        writer.writerows(rows)


def build_valuations(
    dwm1: list[dict[str, str]],
    dwm2: list[dict[str, str]],
    identities: list[dict[str, str]],
) -> list[dict[str, str]]:
    one = {row["monster_id"]: row for row in dwm1}
    two = {row["monster_id"]: row for row in dwm2}
    m1 = {key: metrics(row) for key, row in one.items()}
    m2 = {key: metrics(row, (*CATEGORIES, "~")) for key, row in two.items()}
    m2_common = {key: metrics(row) for key, row in two.items()}

    p1 = dict(zip(one, percentile_ranks([m1[key]["mean"] for key in one])))
    p2 = dict(zip(two, percentile_ranks([m2[key]["mean"] for key in two])))

    staged = []
    shared_scores = []
    for identity in identities:
        id1, id2 = identity["dwm1_monster_id"], identity["dwm2_monster_id"]
        a, b = one.get(id1), two.get(id2)
        if id1 and not a:
            raise ValueError(f"Missing DWM1 monster ID {id1} in {identity['canonical_name']}")
        if id2 and not b:
            raise ValueError(f"Missing DWM2 monster ID {id2} in {identity['canonical_name']}")
        score1 = m1[id1]["mean"] if a else None
        score2 = m2[id2]["mean"] if b else None
        common2 = m2_common[id2]["mean"] if b else None
        common_scores = [score for score in (score1, common2) if score is not None]
        shared = mean(common_scores) if common_scores else None
        if shared is not None:
            shared_scores.append(shared)
        staged.append((identity, a, b, score1, score2, common2, shared))

    shared_ranks = percentile_ranks(shared_scores)
    rank_iter = iter(shared_ranks)
    output = []
    for identity, a, b, score1, score2, common2, shared in staged:
        row = {field: "" for field in FIELDS}
        row.update({
            "valuation_id": identity["valuation_id"],
            "canonical_name": identity["canonical_name"],
            "identity_status": identity["identity_status"],
            "dwm1_name": a["name"] if a else "",
            "dwm1_monster_id": a["monster_id"] if a else "",
            "dwm1_mean_resistance": fmt(score1),
            "dwm1_weakness_count": str(m1[a["monster_id"]]["weakness"]) if a else "",
            "dwm1_strong_protection_count": str(m1[a["monster_id"]]["strong"]) if a else "",
            "dwm1_immunity_count": str(m1[a["monster_id"]]["immunity"]) if a else "",
            "dwm1_percentile": fmt(p1[a["monster_id"]]) if a else "",
            "dwm2_name": b["name"] if b else "",
            "dwm2_monster_id": b["monster_id"] if b else "",
            "dwm2_mean_resistance": fmt(score2),
            "dwm2_common_mean_resistance": fmt(common2),
            "dwm2_weakness_count": str(m2[b["monster_id"]]["weakness"]) if b else "",
            "dwm2_strong_protection_count": str(m2[b["monster_id"]]["strong"]) if b else "",
            "dwm2_immunity_count": str(m2[b["monster_id"]]["immunity"]) if b else "",
            "dwm2_percentile": fmt(p2[b["monster_id"]]) if b else "",
            "shared_mean_resistance": fmt(shared),
            "shared_percentile": fmt(next(rank_iter)) if shared is not None else "",
        })
        if a:
            for category in CATEGORIES:
                row[f"dwm1_{category}"] = a[category]
        if b:
            for category in CATEGORIES:
                row[f"dwm2_{category}"] = b[category]
            row["dwm2_water_resistance"] = b["~"]
        output.append(row)

    output.sort(key=lambda row: (
        row["shared_mean_resistance"] == "",
        float(row["shared_mean_resistance"]) if row["shared_mean_resistance"] else float("inf"),
        row["canonical_name"].casefold(), row["valuation_id"],
    ))
    return output


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data-dir", type=Path, default=DATA)
    parser.add_argument("--output", type=Path, default=OUTPUT)
    args = parser.parse_args()
    dwm1 = read_csv(args.data_dir / "monsters_dwm1.csv")
    dwm2 = read_csv(args.data_dir / "monsters_dwm2.csv")
    rows = build_valuations(dwm1, dwm2, read_csv(args.data_dir / "monster_shared_valuations.csv"))
    write_csv(args.output, rows)
    profile_output = args.data_dir / PROFILE_OUTPUT.name
    profiles = build_profiles(dwm1, dwm2)
    write_profiles(profile_output, profiles)
    print(f"Wrote {len(rows)} resistance valuations to {args.output}")
    print(f"Wrote {len(profiles)} native resistance profiles to {profile_output}")


if __name__ == "__main__":
    main()
