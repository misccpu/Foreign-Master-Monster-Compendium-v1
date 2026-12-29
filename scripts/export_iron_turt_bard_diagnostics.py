"""Export focused IronTurt Bard diagnostics for the v1.2 comparison pilot."""
import json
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

def export_one(game_data, variance):
    monster = create_monster("IronTurt", "59-78", game_data, variance=variance)
    while monster.level < monster.data.max_level:
        if not monster.level_up():
            raise RuntimeError("IronTurt could not reach natural ML.")

    first_missed_level = next(
        (event["level"] for event in monster.level_history
         if event["unavailable_skills"]),
        None,
    )
    target_chains = get_bard_target_chains(monster)
    bard = (
        run_bard_analysis(monster, target_chains, first_missed_level)
        if first_missed_level is not None
        else {"success": True, "results": [], "reason": None}
    )
    return {
        "monster": "IronTurt",
        "pool": "59-78",
        "variance": variance,
        "recruitment_level": monster.data.recruitment_level,
        "maximum_level": monster.data.max_level,
        "natural_first_missed_level": first_missed_level,
        "natural_state_at_ml": {
            "level": monster.level,
            "stats": monster.stats.copy(),
            "known_skills": monster.known_skills.copy(),
            "pending_skills": monster.pending_skills.copy(),
        },
        "natural_level_history": monster.level_history,
        "target_chains": target_chains,
        "bard_analysis": bard,
    }

def main():
    game_data = load_game_data()
    data = {
        "schema_version": 1,
        "purpose": "IronTurt v1.2 historical Bard benchmark pilot",
        "source_branch": "fix/bard-effective-stat-checks",
        "results": {
            str(variance): export_one(game_data, variance)
            for variance in (80, 100)
        },
    }
    output = Path("iron_turt_bard_diagnostics.json")
    output.write_text(json.dumps(data, indent=2, default=lambda value: f"<{type(value).__name__}>"), encoding="utf-8")
    for variance, result in data["results"].items():
        bard = result["bard_analysis"]
        natural = result["natural_state_at_ml"]
        print(
            f'{variance}%: first natural miss={result["natural_first_missed_level"]}; '
            f'natural known={natural["known_skills"]}; '
            f'natural pending={natural["pending_skills"]}; '
            f'target chains={result["target_chains"]}; '
            f'Bard success={bard["success"]}; iterations={len(bard["results"])}; '
            f'reason={bard["reason"]}'
        )
        for index, iteration in enumerate(bard["results"], 1):
            trace = iteration["diagnostic"]
            learned = [
                f'{skill}@{event["attempted_level"]}'
                for event in trace["level_events"]
                for skill in event["learned_skills"]
            ]
            print(
                f'  Iteration {index}: target={iteration["target_level"]}, '
                f'final={iteration["final_level"]}, visits={iteration["visits"]}, '
                f'interventions={len(trace["interventions"])}, '
                f'learned={learned}, pending={trace["final_pending_skills"]}, '
                f'boosts={iteration["boost_totals"]}'
            )
    print(f"Created {output}")

if __name__ == "__main__":
    main()
