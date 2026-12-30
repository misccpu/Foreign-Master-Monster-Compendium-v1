#!/usr/bin/env python3
"""Build cross-game monster identities and shared breeding valuations.

The game-specific tier files remain authoritative. Shared tier is the harder
(minimum breeding tier with the larger numerical value) of the matched
DWM1/DWM2 records. DWM2-only records retain their DWM2 tier.
"""
from __future__ import annotations

import argparse
import csv
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_DATA_DIR = ROOT / "data"
DEFAULT_OUTPUT = DEFAULT_DATA_DIR / "monster_shared_valuations.csv"

# DWM1 spelling -> DWM2 spelling. Source names in the game datasets are not
# changed; this map is only for cross-game identity matching.
NAME_ALIASES = {"anteater": "antbear"}

# Repeated names that identify known, distinct monster forms.
MULTI_FORM_NAMES = {"orgodemir", "mirudraas", "dracolord", "deathmore"}

FIELDS = [
    "valuation_id", "canonical_name", "identity_status", "identity_basis",
    "name_occurrence", "family",
    "dwm1_name", "dwm1_monster_id", "dwm1_tier", "dwm1_tier_letter",
    "dwm2_name", "dwm2_monster_id", "dwm2_tier", "dwm2_tier_letter",
    "shared_tier", "shared_tier_letter", "tier_basis",
]


def read_rows(path: Path) -> list[dict[str, str]]:
    with path.open(encoding="utf-8-sig", newline="") as handle:
        return list(csv.DictReader(handle))


def write_rows(path: Path, rows: list[dict[str, str]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=FIELDS, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def canonical_key(name: str) -> str:
    key = name.strip().casefold()
    return NAME_ALIASES.get(key, key)


def numerical_tier(value: str) -> float | None:
    return float(value) if value.strip() else None


def letter_tier(value: float | None) -> str:
    if value is None:
        return ""
    return ("F", "D", "C", "B", "A", "S", "X")[min(int(value), 6)]


def tier_text(value: float | None) -> str:
    if value is None:
        return ""
    return str(int(value)) if value.is_integer() else str(value)


def grouped(rows: list[dict[str, str]]) -> dict[str, list[dict[str, str]]]:
    groups: dict[str, list[dict[str, str]]] = defaultdict(list)
    for row in rows:
        groups[canonical_key(row["name"])].append(row)
    for group in groups.values():
        group.sort(key=lambda row: int(row["monster_id"]))
    return groups


def build_shared_valuations(
    dwm1_rows: list[dict[str, str]], dwm2_rows: list[dict[str, str]]
) -> tuple[list[dict[str, str]], dict[str, int]]:
    one, two = grouped(dwm1_rows), grouped(dwm2_rows)
    output: list[dict[str, str]] = []
    review_count = 0

    for key in sorted(set(one) | set(two)):
        left, right = one.get(key, []), two.get(key, [])
        count = max(len(left), len(right))
        for index in range(count):
            a = left[index] if index < len(left) else None
            b = right[index] if index < len(right) else None
            occurrence = index + 1
            if a and b:
                status = "shared"
                basis = (
                    "alias:Anteater=Antbear" if key == "antbear" and
                    a["name"].casefold() != b["name"].casefold()
                    else "case_insensitive_name_and_occurrence"
                )
                valuation_id = f"shared:{key}" + (f":{occurrence}" if count > 1 else "")
                canonical_name = a["name"]
                tier_basis = "higher_of_dwm1_and_dwm2"
            elif a:
                status = "dwm1_only"
                basis = "no_matching_dwm2_record"
                valuation_id = f"dwm1:{a['monster_id']}"
                canonical_name = a["name"]
                tier_basis = "dwm1_only"
            else:
                assert b is not None
                if key in MULTI_FORM_NAMES:
                    status = "dwm2_only_form"
                    basis = "known_distinct_form_without_dwm1_counterpart"
                elif len(right) > 1:
                    status = "dwm2_only_duplicate_name"
                    basis = "unmatched_same_name_occurrence_review"
                    review_count += 1
                else:
                    status = "dwm2_only"
                    basis = "no_matching_dwm1_record"
                valuation_id = f"dwm2:{b['monster_id']}"
                canonical_name = b["name"]
                tier_basis = "dwm2_only"

            t1 = numerical_tier(a.get("tier", "")) if a else None
            t2 = numerical_tier(b.get("tier", "")) if b else None
            available = [tier for tier in (t1, t2) if tier is not None]
            shared = max(available) if available else None
            family = (a or b or {}).get("family", "")
            output.append({
                "valuation_id": valuation_id,
                "canonical_name": canonical_name,
                "identity_status": status,
                "identity_basis": basis,
                "name_occurrence": str(occurrence),
                "family": family,
                "dwm1_name": a["name"] if a else "",
                "dwm1_monster_id": a["monster_id"] if a else "",
                "dwm1_tier": tier_text(t1),
                "dwm1_tier_letter": a.get("tier_letter", "") if a else "",
                "dwm2_name": b["name"] if b else "",
                "dwm2_monster_id": b["monster_id"] if b else "",
                "dwm2_tier": tier_text(t2),
                "dwm2_tier_letter": b.get("tier_letter", "") if b else "",
                "shared_tier": tier_text(shared),
                "shared_tier_letter": letter_tier(shared),
                "tier_basis": tier_basis,
            })

    output.sort(key=lambda row: (
        row["shared_tier"] == "",
        float(row["shared_tier"]) if row["shared_tier"] else float("inf"),
        row["canonical_name"].casefold(),
        row["valuation_id"],
    ))
    summary = {
        "valuation_count": len(output),
        "shared_identity_count": sum(row["identity_status"] == "shared" for row in output),
        "dwm1_only_count": sum(row["identity_status"] == "dwm1_only" for row in output),
        "dwm2_only_count": sum(row["identity_status"] in {"dwm2_only", "dwm2_only_form"} for row in output),
        "known_form_count": sum(row["identity_status"] == "dwm2_only_form" for row in output),
        "duplicate_name_review_count": review_count,
    }
    return output, summary


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data-dir", type=Path, default=DEFAULT_DATA_DIR)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args()
    rows, summary = build_shared_valuations(
        read_rows(args.data_dir / "monster_tiers_dwm1.csv"),
        read_rows(args.data_dir / "monster_tiers_dwm2.csv"),
    )
    write_rows(args.output, rows)
    print(
        f"Wrote {summary['valuation_count']} valuations: "
        f"{summary['shared_identity_count']} shared, "
        f"{summary['dwm1_only_count']} DWM1-only, "
        f"{summary['dwm2_only_count']} DWM2-only; "
        f"{summary['duplicate_name_review_count']} duplicate-name records need review."
    )
    print(f"Output: {args.output}")


if __name__ == "__main__":
    main()
