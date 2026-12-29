
import unittest

import monster_block_generator as mbg


class ComboPrerequisiteRegressionTests(unittest.TestCase):

    def setUp(self):
        self.game_data = mbg.GameData(
            skills={
                "SkillA": {
                    "level": 1,
                    "hp": 0, "mp": 0, "atk": 0,
                    "def": 0, "agl": 0, "int": 0
                },
                "SkillB": {
                    "level": 1,
                    "hp": 0, "mp": 0, "atk": 0,
                    "def": 0, "agl": 0, "int": 0
                },
                "ComboSkill": {
                    "level": 1,
                    "hp": 0, "mp": 0, "atk": 0,
                    "def": 0, "agl": 0, "int": 0
                }
            },
            combos={
                "ComboSkill": ["SkillA", "SkillB"]
            }
        )

        self.game_data.growths_by_level = {
            level: {growth: 0 for growth in range(32)}
            for level in range(1, 12)
        }

        self.monster_data = mbg.MonsterData(
            name="TestMon",
            family="Slime",
            max_level=10,
            exp_growth=10,
            growth_values={
                "hp": 0, "mp": 0, "atk": 0,
                "def": 0, "agl": 0, "int": 0
            },
            natural_skills=[],
            resistances={},
            pool="1-18",
            recruitment_level=1,
            starting_stats={
                "hp": 100, "mp": 100, "atk": 100,
                "def": 100, "agl": 100, "int": 100
            },
            innate_skills=["SkillA", "SkillB"]
        )

    def test_combo_not_learned_with_missing_prerequisite(self):
        self.monster_data.innate_skills = ["SkillA"]
        self.monster_data.innate_skills = ["SkillA"]
        self.monster_data.natural_skills = ["SkillB"]
        self.game_data.skills["SkillB"]["level"] = 2

        monster = mbg.Monster(self.monster_data, self.game_data)

        self.assertNotIn("ComboSkill", monster.pending_skills)
        self.assertNotIn("SkillB", monster.known_skills)

        monster.check_skill_acquisition()

        self.assertNotIn("ComboSkill", monster.known_skills)
        self.assertNotIn("ComboSkill", monster.pending_skills)

    def test_combo_learned_when_all_prerequisites_are_known(self):
        monster = mbg.Monster(
            self.monster_data,
            self.game_data
        )

        monster.level_up()

        self.assertIn("ComboSkill", monster.known_skills)
        self.assertNotIn("ComboSkill", monster.pending_skills)

    def test_combo_waits_until_next_level_up_for_new_prerequisite(self):
        monster_data = self.monster_data
        monster_data.innate_skills = ["SkillA"]
        monster_data.natural_skills = ["SkillB"]

        monster = mbg.Monster(monster_data, self.game_data)

        # SkillB is learned on this level-up. The combo is not yet pending
        # because eligibility is evaluated before skill acquisition.
        monster.level_up()

        self.assertIn("SkillB", monster.known_skills)
        self.assertNotIn("ComboSkill", monster.known_skills)
        self.assertNotIn("ComboSkill", monster.pending_skills)

        # It enters pending and can be learned on the following level-up.
        monster.level_up()

        self.assertIn("ComboSkill", monster.known_skills)
        self.assertNotIn("ComboSkill", monster.pending_skills)


    def test_base_skill_enters_pending_when_level_requirement_is_reached(self):
        self.monster_data.innate_skills = ["SkillA"]
        self.monster_data.natural_skills = ["SkillB"]
        self.game_data.skills["SkillB"]["level"] = 2
        self.game_data.skills["SkillB"]["int"] = 999

        monster = mbg.Monster(self.monster_data, self.game_data)

        self.assertNotIn("SkillB", monster.pending_skills)
        monster.level_up()

        self.assertIn("SkillB", monster.pending_skills)
        self.assertNotIn("SkillB", monster.known_skills)

    def test_upgrade_enters_pending_after_prerequisite_is_known(self):
        self.game_data.skills["UpgradeSkill"] = {
            "level": 1,
            "hp": 0, "mp": 0, "atk": 0,
            "def": 0, "agl": 0, "int": 999
        }
        self.game_data.upgrades["SkillA"] = "UpgradeSkill"

        monster = mbg.Monster(self.monster_data, self.game_data)

        self.assertIn("UpgradeSkill", monster.pending_skills)
        self.assertNotIn("UpgradeSkill", monster.known_skills)

    def test_metaly_pending_skills_exclude_skills_beyond_ml_plus_two(self):
        game_data = mbg.load_game_data()
        monster = mbg.create_monster(
            "Metaly", "39-58", game_data, variance=100
        )
        boosts = {stat: 1000 for stat in mbg.STATS}

        while monster.level < monster.data.max_level + 2:
            self.assertTrue(monster.level_up(stat_bonuses=boosts))

        for skill in ("Blazemost", "Blizzard", "Defeat"):
            self.assertIn(skill, monster.possible_skills)
            self.assertNotIn(skill, monster.pending_skills)
            self.assertNotIn(skill, monster.known_skills)



if __name__ == "__main__":
    unittest.main(verbosity=2)
