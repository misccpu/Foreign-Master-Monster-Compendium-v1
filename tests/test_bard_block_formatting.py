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

    def make_entry(self, offset, endpoint, direction, stats, prepare_levels, skills):
        return {
            "name": "TestMon",
            "pool": "1-18",
            "recruitment_level": 10,
            "actual_ml_offset": offset,
            "endpoint": endpoint,
            "visits": 12,
            "boundary_direction": direction,
            "skills": skills,
            "sessions": [
                {"prepare_level": level, "recruitment_stats": stats}
                for level in prepare_levels
            ],
        }

    def test_minimum_profile_omits_normal_lower_endpoints(self):
        entry = self.make_entry(
            0, "100", "minimum",
            {"hp": 80, "mp": 85, "atk": 80, "def": 90, "agl": 100, "int": 100},
            [42, 43], ["Hustle", "K.O.Dance"],
        )
        block = mbg.format_bard_boosts(self.monster_data, [entry])

        self.assertIn("+0", block)
        self.assertIn("42-43", block)
        self.assertIn(">=", block)
        self.assertIn("85", block)
        self.assertIn("90", block)
        self.assertIn("Hustle", block)
        self.assertIn("K.O.Dance", block)
        self.assertLess(block.index("Hustle"), block.index("K.O.Dance"))
        self.assertNotIn("  80", block)

    def test_maximum_profile_omits_normal_upper_endpoints(self):
        entry = self.make_entry(
            -2, "80", "maximum",
            {"hp": 100, "mp": 99, "atk": 100, "def": 90, "agl": 100, "int": 100},
            [41], ["Hustle"],
        )
        block = mbg.format_bard_boosts(self.monster_data, [entry])

        self.assertIn("-2", block)
        self.assertIn("<=", block)
        self.assertIn("99", block)
        self.assertIn("90", block)
        self.assertIn("Hustle", block)

    def test_distinct_tied_profiles_remain_separate_rows(self):
        first = self.make_entry(
            0, "100", "minimum",
            {"hp": 80, "mp": 85, "atk": 80, "def": 80, "agl": 100, "int": 100},
            [40], ["Hustle"],
        )
        second = self.make_entry(
            0, "100", "minimum",
            {"hp": 80, "mp": 90, "atk": 80, "def": 80, "agl": 100, "int": 100},
            [41], ["Hustle"],
        )
        block = mbg.format_bard_boosts(self.monster_data, [first, second])

        self.assertEqual(block.count(">="), 2)
        self.assertIn("40", block)
        self.assertIn("41", block)
        self.assertIn("85", block)
        self.assertIn("90", block)

    def test_empty_minimum_and_maximum_profiles_combine_as_both(self):
        minimum = self.make_entry(
            0, "100", "minimum",
            {"hp": 80, "mp": 80, "atk": 80, "def": 80, "agl": 100, "int": 80},
            [42, 43], ["Meditate"],
        )
        maximum = self.make_entry(
            0, "80", "maximum",
            {"hp": 100, "mp": 100, "atk": 100, "def": 100, "agl": 100, "int": 100},
            [42, 43], ["Meditate"],
        )
        block = mbg.format_bard_boosts(self.monster_data, [minimum, maximum])
        data_rows = [line for line in block.splitlines() if "Meditate" in line]

        self.assertEqual(len(data_rows), 1)
        self.assertNotIn(">=", block)
        self.assertNotIn("<=", block)
        # BOTH is intentionally represented by a blank boundary marker.
        lines = block.splitlines()
        second_line = lines[lines.index(data_rows[0]) + 1]
        self.assertIn("-----", second_line)

    def test_minimum_and_maximum_with_stat_constraints_stay_separate(self):
        minimum = self.make_entry(
            0, "100", "minimum",
            {"hp": 85, "mp": 80, "atk": 80, "def": 80, "agl": 100, "int": 80},
            [42], ["Meditate"],
        )
        maximum = self.make_entry(
            0, "80", "maximum",
            {"hp": 95, "mp": 100, "atk": 100, "def": 100, "agl": 100, "int": 100},
            [42], ["Meditate"],
        )
        block = mbg.format_bard_boosts(self.monster_data, [minimum, maximum])

        self.assertEqual(block.count("Meditate"), 2)
        self.assertIn(">=", block)
        self.assertIn("<=", block)

    def test_identical_rows_across_consecutive_ml_offsets_merge(self):
        entries = [
            self.make_entry(
                offset, "100", "minimum",
                {"hp": 85, "mp": 80, "atk": 80, "def": 80, "agl": 100, "int": 80},
                [42, 43], ["Hustle"],
            )
            for offset in (-2, -1)
        ]
        block = mbg.format_bard_boosts(self.monster_data, entries)
        data_rows = [line for line in block.splitlines() if "Hustle" in line]

        self.assertEqual(len(data_rows), 1)
        self.assertIn("-2 to -1", data_rows[0])

    def test_ml_rows_do_not_merge_when_prepare_ranges_differ(self):
        entries = [
            self.make_entry(
                -2, "100", "minimum",
                {"hp": 85, "mp": 80, "atk": 80, "def": 80, "agl": 100, "int": 80},
                [56], ["Hellblast"],
            ),
            self.make_entry(
                -1, "100", "minimum",
                {"hp": 85, "mp": 80, "atk": 80, "def": 80, "agl": 100, "int": 80},
                [56, 57], ["Hellblast"],
            ),
        ]
        block = mbg.format_bard_boosts(self.monster_data, entries)
        data_rows = [line for line in block.splitlines() if "Hellblast" in line]

        self.assertEqual(len(data_rows), 2)
        self.assertIn("-2", data_rows[0])
        self.assertIn("-1", data_rows[1])
        self.assertNotIn("to", block)

    def test_metal_king_style_profiles_collapse_without_losing_prepare_mapping(self):
        entries = []
        upper_stats = {
            "hp": 100, "mp": 100, "atk": 100,
            "def": 100, "agl": 100, "int": 100,
        }
        lower_stats = {
            "hp": 80, "mp": 80, "atk": 80,
            "def": 80, "agl": 100, "int": 80,
        }
        for offset in (-2, -1, 0, 1, 2):
            top_prepares = list(range(56, 57 + (offset + 2)))
            entries.append(self.make_entry(
                offset, "100", "minimum", lower_stats,
                top_prepares, ["Hellblast"],
            ))
            entries.append(self.make_entry(
                offset, "80", "maximum", upper_stats,
                top_prepares, ["Hellblast"],
            ))
            for prepare, hp in (([55], 81), ([53, 54], 82), ([52], 83), ([50, 51], 84)):
                profile = dict(lower_stats)
                profile["hp"] = hp
                entries.append(self.make_entry(
                    offset, "100", "minimum", profile,
                    prepare, ["Hellblast"],
                ))

        block = mbg.format_bard_boosts(self.monster_data, entries)
        data_rows = [line for line in block.splitlines() if "Hellblast" in line]

        self.assertEqual(len(data_rows), 9)
        self.assertEqual(
            sum("-2 to +2" in line for line in data_rows),
            4,
        )
        self.assertEqual(sum(">= " in line or "<= " in line for line in block.splitlines()), 4)
        self.assertTrue(any("53-54" in line and "-2 to +2" in line for line in data_rows))
        self.assertFalse(any("56 to 60" in line for line in data_rows))

    def test_skills_column_precedes_recruitment_stat_columns(self):
        entry = self.make_entry(
            0, "100", "minimum",
            {"hp": 85, "mp": 80, "atk": 80, "def": 80, "agl": 100, "int": 80},
            [42], ["Hustle"],
        )
        block = mbg.format_bard_boosts(self.monster_data, [entry])
        header = block.splitlines()[1]

        self.assertLess(header.index("Skills"), header.index("Visits"))
        self.assertLess(header.index("Prep"), header.index("HP"))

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
            0, "100", "maximum",
            {"hp": 100, "mp": 100, "atk": 100, "def": 100, "agl": 100, "int": 100},
            [14], [],
        )
        with self.assertRaisesRegex(
            ValueError,
            r"TestMon \| pool 1-18 \| recruitment level 10 \| ML \+0 "
            r"\| endpoint 100 \| prepare 14: positive Bard visits but no Bard-attributable skills",
        ):
            mbg.format_bard_boosts(self.monster_data, [entry])

    def test_zero_visit_row_raises_contextual_error(self):
        entry = self.make_entry(
            0, "100", "maximum",
            {"hp": 100, "mp": 100, "atk": 100, "def": 100, "agl": 100, "int": 100},
            [14], ["Hustle"],
        )
        entry["visits"] = 0
        with self.assertRaisesRegex(ValueError, "must have a positive visit count"):
            mbg.format_bard_boosts(self.monster_data, [entry])


if __name__ == "__main__":
    unittest.main()
