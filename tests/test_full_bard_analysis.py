import copy
import unittest
from types import SimpleNamespace

from scripts.export_full_bard_analysis import (
    scan_natural_progression_to_ml_plus_two,
)


class TestNaturalProgressionScan(unittest.TestCase):
    class FakeMonster:
        def __init__(self):
            self.level = 8
            self.data = SimpleNamespace(max_level=10)
            self.stats = {"hp": 10}
            self.known_skills = ["EarlySkill"]
            self.pending_skills = ["LateSkill"]
            self.level_history = []

        def copy(self):
            return copy.deepcopy(self)

        def level_up(self):
            if self.level >= self.data.max_level + 2:
                return False
            self.level += 1
            self.level_history.append({
                "level": self.level,
                "stats_before": {"hp": self.stats["hp"] - 1},
                "stats_after": self.stats.copy(),
                "gains": {"hp": 1},
                "known_skills_before": self.known_skills.copy(),
                "known_skills_after": self.known_skills.copy(),
                "pending_skills_before": self.pending_skills.copy(),
                "pending_skills_after": self.pending_skills.copy(),
                "learned_skills": [],
                "unavailable_skills": (
                    ["LateSkill"] if self.level == 11 else
                    ["LaterSkill"] if self.level == 12 else []
                ),
                "combo_warnings": [],
            })
            return True

    def test_checks_ml_plus_one_and_ml_plus_two_and_preserves_ml_snapshot(self):
        monster = self.FakeMonster()
        (
            ml_monster,
            natural_ml,
            ml_miss,
            first_miss,
            progression,
        ) = scan_natural_progression_to_ml_plus_two(monster)

        self.assertEqual(ml_monster.level, 10)
        self.assertEqual(natural_ml["stats"], {"hp": 10})
        self.assertEqual(natural_ml["known_skills"], ["EarlySkill"])
        self.assertEqual(natural_ml["pending_skills"], ["LateSkill"])
        self.assertIsNone(ml_miss)
        self.assertEqual(first_miss, 11)
        self.assertEqual(monster.level, 12)
        self.assertEqual(
            [event["level"] for event in monster.level_history],
            [9, 10, 11, 12],
        )
        self.assertEqual(
            [event["unavailable_skills"] for event in monster.level_history[-2:]],
            [["LateSkill"], ["LaterSkill"]],
        )
        self.assertEqual(
            [event["level"] for event in progression],
            [9, 10, 11, 12],
        )
        self.assertEqual(progression[2]["stat_gains"], {"hp": 1})
        self.assertEqual(progression[2]["unavailable_skills"], ["LateSkill"])
        self.assertEqual(progression[3]["unavailable_skills"], ["LaterSkill"])


if __name__ == "__main__":
    unittest.main()
