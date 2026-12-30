import unittest
from types import SimpleNamespace

import monster_block_generator as mbg


class TestBardBlockFormatting(unittest.TestCase):

    def setUp(self):
        self.monster_data = SimpleNamespace(
            name="TestMon",
            pool="1-18",
            recruitment_level=10,
            starting_stats={
                "hp": 100, "mp": 100, "atk": 100,
                "def": 100, "agl": 100, "int": 100,
            },
        )

    def make_entry(
        self, ml, direction, stats, prepare_levels, skills, visits=12,
        endpoint=None,
    ):
        return {
            "name": "TestMon",
            "pool": "1-18",
            "recruitment_level": 10,
            "actual_maximum_level": ml,
            "actual_ml_offset": ml - 40,
            "endpoint": endpoint or ("100" if direction == "minimum" else "80"),
            "visits": visits,
            "boundary_direction": direction,
            "skills": skills,
            "sessions": [
                {"prepare_level": level, "recruitment_stats": stats}
                for level in prepare_levels
            ],
        }

    @staticmethod
    def minimum_stats(**overrides):
        stats = {
            "hp": 80, "mp": 80, "atk": 80,
            "def": 80, "agl": 100, "int": 80,
        }
        stats.update(overrides)
        return stats

    @staticmethod
    def maximum_stats(**overrides):
        stats = {
            "hp": 100, "mp": 100, "atk": 100,
            "def": 100, "agl": 100, "int": 100,
        }
        stats.update(overrides)
        return stats

    def test_skill_guarantee_annotations_and_consolidated_ml_rows(self):
        self.monster_data.starting_stats["int"] = 90
        entries = [
            self.make_entry(43, "maximum", self.maximum_stats(int=66), [41],
                            ["K.O.Dance", "Imitate", "Hustle"], 64),
            self.make_entry(44, "minimum", self.minimum_stats(int=74), [42],
                            ["K.O.Dance", "Imitate"], 60),
            self.make_entry(45, "minimum", self.minimum_stats(int=74), [42],
                            ["Imitate"], 60),
            self.make_entry(46, "minimum", self.minimum_stats(int=74), [42],
                            ["Imitate"], 60),
            self.make_entry(47, "minimum", self.minimum_stats(mp=59, int=78), [45],
                            ["Imitate"], 2),
        ]
        block = mbg.format_bard_boosts(self.monster_data, entries)

        self.assertTrue(block.startswith("BARD BOOST:\n"))
        self.assertNotIn("\nML 43-47\n", block)
        self.assertIn("K.O.Dance (guaranteed ML 45)", block)
        self.assertIn("Hustle (guaranteed ML 44)", block)
        self.assertEqual(block.count("Imitate"), 1)
        self.assertIn("44-46", block)
        self.assertIn("64", block)
        self.assertIn("60", block)
        self.assertIn("2", block)
        self.assertNotIn("BOTH", block)

    def test_minimum_profile_omits_normal_lower_endpoints(self):
        entry = self.make_entry(
            40, "minimum",
            self.minimum_stats(mp=85, **{"def": 90}),
            [42, 43], ["Hustle", "K.O.Dance"],
        )
        block = mbg.format_bard_boosts(self.monster_data, [entry])

        self.assertIn("BARD BOOST:", block)
        self.assertIn("  40", block)
        self.assertIn("42-43", block)
        self.assertIn(">=", block)
        self.assertIn("85", block)
        self.assertIn("90", block)
        self.assertIn("Hustle", block)
        self.assertIn("K.O.Dance", block)
        self.assertNotIn("  80", block)

    def test_maximum_profile_omits_normal_upper_endpoints(self):
        entry = self.make_entry(
            38, "maximum",
            self.maximum_stats(mp=99, **{"def": 90}),
            [41], ["Hustle"],
        )
        block = mbg.format_bard_boosts(self.monster_data, [entry])

        self.assertIn("  38", block)
        self.assertIn("<=", block)
        self.assertIn("99", block)
        self.assertIn("90", block)
        self.assertIn("Hustle", block)

    def test_distinct_tied_profiles_remain_separate_prep_rows(self):
        first = self.make_entry(
            40, "minimum", self.minimum_stats(mp=85), [40], ["Hustle"]
        )
        second = self.make_entry(
            40, "minimum", self.minimum_stats(mp=90), [41], ["Hustle"]
        )
        block = mbg.format_bard_boosts(self.monster_data, [first, second])

        self.assertIn("40", block)
        self.assertIn("41", block)
        self.assertIn("85", block)
        self.assertIn("90", block)

    def test_empty_minimum_and_maximum_profiles_combine_with_blank_sign(self):
        minimum = self.make_entry(
            40, "minimum", self.minimum_stats(), [42, 43], ["Meditate"]
        )
        maximum = self.make_entry(
            40, "maximum", self.maximum_stats(), [42, 43], ["Meditate"]
        )
        block = mbg.format_bard_boosts(self.monster_data, [minimum, maximum])

        self.assertNotIn("BOTH", block)
        self.assertNotIn(">=", block)
        self.assertNotIn("<=", block)
        data = [line for line in block.splitlines() if "42-43" in line]
        self.assertEqual(len(data), 1)
        self.assertIn("--", data[0])

    def test_minimum_and_maximum_with_stat_constraints_stay_separate(self):
        minimum = self.make_entry(
            40, "minimum", self.minimum_stats(hp=85), [42], ["Meditate"]
        )
        maximum = self.make_entry(
            40, "maximum", self.maximum_stats(hp=95), [42], ["Meditate"]
        )
        block = mbg.format_bard_boosts(self.monster_data, [minimum, maximum])

        self.assertIn(">=", block)
        self.assertIn("<=", block)
        self.assertEqual(sum(line.count("Meditate") for line in block.splitlines()), 1)

    def test_identical_prep_rows_merge_across_consecutive_mls(self):
        entries = [
            self.make_entry(
                ml, "minimum", self.minimum_stats(mp=85),
                [42, 43], ["Hustle"],
            )
            for ml in (40, 41)
        ]
        block = mbg.format_bard_boosts(self.monster_data, entries)

        self.assertIn("40-41", block)
        self.assertEqual(sum("42-43" in line for line in block.splitlines()), 1)

    def test_different_prep_ranges_do_not_merge_across_mls(self):
        entries = [
            self.make_entry(38, "minimum", self.minimum_stats(mp=85), [56], ["Hellblast"]),
            self.make_entry(39, "minimum", self.minimum_stats(mp=85), [56, 57], ["Hellblast"]),
        ]
        block = mbg.format_bard_boosts(self.monster_data, entries)

        self.assertIn("38-39", block)
        self.assertIn("56+", block)

    def test_metal_king_style_profiles_collapse_and_keep_open_prep_tail(self):
        entries = []
        for ml in range(58, 63):
            top_prepares = list(range(56, ml - 1))
            entries.append(self.make_entry(
                ml, "minimum", self.minimum_stats(),
                top_prepares, ["Hellblast"], 8,
            ))
            entries.append(self.make_entry(
                ml, "maximum", self.maximum_stats(),
                top_prepares, ["Hellblast"], 8,
            ))
            for prepares, hp in (([55], 81), ([53, 54], 82), ([52], 83), ([50, 51], 84)):
                entries.append(self.make_entry(
                    ml, "minimum", self.minimum_stats(hp=hp),
                    prepares, ["Hellblast"], 8,
                ))

        block = mbg.format_bard_boosts(self.monster_data, entries)
        data_rows = [line for line in block.splitlines() if line.strip().startswith("58-62")]

        self.assertIn("58-62", block)
        self.assertEqual(len(data_rows), 5)
        self.assertIn("50-51", block)
        self.assertIn("53-54", block)
        self.assertIn("56+", block)
        self.assertNotIn("BOTH", block)
        self.assertNotIn(">=", "\\n".join(line for line in data_rows if "56+" in line))
        self.assertNotIn("<=", "\\n".join(line for line in data_rows if "56+" in line))

    def test_skill_guarantee_uses_first_following_ml(self):
        entries = [
            self.make_entry(20, "minimum", self.minimum_stats(), [10], ["SkillA", "SkillB"]),
            self.make_entry(22, "minimum", self.minimum_stats(), [12], ["SkillB"]),
        ]
        block = mbg.format_bard_boosts(self.monster_data, entries)

        self.assertIn("SkillA (guaranteed ML 22)", block)
        self.assertEqual(block.count("SkillB"), 1)
        self.assertNotIn("guaranteed ML", block.split("SkillB", 1)[1].split("\n", 1)[0])

    def test_no_matching_bard_data_omits_section(self):
        self.assertEqual(mbg.format_bard_boosts(self.monster_data, []), "")

    def test_prepare_levels_compress_each_consecutive_run(self):
        self.assertEqual(
            mbg.format_level_range([14, 15, 16, 17, 18, 19, 20, 21, 22, 23, 24, 25, 27]),
            "14-25, 27",
        )
        self.assertEqual(mbg.format_level_range([14, 16, 17, 20]), "14, 16-17, 20")
        self.assertEqual(mbg.format_level_range([14, 14, 15]), "14-15")

    def test_positive_visit_row_with_empty_skills_raises_contextual_error(self):
        entry = self.make_entry(
            40, "maximum", self.maximum_stats(), [14], [],
        )
        with self.assertRaisesRegex(
            ValueError,
            r"TestMon \\| pool 1-18 \\| recruitment level 10 \\| ML 40: "
            r"positive Bard visits but no Bard-attributable skills",
        ):
            mbg.format_bard_boosts(self.monster_data, [entry])

    def test_zero_visit_row_raises_contextual_error(self):
        entry = self.make_entry(
            40, "maximum", self.maximum_stats(), [14], ["Hustle"],
        )
        entry["visits"] = 0
        with self.assertRaisesRegex(ValueError, "must have a positive visit count"):
            mbg.format_bard_boosts(self.monster_data, [entry])


if __name__ == "__main__":
    unittest.main()
