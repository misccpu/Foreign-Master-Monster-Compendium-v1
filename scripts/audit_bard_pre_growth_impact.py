#!/usr/bin/env python3
"""Compare separate Bard analysis under baseline and pre-growth DWM1 mechanics."""
import argparse
import csv
import importlib.util
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def load_module(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


def load_bard_for(generator, path, name):
    sys.modules["monster_block_generator"] = generator
    return load_module(path, name)


def run_entry(generator, bard, name, record, variance, game_data):
    monster = generator.create_monster(
        name, record["pool"], game_data,
        variance=variance, recruitment_level=int(record["level"]),
    )
    first_missed_level = None
    while monster.level < monster.data.max_level:
        if not monster.level_up():
            break
        if first_missed_level is None and monster.level_history[-1]["unavailable_skills"]:
            first_missed_level = monster.level

    target_chains = bard.get_bard_target_chains(monster)
    result = bard.run_bard_analysis(monster, target_chains, first_missed_level)
    snapshots = {}
    for stat, snapshot in result["minimum_snapshots"].items():
        snapshots[stat] = {
            "boost_count": snapshot["boost_count"],
            "target_level": snapshot["target_level"],
            "boost_total": snapshot["boost_totals"][stat],
        }

    return {
        "first_missed_level": first_missed_level,
        "target_chains": len(target_chains),
        "target_skills": sum(len(chain) for chain in target_chains),
        "target_chain_values": target_chains,
        "success": result["success"],
        "reason": result["reason"] or "",
        "iterations": len(result["results"]),
        "total_visits": sum(item["visits"] for item in result["results"]),
        "minimum_snapshots": snapshots,
        "minimum_snapshots_raw": result["minimum_snapshots"],
    }


def calculate_recruitment_minimums(generator, bard, game_data, name, record, target_chains, snapshots):
    monster_data = generator.get_monster_data(
        name, record["pool"], game_data,
        recruitment_level=int(record["level"]),
    )
    minimums = {}
    for chain in target_chains:
        if not chain or not snapshots:
            continue
        target_skill = chain[-1]
        calculation = bard.calculate_bard_snapshot_recruitment_minimums(
            monster_data, game_data, snapshots, target_skill
        )
        minimums[target_skill] = {
            "success": calculation["success"],
            "minimum_stats": calculation["minimum_stats"],
            "reason": calculation["reason"],
        }
    return minimums



def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--baseline-ref", default="origin/main")
    parser.add_argument("--output", default="bard-impact-audit")
    args = parser.parse_args()
    output = Path(args.output)
    output.mkdir(parents=True, exist_ok=True)

    baseline_path = ROOT / ".bard_audit_baseline.py"
    source = subprocess.run(
        ["git", "show", args.baseline_ref + ":monster_block_generator.py"],
        cwd=ROOT, check=True, capture_output=True, text=True,
    ).stdout
    baseline_path.write_text(source, encoding="utf-8")

    try:
        baseline = load_module(baseline_path, "mbg_bard_baseline")
        baseline_bard = load_bard_for(
            baseline, ROOT / "bard_analysis.py", "bard_analysis_baseline"
        )
        current = load_module(
            ROOT / "monster_block_generator.py", "mbg_bard_current"
        )
        current_bard = load_bard_for(
            current, ROOT / "bard_analysis.py", "bard_analysis_current"
        )

        old_data = baseline.load_game_data()
        new_data = current.load_game_data()
        rows = []
        errors = []
        changed = 0
        total = 0

        for name in sorted(new_data.foreign_master_monsters):
            for record in new_data.foreign_master_monsters[name]:
                for variance in (80, 100):
                    total += 1
                    try:
                        old = run_entry(
                            baseline, baseline_bard, name, record, variance, old_data
                        )
                        new = run_entry(
                            current, current_bard, name, record, variance, new_data
                        )
                    except Exception as error:
                        errors.append({
                            "name": name,
                            "pool": record["pool"],
                            "recruitment_level": record["level"],
                            "variance": variance,
                            "error": "{}: {}".format(type(error).__name__, error),
                        })
                        continue

                    old_comparable = {
                        key: value for key, value in old.items()
                        if key not in ("minimum_snapshots_raw", "target_chain_values")
                    }
                    new_comparable = {
                        key: value for key, value in new.items()
                        if key not in ("minimum_snapshots_raw", "target_chain_values")
                    }
                    is_changed = (
                        json.dumps(old_comparable, sort_keys=True)
                        != json.dumps(new_comparable, sort_keys=True)
                        or old["target_chain_values"] != new["target_chain_values"]
                        or old["minimum_snapshots"] != new["minimum_snapshots"]
                    )
                    if (
                        old["target_chain_values"] != new["target_chain_values"]
                        or old["minimum_snapshots"] != new["minimum_snapshots"]
                    ):
                        old["recruitment_minimums"] = calculate_recruitment_minimums(
                            baseline, baseline_bard, old_data, name, record,
                            old["target_chain_values"], old["minimum_snapshots_raw"]
                        )
                        new["recruitment_minimums"] = calculate_recruitment_minimums(
                            current, current_bard, new_data, name, record,
                            new["target_chain_values"], new["minimum_snapshots_raw"]
                        )
                    else:
                        # Identical Bard inputs imply identical derived minimums;
                        # avoid repeating expensive refinement/validation work.
                        old["recruitment_minimums"] = {}
                        new["recruitment_minimums"] = {}
                    changed += int(is_changed)
                    rows.append({
                        "name": name,
                        "pool": record["pool"],
                        "recruitment_level": int(record["level"]),
                        "variance": variance,
                        "changed": is_changed,
                        "old_first_missed_level": old["first_missed_level"],
                        "new_first_missed_level": new["first_missed_level"],
                        "old_target_chains": old["target_chains"],
                        "new_target_chains": new["target_chains"],
                        "old_success": old["success"],
                        "new_success": new["success"],
                        "old_iterations": old["iterations"],
                        "new_iterations": new["iterations"],
                        "old_total_visits": old["total_visits"],
                        "new_total_visits": new["total_visits"],
                        "old_minimum_snapshots": json.dumps(old["minimum_snapshots"], sort_keys=True),
                        "new_minimum_snapshots": json.dumps(new["minimum_snapshots"], sort_keys=True),
                        "old_recruitment_minimums": json.dumps(old["recruitment_minimums"], sort_keys=True),
                        "new_recruitment_minimums": json.dumps(new["recruitment_minimums"], sort_keys=True),
                        "old_recruitment_minimum_failures": sum(
                            not item["success"] for item in old["recruitment_minimums"].values()
                        ),
                        "new_recruitment_minimum_failures": sum(
                            not item["success"] for item in new["recruitment_minimums"].values()
                        ),
                        "old_reason": old["reason"],
                        "new_reason": new["reason"],
                    })

        fields = list(rows[0]) if rows else [
            "name", "pool", "recruitment_level", "variance", "changed"
        ]
        with (output / "bard_entry_comparison.csv").open(
            "w", encoding="utf-8", newline=""
        ) as handle:
            writer = csv.DictWriter(handle, fieldnames=fields)
            writer.writeheader()
            writer.writerows(rows)

        error_fields = ["name", "pool", "recruitment_level", "variance", "error"]
        with (output / "bard_errors.csv").open(
            "w", encoding="utf-8", newline=""
        ) as handle:
            writer = csv.DictWriter(handle, fieldnames=error_fields)
            writer.writeheader()
            writer.writerows(errors)

        old_minimum_failures = sum(row["old_recruitment_minimum_failures"] for row in rows)
        new_minimum_failures = sum(row["new_recruitment_minimum_failures"] for row in rows)
        report = [
            "# DWM1 Bard Pre-growth Timing Validation",
            "",
            f"- Entry/variance cases attempted: **{total}**",
            f"- Cases completed: **{len(rows)}**",
            f"- Cases with changed Bard results: **{changed}**",
            f"- Cases with errors: **{len(errors)}**",
            f"- Failed algebraic recruitment-minimum calculations (baseline): **{old_minimum_failures}**",
            f"- Failed algebraic recruitment-minimum calculations (corrected): **{new_minimum_failures}**",
            "",
            "The same Bard analysis implementation and datasets were run against",
            "the baseline and corrected Monster models. Differences reflect the",
            "change to DWM1 level-up skill-check timing and natural skill state.",
            "",
            "See bard_entry_comparison.csv for per-entry results and",
            "bard_errors.csv for any cases that could not be completed.",
        ]
        (output / "README.md").write_text("\n".join(report) + "\n", encoding="utf-8")
        print("\n".join(report))
        if errors:
            raise SystemExit(1)
    finally:
        baseline_path.unlink(missing_ok=True)


if __name__ == "__main__":
    main()
