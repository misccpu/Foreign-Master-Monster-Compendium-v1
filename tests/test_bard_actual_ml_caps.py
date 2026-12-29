import unittest
from unittest.mock import patch

import bard_analysis as bard
from scripts.export_full_bard_analysis import scan_natural_progression_to_level
from monster_block_generator import (
    create_monster,
    get_monster_data,
    load_game_data,
)
from bard_analysis import run_bard_iteration


class TestActualMaximumLevelCaps(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.game_data = load_game_data()

    def test_natural_scan_stops_at_each_requested_actual_ml(self):
        for name, pool, recruitment_level in (
            ("AgDevil", "1-18", 5),
            ("Gismo", "39-58", 21),
        ):
            monster_data = self.game_data.foreign_master_monsters[name]
            nominal_ml = int(self.game_data.monsters[name]["maxlevel"])

            for offset in (-2, -1, 0, 1, 2):
                actual_ml = nominal_ml + offset
                for variance in (80, 100):
                    with self.subTest(
                        name=name,
                        actual_ml=actual_ml,
                        variance=variance,
                    ):
                        monster = create_monster(
                            name,
                            pool,
                            self.game_data,
                            variance=variance,
                            recruitment_level=recruitment_level,
                        )
                        capped, state, first_miss, progression = (
                            scan_natural_progression_to_level(
                                monster, actual_ml
                            )
                        )

                        self.assertEqual(capped.level, actual_ml)
                        self.assertEqual(
                            progression[-1]["level"]
                            if progression else recruitment_level,
                            actual_ml,
                        )
                        self.assertEqual(
                            len(progression),
                            actual_ml - recruitment_level,
                        )
                        self.assertEqual(state["stats"], capped.stats)
                        self.assertLessEqual(
                            capped.level,
                            actual_ml,
                        )

    def test_gismo_final_upgrades_are_targeted_when_prerequisites_unlock_at_cap(self):
        from bard_analysis import get_bard_target_chains

        monster = create_monster(
            "Gismo",
            "39-58",
            self.game_data,
            variance=100,
            recruitment_level=21,
        )
        actual_ml = 42
        while monster.level < actual_ml:
            self.assertTrue(monster.level_up())

        target_chains = get_bard_target_chains(
            monster,
            actual_max_level=actual_ml,
        )
        targeted_skills = {
            skill for chain in target_chains for skill in chain
        }

        self.assertIn("WhiteFire", targeted_skills)
        self.assertIn("WhiteAir", targeted_skills)

    def test_actual_ml_export_retains_diagnostics_only_for_best_sessions(self):
        from scripts.export_actual_ml_bard_analysis import (
            compact_endpoint_for_recruitment,
        )

        endpoint = {
            "iterations": [
                {
                    "target_level": 10,
                    "visits": 5,
                    "final_pending_skills": [],
                    "diagnostic": {"session": 10},
                },
                {
                    "target_level": 11,
                    "visits": 3,
                    "final_pending_skills": [],
                    "diagnostic": {"session": 11},
                },
                {
                    "target_level": 12,
                    "visits": 3,
                    "final_pending_skills": [],
                    "diagnostic": {"session": 12},
                },
                {
                    "target_level": 13,
                    "visits": 2,
                    "final_pending_skills": ["Unresolved"],
                    "diagnostic": {"session": 13},
                },
            ]
        }

        compact = compact_endpoint_for_recruitment(endpoint)
        iterations = compact["iterations"]

        self.assertEqual(compact["minimum_visit_target_levels"], [11, 12])
        self.assertFalse(iterations[0]["diagnostic_retained"])
        self.assertTrue(iterations[1]["diagnostic_retained"])
        self.assertTrue(iterations[2]["diagnostic_retained"])
        self.assertFalse(iterations[3]["diagnostic_retained"])
        self.assertNotIn("diagnostic", iterations[0])
        self.assertNotIn("diagnostic", iterations[3])

    def test_recruitment_profile_replay_receives_actual_ml_cap(self):
        monster_data = get_monster_data(
            "Gismo", "39-58", self.game_data, recruitment_level=21
        )
        actual_ml = 38
        mock_result = {
            "success": True,
            "final_level": actual_ml,
            "visits": 0,
            "boost_order": [],
            "boost_totals": {stat: 0 for stat in bard.STATS},
            "diagnostic": {
                "final_known_skills": [],
                "final_pending_skills": [],
            },
            "reason": None,
        }

        with patch.object(
                bard, "run_bard_iteration", return_value=mock_result
        ) as run_iteration:
            result = bard._run_bard_recruitment_profile(
                monster_data,
                self.game_data,
                actual_ml,
                None,
                monster_data.starting_stats.copy(),
                0,
                variance=100,
                actual_max_level=actual_ml,
            )

        self.assertTrue(result["success"])
        self.assertEqual(
            run_iteration.call_args.kwargs["actual_max_level"],
            actual_ml,
        )

    def test_recruitment_above_actual_ml_produces_no_level_ups(self):
        from scripts.export_full_bard_analysis import analyze_entry

        name = "Metaly"
        pool = "79-98"
        recruitment_level = 30
        nominal_ml = int(self.game_data.monsters[name]["maxlevel"])
        actual_ml = nominal_ml - 2

        monster = create_monster(
            name,
            pool,
            self.game_data,
            variance=100,
            recruitment_level=recruitment_level,
        )
        capped, state, first_miss, progression = (
            scan_natural_progression_to_level(monster, actual_ml)
        )

        self.assertEqual(capped.level, recruitment_level)
        self.assertEqual(state["stats"], capped.stats)
        self.assertIsNone(first_miss)
        self.assertEqual(progression, [])

        result = analyze_entry(
            self.game_data,
            name,
            pool,
            recruitment_level,
            100,
            actual_max_level=actual_ml,
        )
        self.assertTrue(result["bard_success"])
        self.assertEqual(result["iteration_count"], 0)
        self.assertEqual(result["total_visits"], 0)

    def test_bard_iteration_never_exceeds_explicit_actual_ml_cap(self):
        name = "Gismo"
        pool = "39-58"
        recruitment_level = 21
        nominal_ml = int(self.game_data.monsters[name]["maxlevel"])

        for offset in (-2, -1, 0, 1, 2):
            actual_ml = nominal_ml + offset
            with self.subTest(actual_ml=actual_ml):
                monster = create_monster(
                    name,
                    pool,
                    self.game_data,
                    variance=100,
                    recruitment_level=recruitment_level,
                )
                while monster.level < actual_ml - 1:
                    self.assertTrue(monster.level_up())

                result = run_bard_iteration(
                    monster,
                    actual_ml,
                    actual_max_level=actual_ml,
                )
                self.assertLessEqual(result["final_level"], actual_ml)
                self.assertEqual(result["final_level"], actual_ml)


if __name__ == "__main__":
    unittest.main()
