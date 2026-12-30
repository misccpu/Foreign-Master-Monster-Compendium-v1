import tempfile
import unittest
from pathlib import Path

from scripts.generate_shared_monster_valuations import (
    build_shared_valuations,
    read_rows,
)


class TestSharedMonsterValuations(unittest.TestCase):
    def test_aliases_and_case_only_name_changes_share_identity(self):
        one = [
            {"name": "Anteater", "monster_id": "53", "family": "Beast", "tier": "0.5", "tier_letter": "F"},
            {"name": "Putrepup", "monster_id": "157", "family": "Zombie", "tier": "0", "tier_letter": "F"},
        ]
        two = [
            {"name": "Antbear", "monster_id": "80", "family": "Beast", "tier": "1", "tier_letter": "F"},
            {"name": "PutrePup", "monster_id": "248", "family": "Zombie", "tier": "0.5", "tier_letter": "F"},
        ]
        rows, summary = build_shared_valuations(one, two)
        by_id = {row["valuation_id"]: row for row in rows}
        ant = by_id["shared:antbear"]
        pup = by_id["shared:putrepup"]
        self.assertEqual((ant["dwm1_name"], ant["dwm2_name"]), ("Anteater", "Antbear"))
        self.assertEqual(ant["shared_tier"], "1")
        self.assertEqual(pup["shared_tier"], "0.5")
        self.assertEqual(summary["shared_identity_count"], 2)

    def test_repeated_names_pair_by_id_order_and_extras_are_flagged(self):
        one = [
            {"name": "Roboster", "monster_id": "189", "family": "Material", "tier": "0.5", "tier_letter": "F"},
        ]
        two = [
            {"name": "Roboster", "monster_id": "297", "family": "Material", "tier": "0.5", "tier_letter": "F"},
            {"name": "Roboster2", "monster_id": "298", "family": "Material", "tier": "1", "tier_letter": "D"},
        ]
        rows, summary = build_shared_valuations(one, two)
        shared = next(row for row in rows if row["identity_status"] == "shared")
        extra = next(row for row in rows if row["canonical_name"] == "Roboster2")
        self.assertEqual((shared["dwm1_monster_id"], shared["dwm2_monster_id"]), ("189", "297"))
        self.assertEqual(extra["dwm2_monster_id"], "298")
        self.assertEqual(extra["identity_status"], "dwm2_only")
        self.assertEqual(summary["duplicate_name_review_count"], 0)

    def test_shared_tier_uses_the_higher_game_specific_tier(self):
        one = [{"name": "Darkdrium", "monster_id": "214", "family": "???", "tier": "6.5", "tier_letter": "X"}]
        two = [{"name": "Darkdrium", "monster_id": "369", "family": "???", "tier": "5.5", "tier_letter": "S"}]
        rows, _ = build_shared_valuations(one, two)
        self.assertEqual(rows[0]["shared_tier"], "6.5")
        self.assertEqual(rows[0]["shared_tier_letter"], "X")

    def test_full_repository_data_has_complete_coverage(self):
        root = Path(__file__).resolve().parents[1] / "data"
        rows, summary = build_shared_valuations(
            read_rows(root / "monster_tiers_dwm1.csv"),
            read_rows(root / "monster_tiers_dwm2.csv"),
        )
        self.assertEqual(summary["valuation_count"], 312)
        self.assertEqual(summary["shared_identity_count"], 215)
        self.assertEqual(summary["dwm1_only_count"], 0)
        self.assertEqual(summary["dwm2_only_count"], 95)
        self.assertEqual(summary["known_form_count"], 2)
        self.assertEqual(summary["duplicate_name_review_count"], 0)
        self.assertEqual(summary["known_form_count"], 2)
        darkdrium = next(row for row in rows if row["canonical_name"] == "Darkdrium")
        self.assertEqual(darkdrium["shared_tier_letter"], "X")


if __name__ == "__main__":
    unittest.main()
