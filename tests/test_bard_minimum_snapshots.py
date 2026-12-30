import unittest
from types import SimpleNamespace
from unittest.mock import patch

from scripts.calculate_bard_recruitment_minimums import (
    calculate_maximum_recruitment_profile,
    choose_best_session_levels,
    format_level_ranges,
    choose_minimum_snapshots,
    choose_winning_endpoints,
)
from monster_block_generator import (
    STATS,
    get_cumulative_growth,
    get_monster_data,
    load_game_data,
    apply_stat_variance,
)

from bard_analysis import (
    _run_bard_recruitment_profile,
    analyze_bard_snapshot_recruitment_minimums,
    calculate_bard_snapshot_recruitment_minimums,
    refine_bard_snapshot_recruitment_minimums,
    run_bard_analysis,
    update_minimum_bard_snapshots,
    validate_bard_snapshot_recruitment_minimums,
)


def make_result(target_level, boost_counts, success=True):
    boost_totals = {
        stat: boost_counts.get(stat, 0) * 20
        for stat in STATS
    }
    return {
        "success": success,
        "target_level": target_level,
        "boost_order": [
            stat
            for stat in STATS
            for _ in range(boost_counts.get(stat, 0))
        ],
        "boost_totals": boost_totals,
        "diagnostic": {
            "initial_state": {
                "level": target_level - 1,
                "stats": {
                    stat: target_level * 10 + index
                    for index, stat in enumerate(STATS)
                }
            },
            "interventions": [],
            "level_events": []
        }
    }


class MinimumBardSnapshotTests(unittest.TestCase):

    def test_rom_exact_recruitment_variance_fraction(self):
        # The ROM uses floor(value * 205 / 256), not floor(value * 80 / 100).
        self.assertEqual(apply_stat_variance(256, 80), 205)
        self.assertEqual(apply_stat_variance(512, 80), 410)
        self.assertEqual(apply_stat_variance(256, 100), 256)



    def test_format_level_ranges_groups_only_consecutive_levels(self):
        self.assertEqual(
            format_level_ranges([13, 14, 15, 17, 19, 20]),
            "L13-L15, L17, L19-L20"
        )

    def test_best_session_levels_preserves_ties(self):
        endpoint = {
            "iterations": [
                {
                    "target_level": 21,
                    "visits": 8,
                    "final_pending_skills": ["HealAll"]
                },
                {
                    "target_level": 22,
                    "visits": 4,
                    "final_pending_skills": []
                },
                {
                    "target_level": 23,
                    "visits": 4,
                    "final_pending_skills": []
                },
                {
                    "target_level": 24,
                    "visits": 6,
                    "final_pending_skills": []
                }
            ]
        }

        self.assertEqual(choose_best_session_levels(endpoint), [22, 23])

    def test_all_six_snapshots_come_from_one_preparation_level(self):
        target_level = 22
        boost_totals = {
            stat: index * 20
            for index, stat in enumerate(STATS)
        }
        boost_order = [
            stat
            for stat in STATS
            for _ in range(boost_totals[stat] // 20)
        ]
        endpoint = {
            "iterations": [{
                "target_level": target_level,
                "visits": len(boost_order),
                "final_pending_skills": [],
                "boost_totals": boost_totals,
                "diagnostic": {
                    "initial_state": {"level": target_level - 1},
                    "interventions": [{
                        "visits": [
                            {"boosted_stat": stat}
                            for stat in boost_order
                        ]
                    }],
                    "level_events": []
                }
            }]
        }

        snapshots = choose_minimum_snapshots(endpoint, target_level)

        self.assertEqual(set(snapshots), set(STATS))
        self.assertEqual(
            {snapshot["target_level"] for snapshot in snapshots.values()},
            {target_level}
        )
        self.assertEqual(
            {id(snapshot["diagnostic"]) for snapshot in snapshots.values()},
            {id(endpoint["iterations"][0]["diagnostic"])}
        )
        for index, stat in enumerate(STATS):
            self.assertEqual(snapshots[stat]["boost_count"], index)


    def test_winning_endpoint_uses_lower_minimum_visit_count(self):
        entry = {
            "endpoints": {
                "80": {
                    "iterations": [
                        {"target_level": 20, "visits": 5, "final_pending_skills": []},
                        {"target_level": 21, "visits": 5, "final_pending_skills": []},
                        {"target_level": 22, "visits": 7, "final_pending_skills": []}
                    ]
                },
                "100": {
                    "iterations": [
                        {"target_level": 20, "visits": 8, "final_pending_skills": []},
                        {"target_level": 21, "visits": 6, "final_pending_skills": []}
                    ]
                }
            }
        }

        self.assertEqual(
            choose_winning_endpoints(entry),
            [{
                "endpoint": "80", "levels": [20, 21],
                "visits": 5, "no_bard_required": False
            }]
        )


    def test_zero_visit_endpoint_wins_over_endpoint_requiring_bard(self):
        entry = {
            "endpoints": {
                "80": {
                    "iteration_count": 2,
                    "iterations": [
                        {"target_level": 20, "visits": 3, "final_pending_skills": []},
                        {"target_level": 21, "visits": 5, "final_pending_skills": []}
                    ]
                },
                "100": {
                    "iteration_count": 0,
                    "iterations": []
                }
            }
        }

        self.assertEqual(
            choose_winning_endpoints(entry),
            [{
                "endpoint": "100",
                "levels": [],
                "visits": 0,
                "no_bard_required": True
            }]
        )

    def test_equal_endpoint_visit_counts_preserve_both_scenarios(self):
        entry = {
            "endpoints": {
                "80": {
                    "iterations": [
                        {"target_level": 20, "visits": 4, "final_pending_skills": []}
                    ]
                },
                "100": {
                    "iterations": [
                        {"target_level": 21, "visits": 4, "final_pending_skills": []}
                    ]
                }
            }
        }

        self.assertEqual(
            choose_winning_endpoints(entry),
            [
                {
                    "endpoint": "80", "levels": [20],
                    "visits": 4, "no_bard_required": False
                },
                {
                    "endpoint": "100", "levels": [21],
                    "visits": 4, "no_bard_required": False
                }
            ]
        )

    def test_maximum_profile_lowers_only_stats_needed_to_preserve_budget(self):
        game_data = load_game_data()
        monster_data = get_monster_data("LizardFly", "1-18", game_data)
        upper = monster_data.starting_stats.copy()
        required = upper.copy()
        required["hp"] -= 2
        required["mp"] -= 1

        def fake_evaluate(
                monster_data_arg, game_data_arg, target_level, target_skill,
                candidate_stats, visit_limit):
            success = all(
                candidate_stats[stat] <= required[stat]
                for stat in ("hp", "mp")
            )
            return {
                "success": success,
                "acquired": success,
                "visits": visit_limit if success else visit_limit + 1,
                "visit_limit": visit_limit
            }

        with patch(
            "scripts.calculate_bard_recruitment_minimums.evaluate_maximum_profile",
            side_effect=fake_evaluate
        ):
            result = calculate_maximum_recruitment_profile(
                monster_data, game_data, 20, None, 5
            )

        self.assertTrue(result["success"])
        self.assertEqual(result["maximum_stats"]["hp"], required["hp"])
        self.assertEqual(result["maximum_stats"]["mp"], required["mp"])
        for stat in ("atk", "def", "agl", "int"):
            self.assertEqual(result["maximum_stats"][stat], upper[stat])
        self.assertEqual(result["plus_one_status"]["hp"], "proven")
        self.assertEqual(result["plus_one_status"]["mp"], "proven")

    def test_keeps_lowest_boost_count_for_each_stat(self):
        snapshots = {}

        update_minimum_bard_snapshots(
            snapshots,
            make_result(21, {"hp": 2, "mp": 1, "atk": 3})
        )
        update_minimum_bard_snapshots(
            snapshots,
            make_result(22, {"hp": 1, "mp": 2, "atk": 3})
        )

        self.assertEqual(snapshots["hp"]["target_level"], 22)
        self.assertEqual(snapshots["hp"]["boost_count"], 1)
        self.assertEqual(snapshots["mp"]["target_level"], 21)
        self.assertEqual(snapshots["mp"]["boost_count"], 1)
        self.assertEqual(snapshots["atk"]["target_level"], 21)
        self.assertEqual(snapshots["atk"]["boost_count"], 3)

    def test_equal_count_preserves_earliest_target_level(self):
        snapshots = {}

        update_minimum_bard_snapshots(
            snapshots,
            make_result(21, {"hp": 2})
        )
        update_minimum_bard_snapshots(
            snapshots,
            make_result(22, {"hp": 2})
        )

        self.assertEqual(snapshots["hp"]["target_level"], 21)
        self.assertEqual(snapshots["hp"]["natural_state"]["level"], 20)

    def test_snapshot_preserves_full_order_and_totals(self):
        snapshots = {}
        result = make_result(21, {"hp": 1, "agl": 2})
        result["boost_order"] = ["hp", "agl", "agl"]

        update_minimum_bard_snapshots(snapshots, result)

        self.assertEqual(snapshots["hp"]["boost_order"], ["hp", "agl", "agl"])
        self.assertEqual(snapshots["hp"]["boost_totals"]["agl"], 40)
        self.assertEqual(snapshots["hp"]["natural_state"]["level"], 20)


    def test_analysis_updates_snapshots_after_each_completed_target_level(self):
        class FakeMonster:
            def __init__(self, level=21):
                self.level = level
                self.data = SimpleNamespace(max_level=21, recruitment_level=1)

            def copy(self):
                return FakeMonster(self.level)

            def level_up(self, levels=1):
                self.level += levels
                return True

            def level_down(self, levels=1):
                self.level -= levels
                return True

        def fake_iteration(monster, target_level):
            counts = (
                {"hp": 2, "mp": 1}
                if target_level == 21
                else {"hp": 1, "mp": 2}
            )
            return make_result(target_level, counts)

        with patch(
            "bard_analysis.get_bard_upgrade_horizon",
            return_value=1
        ), patch(
            "bard_analysis._has_natural_missed_skill",
            return_value=True
        ), patch(
            "bard_analysis.run_bard_iteration",
            side_effect=fake_iteration
        ):
            analysis = run_bard_analysis(FakeMonster(), [["HealAll"]], 21)

        self.assertEqual(
            [item["target_level"] for item in analysis["results"]],
            [21, 22, 23]
        )
        self.assertEqual(len(analysis["results"]), 3)
        self.assertEqual(
            analysis["minimum_snapshots"]["hp"]["target_level"], 22
        )
        self.assertEqual(
            analysis["minimum_snapshots"]["mp"]["target_level"], 21
        )

    def test_calculates_recruitment_minimums_from_each_stat_snapshot(self):
        game_data = load_game_data()
        monster_data = get_monster_data("LizardFly", "1-18", game_data)
        snapshots = {}
        expected = {}

        for index, stat in enumerate(STATS):
            target_level = 12 + index
            lower_bound = (
                monster_data.starting_stats[stat]
                if stat == "agl"
                else apply_stat_variance(monster_data.starting_stats[stat], 80)
            )
            desired = min(
                monster_data.starting_stats[stat],
                lower_bound + 1
            )
            growth = get_cumulative_growth(
                monster_data, game_data, stat, target_level
            )
            bard_bonus = 20 if index % 2 else 0
            thresholds = {item: 0 for item in STATS}
            thresholds[stat] = desired + growth + bard_bonus
            boosts = {item: 0 for item in STATS}
            boosts[stat] = bard_bonus

            snapshots[stat] = {
                "target_level": target_level,
                "boost_order": ["hp", "mp"],
                "diagnostic": {
                    "level_events": [{
                        "attempted_level": target_level,
                        "status": "completed",
                        "learned_skills": ["Blaze"],
                        "thresholds_before": thresholds,
                        "state_after": {
                            "bard_boosts": boosts
                        }
                    }]
                }
            }
            expected[stat] = desired

        result = calculate_bard_snapshot_recruitment_minimums(
            monster_data, game_data, snapshots
        )

        self.assertTrue(result["success"], result["reason"])
        self.assertEqual(result["minimum_stats"], expected)
        self.assertEqual(
            result["stat_details"]["hp"]["snapshot_target_level"], 12
        )
        self.assertEqual(
            result["stat_details"]["int"]["snapshot_target_level"], 17
        )

    def test_recruitment_minimums_ignore_rewound_and_non_acquisition_events(self):
        game_data = load_game_data()
        monster_data = get_monster_data("LizardFly", "1-18", game_data)
        target_level = 20
        acquired_skill = "Meditate"
        snapshots = {}
        expected_minimums = {}

        for stat in STATS:
            lower_bound = (
                monster_data.starting_stats[stat]
                if stat == "agl"
                else apply_stat_variance(monster_data.starting_stats[stat], 80)
            )
            growth = get_cumulative_growth(
                monster_data, game_data, stat, target_level
            )
            # Make the successful retry's requirement exactly the permitted
            # recruitment lower bound after its one-point Bard boost.
            threshold = lower_bound + growth + 1
            game_data.skills[acquired_skill][stat] = threshold
            expected_minimums[stat] = lower_bound

            bard_bonus = 1
            boosts = {item: 0 for item in STATS}
            boosts[stat] = bard_bonus
            zero_boosts = {item: 0 for item in STATS}
            thresholds = {item: 0 for item in STATS}
            thresholds[stat] = threshold

            failed_attempt = {
                "attempted_level": target_level,
                "status": "rewound_for_bard",
                "thresholds_before": {
                    item: threshold + 1000 for item in STATS
                },
                "state_after": {"bard_boosts": zero_boosts},
                "learned_skills": ["Blaze"],
                "unavailable_skills": [acquired_skill],
            }
            completed_without_acquisition = {
                "attempted_level": target_level + 1,
                "status": "completed",
                "thresholds_before": {
                    item: threshold + 1000 for item in STATS
                },
                "state_after": {"bard_boosts": zero_boosts},
                "learned_skills": [],
                "unavailable_skills": [],
            }
            successful_retry = {
                "attempted_level": target_level,
                "status": "completed",
                "thresholds_before": thresholds,
                "state_after": {"bard_boosts": boosts},
                "learned_skills": [acquired_skill],
                "unavailable_skills": [],
            }
            snapshots[stat] = {
                "target_level": target_level,
                "boost_order": ["hp", "hp"],
                "diagnostic": {
                    "level_events": [
                        failed_attempt,
                        completed_without_acquisition,
                        successful_retry,
                    ]
                },
            }

        result = calculate_bard_snapshot_recruitment_minimums(
            monster_data, game_data, snapshots, acquired_skill
        )

        self.assertTrue(result["success"], result["reason"])
        for stat in STATS:
            self.assertEqual(
                result["minimum_stats"][stat], expected_minimums[stat]
            )
            self.assertEqual(
                result["stat_details"][stat]["limiting_checks"][0]["level"],
                target_level,
            )
            self.assertEqual(
                result["stat_details"][stat]["limiting_checks"][0]["bard_bonus"],
                1,
            )

    def test_target_skill_calculation_ignores_unrelated_chain_thresholds(self):
        game_data = load_game_data()
        monster_data = get_monster_data("Dragon", "39-58", game_data)
        snapshots = {}
        expected = {}

        target_chain_skills = ("HealMore", "HealAll")
        for index, stat in enumerate(STATS):
            target_level = 35 + index
            lower_bound = (
                monster_data.starting_stats[stat]
                if stat == "agl"
                else apply_stat_variance(monster_data.starting_stats[stat], 80)
            )
            events = []
            requirements = []

            for skill_index, skill in enumerate(target_chain_skills):
                requirement = game_data.skills[skill][stat]
                if requirement <= 0:
                    continue
                check_level = target_level + skill_index
                bard_bonus = skill_index * 20
                boosts = {item: 0 for item in STATS}
                boosts[stat] = bard_bonus
                events.append({
                    "attempted_level": check_level - 1,
                    "status": "rewound_for_bard",
                    "thresholds_before": {
                        item: 9999 for item in STATS
                    },
                    "state_after": {
                        "bard_boosts": {item: 0 for item in STATS}
                    },
                    "learned_skills": [],
                    "unavailable_skills": [skill]
                })
                events.append({
                    "attempted_level": check_level,
                    "status": "completed",
                    "thresholds_before": {
                        item: 9999 for item in STATS
                    },
                    "state_after": {"bard_boosts": boosts},
                    "learned_skills": [skill],
                    "unavailable_skills": ["WhiteFire"]
                })
                requirements.append(
                    requirement
                    - get_cumulative_growth(
                        monster_data, game_data, stat, check_level
                    )
                    - bard_bonus
                )

            snapshots[stat] = {
                "target_level": target_level,
                "boost_order": [],
                "diagnostic": {"level_events": events}
            }
            expected[stat] = max(
                lower_bound,
                max(requirements, default=lower_bound)
            )

        result = calculate_bard_snapshot_recruitment_minimums(
            monster_data, game_data, snapshots, "HealAll"
        )

        self.assertTrue(result["success"], result["reason"])
        self.assertEqual(result["target_chain"], ["Heal", "HealMore", "HealAll"])
        self.assertEqual(result["minimum_stats"], expected)


    def test_recruitment_profile_replay_uses_selected_growth_variance(self):
        game_data = load_game_data()
        monster_data = get_monster_data("LizardFly", "1-18", game_data)

        class FakeCandidate:
            def __init__(self):
                self.level = 19
                self.data = SimpleNamespace(max_level=20)
                self.known_skills = []
                self.possible_skills = []
                self.pending_skills = []

        fake = FakeCandidate()
        replay = {
            "success": True,
            "visits": 0,
            "final_level": 20,
            "boost_order": [],
            "boost_totals": {stat: 0 for stat in STATS},
            "diagnostic": {"final_known_skills": []}
        }

        with patch(
            "bard_analysis.Monster",
            return_value=fake
        ) as constructor, patch(
            "bard_analysis.run_bard_iteration",
            return_value=replay
        ):
            result = _run_bard_recruitment_profile(
                monster_data,
                game_data,
                20,
                None,
                monster_data.starting_stats.copy(),
                0,
                variance=80
            )

        self.assertTrue(result["success"])
        constructor.assert_called_once_with(
            monster_data, game_data, variance=80
        )

    def test_candidate_replay_restricts_pending_skills_to_target_chain(self):
        game_data = load_game_data()
        monster_data = get_monster_data("Dragon", "39-58", game_data)
        captured = {}

        def fake_iteration(candidate, target_level):
            captured["pending"] = candidate.pending_skills.copy()
            captured["possible"] = candidate.possible_skills.copy()
            return {
                "success": True,
                "visits": 0,
                "final_level": target_level,
                "boost_order": [],
                "boost_totals": {stat: 0 for stat in STATS},
                "reason": None,
                "diagnostic": {
                    "final_known_skills": candidate.known_skills + ["HealAll"]
                }
            }

        with patch(
            "bard_analysis.run_bard_iteration",
            side_effect=fake_iteration
        ):
            result = _run_bard_recruitment_profile(
                monster_data,
                game_data,
                22,
                "HealAll",
                monster_data.starting_stats.copy(),
                10
            )

        self.assertTrue(result["success"])
        self.assertTrue(captured["pending"])
        self.assertTrue(
            all(
                skill in {"Heal", "HealMore", "HealAll"}
                for skill in captured["pending"]
            )
        )
        self.assertNotIn("WhiteFire", captured["possible"])

    def test_validates_combined_profile_at_each_snapshot_level_and_minus_one(self):
        game_data = load_game_data()
        monster_data = get_monster_data("LizardFly", "1-18", game_data)
        snapshots = {
            stat: {
                "target_level": 12 + (index % 3),
                "boost_order": ["hp"] * (index + 1),
                "diagnostic": {}
            }
            for index, stat in enumerate(STATS)
        }
        minimum_stats = {
            stat: monster_data.starting_stats[stat]
            for stat in STATS
        }
        calls = []

        def fake_profile(
                monster_data_arg, game_data_arg, target_level, target_skill,
                candidate_stats, visit_limit):
            calls.append((target_level, candidate_stats.copy(), visit_limit))
            return {"success": len(calls) <= 3}

        with patch(
            "bard_analysis._run_bard_recruitment_profile",
            side_effect=fake_profile
        ):
            result = validate_bard_snapshot_recruitment_minimums(
                monster_data,
                game_data,
                "HealAll",
                snapshots,
                minimum_stats
            )

        self.assertTrue(result["success"])
        self.assertTrue(result["combined_success"])
        self.assertTrue(result["each_minus_one_fails"])
        self.assertEqual(
            list(result["combined_checks"]),
            [12, 13, 14]
        )
        self.assertEqual(len(result["minus_one_checks"]), len(STATS))
        self.assertEqual(len(calls), 3 + len(STATS) * 3)

        for index, stat in enumerate(STATS):
            stat_calls = calls[3 + index * 3: 3 + (index + 1) * 3]
            self.assertEqual(
                [call[0] for call in stat_calls], [12, 13, 14]
            )
            for target_level, candidate_stats, visit_limit in stat_calls:
                self.assertEqual(
                    candidate_stats[stat], minimum_stats[stat] - 1
                )
                self.assertEqual(visit_limit, target_level - 11)

    def test_refinement_adjusts_and_then_minimizes_combined_profile(self):
        game_data = load_game_data()
        monster_data = get_monster_data("LizardFly", "1-18", game_data)
        lower = {
            stat: (
                monster_data.starting_stats[stat]
                if stat == "agl"
                else apply_stat_variance(monster_data.starting_stats[stat], 80)
            )
            for stat in STATS
        }

        def fake_evaluate(
                monster_data_arg, game_data_arg, target_skill,
                minimum_snapshots, candidate_stats):
            hp_short = max(0, lower["hp"] + 1 - candidate_stats["hp"])
            mp_short = max(0, lower["mp"] + 1 - candidate_stats["mp"])
            score = hp_short + mp_short
            return {
                "success": score == 0,
                "score": score,
                "combined_checks": {}
            }

        with patch(
            "bard_analysis._evaluate_bard_snapshot_profile",
            side_effect=fake_evaluate
        ):
            result = refine_bard_snapshot_recruitment_minimums(
                monster_data, game_data, "TestSkill", {}, lower
            )

        self.assertTrue(result["success"])
        self.assertEqual(result["minimum_stats"]["hp"], lower["hp"] + 1)
        self.assertEqual(result["minimum_stats"]["mp"], lower["mp"] + 1)
        for stat in ("atk", "def", "agl", "int"):
            self.assertEqual(result["minimum_stats"][stat], lower[stat])

    def test_orchestrator_calculates_then_validates(self):
        game_data = load_game_data()
        monster_data = get_monster_data("LizardFly", "1-18", game_data)
        snapshots = {"snapshot": "data"}
        calculation = {
            "success": True,
            "minimum_stats": {stat: 1 for stat in STATS}
        }
        validation = {
            "success": True,
            "combined_success": True,
            "each_minus_one_fails": True
        }

        refinement = {
            "success": True,
            "minimum_stats": {stat: 2 for stat in STATS}
        }

        with patch(
            "bard_analysis.calculate_bard_snapshot_recruitment_minimums",
            return_value=calculation
        ) as calculate, patch(
            "bard_analysis.refine_bard_snapshot_recruitment_minimums",
            return_value=refinement
        ) as refine, patch(
            "bard_analysis.validate_bard_snapshot_recruitment_minimums",
            return_value=validation
        ) as validate:
            result = analyze_bard_snapshot_recruitment_minimums(
                monster_data, game_data, "HealAll", snapshots
            )

        self.assertTrue(result["success"])
        self.assertEqual(result["minimum_stats"], refinement["minimum_stats"])
        calculate.assert_called_once_with(
            monster_data, game_data, snapshots, "HealAll"
        )
        refine.assert_called_once_with(
            monster_data,
            game_data,
            "HealAll",
            snapshots,
            calculation["minimum_stats"]
        )
        validate.assert_called_once_with(
            monster_data,
            game_data,
            "HealAll",
            snapshots,
            refinement["minimum_stats"]
        )

    def test_successful_result_without_diagnostic_is_skipped(self):
        snapshots = {}
        result = {
            "success": True,
            "target_level": 21,
            "boost_order": [],
            "boost_totals": {stat: 0 for stat in STATS},
        }

        update_minimum_bard_snapshots(snapshots, result)

        self.assertEqual(snapshots, {})

    def test_failed_iteration_does_not_replace_snapshot(self):
        snapshots = {}
        update_minimum_bard_snapshots(
            snapshots,
            make_result(21, {"hp": 2})
        )
        update_minimum_bard_snapshots(
            snapshots,
            make_result(22, {"hp": 0}, success=False)
        )

        self.assertEqual(snapshots["hp"]["target_level"], 21)
        self.assertEqual(snapshots["hp"]["boost_count"], 2)


if __name__ == "__main__":
    unittest.main()
