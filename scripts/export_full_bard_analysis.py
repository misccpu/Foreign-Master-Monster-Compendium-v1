"""Export a full DWM1 Foreign Master Bard analysis at both variance endpoints."""
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from bard_analysis import (
    get_bard_target_chains,
    run_bard_analysis,
)

from monster_block_generator import (
    STATS,
    create_monster,
    load_game_data,
)


def scan_natural_progression_to_ml_plus_two(monster):
    """Check every natural level-up through ML + 2 and retain the ML snapshot."""
    while monster.level < monster.data.max_level:
        if not monster.level_up():
            raise RuntimeError("Could not reach natural ML.")

    natural_ml_monster = monster.copy()
    natural_ml_state = {
        "stats": monster.stats.copy(),
        "known_skills": monster.known_skills.copy(),
        "pending_skills": monster.pending_skills.copy(),
    }
    natural_ml_first_missed_level = next(
        (
            event["level"] for event in monster.level_history
            if event["unavailable_skills"]
        ),
        None,
    )

    while monster.level < monster.data.max_level + 2:
        if not monster.level_up():
            raise RuntimeError("Could not complete natural progression through ML + 2.")

    first_missed_level = next(
        (
            event["level"] for event in monster.level_history
            if event["unavailable_skills"]
        ),
        None,
    )
    natural_progression = [
        {
            "level": event["level"],
            "stats_before": event.get("stats_before", {}),
            "stats_after": event.get("stats_after", {}),
            "stat_gains": event.get("gains", {}),
            "known_skills_before": event.get("known_skills_before", []),
            "known_skills_after": event.get("known_skills_after", []),
            "pending_skills_before": event.get("pending_skills_before", []),
            "pending_skills_after": event.get("pending_skills_after", []),
            "learned_skills": event.get("learned_skills", []),
            "unavailable_skills": event.get("unavailable_skills", []),
            "combo_warnings": event.get("combo_warnings", []),
        }
        for event in monster.level_history
    ]
    return (
        natural_ml_monster,
        natural_ml_state,
        natural_ml_first_missed_level,
        first_missed_level,
        natural_progression,
    )


def scan_natural_progression_to_level(monster, hard_cap):
    """Check natural progression through one absolute actual-ML hard cap."""
    # Some Foreign Masters are recruited above their actual ML. In that
    # case they have no remaining level-ups; preserve their recruited state.
    while monster.level < hard_cap:
        if not monster.level_up():
            raise RuntimeError(
                "Could not complete natural progression to actual maximum level."
            )

    capped_monster = monster.copy()
    capped_state = {
        "stats": monster.stats.copy(),
        "known_skills": monster.known_skills.copy(),
        "pending_skills": monster.pending_skills.copy(),
    }
    first_missed_level = next(
        (
            event["level"] for event in monster.level_history
            if event["unavailable_skills"]
        ),
        None,
    )
    natural_progression = [
        {
            "level": event["level"],
            "stats_before": event.get("stats_before", {}),
            "stats_after": event.get("stats_after", {}),
            "stat_gains": event.get("gains", {}),
            "known_skills_before": event.get("known_skills_before", []),
            "known_skills_after": event.get("known_skills_after", []),
            "pending_skills_before": event.get("pending_skills_before", []),
            "pending_skills_after": event.get("pending_skills_after", []),
            "learned_skills": event.get("learned_skills", []),
            "unavailable_skills": event.get("unavailable_skills", []),
            "combo_warnings": event.get("combo_warnings", []),
        }
        for event in monster.level_history
    ]
    return capped_monster, capped_state, first_missed_level, natural_progression


def analyze_entry(
        game_data, name, pool, recruitment_level, variance,
        actual_max_level=None):
    monster = create_monster(
        name, pool, game_data, variance=variance,
        recruitment_level=recruitment_level
    )
    if actual_max_level is None:
        (
            natural_ml_monster,
            natural_ml_state,
            natural_ml_first_missed_level,
            first_missed_level,
            natural_progression,
        ) = scan_natural_progression_to_ml_plus_two(monster)
        hard_cap = monster.data.max_level + 2
    else:
        (
            natural_ml_monster,
            natural_ml_state,
            first_missed_level,
            natural_progression,
        ) = scan_natural_progression_to_level(monster, actual_max_level)
        natural_ml_first_missed_level = first_missed_level
        hard_cap = actual_max_level

    target_chains = get_bard_target_chains(
        natural_ml_monster,
        actual_max_level=hard_cap,
    )
    # The supplied hard cap is absolute; no Bard retry or level-up may
    # continue beyond the actual maximum level for this scenario.
    bard = (
        run_bard_analysis(
            natural_ml_monster,
            target_chains,
            first_missed_level,
            actual_max_level=hard_cap,
        )
        if target_chains
        else {"success": True, "results": [], "reason": None}
    )

    iterations = bard.get("results", [])
    return {
        "name": name,
        "pool": pool,
        "recruitment_level": monster.data.recruitment_level,
        "variance": variance,
        "recruitment_level": monster.data.recruitment_level,
        "maximum_level": hard_cap,
        "natural_first_missed_level": first_missed_level,
        "natural_ml_first_missed_level": natural_ml_first_missed_level,
        "natural_ml_stats": natural_ml_state["stats"],
        "natural_ml_known_skills": natural_ml_state["known_skills"],
        "natural_ml_pending_skills": natural_ml_state["pending_skills"],
        "natural_progression": natural_progression,
        "natural_progression_level_checks": len(natural_progression),
        "target_chains": target_chains,
        "bard_success": bard.get("success", False),
        "bard_reason": bard.get("reason"),
        "iteration_count": len(iterations),
        "total_visits": sum(item.get("visits", 0) for item in iterations),
        "iterations": [
            {
                "target_level": item.get("target_level"),
                "final_level": item.get("final_level"),
                "visits": item.get("visits"),
                "interventions": len(item.get("diagnostic", {}).get("interventions", [])),
                "final_pending_skills": item.get("diagnostic", {}).get("final_pending_skills", []),
                "final_known_skills": item.get("diagnostic", {}).get("final_known_skills", []),
                "boost_totals": item.get("boost_totals", {}),
                "x_history": item.get("x_history", []),
                "diagnostic": item.get("diagnostic", {}),
            }
            for item in iterations
        ],
    }


def main():
    game_data = load_game_data()
    entries = sorted(
        (
            (name, record["pool"], int(record["level"]))
            for name, records in game_data.foreign_master_monsters.items()
            for record in records
        ),
        key=lambda item: (item[1], item[0], item[2]),
    )

    results = []
    failures = []
    for index, (name, pool, recruitment_level) in enumerate(entries, 1):
        entry_result = {
            "name": name, "pool": pool,
            "recruitment_level": recruitment_level, "endpoints": {}
        }
        for variance in (80, 100):
            try:
                entry_result["endpoints"][str(variance)] = analyze_entry(
                    game_data, name, pool, recruitment_level, variance
                )
            except Exception as error:
                failures.append({
                    "name": name,
                    "pool": pool,
                    "recruitment_level": recruitment_level,
                    "variance": variance,
                    "error_type": type(error).__name__,
                    "error": str(error),
                })
                entry_result["endpoints"][str(variance)] = {
                    "error": type(error).__name__,
                    "reason": str(error),
                }
        results.append(entry_result)
        print(
            f"[{index}/{len(entries)}] {name} pool {pool} "
            f"recruitment level {recruitment_level}"
        )

    successful = [
        endpoint
        for entry in results
        for endpoint in entry["endpoints"].values()
        if "error" not in endpoint
    ]
    bard_failures = [
        endpoint
        for endpoint in successful
        if not endpoint["bard_success"]
    ]
    no_bard_required = [
        endpoint
        for endpoint in successful
        if endpoint["iteration_count"] == 0
    ]

    output = {
        "schema_version": 1,
        "purpose": "Full DWM1 Foreign Master Bard analysis at 80% and 100% recruitment-stat endpoints",
        "entry_count": len(entries),
        "endpoint_count": len(entries) * 2,
        "successful_endpoint_calculations": len(successful),
        "calculation_errors": failures,
        "bard_analysis_failures": [
            {
                "name": endpoint["name"],
                "pool": endpoint["pool"],
                "recruitment_level": endpoint["recruitment_level"],
                "variance": endpoint["variance"],
                "reason": endpoint["bard_reason"],
            }
            for endpoint in bard_failures
        ],
        "no_bard_required_count": len(no_bard_required),
        "total_iterations": sum(x["iteration_count"] for x in successful),
        "total_bard_visits": sum(x["total_visits"] for x in successful),
        "results": results,
    }
    Path("full_bard_analysis.json").write_text(
        json.dumps(output, indent=2, default=lambda value: f"<{type(value).__name__}>"),
        encoding="utf-8",
    )
    print("FULL ANALYSIS SUMMARY")
    print(f"Entries: {len(entries)}; endpoints: {len(entries) * 2}")
    print(f"Successful endpoint calculations: {len(successful)}")
    print(f"Calculation errors: {len(failures)}")
    print(f"Bard analysis failures: {len(bard_failures)}")
    print(f"No Bard required: {len(no_bard_required)}")
    print(f"Total Bard iterations: {output['total_iterations']}")
    print(f"Total Bard visits: {output['total_bard_visits']}")
    if failures:
        print("CALCULATION ERROR DETAILS")
        for failure in failures:
            print(json.dumps(failure, sort_keys=True))
    if bard_failures:
        print("BARD ANALYSIS FAILURE DETAILS")
        for entry in results:
            for endpoint in entry["endpoints"].values():
                if endpoint.get("bard_success") is False:
                    print(json.dumps({
                        "name": endpoint["name"],
                        "pool": endpoint["pool"],
                        "recruitment_level": endpoint["recruitment_level"],
                        "variance": endpoint["variance"],
                        "reason": endpoint["bard_reason"],
                        "natural_ml_known_skills": endpoint["natural_ml_known_skills"],
                        "natural_ml_pending_skills": endpoint["natural_ml_pending_skills"],
                        "target_chains": endpoint["target_chains"],
                        "iterations": endpoint["iterations"],
                    }, sort_keys=True))
    print("Created full_bard_analysis.json")
    if failures or bard_failures:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
