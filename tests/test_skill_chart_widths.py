import unittest

import monster_block_generator as mbg


class TestSkillChartWidths(unittest.TestCase):

    def make_rows(self):
        return [{
            "label": "LongSkillChain > AnotherSkill > FinalSkill",
            "pre_branch": {100: "*", 80: "*"},
            "scenarios": {
                43: {100: "A" * 15, 80: "B" * 15},
                46: {100: "C" * 16, 80: "D" * 15},
            },
        }]

    def make_groups(self):
        return [
            {"start": 43, "end": 45, "representative": 43},
            {"start": 46, "end": 46, "representative": 46},
        ]

    def test_splits_scenarios_when_skill_header_would_overflow(self):
        rows = self.make_rows()
        groups = self.make_groups()

        batches = mbg.split_skill_chart_scenarios(rows, groups)

        self.assertEqual(len(batches), 2)
        for batch in batches:
            widths = mbg.get_skill_chart_column_widths(
                rows, batch, include_pre_branch=False
            )
            self.assertGreaterEqual(widths["skill"], len("Skill"))
            chart = mbg.build_skill_chart(
                rows, batch, include_pre_branch=False
            )
            self.assertIn("Skill", chart.splitlines()[2])
            self.assertTrue(
                all(len(line) <= 79 for line in chart.splitlines()),
                chart,
            )

    def test_chart_widths_remain_within_limit_for_single_scenario_group(self):
        rows = self.make_rows()
        group = [self.make_groups()[0]]

        chart = mbg.build_skill_chart(rows, group, include_pre_branch=False)

        self.assertTrue(
            all(len(line) <= 79 for line in chart.splitlines()),
            chart,
        )


if __name__ == "__main__":
    unittest.main()
