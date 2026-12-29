import unittest

import monster_block_generator as mbg


class PreGrowthSkillCheckTests(unittest.TestCase):
    """DWM1 checks skill stats at the new level before that level's growth."""

    @staticmethod
    def make_fixture():
        monster_data = mbg.MonsterData(
            name="TestMonster",
            family="Slime",
            max_level=2,
            exp_growth=1,
            growth_values={stat: 0 for stat in mbg.STATS},
            natural_skills=["TestSkill"],
            resistances={},
            pool="test",
            recruitment_level=1,
            starting_stats={
                "hp": 9,
                "mp": 0,
                "atk": 0,
                "def": 0,
                "agl": 0,
                "int": 0,
            },
            innate_skills=[],
        )
        game_data = mbg.GameData(
            growths_by_level={
                1: {0: 9},
                2: {0: 10},
                3: {0: 11},
                4: {0: 12},
            },
            skills={
                "TestSkill": {
                    "level": 2,
                    "hp": 10,
                    "mp": 0,
                    "atk": 0,
                    "def": 0,
                    "agl": 0,
                    "int": 0,
                }
            },
        )
        return monster_data, game_data

    def test_current_level_growth_does_not_satisfy_skill_check(self):
        monster_data, game_data = self.make_fixture()
        monster = mbg.Monster(monster_data, game_data)

        self.assertTrue(monster.level_up())

        history = monster.level_history[-1]
        self.assertEqual(monster.level, 2)
        self.assertEqual(history["stats_before"]["hp"], 9)
        self.assertEqual(history["gains"]["hp"], 1)
        self.assertEqual(history["stats_after"]["hp"], 10)
        self.assertNotIn("TestSkill", history["learned_skills"])
        self.assertIn("TestSkill", history["unavailable_skills"])
        self.assertNotIn("TestSkill", monster.known_skills)

    def test_skill_is_learned_on_next_level_up(self):
        monster_data, game_data = self.make_fixture()
        monster = mbg.Monster(monster_data, game_data)

        monster.level_up()
        self.assertTrue(monster.level_up())

        history = monster.level_history[-1]
        self.assertEqual(monster.level, 3)
        self.assertEqual(history["stats_before"]["hp"], 10)
        self.assertIn("TestSkill", history["learned_skills"])
        self.assertIn("TestSkill", monster.known_skills)

    def test_all_foreign_master_ml_scenarios_capture_every_acquisition(self):
        game_data = mbg.load_game_data()
        checked_scenarios = 0

        for name, records in game_data.foreign_master_monsters.items():
            for record in records:
                monster_data = mbg.get_monster_data(
                    name,
                    record["pool"],
                    game_data,
                    recruitment_level=int(record["level"]),
                )
                valid_max_levels = mbg.get_valid_max_levels(monster_data)

                if not valid_max_levels:
                    continue

                branch_level, starting_states = (
                    mbg.create_scenario_starting_states(
                        monster_data, game_data, valid_max_levels
                    )
                )
                scenarios = mbg.create_skill_scenarios(
                    starting_states, valid_max_levels, branch_level
                )

                for (max_level, percentage), scenario in scenarios.items():
                    history_start = len(
                        starting_states[percentage].level_history
                    )
                    expected = {}

                    for event in scenario.monster_snapshot.level_history[
                            history_start:]:
                        for skill in event["learned_skills"]:
                            expected[skill] = event["level"]

                    self.assertEqual(
                        scenario.learned_skills,
                        expected,
                        "{} pool {} recruitment Lv. {} ML {} variance {}"
                        .format(
                            name,
                            record["pool"],
                            record["level"],
                            max_level,
                            percentage,
                        ),
                    )
                    self.assertEqual(
                        scenario.monster_snapshot.level,
                        max_level,
                    )
                    checked_scenarios += 1

        self.assertGreater(checked_scenarios, 0)

    def test_each_max_level_scenario_observes_correct_check_timing(self):
        monster_data, game_data = self.make_fixture()
        valid_max_levels = mbg.get_valid_max_levels(monster_data)

        self.assertEqual(valid_max_levels, [2, 3, 4])

        branch_level, starting_states = mbg.create_scenario_starting_states(
            monster_data, game_data, valid_max_levels
        )
        scenarios = mbg.create_skill_scenarios(
            starting_states, valid_max_levels, branch_level
        )

        # ML 2 ends immediately after the growth that first reaches HP 10.
        self.assertNotIn(
            "TestSkill",
            scenarios[(2, 100)].monster_snapshot.known_skills,
        )

        # ML 3 gets another check, which sees the HP gained at level 2.
        self.assertIn(
            "TestSkill",
            scenarios[(3, 100)].monster_snapshot.known_skills,
        )
        self.assertEqual(
            next(
                event["level"]
                for event in scenarios[(3, 100)].monster_snapshot.level_history
                if "TestSkill" in event["learned_skills"]
            ),
            3,
        )
        self.assertEqual(
            scenarios[(3, 100)].learned_skills,
            {"TestSkill": 3},
        )
        self.assertEqual(
            scenarios[(4, 100)].learned_skills,
            {"TestSkill": 3},
        )

        # Higher ML scenarios retain the same level-3 acquisition.
        self.assertIn(
            "TestSkill",
            scenarios[(4, 100)].monster_snapshot.known_skills,
        )


if __name__ == "__main__":
    unittest.main(verbosity=2)
