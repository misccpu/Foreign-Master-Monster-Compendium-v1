import unittest

from scripts.generate_monster_resistance_valuations import (
    build_profiles,
    build_valuations,
    metrics,
    percentile_ranks,
)


class TestMonsterResistanceValuations(unittest.TestCase):
    def test_mean_and_profile_counts(self):
        row = {key: str(value) for key, value in zip("ABCDEFGHIJKLMNOPQRSTUVWXYZ", [0, 1, 2, 3] * 6 + [0, 1])}
        result = metrics(row)
        self.assertAlmostEqual(result["mean"], 37 / 26)
        self.assertEqual(result["weakness"], 7)
        self.assertEqual(result["immunity"], 6)
        self.assertEqual(result["strong"], 12)

    def test_profiles_are_keyed_by_game_and_native_id(self):
        one = [{"name": "One", "monster_id": "1", "family": "Slime", **{key: "1" for key in "ABCDEFGHIJKLMNOPQRSTUVWXYZ"}}]
        two = [{"name": "Two", "monster_id": "2", "family": "Dragon", **{key: "2" for key in "ABCDEFGHIJKLMNOPQRSTUVWXYZ"}, "~": "3"}]
        rows = build_profiles(one, two)
        self.assertEqual(len(rows), 2)
        self.assertEqual((rows[0]["game"], rows[0]["monster_id"]), ("DWM1", "1"))
        self.assertEqual(rows[0]["water"], "")
        self.assertEqual((rows[1]["game"], rows[1]["monster_id"]), ("DWM2", "2"))
        self.assertEqual(rows[1]["water"], "3")

    def test_percentiles_use_midrank_for_ties(self):
        ranks = percentile_ranks([0.0, 1.0, 1.0, 2.0])
        self.assertEqual(ranks, [0.0, 0.5, 0.5, 1.0])

    def test_shared_score_uses_common_26_categories(self):
        one = [{"name": "Test", "monster_id": "1", **{key: "1" for key in "ABCDEFGHIJKLMNOPQRSTUVWXYZ"}}]
        two = [{"name": "Test", "monster_id": "2", **{key: "3" for key in "ABCDEFGHIJKLMNOPQRSTUVWXYZ"}, "~": "0"}]
        identity = [{
            "valuation_id": "shared:test", "canonical_name": "Test",
            "identity_status": "shared", "dwm1_monster_id": "1", "dwm2_monster_id": "2",
        }]
        result = build_valuations(one, two, identity)[0]
        self.assertEqual(result["dwm1_mean_resistance"], "1")
        self.assertEqual(result["dwm2_mean_resistance"], "2.888889")
        self.assertEqual(result["dwm2_common_mean_resistance"], "3")
        self.assertEqual(result["shared_mean_resistance"], "2")

    def test_full_dataset_has_one_row_per_shared_valuation(self):
        from pathlib import Path
        from scripts.generate_monster_resistance_valuations import read_csv
        root = Path(__file__).resolve().parents[1] / "data"
        rows = build_valuations(
            read_csv(root / "monsters_dwm1.csv"),
            read_csv(root / "monsters_dwm2.csv"),
            read_csv(root / "monster_shared_valuations.csv"),
        )
        self.assertEqual(len(rows), 312)
        self.assertEqual(len({row["valuation_id"] for row in rows}), 312)
        self.assertTrue(all(row["shared_mean_resistance"] for row in rows))
        darkdrium = next(row for row in rows if row["canonical_name"] == "Darkdrium")
        self.assertEqual(darkdrium["dwm1_monster_id"], "214")
        self.assertEqual(darkdrium["dwm2_monster_id"], "369")
        self.assertEqual(darkdrium["dwm2_water_resistance"], "2")


if __name__ == "__main__":
    unittest.main()
