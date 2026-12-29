import unittest

from monster_block_generator import (
    create_monster,
    generate_monster_block,
    get_monster_data,
    load_game_data,
)


class TestForeignMasterEntryIdentity(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.game_data = load_game_data()

    def test_bombcrag_same_pool_entries_are_selected_by_recruitment_level(self):
        level_39 = get_monster_data(
            "BombCrag", "99-118", self.game_data, recruitment_level=39
        )
        level_40 = get_monster_data(
            "BombCrag", "99-118", self.game_data, recruitment_level=40
        )

        self.assertEqual(level_39.recruitment_level, 39)
        self.assertEqual(level_40.recruitment_level, 40)
        self.assertNotEqual(level_39.starting_stats, level_40.starting_stats)
        self.assertEqual(level_39.innate_skills, ["VacuSlash", "Surge", "MouthShut"])
        self.assertEqual(level_40.innate_skills, ["Transform", "PalsyAir", "BigTrip"])

    def test_balzak_entries_are_selected_by_pool_and_level(self):
        lower_pool = get_monster_data(
            "Balzak", "119-138", self.game_data, recruitment_level=33
        )
        upper_pool = get_monster_data(
            "Balzak", "139+", self.game_data, recruitment_level=33
        )

        self.assertEqual(lower_pool.starting_stats["hp"], 330)
        self.assertEqual(upper_pool.starting_stats["hp"], 380)
        self.assertEqual(lower_pool.innate_skills[0], "SleepAll")
        self.assertEqual(upper_pool.innate_skills[0], "Thordain")

    def test_ambiguous_same_name_and_pool_requires_recruitment_level(self):
        with self.assertRaisesRegex(
            ValueError, "Specify recruitment_level"
        ):
            get_monster_data(
                "BombCrag", "99-118", self.game_data
            )

    def test_overlevel_metaly_generates_innate_only_block(self):
        monster_data = get_monster_data(
            "Metaly", "79-98", self.game_data, recruitment_level=30
        )

        self.assertEqual(monster_data.max_level, 20)
        self.assertEqual(monster_data.recruitment_level, 30)

        block = generate_monster_block(monster_data, self.game_data)

        self.assertIn("Metaly Lv. 30/20+", block)
        self.assertNotIn("Innate Skills:", block)
        self.assertIn("Heal", block)
        self.assertTrue(block.isascii())

    def test_create_monster_preserves_exact_duplicate_pool_entry(self):
        monster = create_monster(
            "BombCrag",
            "99-118",
            self.game_data,
            recruitment_level=40
        )

        self.assertEqual(monster.data.recruitment_level, 40)
        self.assertEqual(monster.data.starting_stats["hp"], 260)

    def test_phoenix_entries_retain_each_recruitment_level(self):
        expected = {
            "19-38": (12, 50),
            "39-58": (20, 81),
            "59-78": (26, 110),
            "99-118": (40, 181),
        }

        for pool, (level, hp) in expected.items():
            with self.subTest(pool=pool):
                monster_data = get_monster_data(
                    "Phoenix", pool, self.game_data, recruitment_level=level
                )
                self.assertEqual(monster_data.recruitment_level, level)
                self.assertEqual(monster_data.starting_stats["hp"], hp)


if __name__ == "__main__":
    unittest.main()
