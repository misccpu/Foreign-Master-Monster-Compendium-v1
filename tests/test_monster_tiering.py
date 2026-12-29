import tempfile
import unittest
from pathlib import Path

from scripts.generate_monster_tiers import (
    analyze_game,
    calculate_recipe_tier,
    tier_letter,
    tier_text,
    write_outputs,
)


class TestTierMath(unittest.TestCase):
    def test_equal_parent_tiers_advance_one_full_tier(self):
        self.assertEqual(calculate_recipe_tier(0, 0), 2)
        self.assertEqual(calculate_recipe_tier(1, 1), 2)
        self.assertEqual(calculate_recipe_tier(2, 2), 4)

    def test_unequal_parent_tiers_advance_half_tier_from_higher(self):
        self.assertEqual(calculate_recipe_tier(2, 1), 3)
        self.assertEqual(calculate_recipe_tier(4, 2), 5)

    def test_generic_family_plus_specific_tier_zero_is_half_tier(self):
        self.assertEqual(
            calculate_recipe_tier(
                0, 0, pedigree_is_family=True, mate_is_family=False
            ),
            1,
        )
        self.assertEqual(
            calculate_recipe_tier(
                0, 0, pedigree_is_family=True, mate_is_family=True
            ),
            0,
        )

    def test_tier_text_uses_half_steps(self):
        self.assertEqual(tier_text(0), "0")
        self.assertEqual(tier_text(1), "0.5")
        self.assertEqual(tier_text(2), "1")
        self.assertEqual(tier_text(5), "2.5")
        self.assertEqual(tier_text(None), "")

    def test_letter_tiers_use_one_letter_per_full_numeric_tier(self):
        expected = {0: "F", 1: "F", 2: "D", 3: "D", 4: "C", 5: "C",
                    6: "B", 7: "B", 8: "A", 9: "A", 10: "S", 11: "S",
                    12: "X", 13: "X"}
        for half_tier, letter in expected.items():
            with self.subTest(half_tier=half_tier):
                self.assertEqual(tier_letter(half_tier), letter)
        self.assertEqual(tier_letter(None), "")


class TestIterativeTiering(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.data_dir = Path(self.temp.name)
        (self.data_dir / "monsters_dwm1.csv").write_text(
            "name,monster_id,family\n"
            "BaseA,1,Slime\nBaseB,2,Dragon\nHalfA,3,Beast\n"
            "HalfB,4,Bird\nTierOne,5,Plant\nHigher,6,Devil\n",
            encoding="utf-8",
        )
        (self.data_dir / "breeding_recipes_dwm1.csv").write_text(
            "pedigree,pedigree_id,mate,mate_id,offspring,offspring_id,rule_type\n"
            "SlimeFamily,,DragonFamily,,BaseA,1,default_table\n"
            "BeastFamily,,BirdFamily,,BaseB,2,default_table\n"
            "PlantFamily,,BaseA,1,HalfA,3,default_table\n"
            "DevilFamily,,BaseB,2,HalfB,4,default_table\n"
            "HalfA,3,HalfB,4,TierOne,5,default_table\n"
            "TierOne,5,BaseA,1,Higher,6,default_table\n",
            encoding="utf-8",
        )

    def tearDown(self):
        self.temp.cleanup()

    def test_synchronous_passes_and_recipe_tiers(self):
        result = analyze_game("dwm1", self.data_dir)
        tiers = {row["name"]: row["tier"] for row in result["monster_rows"]}
        self.assertEqual(tiers["BaseA"], "0")
        self.assertEqual(tiers["BaseB"], "0")
        self.assertEqual(tiers["HalfA"], "0.5")
        self.assertEqual(tiers["HalfB"], "0.5")
        self.assertEqual(tiers["TierOne"], "1")
        self.assertEqual(tiers["Higher"], "1.5")
        self.assertGreaterEqual(result["report"]["pass_count"], 3)

    def test_every_recipe_is_retained_and_final_recipe_tier_is_computed(self):
        result = analyze_game("dwm1", self.data_dir)
        self.assertEqual(len(result["recipe_rows"]), 6)
        by_offspring = {row["offspring"]: row for row in result["recipe_rows"]}
        self.assertEqual(by_offspring["TierOne"]["recipe_tier"], "1")
        self.assertEqual(by_offspring["Higher"]["recipe_tier"], "1.5")
        numeric_tiers = [float(row["recipe_tier"]) for row in result["recipe_rows"] if row["recipe_tier"]]
        self.assertEqual(numeric_tiers, sorted(numeric_tiers))

    def test_special_generic_family_selector_counts_as_tier_zero(self):
        result = analyze_game("dwm1", self.data_dir)
        by_offspring = {row["offspring"]: row for row in result["recipe_rows"]}
        self.assertEqual(by_offspring["HalfA"]["pedigree_tier"], "0")

    def test_unknown_and_unreachable_monsters_are_reported(self):
        (self.data_dir / "monsters_dwm1.csv").write_text(
            "name,monster_id,family\n"
            "BaseA,1,Slime\nBaseB,2,Dragon\nHalfA,3,Beast\n"
            "HalfB,4,Bird\nTierOne,5,Plant\nHigher,6,Devil\n"
            "Isolated,7,Material\n",
            encoding="utf-8",
        )
        result = analyze_game("dwm1", self.data_dir)
        self.assertIn(
            {"name": "Isolated", "monster_id": "7"},
            result["report"]["no_breeding_pairs"],
        )
        isolated = next(row for row in result["monster_rows"] if row["name"] == "Isolated")
        self.assertEqual(isolated["tier"], "0")
        self.assertEqual(isolated["status"], "starting_stock_tier_zero")

    def test_unproduced_monsters_are_seeded_and_boss_family_is_not_generic(self):
        (self.data_dir / "monsters_dwm1.csv").write_text(
            "name,monster_id,family\n"
            "Starting,1,Slime\nBossChild,2,Slime\n",
            encoding="utf-8",
        )
        (self.data_dir / "breeding_recipes_dwm1.csv").write_text(
            "pedigree,pedigree_id,mate,mate_id,offspring,offspring_id,rule_type\n"
            "SlimeFamily,,BossFamily,,BossChild,2,default_table\n",
            encoding="utf-8",
        )
        result = analyze_game("dwm1", self.data_dir)
        tiers = {row["name"]: row["tier"] for row in result["monster_rows"]}
        self.assertEqual(tiers["Starting"], "0")
        self.assertEqual(tiers["BossChild"], "2.5")
        self.assertEqual(result["recipe_rows"][0]["mate_tier"], "2")

    def test_outputs_are_separate_and_do_not_modify_inputs(self):
        result = analyze_game("dwm1", self.data_dir)
        output = Path(self.temp.name) / "out"
        write_outputs("dwm1", result, output)
        self.assertTrue((output / "breeding_recipe_tiers_dwm1.csv").exists())
        self.assertTrue((output / "monster_tiers_dwm1.csv").exists())
        self.assertTrue((output / "tiering_report_dwm1.json").exists())
        import csv
        with (output / "breeding_recipe_tiers_dwm1.csv").open(encoding="utf-8") as handle:
            recipe_fields = next(csv.reader(handle))
        self.assertIn("tier_letter", recipe_fields)


class TestCurrentRepositoryDatasets(unittest.TestCase):
    def test_both_game_datasets_are_analyzable(self):
        from pathlib import Path

        data_dir = Path(__file__).resolve().parents[1] / "data"
        dwm1 = analyze_game("dwm1", data_dir)
        dwm2 = analyze_game("dwm2", data_dir)

        self.assertEqual(dwm1["report"]["monster_count"], 215)
        self.assertEqual(dwm2["report"]["monster_count"], 312)
        self.assertEqual(dwm1["report"]["recipe_count"], 1022)
        self.assertEqual(dwm2["report"]["recipe_count"], 1273)
        self.assertEqual(dwm1["report"]["tiered_monster_count"], 215)
        self.assertEqual(dwm2["report"]["tiered_monster_count"], 312)
        self.assertEqual(dwm1["report"]["unassigned_monster_count"], 0)
        self.assertEqual(dwm2["report"]["unassigned_monster_count"], 0)
        self.assertEqual(dwm1["report"]["pass_count"], 14)
        self.assertEqual(dwm2["report"]["pass_count"], 12)
        self.assertTrue(all(
            result["recipe_rows"][index]["recipe_tier"] <= result["recipe_rows"][index + 1]["recipe_tier"]
            for result in (dwm1, dwm2)
            for index in range(len(result["recipe_rows"]) - 1)
            if result["recipe_rows"][index]["recipe_tier"] and result["recipe_rows"][index + 1]["recipe_tier"]
        ))
        self.assertIn(
            {"name": "Darck", "monster_id": "372"},
            dwm2["report"]["no_breeding_pairs"],
        )
        self.assertTrue(any(
            row["name"] == "Watabou" and row["monster_id"] == "109"
            and row["tier"] == "5"
            for row in dwm1["report"]["special_cases"]
        ))
        self.assertTrue(any(
            row["name"] == "Warubou" and row["tier"] == "5"
            for row in dwm2["report"]["special_cases"]
        ))
        self.assertTrue(any(
            row["name"] == "Watabou" and row["tier"] == "5"
            for row in dwm2["report"]["special_cases"]
        ))
        self.assertTrue(any(
            row["name"] == "WonderEgg" and row["tier"] == "5"
            for row in dwm2["report"]["special_cases"]
        ))
        self.assertTrue(any(
            row["name"] == "BigRoost" and row["tier"] == "0"
            for row in dwm1["monster_rows"]
        ))
        darck = next(row for row in dwm2["monster_rows"] if row["name"] == "Darck")
        self.assertEqual(darck["tier"], "1.5")
        self.assertEqual(darck["status"], "derived_question_family_baseline")
        link_recipes = [
            row for row in dwm2["recipe_rows"]
            if row["requirement"].strip().lower() == "link"
        ]
        self.assertTrue(link_recipes)
        self.assertTrue(all(float(row["recipe_tier"]) >= 5 for row in link_recipes))


if __name__ == "__main__":
    unittest.main()
