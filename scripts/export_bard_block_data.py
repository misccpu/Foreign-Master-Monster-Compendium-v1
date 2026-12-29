"""Create compact player-facing Bard block data from the full analysis artifact."""
import argparse
import csv
import json
from collections import defaultdict
from pathlib import Path

STATS = ("hp", "mp", "atk", "def", "agl", "int")


def load_boundary_groups(path):
    grouped = defaultdict(list)
    with path.open("r", encoding="utf-8-sig", newline="") as handle:
        for row in csv.DictReader(handle):
            key = (
                row["monster"], row["pool"], int(row["recruitment_level"]),
                int(row["actual_maximum_level"]), row["winning_endpoint"],
                int(row["preparation_level"]), int(row["first_level_up"]),
                int(row["minimum_bard_visits"]), row["boundary_direction"],
            )
            grouped[key].append(row)

    for key, rows in grouped.items():
        if len(rows) != len(STATS) or {row["stat"] for row in rows} != set(STATS):
            raise ValueError("Expected six unique stat rows for {}.".format(key))
        if not all(row["combined_success"].lower() == "true" for row in rows):
            raise ValueError("Unvalidated recruitment profile for {}.".format(key))
    return grouped


def get_boost_order(iteration):
    diagnostic = iteration.get("diagnostic")
    if not diagnostic:
        raise ValueError("Winning iteration is missing retained diagnostics.")
    order = [
        visit["boosted_stat"]
        for intervention in diagnostic["interventions"]
        for visit in intervention["visits"]
    ]
    if len(order) != iteration["visits"]:
        raise ValueError("Reconstructed boost order does not match visit count.")
    return order


def export_bard_block_data(analysis_path, boundary_path):
    report = json.loads(analysis_path.read_text(encoding="utf-8"))
    groups = load_boundary_groups(boundary_path)
    scenario_index = {
        (item["name"], item["pool"], item["recruitment_level"], item["actual_maximum_level"]): item
        for item in report["results"]
    }

    by_scenario_endpoint = defaultdict(list)
    for key, rows in groups.items():
        name, pool, recruitment_level, actual_ml, endpoint, prepare, first_level, visits, direction = key
        stats = {row["stat"]: int(row["boundary_value"]) for row in rows}
        by_scenario_endpoint[(name, pool, recruitment_level, actual_ml, endpoint)].append({
            "prepare_level": prepare,
            "first_level_up": first_level,
            "visits": visits,
            "boundary_direction": direction,
            "recruitment_stats": stats,
        })

    entries = []
    for identity, session_groups in sorted(by_scenario_endpoint.items()):
        name, pool, recruitment_level, actual_ml, endpoint_name = identity
        scenario = scenario_index.get((name, pool, recruitment_level, actual_ml))
        if scenario is None:
            raise ValueError("Missing scenario data for {}.".format(identity))
        endpoint = scenario["endpoints"][endpoint_name]
        endpoint_iterations = endpoint["iterations"]
        successful_iterations = [
            item for item in endpoint_iterations
            if not item["final_pending_skills"]
        ]
        if not successful_iterations:
            raise ValueError(
                "No successful Bard iteration for {}.".format(identity)
            )
        min_visits = min(item["visits"] for item in successful_iterations)
        if min_visits <= 0:
            raise ValueError(
                "Bard session has a non-positive visit count for {} "
                "(minimum visits: {}).".format(identity, min_visits)
            )
        winners = [
            item for item in endpoint_iterations
            if not item["final_pending_skills"] and item["visits"] == min_visits
        ]
        winner_by_level = {item["target_level"] - 1: item for item in winners}
        session_groups.sort(key=lambda item: item["prepare_level"])

        expected_prepare_levels = set(winner_by_level)
        exported_prepare_levels = {
            item["prepare_level"] for item in session_groups
        }
        if exported_prepare_levels != expected_prepare_levels:
            missing = sorted(expected_prepare_levels - exported_prepare_levels)
            unexpected = sorted(exported_prepare_levels - expected_prepare_levels)
            raise ValueError(
                "{} | pool {} | recruitment level {} | ML {:+d} | endpoint {}: "
                "recruitment-boundary coverage mismatch; missing preparation "
                "levels {}, unexpected preparation levels {}.".format(
                    name, pool, recruitment_level,
                    scenario["actual_ml_offset"], endpoint_name,
                    missing, unexpected,
                )
            )

        if any(item["visits"] != min_visits for item in session_groups):
            raise ValueError("Boundary data does not use the minimum visit count for {}.".format(identity))

        skill_sequences = []
        for item in session_groups:
            iteration = winner_by_level.get(item["prepare_level"])
            if iteration is None or iteration["target_level"] != item["first_level_up"]:
                raise ValueError("No winning iteration matches preparation level for {}.".format(identity))
            natural = set(endpoint["natural_ml_known_skills"])
            acquired = [
                skill for skill in iteration["final_known_skills"]
                if skill not in natural
            ]
            if not acquired:
                raise ValueError(
                    "{} | pool {} | recruitment level {} | ML {:+d} | "
                    "endpoint {} | prepare {}: positive Bard visits but "
                    "no Bard-attributable skills.".format(
                        name, pool, recruitment_level,
                        scenario["actual_ml_offset"], endpoint_name,
                        item["prepare_level"],
                    )
                )
            skill_sequences.append(acquired)
            item["boost_order"] = get_boost_order(iteration)
        if any(set(skills) != set(skill_sequences[0]) for skills in skill_sequences[1:]):
            raise ValueError("Tied winning sessions grant different skills for {}.".format(identity))

        entries.append({
            "name": name,
            "pool": pool,
            "recruitment_level": recruitment_level,
            "actual_maximum_level": actual_ml,
            "actual_ml_offset": scenario["actual_ml_offset"],
            "endpoint": endpoint_name,
            "visits": min_visits,
            "boundary_direction": session_groups[0]["boundary_direction"],
            "prepare_levels": [item["prepare_level"] for item in session_groups],
            "skills": skill_sequences[0],
            "sessions": session_groups,
        })

    entries.sort(key=lambda item: (
        item["pool"], item["name"], item["recruitment_level"],
        item["actual_ml_offset"], item["endpoint"],
    ))
    return {
        "schema_version": 1,
        "source_schema_version": report["schema_version"],
        "description": "Validated minimum-visit Bard sessions and recruitment boundaries for actual-ML scenarios.",
        "entry_count": len(entries),
        "entries": entries,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("analysis_json", type=Path)
    parser.add_argument("boundary_csv", type=Path)
    parser.add_argument("output_json", type=Path)
    args = parser.parse_args()
    data = export_bard_block_data(args.analysis_json, args.boundary_csv)
    args.output_json.parent.mkdir(parents=True, exist_ok=True)
    args.output_json.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
    print("Exported {} validated Bard block entries to {}".format(data["entry_count"], args.output_json))


if __name__ == "__main__":
    main()
