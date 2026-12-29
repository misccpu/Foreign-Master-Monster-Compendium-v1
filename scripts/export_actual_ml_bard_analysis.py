"""Export all five actual-ML Bard scenarios for every DWM1 Foreign Master."""
import argparse
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from scripts.export_full_bard_analysis import analyze_entry
from monster_block_generator import load_game_data


VARIANCES = (80, 100)
ACTUAL_ML_OFFSETS = (-2, -1, 0, 1, 2)


def get_entries(game_data, monster_names=None):
    entries = sorted(
        (
            (name, record["pool"], int(record["level"]))
            for name, records in game_data.foreign_master_monsters.items()
            for record in records
            if monster_names is None or name in monster_names
        ),
        key=lambda item: (item[1], item[0], item[2]),
    )
    return entries


def compact_endpoint_for_recruitment(endpoint):
    """Keep full diagnostics only for the minimum-visit successful sessions.

    Recruitment-boundary analysis needs the visit count for every session, but
    only the winning session diagnostics are needed to reconstruct the six-stat
    snapshots. Retaining all visit-by-visit traces makes the full-roster JSON
    unnecessarily large.
    """
    successful = [
        item for item in endpoint["iterations"]
        if not item["final_pending_skills"]
    ]
    minimum_visits = (
        min(item["visits"] for item in successful)
        if successful else None
    )
    minimum_levels = [
        item["target_level"]
        for item in successful
        if item["visits"] == minimum_visits
    ] if minimum_visits is not None else []

    compact_iterations = []
    for item in endpoint["iterations"]:
        compact = {
            key: value
            for key, value in item.items()
            if key != "diagnostic"
        }
        keep_diagnostic = (
            not item["final_pending_skills"]
            and item["visits"] == minimum_visits
        )
        if keep_diagnostic:
            compact["diagnostic"] = item["diagnostic"]
        compact["diagnostic_retained"] = keep_diagnostic
        compact_iterations.append(compact)

    endpoint = endpoint.copy()
    endpoint["iterations"] = compact_iterations
    endpoint["minimum_visit_target_levels"] = minimum_levels
    return endpoint


def analyze_actual_ml_scenarios(game_data, entries):
    results = []
    calculation_errors = []
    bard_failures = []

    for index, (name, pool, recruitment_level) in enumerate(entries, 1):
        nominal_ml = int(game_data.monsters[name]["maxlevel"])
        print(
            "[{}/{}] {} pool {} recruitment level {}".format(
                index, len(entries), name, pool, recruitment_level
            ),
            flush=True,
        )

        for offset in ACTUAL_ML_OFFSETS:
            actual_ml = nominal_ml + offset
            scenario = {
                "name": name,
                "pool": pool,
                "recruitment_level": recruitment_level,
                "nominal_maximum_level": nominal_ml,
                "actual_maximum_level": actual_ml,
                "actual_ml_offset": offset,
                "endpoints": {},
            }

            for variance in VARIANCES:
                try:
                    endpoint = analyze_entry(
                        game_data,
                        name,
                        pool,
                        recruitment_level,
                        variance,
                        actual_max_level=actual_ml,
                    )
                    endpoint = compact_endpoint_for_recruitment(endpoint)
                    scenario["endpoints"][str(variance)] = endpoint
                    if not endpoint["bard_success"]:
                        bard_failures.append({
                            "name": name,
                            "pool": pool,
                            "recruitment_level": recruitment_level,
                            "actual_maximum_level": actual_ml,
                            "variance": variance,
                            "reason": endpoint["bard_reason"],
                        })

                    if any(
                            iteration["final_level"] > actual_ml
                            for iteration in endpoint["iterations"]
                    ):
                        bard_failures.append({
                            "name": name,
                            "pool": pool,
                            "recruitment_level": recruitment_level,
                            "actual_maximum_level": actual_ml,
                            "variance": variance,
                            "reason": "Bard iteration exceeded the actual-ML hard cap.",
                        })

                    if name == "Gismo" and actual_ml >= 30:
                        natural_known = set(endpoint["natural_ml_known_skills"])
                        bard_known = {
                            skill
                            for iteration in endpoint["iterations"]
                            for skill in iteration["final_known_skills"]
                        }
                        targeted = {
                            skill
                            for chain in endpoint["target_chains"]
                            for skill in chain
                        }
                        expected = {"WhiteFire", "WhiteAir"}
                        missing_targets = expected - natural_known - targeted
                        missing_acquisitions = expected - natural_known - bard_known
                        if missing_targets or missing_acquisitions:
                            bard_failures.append({
                                "name": name,
                                "pool": pool,
                                "recruitment_level": recruitment_level,
                                "actual_maximum_level": actual_ml,
                                "variance": variance,
                                "reason": (
                                    "Gismo final upgrade coverage failed; missing "
                                    "target chains: "
                                    + ", ".join(sorted(missing_targets))
                                    + "; missing natural/Bard acquisitions: "
                                    + ", ".join(sorted(missing_acquisitions))
                                ),
                            })
                except Exception as error:
                    scenario["endpoints"][str(variance)] = {
                        "error": type(error).__name__,
                        "reason": str(error),
                    }
                    calculation_errors.append({
                        "name": name,
                        "pool": pool,
                        "recruitment_level": recruitment_level,
                        "actual_maximum_level": actual_ml,
                        "variance": variance,
                        "error_type": type(error).__name__,
                        "error": str(error),
                    })

            results.append(scenario)

    successful_endpoints = [
        endpoint
        for scenario in results
        for endpoint in scenario["endpoints"].values()
        if "error" not in endpoint
    ]
    return {
        "schema_version": 2,
        "purpose": (
            "Independent DWM1 Foreign Master Bard analysis for actual ML "
            "M-2 through M+2 at 80% and 100% growth endpoints."
        ),
        "entry_count": len({
            (name, pool, recruitment_level)
            for name, pool, recruitment_level in entries
        }),
        "scenario_count": len(results),
        "endpoint_count": len(successful_endpoints),
        "calculation_errors": calculation_errors,
        "bard_analysis_failures": bard_failures,
        "total_iterations": sum(
            endpoint["iteration_count"] for endpoint in successful_endpoints
        ),
        "total_bard_visits": sum(
            endpoint["total_visits"] for endpoint in successful_endpoints
        ),
        "results": results,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--monsters",
        nargs="+",
        help="Optional monster-name filter for pilot or focused runs.",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=Path("out/full_actual_ml_bard_analysis.json"),
    )
    args = parser.parse_args()

    game_data = load_game_data()
    entries = get_entries(
        game_data,
        set(args.monsters) if args.monsters else None,
    )
    if not entries:
        raise SystemExit("No Foreign Master entries matched the supplied names.")

    report = analyze_actual_ml_scenarios(game_data, entries)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(
        json.dumps(report, indent=2),
        encoding="utf-8",
    )
    print("ACTUAL-ML BARD ANALYSIS SUMMARY")
    print("Entries: {}".format(report["entry_count"]))
    print("Independent actual-ML scenarios: {}".format(report["scenario_count"]))
    print("Successful endpoints: {}".format(report["endpoint_count"]))
    print("Calculation errors: {}".format(len(report["calculation_errors"])))
    print("Bard analysis failures: {}".format(len(report["bard_analysis_failures"])))
    print("Bard iterations: {}".format(report["total_iterations"]))
    print("Bard visits: {}".format(report["total_bard_visits"]))
    print("Created {}".format(args.output))
    if report["calculation_errors"] or report["bard_analysis_failures"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
