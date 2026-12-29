import unittest

from monster_block_generator import (
    apply_stat_variance,
    create_monster,
    load_game_data,
)


class TestRomExactStatVariance(unittest.TestCase):

    def test_lower_endpoint_uses_205_over_256_integer_arithmetic(self):
        cases = (
            (1, 0),
            (100, 80),
            (255, 204),
            (256, 205),
            (999, 799),
            (1000, 800),
        )
        for starting_value, expected in cases:
            with self.subTest(starting_value=starting_value):
                self.assertEqual(
                    apply_stat_variance(starting_value, 80),
                    expected,
                )

    def test_upper_endpoint_is_exactly_256_over_256(self):
        for starting_value in (1, 100, 255, 256, 999, 1000):
            with self.subTest(starting_value=starting_value):
                self.assertEqual(
                    apply_stat_variance(starting_value, 100),
                    starting_value,
                )

    def test_monster_creation_applies_variance_to_five_stats_but_not_agl(self):
        game_data = load_game_data()
        monster = create_monster(
            "LizardFly",
            "1-18",
            game_data,
            variance=80,
        )

        for stat in ("hp", "mp", "atk", "def", "int"):
            with self.subTest(stat=stat):
                self.assertEqual(
                    monster.stats[stat],
                    monster.data.starting_stats[stat] * 205 // 256,
                )

        self.assertEqual(
            monster.stats["agl"],
            monster.data.starting_stats["agl"],
        )


if __name__ == "__main__":
    unittest.main()
