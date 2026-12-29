import json
from dataclasses import asdict, is_dataclass
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from bard_analysis import (
    get_bard_target_chains,
    run_bard_analysis,
)

from monster_block_generator import (
    create_monster,
    load_game_data,
)

def to_jsonable(value):
    if is_dataclass(value):
        return to_jsonable(asdict(value))
    if value.__class__.__name__ == "Monster":
        return {
            "level": value.level,
            "stats": value.stats,
            "known_skills": value.known_skills,
            "possible_skills": value.possible_skills,
            "pending_skills": value.pending_skills,
        }
    if isinstance(value, dict):
        return {key: to_jsonable(item) for key, item in value.items() if key != "monster"}
    if isinstance(value, (list, tuple)):
        return [to_jsonable(item) for item in value]
    return value

def export_one(game_data, variance):
    monster = create_monster("LizardFly", "1-18", game_data, variance=variance)
    while monster.level < monster.data.max_level:
        monster.level_up()

    first_missed_level = next(
        (
            event["level"]
            for event in monster.level_history
            if event["unavailable_skills"]
        ),
        None,
    )
    target_chains = get_bard_target_chains(monster)
    bard = (
        run_bard_analysis(monster, target_chains, first_missed_level)
        if first_missed_level is not None
        else {"success": True, "results": [], "reason": None}
    )

    return {
        "monster": "LizardFly",
        "pool": "1-18",
        "variance": variance,
        "recruitment_level": monster.data.recruitment_level,
        "maximum_level": monster.data.max_level,
        "first_missed_level": first_missed_level,
        "natural_state_at_ml": {
            "level": monster.level,
            "stats": monster.stats,
            "known_skills": monster.known_skills,
            "pending_skills": monster.pending_skills,
        },
        "natural_level_history": monster.level_history,
        "target_chains": target_chains,
        "bard_analysis": bard,
    }

def main():
    game_data = load_game_data()
    diagnostics = {
        "schema_version": 1,
        "source": "fix/bard-effective-stat-checks",
        "results": {
            str(variance): export_one(game_data, variance)
            for variance in (80, 100)
        },
    }
    output = Path("lizardfly_diagnostics.json")
    output.write_text(json.dumps(to_jsonable(diagnostics), indent=2), encoding="utf-8")

    for variance, result in diagnostics["results"].items():
        bard = result["bard_analysis"]
        natural = result["natural_state_at_ml"]
        print(
            "{}%: first missed level={}, Bard iterations={}, Bard success={}, reason={}".format(
                variance,
                result["first_missed_level"],
                len(bard.get("results", [])),
                bard.get("success"),
                bard.get("reason"),
            )
        )
        print("  Natural ML state: level={}, stats={}, known={}, pending={}".format(
            natural["level"], natural["stats"], natural["known_skills"], natural["pending_skills"]
        ))
        for index, iteration in enumerate(bard.get("results", []), start=1):
            trace = iteration["diagnostic"]
            learned = [
                "{}@{}".format(skill, event["attempted_level"])
                for event in trace["level_events"]
                for skill in event["learned_skills"]
            ]
            print(
                "  Iteration {}: target={}, final={}, visits={}, interventions={}, learned={}, pending={}, boosts={}".format(
                    index,
                    iteration["target_level"],
                    iteration["final_level"],
                    iteration["visits"],
                    len(trace["interventions"]),
                    learned,
                    trace["final_pending_skills"],
                    iteration["boost_totals"],
                )
            )
    print("Created {}".format(output))

if __name__ == "__main__":
    main()
