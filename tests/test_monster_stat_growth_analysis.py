import unittest
from pathlib import Path

from scripts.generate_monster_stat_growth_analysis import (
    build_analysis,
    percentile_ranks,
    read_csv,
)


class TestMonsterStatGrowthAnalysis(unittest.TestCase):
    def test_percentile_ranks_keep_ties_equal(self):
        self.assertEqual(percentile_ranks([0, 1, 1, 2]), [0, 0.5, 0.5, 1])

    def test_growth_is_curve_at_max_level_minus_level_one(self):
        one = [{
            "name": "Test", "monster_id": "1", "family": "Slime",
            "maxlevel": "3", "exp": "10",
            "hp": "0", "mp": "1", "atk": "2", "def": "3", "agl": "0", "int": "1",
        }]
        two = [{
            "name": "Test2", "monster_id": "2", "family": "Slime",
            "maxlevel": "3", "exp": "10",
            "hp": "0", "mp": "1", "atk": "2", "def": "3", "agl": "0", "int": "1",
        }]
        growth = [
            {"level": "1", "0": "0", "1": "0", "2": "0", "3": "0"},
            {"level": "3", "0": "2", "1": "3", "2": "8", "3": "14"},
        ]
        result = build_analysis(one, two, growth)
        first = result[0]
        self.assertEqual(first["hp_growth_to_max_level"], "2")
        self.assertEqual(first["mp_growth_to_max_level"], "3")
        self.assertEqual(first["atk_growth_to_max_level"], "8")
        self.assertEqual(first["growth_data_status"], "derived_from_dwm1_growth_table")
        second = result[1]
        self.assertEqual(second["growth_data_status"], "community_growth_parameters_only_increment_table_incomplete")
        self.assertEqual(second["hp_growth_to_max_level"], "")

    def test_fixed_level_milestones_are_only_populated_when_reachable(self):
        one = [{
            "name": "Test", "monster_id": "1", "family": "Slime",
            "maxlevel": "10", "exp": "10",
            "hp": "0", "mp": "1", "atk": "2", "def": "3", "agl": "0", "int": "1",
        }]
        growth = [
            {"level": "1", "0": "0", "1": "0", "2": "0", "3": "0"},
            {"level": "10", "0": "6", "1": "17", "2": "36", "3": "72"},
        ]
        rows = build_analysis(one, [], growth)
        self.assertEqual(rows[0]["hp_growth_to_level_10"], "6")
        self.assertEqual(rows[0]["mp_growth_to_level_10"], "17")
        self.assertEqual(rows[0]["hp_growth_to_level_20"], "")


    def test_dwm2_parameters_match_community_growth_guide_example(self):
        root = Path(__file__).resolve().parents[1] / "data"
        rows = build_analysis(
            read_csv(root / "monsters_dwm1.csv"),
            read_csv(root / "monsters_dwm2.csv"),
            read_csv(root / "growths_by_level_dwm1.csv"),
        )
        slime = next(row for row in rows if row["game"] == "DWM2" and row["name"] == "Slime")
        self.assertEqual(
            [slime[f"{stat}_growth_parameter"] for stat in ("hp", "mp", "atk", "def", "agl", "int")],
            ["22", "11", "14", "17", "11", "13"],
        )

    def test_full_data_contains_all_native_monsters(self):
        root = Path(__file__).resolve().parents[1] / "data"
        rows = build_analysis(
            read_csv(root / "monsters_dwm1.csv"),
            read_csv(root / "monsters_dwm2.csv"),
            read_csv(root / "growths_by_level_dwm1.csv"),
        )
        self.assertEqual(len(rows), 527)
        self.assertEqual(sum(row["game"] == "DWM1" for row in rows), 215)
        self.assertEqual(sum(row["game"] == "DWM2" for row in rows), 312)
        self.assertTrue(all(row["growth_data_status"] == "derived_from_dwm1_growth_table" for row in rows if row["game"] == "DWM1"))
        self.assertTrue(all(row["growth_data_status"] == "community_growth_parameters_only_increment_table_incomplete" for row in rows if row["game"] == "DWM2"))


if __name__ == "__main__":
    unittest.main()
