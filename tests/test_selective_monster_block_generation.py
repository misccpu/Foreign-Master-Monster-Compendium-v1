import io
import unittest
from contextlib import redirect_stdout
from types import SimpleNamespace
from unittest.mock import patch

import monster_block_generator as mbg


class TestSelectiveMonsterBlockGeneration(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.game_data = mbg.load_game_data()
        cls.monster_data = mbg.get_monster_data(
            "LizardFly", "1-18", cls.game_data
        )

    def generate(self, sections=None, bard_entries=None):
        return mbg.generate_monster_block(
            self.monster_data,
            self.game_data,
            bard_entries=bard_entries,
            sections=sections,
        )

    def test_default_sections_preserve_complete_block(self):
        default = self.generate()
        explicit = self.generate(sections={
            "skills", "unavailable", "minimums", "bard", "resistances"
        })
        self.assertEqual(default, explicit)
        self.assertIn("LizardFly", default)
        self.assertIn("Resistances:", default)
        self.assertIn("?Minimums:", default)
        self.assertNotIn("!Minimums:", default)

    def test_lizardfly_chart_shows_calculated_minimum_levels(self):
        block = self.generate(sections={"skills", "minimums"})

        self.assertIn("?Minimums:", block)
        self.assertIn("32?", block)
        self.assertNotIn(" -> !", block)
        self.assertIn(
            "IceStorm: HP 34 at recruitment to guarantee acquisition by Lv. 32",
            block,
        )
        self.assertIn(
            "Scorching: HP 34 at recruitment to guarantee acquisition by Lv. 32",
            block,
        )

    def test_resistance_only_includes_header_and_resistances(self):
        with patch.object(mbg, "analyze_monster") as analyze:
            block = self.generate(sections={"resistances"})
        analyze.assert_not_called()
        self.assertIn("LizardFly", block)
        self.assertIn("Resistances:", block)
        self.assertNotIn("BARD BOOSTS", block)
        self.assertNotIn("Recruitment Stat Minimums:", block)

    def test_bard_only_does_not_run_skill_analysis(self):
        with patch.object(mbg, "analyze_monster") as analyze:
            block = self.generate(sections={"bard"}, bard_entries=[])
        analyze.assert_not_called()
        self.assertIn("LizardFly", block)
        self.assertNotIn("BARD BOOSTS", block)
        self.assertNotIn("Resistances:", block)

    def test_skill_only_omits_bard_and_resistance_sections(self):
        block = self.generate(sections={"skills"})
        self.assertIn("LizardFly", block)
        self.assertNotIn("BARD BOOSTS", block)
        self.assertNotIn("Resistances:", block)

    def test_header_is_always_included_even_with_empty_section_selection(self):
        block = self.generate(sections=set())
        self.assertIn("LizardFly", block)
        self.assertNotIn("Resistances:", block)
        self.assertNotIn("BARD BOOSTS", block)

    def test_full_compendium_applies_monster_and_section_filters(self):
        game_data = SimpleNamespace(
            foreign_master_monsters={
                "Alpha": [{"pool": "1-18", "level": "5"}],
                "Beta": [{"pool": "19-38", "level": "8"}],
            }
        )
        generated = []
        output = io.StringIO()

        def fake_generate(monster_data, data, bard_entries, sections=None):
            generated.append((monster_data.name, sections))
            return "HEADER " + monster_data.name + "\n\nBARD"

        def fake_get_monster_data(name, pool, data, recruitment_level=None):
            return SimpleNamespace(name=name)

        with (
            patch.object(mbg, "load_game_data", return_value=game_data),
            patch.object(mbg, "audit_combo_recipes", return_value=[]),
            patch.object(mbg, "get_monster_data", side_effect=fake_get_monster_data),
            patch.object(mbg, "generate_monster_block", side_effect=fake_generate),
            redirect_stdout(output),
        ):
            mbg.generate_full_compendium(
                bard_data_path="missing-bard-data.json",
                monster_names={"Beta"},
                sections={"bard"},
            )

        self.assertEqual(generated, [("Beta", {"bard"})])
        self.assertIn("HEADER Beta", output.getvalue())
        self.assertNotIn("HEADER Alpha", output.getvalue())

    def test_selective_generation_skips_entries_without_selected_content(self):
        game_data = SimpleNamespace(
            foreign_master_monsters={
                "Alpha": [{"pool": "1-18", "level": "5"}],
            }
        )
        output = io.StringIO()

        with (
            patch.object(mbg, "load_game_data", return_value=game_data),
            patch.object(mbg, "audit_combo_recipes", return_value=[]),
            patch.object(
                mbg, "get_monster_data",
                return_value=SimpleNamespace(name="Alpha")
            ),
            patch.object(mbg, "generate_monster_block", return_value="HEADER ONLY"),
            redirect_stdout(output),
        ):
            mbg.generate_full_compendium(
                bard_data_path="missing-bard-data.json",
                sections={"bard"},
            )

        self.assertNotIn("HEADER ONLY", output.getvalue())
        self.assertIn("Skipped (no selected content): 1", output.getvalue())

    def test_unknown_section_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "Unknown monster-block section"):
            self.generate(sections={"bard", "growth"})

    def test_section_names_are_validated_before_monster_analysis(self):
        with patch.object(mbg, "create_monster") as create:
            with self.assertRaises(ValueError):
                self.generate(sections={"not-a-section"})
        create.assert_not_called()


if __name__ == "__main__":
    unittest.main()
