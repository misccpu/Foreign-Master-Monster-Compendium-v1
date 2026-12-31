import unittest

import monster_block_generator as mbg


class SkillThresholdSimulationTests(unittest.TestCase):
    def setUp(self):
        self.game_data = mbg.GameData(
            skills={
                "TestSkill": {
                    "level": 1,
                    "hp": 85,
                    "mp": 85,
                    "atk": 0,
                    "def": 0,
                    "agl": 0,
                    "int": 0,
                }
            }
        )
        self.game_data.growths_by_level = {
            level: {growth: 0 for growth in range(32)}
            for level in range(1, 15)
        }
        self.monster_data = mbg.MonsterData(
            name="TestMon",
            family="Slime",
            max_level=12,
            exp_growth=10,
            growth_values={stat: 0 for stat in mbg.STATS},
            natural_skills=["TestSkill"],
            resistances={},
            pool="1-18",
            recruitment_level=1,
            starting_stats={stat: 100 for stat in mbg.STATS},
            innate_skills=[],
        )

    def test_finds_lowest_recruitment_value_that_meets_requirement(self):
        minimum = mbg.find_minimum_recruitment_stat(
            self.monster_data,
            self.game_data,
            "TestSkill",
            "hp",
            2,
        )

        self.assertEqual(minimum, 85)

    def test_returns_80_percent_endpoint_when_it_is_sufficient(self):
        self.game_data.skills["TestSkill"]["hp"] = 70

        minimum = mbg.find_minimum_recruitment_stat(
            self.monster_data,
            self.game_data,
            "TestSkill",
            "hp",
            2,
        )

        self.assertEqual(minimum, 80)

    def test_agility_search_uses_full_starting_value(self):
        self.game_data.skills["TestSkill"]["agl"] = 90

        minimum = mbg.find_minimum_recruitment_stat(
            self.monster_data,
            self.game_data,
            "TestSkill",
            "agl",
            2,
        )

        self.assertEqual(minimum, 100)

    def test_combined_validator_rejects_insufficient_stat_set(self):
        valid = mbg.validate_combined_minimums(
            self.monster_data,
            self.game_data,
            "TestSkill",
            2,
            {"hp": 84, "mp": 100},
        )

        self.assertFalse(valid)

    def test_identical_thresholds_are_consolidated_across_max_levels(self):
        scenarios = {
            (10, 80): mbg.SkillScenario(
                max_level=10,
                starting_stat_percentage=80,
                learned_skills={"TestSkill": 3},
            ),
            (10, 100): mbg.SkillScenario(
                max_level=10,
                starting_stat_percentage=100,
                learned_skills={"TestSkill": 2},
            ),
            (12, 80): mbg.SkillScenario(
                max_level=12,
                starting_stat_percentage=80,
                learned_skills={"TestSkill": 3},
            ),
            (12, 100): mbg.SkillScenario(
                max_level=12,
                starting_stat_percentage=100,
                learned_skills={"TestSkill": 2},
            ),
        }

        thresholds = mbg.create_skill_thresholds(
            self.monster_data,
            self.game_data,
            scenarios,
        )

        self.assertEqual(len(thresholds), 1)
        self.assertEqual(thresholds[0].skill, "TestSkill")
        self.assertEqual(thresholds[0].acquisition_level, 2)
        self.assertEqual(thresholds[0].minimum_stats, {"hp": 85, "mp": 85})
        self.assertEqual(thresholds[0].max_levels, [10, 12])


    def test_chart_displays_calculated_threshold_level_with_question_mark(self):
        chart_data = {
            "TestSkill": {
                "pre_branch": {100: None, 80: None},
                "scenarios": {
                    10: {100: 2, 80: None},
                    12: {100: 2, 80: None},
                    14: {100: 4, 80: None},
                },
            }
        }

        rows = mbg.get_skill_chain_chart_data(
            chart_data,
            [["TestSkill"]],
            set(),
            {"TestSkill": {10: 2, 12: 2}},
        )

        self.assertEqual(rows[0]["scenarios"][10][80], ["2?"])
        self.assertEqual(rows[0]["scenarios"][12][80], ["2?"])
        self.assertEqual(rows[0]["scenarios"][14][80], [None])





if __name__ == "__main__":
    unittest.main(verbosity=2)
