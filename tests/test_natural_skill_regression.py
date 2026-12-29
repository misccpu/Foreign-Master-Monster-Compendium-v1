import unittest

import monster_block_generator as mbg


class NaturalSkillRegressionTests(unittest.TestCase):

    # Expected acquisition levels at 100% and 80% starting stats.
    TEST_CASES = [
        ("CactiBall", "Paralyze", 18, 19),
        ("DarkEye", "PalsyAir", 29, 30),
        ("Gasgon", "Farewell", 36, 36),
        ("MistyWing", "EerieLite", 19, 21),
        ("Reaper", "EerieLite", 16, 16),
        ("Snapper", "RainSlash", 35, 35),
    ]

    @classmethod
    def setUpClass(cls):
        cls.game_data = mbg.load_game_data()
        cls.pool = "1-18"

    def test_natural_skill_acquisition(self):
        for name, skill, expected_100, expected_80 in self.TEST_CASES:
            with self.subTest(monster=name, variance=100):
                self.check_acquisition(
                    name, skill, 100, expected_100
                )

            with self.subTest(monster=name, variance=80):
                self.check_acquisition(
                    name, skill, 80, expected_80
                )

    def check_acquisition(self, name, skill, variance, expected_level):
        monster_data = mbg.get_monster_data(
            name, self.pool, self.game_data
        )

        monster = mbg.Monster(
            monster_data,
            self.game_data,
            variance=variance
        )

        # Confirm Monster has its own natural-skills list.
        self.assertIn(skill, monster.natural_skills)

        # A natural skill should not need its combo prerequisites.
        combo_prerequisites = self.game_data.combos.get(skill)
        if combo_prerequisites:
            self.assertTrue(
                any(
                    prerequisite not in monster.known_skills
                    for prerequisite in combo_prerequisites
                ),
                "{} unexpectedly starts with every combo prerequisite."
                .format(name)
            )

        # Simulate level-ups until the skill is learned.
        while (
            skill not in monster.known_skills
            and monster.level < monster.data.max_level + 2
        ):
            monster.level_up()

        acquisition = next(
            (
                history["level"]
                for history in monster.level_history
                if skill in history["learned_skills"]
            ),
            None
        )

        self.assertIsNotNone(
            acquisition,
            "{} did not learn {} at {}% variance."
            .format(name, skill, variance)
        )

        self.assertEqual(
            acquisition,
            expected_level,
            "{} learned {} at Lv. {}, expected Lv. {}."
            .format(name, skill, acquisition, expected_level)
        )


if __name__ == "__main__":
    unittest.main(verbosity=2)
