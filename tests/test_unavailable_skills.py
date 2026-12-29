
import unittest

import monster_block_generator as mbg


class TestUnavailableSkills(unittest.TestCase):

    def make_analysis(self, shared=None, scenarios=None):
        monster = mbg.MonsterData(
            name="Test",
            family="Beast",
            max_level=38,
            exp_growth=0,
            growth_values={},
            natural_skills=[],
            resistances={},
            pool="19-38",
            recruitment_level=1,
            starting_stats={},
            innate_skills=[],
        )

        return mbg.MonsterAnalysis(
            monster=monster,
            shared_skills=shared if shared is not None else {80: {}, 100: {}},
            scenarios=scenarios if scenarios is not None else {},
        )

    def test_skill_learned_in_any_scenario_is_not_unavailable(self):
        analysis = self.make_analysis(
            scenarios={
                "scenario_1": mbg.SkillScenario(
                    max_level=36,
                    starting_stat_percentage=80,
                    learned_skills={"Fire": 12},
                ),
                "scenario_2": mbg.SkillScenario(
                    max_level=40,
                    starting_stat_percentage=100,
                    learned_skills={},
                ),
            }
        )

        result = mbg.get_unavailable_skills(analysis, ["Fire"])

        self.assertEqual(result, [])

    def test_shared_skill_is_not_unavailable(self):
        analysis = self.make_analysis(
            shared={
                80: {"Fire": 12},
                100: {},
            }
        )

        result = mbg.get_unavailable_skills(analysis, ["Fire"])

        self.assertEqual(result, [])

    def test_skill_never_learned_is_unavailable(self):
        analysis = self.make_analysis()

        result = mbg.get_unavailable_skills(analysis, ["Fire"])

        self.assertEqual(result, ["Fire"])

    def test_unlearned_upgrade_is_unavailable_when_base_is_learned(self):
        analysis = self.make_analysis(
            shared={
                80: {"TailWind": 10},
                100: {"TailWind": 10},
            }
        )

        result = mbg.get_unavailable_skills(
            analysis,
            ["TailWind", "StormWind"],
        )

        self.assertEqual(result, ["StormWind"])

    def test_possible_combo_that_is_never_learned_is_unavailable(self):
        monster = mbg.MonsterData(
            name="Test",
            family="Beast",
            max_level=38,
            exp_growth=0,
            growth_values={},
            natural_skills=["Fire", "Wind"],
            resistances={},
            pool="19-38",
            recruitment_level=1,
            starting_stats={},
            innate_skills=[],
        )
        game_data = mbg.GameData(
            combos={"Storm": ["Fire", "Wind"]}
        )

        possible_skills = mbg.get_possible_skills(monster, game_data)
        analysis = self.make_analysis()

        self.assertEqual(
            mbg.get_unavailable_skills(analysis, possible_skills),
            ["Fire", "Wind", "Storm"],
        )

    def test_combo_with_impossible_prerequisite_is_not_a_candidate(self):
        monster = mbg.MonsterData(
            name="Test",
            family="Beast",
            max_level=38,
            exp_growth=0,
            growth_values={},
            natural_skills=[],
            resistances={},
            pool="19-38",
            recruitment_level=1,
            starting_stats={},
            innate_skills=["Fire"],
        )
        game_data = mbg.GameData(
            combos={"Storm": ["Fire", "Wind"]}
        )

        possible_skills = mbg.get_possible_skills(monster, game_data)

        self.assertEqual(possible_skills, ["Fire"])

    def test_nested_combo_is_possible_when_all_prerequisites_are_possible(self):
        monster = mbg.MonsterData(
            name="Test",
            family="Beast",
            max_level=38,
            exp_growth=0,
            growth_values={},
            natural_skills=["Fire", "Wind"],
            resistances={},
            pool="19-38",
            recruitment_level=1,
            starting_stats={},
            innate_skills=[],
        )
        game_data = mbg.GameData(
            combos={
                "Storm": ["Fire", "Wind"],
                "Rain": ["Storm", "Wind"],
            }
        )

        possible_skills = mbg.get_possible_skills(monster, game_data)

        self.assertEqual(
            possible_skills,
            ["Fire", "Wind", "Storm", "Rain"],
        )


if __name__ == "__main__":
    unittest.main()
