
import unittest

import monster_block_generator as mbg


class TestInnateUpgradeChains(unittest.TestCase):

    def test_skill_chart_border_matches_enclosed_row_width(self):
        rows = [{
            "label": "Skill -> Upgrade",
            "pre_branch": {100: "*", 80: "*"},
            "scenarios": {},
        }]

        chart = mbg.build_skill_chart(rows, [])
        lines = chart.splitlines()

        self.assertEqual(len({len(line) for line in lines}), 1)


    def test_innate_intermediate_skill_starts_chain(self):
        chart_data = {"BlazeAir": {}}
        upgrades = {
            "FireAir": "BlazeAir",
            "BlazeAir": "Scorching",
            "Scorching": "WhiteFire",
        }
        known_skills = {"BlazeAir"}
        possible_skills = [
            "BlazeAir",
            "Scorching",
            "WhiteFire",
        ]

        chains = mbg.get_skill_chains(
            chart_data,
            upgrades,
            known_skills,
            possible_skills,
        )

        self.assertEqual(
            chains,
            [["BlazeAir", "Scorching", "WhiteFire"]]
        )

    def test_innate_skill_with_available_predecessor_keeps_full_chain(self):
        chart_data = {"FireAir": {}, "BlazeAir": {}}
        upgrades = {
            "FireAir": "BlazeAir",
            "BlazeAir": "Scorching",
            "Scorching": "WhiteFire",
        }
        known_skills = {"FireAir", "BlazeAir"}
        possible_skills = [
            "FireAir",
            "BlazeAir",
            "Scorching",
            "WhiteFire",
        ]

        chains = mbg.get_skill_chains(
            chart_data,
            upgrades,
            known_skills,
            possible_skills,
        )

        self.assertEqual(
            chains,
            [["FireAir", "BlazeAir", "Scorching", "WhiteFire"]]
        )

    def test_innate_tailwind_starts_chain_without_predecessor(self):
        chart_data = {"TailWind": {}}
        upgrades = {
            "Wind": "TailWind",
            "TailWind": "StormWind",
        }
        known_skills = {"TailWind"}
        possible_skills = ["TailWind", "StormWind"]

        chains = mbg.get_skill_chains(
            chart_data,
            upgrades,
            known_skills,
            possible_skills,
        )

        self.assertEqual(
            chains,
            [["TailWind", "StormWind"]]
        )

    def test_unavailable_upgrade_displays_dash_not_asterisk(self):
        chart_data = {
            "TailWind": {
                "pre_branch": {
                    100: "*",
                    80: "*",
                },
                "scenarios": {
                    20: {
                        100: None,
                        80: None,
                    }
                },
            }
        }
        chains = [["TailWind", "StormWind"]]
        known_skills = {"TailWind"}

        rows = mbg.get_skill_chain_chart_data(
            chart_data,
            chains,
            known_skills,
        )

        self.assertEqual(
            rows[0]["pre_branch"],
            {
                100: ["*", None],
                80: ["*", None],
            },
        )
        self.assertEqual(
            rows[0]["scenarios"],
            {
                20: {
                    100: ["*", None],
                    80: ["*", None],
                }
            },
        )

    def test_unavailable_upgrade_is_preserved_after_learned_skill(self):
        acquisitions = [12, "-"]

        formatted = mbg.format_skill_acquisitions(acquisitions)

        self.assertEqual(formatted, "12 -> -")

    def test_amberweed_innate_upgrade_chain_appears_in_generated_block(self):
        game_data = mbg.load_game_data()
        monster_data = mbg.get_monster_data(
            "AmberWeed",
            "19-38",
            game_data
        )

        block = mbg.generate_monster_block(monster_data, game_data)

        self.assertIn("BlazeAir", block)
        self.assertIn("Scorching", block)
        self.assertIn("WhiteFire", block)

    def test_gismo_chart_stops_at_attainable_upgrade_skills(self):
        game_data = mbg.load_game_data()
        monster_data = mbg.get_monster_data(
            "Gismo",
            "39-58",
            game_data
        )

        block = mbg.generate_monster_block(monster_data, game_data)

        self.assertIn("Scorching", block)
        self.assertIn("IceStorm", block)
        skill_chart = block.split("\n\nUnavailable:")[0]
        self.assertNotIn("WhiteFire", skill_chart)
        self.assertNotIn("WhiteAir", skill_chart)
        self.assertIn("Unavailable: WhiteFire, WhiteAir", block)
        self.assertTrue(block.isascii())

    def test_lavaman_chart_stops_before_unavailable_blazemost(self):
        game_data = mbg.load_game_data()
        monster_data = mbg.get_monster_data(
            "LavaMan",
            "39-58",
            game_data
        )

        block = mbg.generate_monster_block(monster_data, game_data)
        skill_chart = block.split("\n\nUnavailable:")[0]

        self.assertIn("Blazemore", skill_chart)
        self.assertNotIn("Blazemost", skill_chart)
        self.assertIn("Unavailable: Blazemost", block)
        self.assertTrue(block.isascii())

    def test_innate_upgrade_chain_is_marked_in_chart(self):
        chart_data = {
            "TailWind": {
                "pre_branch": {100: "*", 80: "*"},
                "scenarios": {
                    20: {100: None, 80: None}
                },
            }
        }
        chains = [["TailWind", "StormWind"]]

        rows = mbg.get_skill_chain_chart_data(
            chart_data,
            chains,
            {"TailWind"},
        )
        row = mbg.format_skill_chain_row(rows[0])

        self.assertEqual(row["pre_branch"][100], "* -> -")
        self.assertEqual(row["pre_branch"][80], "* -> -")
        self.assertEqual(row["scenarios"][20][100], "* -> -")
        self.assertEqual(row["scenarios"][20][80], "* -> -")

    def test_innate_only_chain_is_preserved_without_scenarios(self):
        chains = [["Heal", "HealAll"]]

        rows = mbg.get_skill_chain_chart_data(
            {},
            chains,
            {"Heal"},
        )
        row = mbg.format_skill_chain_row(rows[0])

        self.assertEqual(row["pre_branch"][100], "* -> -")
        self.assertEqual(row["pre_branch"][80], "* -> -")
        self.assertEqual(row["scenarios"], {})


    def test_level_down_does_not_resurrect_jewelbag_consumed_innate_prerequisite(self):
        game_data = mbg.load_game_data()
        monster = mbg.create_monster("JewelBag", "59-78", game_data, variance=80)
        boosts = {stat: 1000 for stat in mbg.STATS}

        while monster.level < monster.data.max_level + 2:
            pending_before = monster.pending_skills.copy()
            if not monster.level_up(stat_bonuses=boosts):
                self.fail("JewelBag could not level up during regression setup.")

            if "SamsiCall" in monster.level_history[-1]["learned_skills"]:
                self.assertNotIn("DiagoCall", monster.known_skills)
                self.assertNotIn("DiagoCall", monster.pending_skills)
                self.assertTrue(monster.level_down())
                self.assertEqual(monster.pending_skills, pending_before)
                self.assertIn("DiagoCall", monster.known_skills)
                self.assertNotIn("DiagoCall", monster.pending_skills)
                return

        self.fail("JewelBag did not acquire SamsiCall in regression setup.")

    def test_level_down_does_not_resurrect_gasgon_consumed_innate_prerequisite(self):
        game_data = mbg.load_game_data()
        monster = mbg.create_monster("Gasgon", "79-98", game_data, variance=80)
        boosts = {stat: 1000 for stat in mbg.STATS}

        while monster.level < monster.data.max_level + 2:
            pending_before = monster.pending_skills.copy()
            if not monster.level_up(stat_bonuses=boosts):
                self.fail("Gasgon could not level up during regression setup.")

            if "HealAll" in monster.level_history[-1]["learned_skills"]:
                self.assertNotIn("HealMore", monster.known_skills)
                self.assertNotIn("HealMore", monster.pending_skills)
                self.assertTrue(monster.level_down())
                self.assertEqual(monster.pending_skills, pending_before)
                self.assertIn("HealMore", monster.known_skills)
                self.assertNotIn("HealMore", monster.pending_skills)
                return

        self.fail("Gasgon did not acquire HealAll in regression setup.")

if __name__ == "__main__":
    unittest.main()
