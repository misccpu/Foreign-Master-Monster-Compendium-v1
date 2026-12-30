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

    def test_distinct_names_and_ids_remain_separate(self):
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


    def test_known_boss_forms_are_distinct_and_pair_by_id_order(self):
        one = [
            {"name": "DracoLord", "monster_id": "200", "family": "???", "tier": "3", "tier_letter": "B"},
            {"name": "DracoLord", "monster_id": "201", "family": "???", "tier": "4", "tier_letter": "A"},
        ]
        two = [
            {"name": "DracoLord", "monster_id": "351", "family": "???", "tier": "3.5", "tier_letter": "B"},
            {"name": "DracoLord", "monster_id": "352", "family": "???", "tier": "4.5", "tier_letter": "A"},
        ]
        rows, summary = build_shared_valuations(one, two)
        forms = {row["valuation_id"]: row for row in rows}
        self.assertEqual(forms["shared:dracolord:1"]["dwm1_monster_id"], "200")
        self.assertEqual(forms["shared:dracolord:1"]["dwm2_monster_id"], "351")
        self.assertEqual(forms["shared:dracolord:2"]["dwm1_monster_id"], "201")
        self.assertEqual(forms["shared:dracolord:2"]["dwm2_monster_id"], "352")
        self.assertEqual(summary["duplicate_name_review_count"], 0)

    def test_orgodemir_forms_are_known_distinct_dwm2_only_records(self):
        two = [
            {"name": "Orgodemir", "monster_id": "370", "family": "???", "tier": "4.5", "tier_letter": "A"},
            {"name": "Orgodemir", "monster_id": "371", "family": "???", "tier": "5", "tier_letter": "S"},
        ]
        rows, summary = build_shared_valuations([], two)
        self.assertEqual([row["identity_status"] for row in rows], ["dwm2_only_form", "dwm2_only_form"])
        self.assertEqual([row["dwm2_monster_id"] for row in rows], ["370", "371"])
        self.assertEqual(summary["known_form_count"], 2)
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
        darkdrium = next(row for row in rows if row["canonical_name"] == "Darkdrium")
        self.assertEqual(darkdrium["shared_tier_letter"], "X")


if __name__ == "__main__":
    unittest.main()
