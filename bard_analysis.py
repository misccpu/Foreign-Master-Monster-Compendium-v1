"""Bard simulation and recruitment-boundary analysis for DWM1 Foreign Masters.

This module operates on the Monster model owned by monster_block_generator.
It deliberately does not change the monster model or its level-up mechanics.
"""
from copy import deepcopy

from monster_block_generator import STATS, Monster, apply_stat_variance, get_cumulative_growth


BARD_WEIGHTS = {
    "hp": 1,
    "mp": 1,
    "atk": 1,
    "def": 1,
    "agl": 2,
    "int": 4
}


def visit_bard(monster, bard_boosts):
    # Records one Bard visit without modifying the monster's natural stats.
    weighted_stats = {
        stat: (
            monster.stats[stat] + bard_boosts.get(stat, 0)
        ) * BARD_WEIGHTS[stat]
        for stat in STATS
    }

    boosted_stat = min(
        STATS,
        key=lambda stat: weighted_stats[stat]
    )

    bard_boosts[boosted_stat] = (
        bard_boosts.get(boosted_stat, 0) + 20
    )

    return boosted_stat


def update_bard_stat_thresholds(
        monster, unavailable_skills, thresholds=None, actual_max_level=None):
    """Raise six stat thresholds for missed skills and their remaining upgrades.

    Each missed skill contributes its own requirements and those of every
    later skill in its upgrade chain. Existing thresholds are never lowered.
    """
    updated = {
        stat: (thresholds or {}).get(stat, 0)
        for stat in STATS
    }

    for missed_skill in unavailable_skills:
        skill = missed_skill

        while skill is not None:
            requirements = monster.game_data.skills[skill]
            if (
                    actual_max_level is not None
                    and requirements["level"] > actual_max_level
            ):
                break

            for stat in STATS:
                updated[stat] = max(
                    updated[stat],
                    requirements[stat]
                )

            skill = monster.game_data.upgrades.get(skill)

    return updated


def initialize_bard_stat_thresholds(monster, actual_max_level=None):
    """Build thresholds from pending skills reachable by the actual ML cap."""
    return update_bard_stat_thresholds(
        monster,
        monster.pending_skills,
        actual_max_level=actual_max_level,
    )


def get_bard_target_chains(monster, actual_max_level=None):
    """Find pending chains and upgrades unlocked by the final capped level-up.

    An upgrade can become eligible only after its prerequisite is learned on
    the final level-up. The game does not enqueue that upgrade until the next
    level-up, which may be beyond the actual ML. Include that frontier when
    its skill-level requirement is within the supplied hard cap.
    """
    monster_data = getattr(monster, "data", None)
    hard_cap = (
        monster_data.max_level + 2
        if actual_max_level is None and monster_data is not None
        else actual_max_level
    )
    target_roots = set()

    for skill in monster.pending_skills:
        target_roots.add(monster.get_upgrade_chain_id(skill))

    # Lightweight test doubles may not carry the full monster/game model.
    # The frontier extension is only meaningful when authoritative skill
    # levels and the actual level cap are available.
    game_data = getattr(monster, "game_data", None)
    if hard_cap is not None and game_data is not None and hasattr(game_data, "skills"):
        known_skills = set(monster.known_skills)
        consumed_skills = set(getattr(monster, "consumed_skills", []))
        for skill in monster.possible_skills:
            if skill in known_skills or skill in consumed_skills:
                continue
            if (
                    skill in game_data.skills
                    and game_data.skills[skill]["level"] > hard_cap
            ):
                continue

            prerequisite = monster.get_upgrade_prerequisite(skill)
            combo_prerequisites = game_data.combos.get(skill)
            upgrade_unlocked_at_cap = (
                prerequisite is not None and prerequisite in known_skills
            )
            combo_unlocked_at_cap = (
                combo_prerequisites is not None
                and all(item in known_skills for item in combo_prerequisites)
            )
            if upgrade_unlocked_at_cap or combo_unlocked_at_cap:
                target_roots.add(monster.get_upgrade_chain_id(skill))

    target_chains = []

    for root in monster.possible_skills:
        if root not in target_roots:
            continue

        chain = []
        skill = root

        while skill:
            if skill in monster.possible_skills:
                skill_data = (
                    game_data.skills.get(skill)
                    if game_data is not None
                    else None
                )
                if (
                        hard_cap is None
                        or skill_data is None
                        or skill_data["level"] <= hard_cap
                ):
                    chain.append(skill)

            skill = monster.game_data.upgrades.get(skill)

        target_chains.append(chain)

    return target_chains


def get_bard_chain_progress(monster, target_chains):
    # Finds the furthest known position in each targeted chain.
    progress = {}

    known_skills = set(getattr(monster, "known_skills", []))
    for chain in target_chains:
        root = chain[0]

        known_index = -1

        for index, skill in enumerate(chain):
            if skill in known_skills:
                known_index = index

        remaining_skills = chain[known_index + 1:]

        progress[root] = {
            "chain": chain.copy(),
            "remaining_skills": remaining_skills,
            "remaining_links": len(remaining_skills)
        }

    return progress


def get_bard_level_ups(chain_progress):
    # Returns the longest remaining targeted chain length.
    return max(
        (
            chain["remaining_links"]
            for chain in chain_progress.values()
        ),
        default=0
    )


def get_bard_upgrade_horizon(monster, actual_max_level=None):
    """Return X: the longest remaining targeted upgrade-chain horizon."""
    target_chains = get_bard_target_chains(monster, actual_max_level)
    chain_progress = get_bard_chain_progress(monster, target_chains)
    return get_bard_level_ups(chain_progress)


def analyze_bard_level_up(
        monster, previous_thresholds, actual_max_level=None):
    """Classify skill changes from the latest level-up and refresh Bard state."""
    if not monster.level_history:
        raise ValueError("Cannot analyze a level-up without level history.")

    history = monster.level_history[-1]
    learned_skills = history["learned_skills"]
    unavailable_skills = history["unavailable_skills"]

    acquired_base_skills = []
    acquired_upgrades = []
    missed_base_skills = []
    missed_upgrades = []

    for skill in learned_skills:
        if monster.get_upgrade_prerequisite(skill) is None:
            acquired_base_skills.append(skill)
        else:
            acquired_upgrades.append(skill)

    for skill in unavailable_skills:
        if monster.get_upgrade_prerequisite(skill) is None:
            missed_base_skills.append(skill)
        else:
            missed_upgrades.append(skill)

    skill_state_changed = bool(learned_skills or unavailable_skills)

    thresholds = previous_thresholds.copy()
    if unavailable_skills:
        thresholds = update_bard_stat_thresholds(
            monster,
            unavailable_skills,
            thresholds,
            actual_max_level=actual_max_level,
        )

    thresholds_increased = any(
        thresholds[stat] > previous_thresholds[stat]
        for stat in STATS
    )

    # X is recalculated from current skill state after any acquisition or miss.
    x = (
        get_bard_upgrade_horizon(monster, actual_max_level)
        if skill_state_changed
        else None
    )

    return {
        "acquired_base_skills": acquired_base_skills,
        "acquired_upgrades": acquired_upgrades,
        "missed_base_skills": missed_base_skills,
        "missed_upgrades": missed_upgrades,
        "skill_state_changed": skill_state_changed,
        "x": x,
        "thresholds": thresholds,
        "thresholds_increased": thresholds_increased
    }

def snapshot_bard_state(monster, bard_boosts=None):
    """Return an immutable-by-convention diagnostic snapshot of Bard-relevant state."""
    bard_boosts = bard_boosts or {stat: 0 for stat in STATS}
    return {
        "level": monster.level,
        "variance": monster.variance,
        "stats": monster.stats.copy(),
        "bard_boosts": bard_boosts.copy(),
        "effective_stats": {
            stat: monster.stats[stat] + bard_boosts[stat]
            for stat in STATS
        },
        "known_skills": monster.known_skills.copy(),
        "pending_skills": monster.pending_skills.copy(),
        "possible_skills": monster.possible_skills.copy(),
        "combo_warnings": deepcopy(monster.combo_warnings)
    }


def run_bard_visits_to_thresholds(
        monster, thresholds, bard_boosts=None, boost_order=None, max_visits=300,
        visit_records=None):
    """Visit the Bard until all six global stat thresholds are met.
    Existing boosts and visit history may be supplied so later interventions
    continue the same iteration rather than resetting its Bard progress.
    """
    bard_boosts = (
        bard_boosts.copy()
        if bard_boosts is not None
        else {stat: 0 for stat in STATS}
    )
    boost_order = (
        boost_order.copy()
        if boost_order is not None
        else []
    )

    def meets_thresholds():
        return all(
            monster.stats[stat] + bard_boosts[stat] >= thresholds[stat]
            for stat in STATS
        )

    starting_visits = len(boost_order)

    while not meets_thresholds():
        if len(boost_order) - starting_visits >= max_visits:
            return {
                "success": False,
                "visits": len(boost_order) - starting_visits,
                "boost_order": boost_order,
                "boost_totals": bard_boosts
            }

        weighted_stats_before = {
            stat: (monster.stats[stat] + bard_boosts[stat]) * BARD_WEIGHTS[stat]
            for stat in STATS
        }
        boosts_before = bard_boosts.copy()
        stats_before = monster.stats.copy()
        boosted_stat = visit_bard(monster, bard_boosts)
        boost_order.append(boosted_stat)

        if visit_records is not None:
            visit_records.append({
                "visit_number": len(boost_order),
                "level": monster.level,
                "natural_stats": stats_before,
                "boosts_before": boosts_before,
                "effective_stats_before": {
                    stat: stats_before[stat] + boosts_before[stat]
                    for stat in STATS
                },
                "weighted_stats_before": weighted_stats_before,
                "boosted_stat": boosted_stat,
                "boost_amount": 20,
                "boosts_after": bard_boosts.copy(),
                "effective_stats_after": {
                    stat: monster.stats[stat] + bard_boosts[stat]
                    for stat in STATS
                },
                "thresholds": thresholds.copy()
            })

    return {
        "success": True,
        "visits": len(boost_order) - starting_visits,
        "boost_order": boost_order,
        "boost_totals": bard_boosts
    }


def run_bard_iteration(
        monster, target_level, max_visits=300, actual_max_level=None):
    """Run one independent Bard iteration up to its actual-ML hard cap.

    The default preserves the historical nominal-ML-plus-two analysis. A
    supplied actual_max_level is an absolute cap: the simulation never
    attempts a level-up beyond it.
    """
    hard_cap = (
        monster.data.max_level + 2
        if actual_max_level is None
        else actual_max_level
    )
    if target_level > hard_cap:
        raise ValueError(
            "Target level {} exceeds actual maximum level {}.".format(
                target_level, hard_cap
            )
        )
    if monster.level != target_level - 1:
        raise ValueError("Monster must start at target level minus one.")

    initial_x = get_bard_upgrade_horizon(monster, hard_cap)
    simulation = monster.copy()
    thresholds = initialize_bard_stat_thresholds(simulation, hard_cap)
    bard_boosts = {stat: 0 for stat in STATS}
    boost_order = []
    events = []
    diagnostic = {
        "initial_state": snapshot_bard_state(simulation),
        "initial_x": initial_x,
        "initial_thresholds": thresholds.copy(),
        "interventions": [],
        "level_events": []
    }

    def intervene(trigger):
        intervention = {
            "trigger": trigger,
            "level": simulation.level,
            "thresholds": thresholds.copy(),
            "state_before": snapshot_bard_state(simulation, bard_boosts),
            "visits": []
        }
        diagnostic["interventions"].append(intervention)
        result = run_bard_visits_to_thresholds(
            simulation,
            thresholds,
            bard_boosts,
            boost_order,
            max_visits,
            intervention["visits"]
        )
        return result

    def build_result(success, reason, x_history):
        final_state = snapshot_bard_state(simulation, bard_boosts)
        diagnostic["final_state"] = final_state
        diagnostic["final_pending_skills"] = simulation.pending_skills.copy()
        diagnostic["final_known_skills"] = simulation.known_skills.copy()
        diagnostic["final_thresholds"] = thresholds.copy()
        diagnostic["final_x"] = get_bard_upgrade_horizon(
            simulation, hard_cap
        )
        diagnostic["outcome"] = {
            "success": success,
            "reason": reason,
            "final_level": simulation.level
        }
        return {
            "success": success,
            "reason": reason,
            "monster": simulation,
            "target_level": target_level,
            "final_level": simulation.level,
            "level_ups": initial_x,
            "x_history": x_history,
            "thresholds": thresholds,
            "events": events,
            "visits": len(boost_order),
            "boost_order": boost_order,
            "boost_totals": bard_boosts,
            "diagnostic": diagnostic
        }

    # Start with natural progression. The Bard is invoked only after a
    # level-up actually misses one or more skills.
    x_history = [initial_x]

    while simulation.level < hard_cap:
        state_before = snapshot_bard_state(simulation, bard_boosts)
        if not simulation.level_up(stat_bonuses=bard_boosts):
            return build_result(
                False,
                "Monster could not complete the next level-up.",
                x_history
            )

        history = deepcopy(simulation.level_history[-1])
        analysis = analyze_bard_level_up(
            simulation, thresholds, hard_cap
        )
        thresholds_before = thresholds.copy()
        event = {
            "level": simulation.level,
            "acquired_base_skills": analysis["acquired_base_skills"],
            "acquired_upgrades": analysis["acquired_upgrades"],
            "missed_base_skills": analysis["missed_base_skills"],
            "missed_upgrades": analysis["missed_upgrades"],
            "x": analysis["x"],
            "thresholds_increased": analysis["thresholds_increased"]
        }
        events.append(event)
        level_event = {
            "attempted_level": simulation.level,
            "status": "completed",
            "state_before": state_before,
            "state_after": snapshot_bard_state(simulation, bard_boosts),
            "stat_gains": history["gains"].copy(),
            "known_skills_before": history["known_skills_before"].copy(),
            "possible_skills_before": history["possible_skills_before"].copy(),
            "learned_skills": history["learned_skills"].copy(),
            "unavailable_skills": history["unavailable_skills"].copy(),
            "combo_warnings": deepcopy(history["combo_warnings"]),
            "acquired_base_skills": analysis["acquired_base_skills"].copy(),
            "acquired_upgrades": analysis["acquired_upgrades"].copy(),
            "missed_base_skills": analysis["missed_base_skills"].copy(),
            "missed_upgrades": analysis["missed_upgrades"].copy(),
            "x_before": x_history[-1],
            "x_after": analysis["x"],
            "thresholds_before": thresholds_before,
            "thresholds_after": analysis["thresholds"].copy(),
            "thresholds_increased": analysis["thresholds_increased"],
            "skill_state_changed": analysis["skill_state_changed"],
            "bard_intervention": None
        }
        diagnostic["level_events"].append(level_event)

        if analysis["skill_state_changed"]:
            x_history.append(analysis["x"])

        if history["unavailable_skills"]:
            thresholds = analysis["thresholds"]

            # A missed skill is the sole trigger for Bard intervention.
            # Rewind the exact failed level-up, then add the boosts required
            # to retry that same level successfully.
            if not simulation.level_down():
                level_event["status"] = "rewind_failed"
                return build_result(
                    False,
                    "Could not rewind after a missed skill.",
                    x_history
                )

            level_event["status"] = "rewound_for_bard"
            level_event["state_after_rewind"] = snapshot_bard_state(
                simulation, bard_boosts
            )
            intervention_index = len(diagnostic["interventions"])
            bard_result = intervene("missed_skill")
            level_event["bard_intervention"] = intervention_index

            if bard_result["visits"] < 1:
                return build_result(
                    False,
                    "A missed skill did not require any Bard boosts.",
                    x_history
                )

            bard_boosts = bard_result["boost_totals"]
            boost_order = bard_result["boost_order"]

            if not bard_result["success"]:
                return build_result(
                    False,
                    "Bard visit limit reached after a missed skill.",
                    x_history
                )

    success = not simulation.pending_skills
    reason = (
        None if success
        else "Skills remain pending: {}".format(simulation.pending_skills)
    )
    return build_result(success, reason, x_history)

def update_minimum_bard_snapshots(minimum_snapshots, result):
    """Keep the earliest completed iteration with the fewest boosts per stat."""
    if not result["success"]:
        return minimum_snapshots

    # Some callers/tests provide lightweight iteration results without the
    # diagnostic trace. They remain valid analysis results, but cannot produce
    # a complete natural-state snapshot.
    diagnostic = result.get("diagnostic")
    if not diagnostic or "initial_state" not in diagnostic:
        return minimum_snapshots

    natural_state = diagnostic["initial_state"]
    snapshot_data = {
        "target_level": result["target_level"],
        "natural_state": deepcopy(natural_state),
        "boost_order": result["boost_order"].copy(),
        "boost_totals": result["boost_totals"].copy(),
        "diagnostic": deepcopy(result["diagnostic"])
    }

    for stat in STATS:
        boost_count = result["boost_totals"][stat] // 20
        current = minimum_snapshots.get(stat)

        # Strictly fewer replaces the snapshot. Equal counts retain the
        # earlier target level because run_bard_analysis processes in order.
        if current is None or boost_count < current["boost_count"]:
            minimum_snapshots[stat] = {
                **deepcopy(snapshot_data),
                "boost_count": boost_count
            }

    return minimum_snapshots


def calculate_bard_snapshot_recruitment_minimums(
        monster_data, game_data, minimum_snapshots, target_skill=None):
    """Reverse per-stat snapshots into recruitment minimums.

    When target_skill is supplied, only actual checks for that skill and its
    preceding upgrade-chain skills contribute requirements. This prevents
    unrelated pending chains from inflating the target's minimums.
    """
    minimum_stats = {}
    stat_details = {}
    errors = []
    target_chain = []

    if target_skill is not None:
        if target_skill not in game_data.skills:
            return {
                "success": False,
                "reason": "Unknown target skill: {}.".format(target_skill),
                "minimum_stats": {},
                "stat_details": {},
                "target_chain": []
            }

        target_chain = [target_skill]
        current = target_skill
        while True:
            prerequisite = next(
                (
                    previous
                    for previous, upgraded in game_data.upgrades.items()
                    if upgraded == current
                ),
                None
            )
            if prerequisite is None:
                break
            target_chain.append(prerequisite)
            current = prerequisite
        target_chain.reverse()

    for stat in STATS:
        snapshot = minimum_snapshots.get(stat)
        if snapshot is None:
            errors.append("Missing minimum Bard snapshot for {}.".format(stat))
            continue

        diagnostic = snapshot.get("diagnostic", {})
        level_events = diagnostic.get("level_events", [])
        if not level_events and target_skill is None:
            errors.append(
                "Snapshot for {} has no recorded skill-check events.".format(stat)
            )
            continue

        lower_bound = (
            monster_data.starting_stats[stat]
            if stat == "agl"
            else apply_stat_variance(monster_data.starting_stats[stat], 80)
        )
        upper_bound = monster_data.starting_stats[stat]
        constraints = []

        for event in level_events:
            # A failed attempt is deliberately retained in the diagnostic
            # trace before the level-up is rewound for Bard intervention.
            # It is not evidence for a recruitment boundary: only the
            # completed retry represents the actual acquisition check.
            if event.get("status") != "completed":
                continue

            learned_skills = set(event.get("learned_skills", []))
            if not learned_skills:
                continue

            if target_skill is None:
                checked_requirements = [(
                    None,
                    event["thresholds_before"][stat]
                )]
            else:
                # Only completed acquisitions in the target's upgrade chain
                # define its recruitment minimum. Misses and unrelated skills
                # must not inflate the target-specific boundary.
                checked_requirements = [
                    (skill, game_data.skills[skill][stat])
                    for skill in target_chain
                    if skill in learned_skills
                ]

            for checked_skill, threshold in checked_requirements:
                if threshold <= 0:
                    continue

                check_level = event["attempted_level"]
                natural_growth = get_cumulative_growth(
                    monster_data, game_data, stat, check_level
                )
                bard_bonus = event["state_after"]["bard_boosts"][stat]
                required_recruitment_value = (
                    threshold - natural_growth - bard_bonus
                )
                constraints.append({
                    "skill": checked_skill,
                    "level": check_level,
                    "threshold": threshold,
                    "natural_growth": natural_growth,
                    "bard_bonus": bard_bonus,
                    "required_recruitment_value": required_recruitment_value
                })

        calculated_value = max(
            (item["required_recruitment_value"] for item in constraints),
            default=lower_bound
        )
        minimum_value = max(lower_bound, calculated_value)

        stat_details[stat] = {
            "snapshot_target_level": snapshot["target_level"],
            "lower_bound": lower_bound,
            "upper_bound": upper_bound,
            "calculated_value": calculated_value,
            "minimum_value": minimum_value,
            "limiting_checks": [
                item for item in constraints
                if item["required_recruitment_value"] == calculated_value
            ]
        }

        if minimum_value > upper_bound:
            errors.append(
                "Calculated {} minimum ({}) exceeds the 100% endpoint ({})."
                .format(stat.upper(), minimum_value, upper_bound)
            )
        else:
            minimum_stats[stat] = minimum_value

    return {
        "success": not errors,
        "reason": "; ".join(errors) if errors else None,
        "minimum_stats": minimum_stats,
        "stat_details": stat_details,
        "target_chain": target_chain
    }


def _run_bard_recruitment_profile(
        monster_data, game_data, target_level, target_skill,
        candidate_stats, visit_limit, variance=100, actual_max_level=None):
    """Run one candidate recruitment profile through the real Bard iteration.

    The variance argument controls subsequent natural growth. Candidate stats
    replace the randomized recruitment roll so a proposed profile can be
    replayed under either the 80% or 100% growth scenario.
    """
    candidate = Monster(monster_data, game_data, variance=variance)
    candidate.stats = candidate_stats.copy()

    while candidate.level < target_level - 1:
        if not candidate.level_up():
            return {
                "success": False,
                "visits": 0,
                "reason": "Could not reconstruct candidate at target level minus one."
            }

    if target_skill is not None and target_skill in candidate.known_skills:
        return {
            "success": True,
            "acquired": True,
            "within_visit_limit": True,
            "visit_limit": visit_limit,
            "visits": 0,
            "already_known": True,
            "final_level": candidate.level,
            "boost_order": [],
            "reason": None
        }

    if target_skill is not None:
        if target_skill not in candidate.possible_skills:
            return {
                "success": False,
                "visits": 0,
                "reason": "Target skill is not possible for this monster."
            }

        target_chain = [target_skill]
        current = target_skill
        while True:
            prerequisite = candidate.get_upgrade_prerequisite(current)
            if prerequisite is None:
                break
            target_chain.append(prerequisite)
            current = prerequisite
        target_chain_set = set(target_chain)
        candidate.possible_skills = [
            skill for skill in candidate.possible_skills
            if skill in target_chain_set or skill in candidate.known_skills
        ]
        candidate.pending_skills = [
            skill for skill in candidate.pending_skills
            if skill in target_chain_set
        ]

        if not candidate.pending_skills:
            return {
                "success": False,
                "visits": 0,
                "reason": "Target skill is neither known nor pending."
            }

    result = (
        run_bard_iteration(candidate, target_level)
        if actual_max_level is None
        else run_bard_iteration(
            candidate,
            target_level,
            actual_max_level=actual_max_level,
        )
    )
    final_known = result["diagnostic"]["final_known_skills"]
    acquired = result["success"] and (
        target_skill is None or target_skill in final_known
    )
    within_visit_limit = result["visits"] <= visit_limit

    return {
        "success": acquired and within_visit_limit,
        "acquired": acquired,
        "within_visit_limit": within_visit_limit,
        "visits": result["visits"],
        "visit_limit": visit_limit,
        "final_level": result["final_level"],
        "boost_order": result["boost_order"].copy(),
        "boost_totals": result["boost_totals"].copy(),
        "diagnostic": deepcopy(result["diagnostic"]),
        "reason": result["reason"] if not acquired else (
            None if within_visit_limit
            else "Candidate exceeded the snapshot's Bard-visit limit."
        )
    }


def _get_bard_snapshot_level_contexts(minimum_snapshots):
    """Return one strict visit-limit context for each represented target level."""
    contexts = {}
    for snapshot in minimum_snapshots.values():
        target_level = snapshot["target_level"]
        current = contexts.get(target_level)
        if (
                current is None
                or len(snapshot["boost_order"]) < len(current["boost_order"])):
            contexts[target_level] = snapshot
    return dict(sorted(contexts.items()))


def _evaluate_bard_snapshot_profile(
        monster_data, game_data, target_skill, minimum_snapshots,
        candidate_stats, actual_max_level=None):
    """Evaluate one profile against every selected snapshot's visit limit."""
    combined_checks = {}
    score = 0

    for target_level, snapshot in _get_bard_snapshot_level_contexts(
            minimum_snapshots).items():
        visit_limit = len(snapshot["boost_order"])
        if actual_max_level is None:
            result = _run_bard_recruitment_profile(
                monster_data,
                game_data,
                target_level,
                target_skill,
                candidate_stats,
                visit_limit,
            )
        else:
            result = _run_bard_recruitment_profile(
                monster_data,
                game_data,
                target_level,
                target_skill,
                candidate_stats,
                visit_limit,
                actual_max_level=actual_max_level,
            )
        combined_checks[target_level] = result

        acquired = result.get("acquired", result["success"])
        if not acquired:
            score += 1000

        visits = result.get("visits")
        if visits is None:
            score += 1000
        else:
            score += max(0, visits - visit_limit)

    return {
        "success": all(
            result["success"] for result in combined_checks.values()
        ),
        "score": score,
        "combined_checks": combined_checks
    }


def refine_bard_snapshot_recruitment_minimums(
        monster_data, game_data, target_skill, minimum_snapshots,
        initial_minimums, actual_max_level=None):
    """Resolve interactions after algebraic minima fail as a combined profile.

    The search starts from the algebraic result. It changes one stat at a time
    only when replay shows the combined profile needs adjustment, then makes a
    coordinate-wise reduction pass to remove any unnecessary increases.
    """
    lower_bounds = {
        stat: (
            monster_data.starting_stats[stat]
            if stat == "agl"
            else apply_stat_variance(monster_data.starting_stats[stat], 80)
        )
        for stat in STATS
    }
    upper_bounds = monster_data.starting_stats.copy()
    profile = initial_minimums.copy()

    def evaluate(candidate):
        if actual_max_level is None:
            return _evaluate_bard_snapshot_profile(
                monster_data,
                game_data,
                target_skill,
                minimum_snapshots,
                candidate,
            )
        return _evaluate_bard_snapshot_profile(
            monster_data,
            game_data,
            target_skill,
            minimum_snapshots,
            candidate,
            actual_max_level=actual_max_level,
        )

    initial_evaluation = evaluate(profile)
    evaluation = initial_evaluation
    maximum_steps = sum(
        upper_bounds[stat] - profile[stat]
        for stat in STATS
    )

    steps = 0
    while not evaluation["success"] and steps < maximum_steps:
        best_profile = None
        best_evaluation = None
        best_rank = None

        for stat in STATS:
            for value in range(profile[stat] + 1, upper_bounds[stat] + 1):
                candidate = profile.copy()
                candidate[stat] = value
                candidate_evaluation = evaluate(candidate)
                total_increase = sum(
                    candidate[item] - initial_minimums[item]
                    for item in STATS
                )
                rank = (
                    candidate_evaluation["score"],
                    total_increase,
                    STATS.index(stat)
                )

                if best_rank is None or rank < best_rank:
                    best_rank = rank
                    best_profile = candidate
                    best_evaluation = candidate_evaluation

        if best_profile is None:
            break

        profile = best_profile
        evaluation = best_evaluation
        steps += 1

    if evaluation["success"]:
        changed = True
        while changed:
            changed = False
            for stat in STATS:
                for value in range(lower_bounds[stat], profile[stat]):
                    candidate = profile.copy()
                    candidate[stat] = value
                    candidate_evaluation = evaluate(candidate)
                    if candidate_evaluation["success"]:
                        profile = candidate
                        evaluation = candidate_evaluation
                        changed = True
                        break

    return {
        "success": evaluation["success"],
        "minimum_stats": profile,
        "initial_minimum_stats": initial_minimums.copy(),
        "initial_evaluation": initial_evaluation,
        "final_evaluation": evaluation,
        "adjustment_steps": steps,
        "reason": None if evaluation["success"] else (
            "Could not find a combined profile within the 100% stat bounds."
        )
    }


def validate_bard_snapshot_recruitment_minimums(
        monster_data, game_data, target_skill, minimum_snapshots,
        minimum_stats, actual_max_level=None):
    """Validate the combined profile and each stat-minus-one across all levels."""
    contexts = _get_bard_snapshot_level_contexts(minimum_snapshots)
    if actual_max_level is None:
        combined_evaluation = _evaluate_bard_snapshot_profile(
            monster_data,
            game_data,
            target_skill,
            minimum_snapshots,
            minimum_stats,
        )
    else:
        combined_evaluation = _evaluate_bard_snapshot_profile(
            monster_data,
            game_data,
            target_skill,
            minimum_snapshots,
            minimum_stats,
            actual_max_level=actual_max_level,
        )
    combined_checks = combined_evaluation["combined_checks"]
    minus_one_checks = {}
    minus_one_status = {}

    for stat in STATS:
        reduced_stats = minimum_stats.copy()
        reduced_stats[stat] -= 1
        stat_checks = {}

        for target_level, snapshot in contexts.items():
            if actual_max_level is None:
                stat_checks[target_level] = _run_bard_recruitment_profile(
                    monster_data,
                    game_data,
                    target_level,
                    target_skill,
                    reduced_stats,
                    len(snapshot["boost_order"]),
                )
            else:
                stat_checks[target_level] = _run_bard_recruitment_profile(
                    monster_data,
                    game_data,
                    target_level,
                    target_skill,
                    reduced_stats,
                    len(snapshot["boost_order"]),
                    actual_max_level=actual_max_level,
                )

        minus_one_checks[stat] = stat_checks
        fails_at_any_level = any(
            not result["success"] for result in stat_checks.values()
        )
        lower_bound = (
            monster_data.starting_stats[stat]
            if stat == "agl"
            else apply_stat_variance(monster_data.starting_stats[stat], 80)
        )

        if fails_at_any_level:
            minus_one_status[stat] = "proven"
        elif minimum_stats[stat] == lower_bound:
            minus_one_status[stat] = "floor"
        else:
            minus_one_status[stat] = "not_minimal"

    each_minus_one_fails_or_is_floor = all(
        status in ("proven", "floor")
        for status in minus_one_status.values()
    )
    combined_success = combined_evaluation["success"]

    return {
        "success": combined_success and each_minus_one_fails_or_is_floor,
        "combined_success": combined_success,
        "each_minus_one_fails": each_minus_one_fails_or_is_floor,
        "combined_checks": combined_checks,
        "minus_one_checks": minus_one_checks,
        "minus_one_status": minus_one_status
    }


def analyze_bard_snapshot_recruitment_minimums(
        monster_data, game_data, target_skill, minimum_snapshots,
        actual_max_level=None):
    """Calculate algebraic minimums and validate the combined/minus-one cases."""
    calculation = calculate_bard_snapshot_recruitment_minimums(
        monster_data, game_data, minimum_snapshots, target_skill
    )
    if not calculation["success"]:
        return {
            "success": False,
            "reason": calculation["reason"],
            "calculation": calculation,
            "validation": None
        }

    if actual_max_level is None:
        refinement = refine_bard_snapshot_recruitment_minimums(
            monster_data,
            game_data,
            target_skill,
            minimum_snapshots,
            calculation["minimum_stats"],
        )
    else:
        refinement = refine_bard_snapshot_recruitment_minimums(
            monster_data,
            game_data,
            target_skill,
            minimum_snapshots,
            calculation["minimum_stats"],
            actual_max_level=actual_max_level,
        )
    if not refinement["success"]:
        return {
            "success": False,
            "reason": refinement["reason"],
            "minimum_stats": refinement["minimum_stats"],
            "calculation": calculation,
            "refinement": refinement,
            "validation": None
        }

    if actual_max_level is None:
        validation = validate_bard_snapshot_recruitment_minimums(
            monster_data,
            game_data,
            target_skill,
            minimum_snapshots,
            refinement["minimum_stats"],
        )
    else:
        validation = validate_bard_snapshot_recruitment_minimums(
            monster_data,
            game_data,
            target_skill,
            minimum_snapshots,
            refinement["minimum_stats"],
            actual_max_level=actual_max_level,
        )
    return {
        "success": validation["success"],
        "reason": None if validation["success"] else (
            "Combined profile or one-or-more minus-one checks failed."
        ),
        "minimum_stats": refinement["minimum_stats"],
        "calculation": calculation,
        "refinement": refinement,
        "validation": validation
    }



def _has_natural_missed_skill(monster):
    """Check whether the next unassisted level-up actually misses a skill."""
    probe = monster.copy()
    if not probe.level_up():
        return False
    return bool(probe.level_history[-1]["unavailable_skills"])

def run_bard_analysis(
        monster_at_ml, target_chains, first_missed_level,
        actual_max_level=None):
    """Run independent Bard iterations within an absolute actual-ML cap.

    With no explicit cap, retain the historical nominal ML + 2 behavior.
    """
    results = []
    minimum_snapshots = {}
    maximum_level = (
        monster_at_ml.data.max_level + 2
        if actual_max_level is None
        else actual_max_level
    )
    # A Foreign Master recruited above its actual ML has no remaining
    # level-ups, so the analysis naturally returns no Bard iterations.

    # The Bard cannot be invoked preemptively to accelerate a frontier
    # upgrade. Without a natural missed skill, there is no Bard session.
    if first_missed_level is None:
        return {
            "success": True,
            "results": results,
            "minimum_snapshots": minimum_snapshots,
            "reason": None
        }

    target_level = first_missed_level

    # No pending chains means there is no Bard iteration to perform.
    if not target_chains:
        return {
            "success": True,
            "results": results,
            "minimum_snapshots": minimum_snapshots,
            "reason": None
        }

    while target_level <= maximum_level:
        if target_level - 1 < monster_at_ml.data.recruitment_level:
            return {
                "success": False,
                "results": results,
                "minimum_snapshots": minimum_snapshots,
                "reason": "Target level precedes available natural history."
            }

        # Reconstruct the natural monster at T - 1 from the original ML
        # snapshot. Levels below ML are replayed backward; levels above ML
        # are replayed forward without Bard bonuses.
        natural_monster = monster_at_ml.copy()
        level_difference = (target_level - 1) - natural_monster.level

        if level_difference < 0:
            if not natural_monster.level_down(-level_difference):
                return {
                    "success": False,
                    "results": results,
                    "minimum_snapshots": minimum_snapshots,
                    "reason": "Could not reconstruct natural state at T - 1."
                }
        else:
            for _ in range(level_difference):
                if not natural_monster.level_up():
                    return {
                        "success": False,
                        "results": results,
                        "minimum_snapshots": minimum_snapshots,
                        "reason": "Could not reconstruct natural state at T - 1."
                    }

        # Only start an independent Bard session when this exact natural
        # level-up misses a skill. This prevents empty/preemptive calls.
        if not _has_natural_missed_skill(natural_monster):
            target_level += 1
            continue

        # X is recalculated from the actual pending/known state at T - 1.
        initial_x = (
            get_bard_upgrade_horizon(natural_monster)
            if actual_max_level is None
            else get_bard_level_ups(
                get_bard_chain_progress(natural_monster, target_chains)
            )
        )

        # A zero horizon at T - 1 does not prove that later level-ups
        # cannot make another skill eligible. Examine every target level
        # through ML + 2; each iteration performs the actual level-up check.

        stopping_level = maximum_level - initial_x + 1
        if (
                first_missed_level is not None
                and target_level > stopping_level):
            break

        if actual_max_level is None:
            # Preserve the historical call shape for existing integrations
            # and test doubles that implement the original signature.
            result = run_bard_iteration(natural_monster, target_level)
        else:
            result = run_bard_iteration(
                natural_monster,
                target_level,
                actual_max_level=maximum_level
            )
        result["stopping_level"] = stopping_level
        results.append(result)

        if not result["success"]:
            return {
                "success": False,
                "results": results,
                "minimum_snapshots": minimum_snapshots,
                "reason": result["reason"]
            }

        # Compare only after the complete target-level iteration has finished.
        update_minimum_bard_snapshots(minimum_snapshots, result)
        target_level += 1

    return {
        "success": True,
        "results": results,
        "minimum_snapshots": minimum_snapshots,
        "reason": None
    }
