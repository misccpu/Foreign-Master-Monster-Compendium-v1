#!/usr/bin/env python3
"""Compare Bard growth endpoints and derive shared-level stat boundaries."""
import argparse
import csv
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import monster_block_generator as mbg
import bard_analysis as bard

STATS = mbg.STATS


def recruitment_endpoints(monster_data):
    high = monster_data.starting_stats.copy()
    low = {
        stat: (
            high[stat]
            if stat == "agl"
            else mbg.apply_stat_variance(high[stat], 80)
        )
        for stat in STATS
    }
    return low, high


def reconstruct_boost_order(iteration):
    """Rebuild the ordered Bard visits retained in the diagnostic trace."""
    return [
        visit["boosted_stat"]
        for intervention in iteration["diagnostic"]["interventions"]
        for visit in intervention["visits"]
    ]


def choose_best_session_levels(endpoint):
    """Return every target level tied for the fewest successful Bard visits."""
    successful = [
        iteration
        for iteration in endpoint["iterations"]
        if not iteration["final_pending_skills"]
    ]
    if not successful:
        return []

    minimum_visits = min(iteration["visits"] for iteration in successful)
    return sorted(
        iteration["target_level"]
        for iteration in successful
        if iteration["visits"] == minimum_visits
    )


def choose_minimum_snapshots(endpoint, target_level):
    """Build all six stat snapshots from one shared Bard preparation level."""
    iterations = [
        iteration
        for iteration in endpoint["iterations"]
        if iteration["target_level"] == target_level
        and not iteration["final_pending_skills"]
    ]
    if len(iterations) != 1:
        raise ValueError(
            "Expected exactly one successful Bard iteration at target level "
            "{}; found {}.".format(target_level, len(iterations))
        )

    iteration = iterations[0]
    boost_order = reconstruct_boost_order(iteration)
    if len(boost_order) != iteration["visits"]:
        raise ValueError(
            "Diagnostic Bard visit count does not match iteration total "
            "at target level {}.".format(target_level)
        )

    snapshot_data = {
        "target_level": target_level,
        "natural_state": iteration["diagnostic"]["initial_state"],
        "boost_order": boost_order,
        "boost_totals": iteration["boost_totals"],
        "diagnostic": iteration["diagnostic"]
    }
    return {
        stat: {
            **snapshot_data,
            "boost_count": iteration["boost_totals"][stat] // 20
        }
        for stat in STATS
    }


def format_level_ranges(levels):
    """Compress consecutive preparation levels into readable inclusive ranges."""
    ordered = sorted(set(levels))
    if not ordered:
        return "none"

    ranges = []
    start = previous = ordered[0]
    for level in ordered[1:]:
        if level == previous + 1:
            previous = level
            continue
        ranges.append(
            "L{}".format(start) if start == previous
            else "L{}-L{}".format(start, previous)
        )
        start = previous = level

    ranges.append(
        "L{}".format(start) if start == previous
        else "L{}-L{}".format(start, previous)
    )
    return ", ".join(ranges)


def choose_winning_endpoints(entry):
    """Choose the growth endpoint(s) with the fewest visits in their best session."""
    candidates = {}
    for endpoint_name in ("80", "100"):
        endpoint = entry["endpoints"].get(endpoint_name, {})
        if endpoint.get("error"):
            continue
        if endpoint.get("iteration_count") == 0:
            candidates[endpoint_name] = {
                "endpoint": endpoint_name,
                "levels": [],
                "visits": 0,
                "no_bard_required": True
            }
            continue

        levels = choose_best_session_levels(endpoint)
        if not levels:
            continue
        visit_count = min(
            iteration["visits"]
            for iteration in endpoint["iterations"]
            if iteration["target_level"] in levels
            and not iteration["final_pending_skills"]
        )
        candidates[endpoint_name] = {
            "endpoint": endpoint_name,
            "levels": levels,
            "visits": visit_count,
            "no_bard_required": False
        }

    if not candidates:
        return []

    lowest_visits = min(item["visits"] for item in candidates.values())
    return [
        item for item in candidates.values()
        if item["visits"] == lowest_visits
    ]


def evaluate_maximum_profile(
        monster_data, game_data, target_level, target_skill,
        candidate_stats, visit_limit, actual_max_level=None):
    """Replay a candidate under 80% growth against the winning visit budget."""
    return bard._run_bard_recruitment_profile(
        monster_data, game_data, target_level, target_skill,
        candidate_stats,
        visit_limit,
        variance=80,
        actual_max_level=actual_max_level,
    )


def calculate_maximum_recruitment_profile(
        monster_data, game_data, target_level, target_skill, visit_limit,
        actual_max_level=None):
    """Find a coordinate-wise highest profile that preserves the 80% visit budget.

    This is a bounded six-coordinate search, not an exhaustive search of all
    stat combinations. It starts at the 100% recruitment-stat ceiling, lowers
    the smallest necessary amount until the replay succeeds, then attempts to
    raise each coordinate independently as far as the same replay permits.

    Exported boundary statuses:
    - ceiling: the value is at that stat's permitted upper bound.
    - proven: increasing this stat by one, with the other five fixed, fails.
      This is a coordinate-wise adjacent boundary, not global optimality
      across coordinated changes to multiple stats.
    """
    lower = {
        stat: (
            monster_data.starting_stats[stat]
            if stat == "agl"
            else mbg.apply_stat_variance(monster_data.starting_stats[stat], 80)
        )
        for stat in STATS
    }
    upper = monster_data.starting_stats.copy()
    profile = upper.copy()

    def evaluate(candidate):
        if actual_max_level is None:
            return evaluate_maximum_profile(
                monster_data, game_data, target_level, target_skill,
                candidate, visit_limit
            )
        return evaluate_maximum_profile(
            monster_data, game_data, target_level, target_skill,
            candidate, visit_limit, actual_max_level
        )

    def score(result):
        if result.get("success"):
            return 0
        if not result.get("acquired", False):
            return 1000 + max(0, visit_limit - result.get("visits", 0))
        return 1000 + max(0, result.get("visits", 0) - visit_limit)

    evaluation = evaluate(profile)
    reductions = 0
    maximum_reductions = sum(
        upper[stat] - lower[stat] for stat in STATS
    )

    while not evaluation["success"] and reductions < maximum_reductions:
        choices = []
        for stat in STATS:
            if profile[stat] <= lower[stat]:
                continue
            candidate = profile.copy()
            candidate[stat] -= 1
            candidate_result = evaluate(candidate)
            choices.append((
                score(candidate_result),
                STATS.index(stat),
                candidate,
                candidate_result
            ))

        if not choices:
            break

        _, _, profile, evaluation = min(
            choices, key=lambda item: item[:2]
        )
        reductions += 1

    if not evaluation["success"]:
        return {
            "success": False,
            "maximum_stats": profile,
            "evaluation": evaluation,
            "reason": "No profile within the 80%-to-100% recruitment-stat range "
                      "meets the winning Bard-visit budget."
        }

    changed = True
    while changed:
        changed = False
        for stat in STATS:
            for value in range(upper[stat], profile[stat], -1):
                candidate = profile.copy()
                candidate[stat] = value
                candidate_result = evaluate(candidate)
                if candidate_result["success"]:
                    profile = candidate
                    evaluation = candidate_result
                    changed = True
                    break

    plus_one_checks = {}
    plus_one_status = {}
    for stat in STATS:
        if profile[stat] >= upper[stat]:
            plus_one_status[stat] = "ceiling"
            continue
        candidate = profile.copy()
        candidate[stat] += 1
        check = evaluate(candidate)
        plus_one_checks[stat] = check
        plus_one_status[stat] = (
            "proven" if not check["success"] else "not_maximal"
        )

    return {
        "success": evaluation["success"] and all(
            status in ("proven", "ceiling")
            for status in plus_one_status.values()
        ),
        "maximum_stats": profile,
        "evaluation": evaluation,
        "plus_one_checks": plus_one_checks,
        "plus_one_status": plus_one_status,
        "adjustment_steps": reductions,
        "reason": None
    }


def analyze_one(name, pool, game_data, endpoint_data, target_skill=None,
                recruitment_level=None, snapshots=None, endpoint_name="100",
                visit_limit=None, actual_max_level=None):
    monster_data = mbg.get_monster_data(name, pool, game_data, recruitment_level)
    low, high = recruitment_endpoints(monster_data)
    if snapshots is None:
        raise ValueError("A single-level Bard preparation snapshot is required.")
    # Full-session boundaries replay every skill pending at the Bard preparation level.
    # An ML-pending skill may not be the first pending skill when the winning
    # session begins at T - 1. Keep target_skill=None unless explicitly requested.

    if not snapshots:
        return None

    if endpoint_name == "80":
        maximum = calculate_maximum_recruitment_profile(
            monster_data, game_data, snapshots["hp"]["target_level"],
            target_skill, visit_limit, actual_max_level
        )
        return {
            "monster": name,
            "pool": pool,
            "recruitment_level": recruitment_level,
            "actual_maximum_level": actual_max_level,
            "success": maximum["success"],
            "target_skill": target_skill,
            "maximums": maximum["maximum_stats"],
            "low": low,
            "high": high,
            "snapshots": snapshots,
            "validation": {
                "success": maximum["success"],
                "combined_success": maximum["evaluation"]["success"],
                "combined_checks": {
                    snapshots["hp"]["target_level"]: maximum["evaluation"]
                },
                "plus_one_status": maximum.get("plus_one_status", {})
            },
            "refinement": {"adjustment_steps": maximum.get("adjustment_steps", 0)},
            "calculation": {"minimum_stats": {}, "stat_details": {}},
            "boundary_direction": "maximum",
            "endpoint": endpoint_name,
            "visit_limit": visit_limit,
            "maximum_result": maximum
        }

    calculation = bard.calculate_bard_snapshot_recruitment_minimums(
        monster_data, game_data, snapshots, target_skill
    )
    if not calculation["success"]:
        return {
            "monster": name,
            "pool": pool,
            "recruitment_level": recruitment_level,
            "actual_maximum_level": actual_max_level,
            "success": False,
            "reason": calculation["reason"],
            "calculation": calculation,
            "validation": None
        }

    if actual_max_level is None:
        refinement = bard.refine_bard_snapshot_recruitment_minimums(
            monster_data,
            game_data,
            target_skill,
            snapshots,
            calculation["minimum_stats"],
        )
    else:
        refinement = bard.refine_bard_snapshot_recruitment_minimums(
            monster_data,
            game_data,
            target_skill,
            snapshots,
            calculation["minimum_stats"],
            actual_max_level=actual_max_level,
        )
    if not refinement["success"]:
        return {
            "monster": name,
            "pool": pool,
            "recruitment_level": recruitment_level,
            "actual_maximum_level": actual_max_level,
            "success": False,
            "reason": refinement["reason"],
            "minimums": refinement["minimum_stats"],
            "calculation": calculation,
            "refinement": refinement,
            "validation": None
        }

    minimums = refinement["minimum_stats"]
    if actual_max_level is None:
        validation = bard.validate_bard_snapshot_recruitment_minimums(
            monster_data,
            game_data,
            target_skill,
            snapshots,
            minimums,
        )
    else:
        validation = bard.validate_bard_snapshot_recruitment_minimums(
            monster_data,
            game_data,
            target_skill,
            snapshots,
            minimums,
            actual_max_level=actual_max_level,
        )

    return {
        "monster": name,
        "pool": pool,
        "recruitment_level": recruitment_level,
        "actual_maximum_level": actual_max_level,
        "success": validation["success"],
        "target_skill": target_skill,
        "minimums": minimums,
        "low": low,
        "high": high,
        "calculation": calculation,
        "refinement": refinement,
        "snapshots": snapshots,
        "validation": validation,
        "boundary_direction": "minimum",
        "endpoint": endpoint_name,
        "visit_limit": visit_limit
    }



def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("analysis_json", type=Path)
    parser.add_argument(
        "--monsters",
        nargs="+",
        help="Optional Foreign Master monster names to validate (default: all entries)."
    )
    parser.add_argument(
        "--target-skill",
        help="Skill whose upgrade chain defines the recruitment minimums."
    )
    parser.add_argument("--pool", help="Restrict matching entries to this pool.")
    parser.add_argument("--level", type=int, help="Restrict matching entries to this recruitment level.")
    parser.add_argument("--csv", type=Path)
    args = parser.parse_args()

    report = json.loads(args.analysis_json.read_text(encoding="utf-8"))
    game_data = mbg.load_game_data()
    rows = []
    roster_entries = [
        item for item in report["results"]
        if (args.monsters is None or item["name"] in args.monsters)
        and (args.pool is None or item["pool"] == args.pool)
        and (args.level is None or item.get("recruitment_level") == args.level)
    ]
    if not roster_entries:
        raise SystemExit("No Foreign Master entries matched the supplied filters.")

    processed_entries = 0
    no_bard_entries = 0
    no_winning_session_entries = []
    validation_failures = []

    for entry in roster_entries:
            name = entry["name"]
            processed_entries += 1
            pool = entry["pool"]
            recruitment_level = entry.get("recruitment_level")
            if recruitment_level is None:
                raise SystemExit(
                    "Analysis JSON lacks recruitment_level for {} pool {}. "
                    "Regenerate the full Bard analysis.".format(name, pool)
                )
            actual_maximum_level = entry.get("actual_maximum_level")
            identity = "{} | pool {} | recruitment level {} | actual ML {}".format(
                name, pool, recruitment_level,
                actual_maximum_level if actual_maximum_level is not None else "legacy"
            )
            winning_endpoints = choose_winning_endpoints(entry)
            if not winning_endpoints:
                print("{}: neither growth endpoint has a successful Bard preparation session.".format(identity))
                no_winning_session_entries.append(identity)
                continue

            if any(item.get("no_bard_required") for item in winning_endpoints):
                if all(item.get("no_bard_required") for item in winning_endpoints):
                    no_bard_entries += 1

            for winning in winning_endpoints:
                endpoint_name = winning["endpoint"]
                if winning.get("no_bard_required"):
                    print("{} | {}% endpoint: no Bard visits required.".format(
                        identity, endpoint_name
                    ))
                    continue
                endpoint_data = entry["endpoints"][endpoint_name]
                bard_levels = [
                    level - 1 for level in winning["levels"]
                ]
                print("{} | {}% endpoint | best Bard preparation levels: {} | {} visits".format(
                    identity, endpoint_name,
                    format_level_ranges(bard_levels), winning["visits"]
                ))
                for preparation_level in winning["levels"]:
                    snapshots = choose_minimum_snapshots(
                        endpoint_data, preparation_level
                    )
                    result = analyze_one(
                        name, pool, game_data, endpoint_data, args.target_skill,
                        recruitment_level=recruitment_level,
                        snapshots=snapshots,
                        endpoint_name=endpoint_name,
                        visit_limit=winning["visits"],
                        actual_max_level=entry.get("actual_maximum_level"),
                    )
                    if result is None:
                        print("{} at L{}: no successful Bard snapshots.".format(
                            identity, preparation_level
                        ))
                        continue
                    if result.get("validation") is None:
                        reason = result.get("reason", "No validation result.")
                        print("{} at L{}: boundary calculation/refinement failed: {}".format(
                            identity, preparation_level, reason
                        ))
                        validation_failures.append("{} at L{}: {}".format(
                            identity, preparation_level, reason
                        ))
                        continue

                    bard_level = preparation_level - 1
                    print("\\n{} | Bard preparation L{} -> next level L{} | target {} | {}% endpoint | {} visits".format(
                        identity, bard_level, preparation_level,
                        result["target_skill"] or "all pending chains",
                        endpoint_name, winning["visits"]
                    ))
                    boundary_values = result.get("minimums", result.get("maximums", {}))
                    if not result["success"]:
                        reason = result.get("maximum_result", {}).get(
                            "reason", "Combined recruitment profile did not validate."
                        )
                        print("Overall validation: FAIL")
                        print("Reason: {}".format(reason))
                        validation_failures.append("{} at L{}: {}".format(
                            identity, preparation_level, reason
                        ))
                        continue

                    print("stat  {}  boundary check".format(
                        "minimum" if endpoint_name == "100" else "maximum"
                    ))
                    for stat in STATS:
                        value = boundary_values[stat]
                        if endpoint_name == "100":
                            status = result["validation"]["minus_one_status"][stat]
                        else:
                            status = result["validation"]["plus_one_status"][stat]
                        print("{:>3} {:>7} {:>13}".format(stat, value, status.upper()))
                        rows.append({
                            "monster": name,
                            "pool": result["pool"],
                            "recruitment_level": result["recruitment_level"],
                            "actual_maximum_level": result.get("actual_maximum_level"),
                            "winning_endpoint": endpoint_name,
                            "preparation_level": bard_level,
                            "first_level_up": preparation_level,
                            "minimum_bard_visits": winning["visits"],
                            "boundary_direction": result["boundary_direction"],
                            "stat": stat,
                            "boundary_value": value,
                            "combined_success": result["validation"]["combined_success"],
                            "adjacent_value_status": status,
                            "adjustment_steps": result["refinement"]["adjustment_steps"]
                        })

                    print("Combined profile checks:")
                    for target_level, combined in result["validation"]["combined_checks"].items():
                        print("  L{}: {} ({} visits; limit {})".format(
                            target_level, "PASS" if combined["success"] else "FAIL",
                            combined.get("visits"), combined.get("visit_limit", winning["visits"])
                        ))
                    print("Overall validation: {}".format(
                        "PASS" if result["success"] else "FAIL"
                    ))
    print("\\nFULL ROSTER BOUNDARY SUMMARY")
    print("Roster entries selected: {}".format(len(roster_entries)))
    print("Roster entries processed: {}".format(processed_entries))
    print("Entries with no Bard visits required: {}".format(no_bard_entries))
    print("Entries with no successful preparation session: {}".format(
        len(no_winning_session_entries)
    ))
    print("Boundary validation failures: {}".format(len(validation_failures)))
    print("Validated stat-boundary rows: {}".format(len(rows)))
    for failure in no_winning_session_entries:
        print("NO SESSION: {}".format(failure))
    for failure in validation_failures:
        print("VALIDATION FAILURE: {}".format(failure))

    if args.csv and rows:
        args.csv.parent.mkdir(parents=True, exist_ok=True)
        with args.csv.open("w", newline="", encoding="utf-8") as csv_file:
            writer = csv.DictWriter(csv_file, fieldnames=rows[0].keys())
            writer.writeheader()
            writer.writerows(rows)
        print("\nWrote {}".format(args.csv))

    if no_winning_session_entries or validation_failures:
        raise SystemExit(
            "Recruitment-boundary analysis incomplete: {} entries had no "
            "successful preparation session and {} boundary validations failed.".format(
                len(no_winning_session_entries), len(validation_failures)
            )
        )


if __name__ == "__main__":
    main()
