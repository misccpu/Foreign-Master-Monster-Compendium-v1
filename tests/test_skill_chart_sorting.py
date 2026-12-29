import unittest

import monster_block_generator as mbg


class TestSkillChartSorting(unittest.TestCase):

    def make_row(self, label, pre_branch, scenarios=None):
        return {
            "label": label,
            "pre_branch": {
                100: pre_branch,
                80: pre_branch,
            },
            "scenarios": scenarios or {},
        }

    def test_sorts_by_displayed_chain_length(self):
        rows = [
            self.make_row("Fire -> FireAir", "12 -> 15"),
            self.make_row("Heal", "*"),
            self.make_row("Wind -> TailWind -> StormWind", "10 -> 14 -> 18"),
        ]

        sorted_rows = mbg.sort_skill_chart_rows(rows)

        self.assertEqual(
            [row["label"] for row in sorted_rows],
            ["Heal", "Fire -> FireAir", "Wind -> TailWind -> StormWind"],
        )

    def test_sorts_by_first_acquisition_level(self):
        rows = [
            self.make_row("Wind", "15"),
            self.make_row("Fire", "8"),
            self.make_row("Heal", "*"),
        ]

        sorted_rows = mbg.sort_skill_chart_rows(rows)

        self.assertEqual(
            [row["label"] for row in sorted_rows],
            ["Heal", "Fire", "Wind"],
        )

    def test_sorts_alphabetically_after_length_and_level(self):
        rows = [
            self.make_row("Wind", "10"),
            self.make_row("Fire", "10"),
            self.make_row("Heal", "10"),
        ]

        sorted_rows = mbg.sort_skill_chart_rows(rows)

        self.assertEqual(
            [row["label"] for row in sorted_rows],
            ["Fire", "Heal", "Wind"],
        )


if __name__ == "__main__":
    unittest.main()