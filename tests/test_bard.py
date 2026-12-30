
import unittest
from unittest.mock import patch
import monster_block_generator as mbg
import bard_analysis as ba
from types import SimpleNamespace

from monster_block_generator import (
    STATS,
    Monster,
    create_monster,
    load_game_data,
    get_valid_max_levels,
    create_scenario_starting_states,
    create_skill_scenarios
)

from bard_analysis import (
    visit_bard,
    get_bard_target_chains,
    get_bard_chain_progress,
    get_bard_level_ups,
    get_bard_upgrade_horizon,
    run_bard_iteration,
    run_bard_analysis,
    update_bard_stat_thresholds,
    initialize_bard_stat_thresholds,
)


class TestSkillScenarioSnapshots(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.game_data = load_game_data()

    def setUp(self):
        self.monster_data = mbg.get_monster_data(
            "LizardFly",
            "1-18",
            self.game_data
        )
        self.valid_max_levels = get_valid_max_levels(self.monster_data)
        self.branch_level, self.starting_states = (
            create_scenario_starting_states(
                self.monster_data,
                self.game_data,
                self.valid_max_levels
            )
        )
        self.scenarios = create_skill_scenarios(
            self.starting_states,
            self.valid_max_levels,
            self.branch_level
        )

    def test_retains_completed_80_and_100_percent_states_at_each_ml(self):
        for max_level in self.valid_max_levels:
            for percentage in (80, 100):
                with self.subTest(max_level=max_level, percentage=percentage):
                    scenario = self.scenarios[(max_level, percentage)]
                    snapshot = scenario.monster_snapshot

                    self.assertIsInstance(snapshot, Monster)
                    self.assertEqual(snapshot.level, max_level)
                    self.assertEqual(snapshot.variance, percentage)

    def test_snapshots_are_independent_of_each_other_and_working_copies(self):
        snapshot_80 = self.scenarios[
            (self.valid_max_levels[0], 80)
        ].monster_snapshot
        snapshot_100 = self.scenarios[
            (self.valid_max_levels[0], 100)
        ].monster_snapshot

        self.assertIsNot(snapshot_80, snapshot_100)

        original_stats = snapshot_80.stats.copy()
        working_copy = snapshot_80.copy()
        working_copy.stats["hp"] += 20

        self.assertEqual(snapshot_80.stats, original_stats)
        self.assertNotEqual(working_copy.stats, snapshot_80.stats)



class TestTraditionalProgressionDiagnostics(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.game_data = load_game_data()

    def test_records_shared_and_independent_natural_level_sequences(self):
        monster_data = mbg.get_monster_data(
            "LizardFly", "1-18", self.game_data
        )
        analysis = mbg.analyze_monster(monster_data, self.game_data)
        diagnostic = analysis.diagnostic

        self.assertEqual(
            set(diagnostic["recruitment_states"]),
            {"80", "100"}
        )
        self.assertEqual(
            set(diagnostic["shared_progression"]),
            {"80", "100"}
        )
        self.assertEqual(
            set(diagnostic["branch_states"]),
            {"80", "100"}
        )

        for percentage in ("80", "100"):
            recruitment = diagnostic["recruitment_states"][percentage]
            branch = diagnostic["branch_states"][percentage]
            shared_events = diagnostic["shared_progression"][percentage]

            self.assertEqual(
                recruitment["level"],
                monster_data.recruitment_level
            )
            self.assertEqual(branch["level"], diagnostic["branch_level"])
            self.assertEqual(
                len(shared_events),
                diagnostic["branch_level"] - monster_data.recruitment_level
            )

            for event in shared_events:
                self.assertEqual(
                    event["state_after"]["level"],
                    event["level"]
                )
                self.assertEqual(
                    event["state_before"]["level"] + 1,
                    event["state_after"]["level"]
                )
                self.assertIn("stat_gains", event)
                self.assertIn("learned_skills", event)
                self.assertIn("unavailable_skills", event)
                self.assertIn("combo_warnings_added", event)
                for stat in mbg.STATS:
                    self.assertEqual(
                        event["state_before"]["stats"][stat]
                        + event["stat_gains"][stat],
                        event["state_after"]["stats"][stat]
                    )

        expected_scenarios = len(analysis.scenarios)
        self.assertEqual(len(diagnostic["scenarios"]), expected_scenarios)

        for scenario in diagnostic["scenarios"]:
            self.assertEqual(
                scenario["final_state"]["level"],
                scenario["max_level"]
            )
            self.assertEqual(
                scenario["branch_state"]["level"],
                diagnostic["branch_level"]
            )
            self.assertEqual(
                len(scenario["level_events"]),
                scenario["max_level"] - diagnostic["branch_level"]
            )
            self.assertEqual(
                scenario["outcome"]["pending_skills"],
                scenario["final_state"]["pending_skills"]
            )
            for event in scenario["level_events"]:
                self.assertEqual(
                    event["state_after"]["level"],
                    event["level"]
                )
                for stat in mbg.STATS:
                    self.assertEqual(
                        event["state_before"]["stats"][stat]
                        + event["stat_gains"][stat],
                        event["state_after"]["stats"][stat]
                    )

    def test_diagnostic_capture_does_not_change_existing_analysis_results(self):
        monster_data = mbg.get_monster_data(
            "LizardFly", "1-18", self.game_data
        )
        analysis = mbg.analyze_monster(monster_data, self.game_data)

        self.assertTrue(analysis.diagnostic)
        self.assertEqual(
            set(analysis.scenarios),
            {
                (scenario["max_level"], scenario["variance"])
                for scenario in analysis.diagnostic["scenarios"]
            }
        )
        for key, scenario in analysis.scenarios.items():
            matching = next(
                item for item in analysis.diagnostic["scenarios"]
                if (item["max_level"], item["variance"]) == key
            )
            self.assertEqual(
                matching["learned_endpoint_skills"],
                scenario.learned_skills
            )
            self.assertEqual(
                matching["final_state"]["stats"],
                scenario.monster_snapshot.stats
            )


class TestUnavailableSkillTracking(unittest.TestCase):

    def make_monster(self):
        monster = Monster.__new__(Monster)
        monster.data = SimpleNamespace(
            name="TestMonster",
            recruitment_level=1,
            max_level=10,
            growth_values={stat: 0 for stat in STATS}
        )
        monster.game_data = SimpleNamespace(
            growths_by_level={
                1: {0: 0},
                2: {0: 1}
            },
            skills={
                "StatMissed": {
                    "level": 2, "hp": 10, "mp": 0, "atk": 0,
                    "def": 0, "agl": 0, "int": 0
                },
                "FutureSkill": {
                    "level": 3, "hp": 10, "mp": 0, "atk": 0,
                    "def": 0, "agl": 0, "int": 0
                },
                "BaseSkill": {
                    "level": 2, "hp": 0, "mp": 0, "atk": 0,
                    "def": 0, "agl": 0, "int": 0
                },
                "UpgradeSkill": {
                    "level": 2, "hp": 10, "mp": 0, "atk": 0,
                    "def": 0, "agl": 0, "int": 0
                },
                "ComboSkill": {
                    "level": 2, "hp": 10, "mp": 0, "atk": 0,
                    "def": 0, "agl": 0, "int": 0
                }
            },
            upgrades={"BaseSkill": "UpgradeSkill"},
            combos={"ComboSkill": ["MissingPrerequisite"]}
        )
        monster.variance = 100
        monster.level = 1
        monster.stats = {stat: 0 for stat in STATS}
        monster.known_skills = []
        monster.natural_skills = []
        monster.possible_skills = [
            "StatMissed", "FutureSkill", "BaseSkill",
            "UpgradeSkill", "ComboSkill"
        ]
        monster.pending_skills = monster.possible_skills.copy()
        monster.level_history = []
        monster.combo_warnings = []
        return monster

    def test_records_only_stat_blocked_skills_after_level_up(self):
        monster = self.make_monster()

        self.assertTrue(monster.level_up())

        history = monster.level_history[-1]
        self.assertEqual(history["learned_skills"], ["BaseSkill"])
        self.assertEqual(history["unavailable_skills"], ["StatMissed"])

    def test_unavailable_tracking_does_not_change_pending_or_known_skills(self):
        monster = self.make_monster()

        monster.level_up()

        self.assertEqual(monster.known_skills, ["BaseSkill"])
        self.assertEqual(
            monster.pending_skills,
            ["StatMissed", "FutureSkill", "UpgradeSkill", "ComboSkill"]
        )

    def test_level_down_remains_compatible_with_added_history_data(self):
        monster = self.make_monster()
        original_stats = monster.stats.copy()
        original_pending = monster.pending_skills.copy()

        monster.level_up()
        self.assertTrue(monster.level_down())

        self.assertEqual(monster.level, 1)
        self.assertEqual(monster.stats, original_stats)
        self.assertEqual(monster.pending_skills, original_pending)



class TestBardStatThresholds(unittest.TestCase):

    def setUp(self):
        self.monster = SimpleNamespace(
            game_data=SimpleNamespace(
                skills={
                    "FrigidAir": {
                        "hp": 21, "mp": 0, "atk": 0,
                        "def": 0, "agl": 0, "int": 0
                    },
                    "IceAir": {
                        "hp": 70, "mp": 0, "atk": 0,
                        "def": 0, "agl": 0, "int": 0
                    },
                    "IceStorm": {
                        "hp": 140, "mp": 0, "atk": 0,
                        "def": 0, "agl": 0, "int": 0
                    },
                    "WhiteAir": {
                        "hp": 210, "mp": 0, "atk": 0,
                        "def": 0, "agl": 0, "int": 0
                    },
                    "Firebane": {
                        "hp": 0, "mp": 34, "atk": 0,
                        "def": 0, "agl": 0, "int": 52
                    },
                    "Firebolt": {
                        "hp": 0, "mp": 96, "atk": 0,
                        "def": 0, "agl": 0, "int": 122
                    }
                },
                upgrades={
                    "FrigidAir": "IceAir",
                    "IceAir": "IceStorm",
                    "IceStorm": "WhiteAir",
                    "Firebane": "Firebolt"
                }
            )
        )

    def test_initializes_thresholds_from_all_pending_skills(self):
        self.monster.pending_skills = ["IceStorm", "Firebane"]

        thresholds = initialize_bard_stat_thresholds(self.monster)

        self.assertEqual(
            thresholds,
            {
                "hp": 210, "mp": 96, "atk": 0,
                "def": 0, "agl": 0, "int": 122
            }
        )

    def test_initializes_zero_thresholds_when_no_skills_are_pending(self):
        self.monster.pending_skills = []

        thresholds = initialize_bard_stat_thresholds(self.monster)

        self.assertEqual(
            thresholds,
            {stat: 0 for stat in STATS}
        )

    def test_initialization_does_not_change_pending_skills(self):
        self.monster.pending_skills = ["IceStorm", "Firebane"]
        original_pending = self.monster.pending_skills.copy()

        initialize_bard_stat_thresholds(self.monster)

        self.assertEqual(self.monster.pending_skills, original_pending)

    def test_includes_missed_skill_and_every_remaining_upgrade(self):
        thresholds = update_bard_stat_thresholds(
            self.monster,
            ["IceStorm"]
        )

        self.assertEqual(
            thresholds,
            {
                "hp": 210, "mp": 0, "atk": 0,
                "def": 0, "agl": 0, "int": 0
            }
        )

    def test_consolidates_requirements_across_multiple_chains(self):
        thresholds = update_bard_stat_thresholds(
            self.monster,
            ["IceStorm", "Firebane"]
        )

        self.assertEqual(
            thresholds,
            {
                "hp": 210, "mp": 96, "atk": 0,
                "def": 0, "agl": 0, "int": 122
            }
        )

    def test_existing_thresholds_only_increase(self):
        starting = {
            "hp": 220, "mp": 80, "atk": 15,
            "def": 25, "agl": 35, "int": 110
        }

        thresholds = update_bard_stat_thresholds(
            self.monster,
            ["Firebane"],
            starting
        )

        self.assertEqual(
            thresholds,
            {
                "hp": 220, "mp": 96, "atk": 15,
                "def": 25, "agl": 35, "int": 122
            }
        )

    def test_singleton_can_set_threshold_above_every_chain_skill(self):
        self.monster.game_data.skills["Singleton"] = {
            "hp": 250, "mp": 0, "atk": 0,
            "def": 0, "agl": 0, "int": 0
        }

        thresholds = update_bard_stat_thresholds(
            self.monster,
            ["IceStorm", "Firebane", "Singleton"]
        )

        self.assertEqual(
            thresholds,
            {
                "hp": 250, "mp": 96, "atk": 0,
                "def": 0, "agl": 0, "int": 122
            }
        )

    def test_empty_missed_skill_list_preserves_existing_thresholds(self):
        starting = {
            "hp": 12, "mp": 24, "atk": 36,
            "def": 48, "agl": 60, "int": 72
        }

        self.assertEqual(
            update_bard_stat_thresholds(self.monster, [], starting),
            starting
        )


class TestVisitBard(unittest.TestCase):

    def make_monster(self, stats):
        return SimpleNamespace(stats=stats.copy())

    def test_uses_stat_weights(self):
        monster = self.make_monster({
            "hp": 100,
            "mp": 100,
            "atk": 100,
            "def": 100,
            "agl": 40,
            "int": 100
        })
        boosts = {stat: 0 for stat in STATS}

        selected = visit_bard(monster, boosts)

        self.assertEqual(selected, "agl")
        self.assertEqual(boosts["agl"], 20)

    def test_uses_tie_break_order(self):
        monster = self.make_monster({
            "hp": 50,
            "mp": 50,
            "atk": 50,
            "def": 50,
            "agl": 50,
            "int": 50
        })
        boosts = {stat: 0 for stat in STATS}

        selected = visit_bard(monster, boosts)

        self.assertEqual(selected, "hp")

    def test_recalculates_after_each_visit(self):
        monster = self.make_monster({
            "hp": 10,
            "mp": 30,
            "atk": 50,
            "def": 70,
            "agl": 100,
            "int": 100
        })
        boosts = {stat: 0 for stat in STATS}

        first = visit_bard(monster, boosts)
        second = visit_bard(monster, boosts)

        self.assertEqual(first, "hp")
        self.assertEqual(second, "hp")
        self.assertEqual(boosts["hp"], 40)

    def test_does_not_modify_natural_stats(self):
        original_stats = {
            "hp": 10,
            "mp": 30,
            "atk": 50,
            "def": 70,
            "agl": 100,
            "int": 100
        }
        monster = self.make_monster(original_stats)
        boosts = {stat: 0 for stat in STATS}

        visit_bard(monster, boosts)

        self.assertEqual(monster.stats, original_stats)



class TestBardVisitThresholdBoundary(unittest.TestCase):
    def test_one_point_int_boundary_changes_bard_visit_count(self):
        thresholds = {
            "hp": 0, "mp": 82, "atk": 0,
            "def": 0, "agl": 0, "int": 80
        }
        starting_stats = {
            "hp": 106, "mp": 37, "atk": 84,
            "def": 59, "agl": 62
        }

        below_boundary = SimpleNamespace(
            stats={**starting_stats, "int": 79}
        )
        at_boundary = SimpleNamespace(
            stats={**starting_stats, "int": 80}
        )

        below_result = ba.run_bard_visits_to_thresholds(
            below_boundary, thresholds
        )
        boundary_result = ba.run_bard_visits_to_thresholds(
            at_boundary, thresholds
        )

        self.assertTrue(below_result["success"])
        self.assertEqual(below_result["visits"], 56)
        self.assertEqual(
            below_result["boost_order"][:8],
            ["mp", "mp", "def", "mp", "def", "atk", "mp", "def"]
        )
        self.assertEqual(
            below_result["boost_order"][-4:],
            ["def", "atk", "hp", "int"]
        )

        self.assertTrue(boundary_result["success"])
        self.assertEqual(boundary_result["visits"], 4)
        self.assertEqual(
            boundary_result["boost_order"],
            ["mp", "mp", "def", "mp"]
        )

        # A one-point INT increase satisfies the INT threshold immediately.
        # Below it, the greedy weighted-stat selection keeps boosting other
        # stats until INT becomes the lowest weighted stat.
        self.assertEqual(
            below_result["boost_totals"]["int"], 20
        )
        self.assertEqual(
            boundary_result["boost_totals"]["int"], 0
        )


class TestBardTargetChains(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.game_data = load_game_data()

    def make_monster(self, pending_skills):
        monster = Monster.__new__(Monster)
        monster.game_data = self.game_data
        monster.pending_skills = pending_skills
        monster.known_skills = []

        # Include every skill appearing in the authoritative upgrade data.
        monster.possible_skills = list(dict.fromkeys(
            list(self.game_data.upgrades.keys())
            + list(self.game_data.upgrades.values())
        ))

        return monster

    def test_targets_entire_chain_when_base_skill_is_missed(self):
        monster = self.make_monster(["IceAir"])

        result = get_bard_target_chains(monster)

        self.assertEqual(
            result,
            [["FrigidAir", "IceAir", "IceStorm", "WhiteAir"]]
        )

    def test_targets_entire_chain_when_later_upgrade_is_missed(self):
        monster = self.make_monster(["IceStorm"])

        result = get_bard_target_chains(monster)

        self.assertEqual(
            result,
            [["FrigidAir", "IceAir", "IceStorm", "WhiteAir"]]
        )

    def test_does_not_duplicate_chain_for_multiple_missed_skills(self):
        monster = self.make_monster(["IceAir", "IceStorm"])

        result = get_bard_target_chains(monster)

        self.assertEqual(
            result,
            [["FrigidAir", "IceAir", "IceStorm", "WhiteAir"]]
        )

    def test_targets_multiple_chains(self):
        monster = self.make_monster(["IceStorm", "Firebane"])

        result = get_bard_target_chains(monster)

        self.assertEqual(
            result,
            [
                ["Firebal", "Firebane", "Firebolt"],
                ["FrigidAir", "IceAir", "IceStorm", "WhiteAir"]
            ]
        )

    def test_does_not_target_chains_without_missed_skills(self):
        monster = self.make_monster([])

        result = get_bard_target_chains(monster)

        self.assertEqual(result, [])

    def test_identifies_targets_from_real_monster_at_ml(self):
        monster = create_monster(
            "LizardFly",
            "1-18",
            self.game_data
        )

        monster.level_up(monster.data.max_level - monster.level)

        pending_at_ml = set(monster.pending_skills)
        result = get_bard_target_chains(monster)

        self.assertTrue(
            pending_at_ml,
            msg="LizardFly should have skills pending at ML."
        )
        self.assertTrue(result)

        for skill in pending_at_ml:
            self.assertTrue(
                any(skill in chain for chain in result),
                msg="Pending skill missing from Bard targets: {}".format(skill)
            )

    def test_calculates_remaining_chain_links(self):
        monster = self.make_monster(["IceAir"])
        monster.known_skills = ["FrigidAir"]

        chains = get_bard_target_chains(monster)
        progress = get_bard_chain_progress(monster, chains)

        self.assertEqual(
            progress["FrigidAir"]["remaining_links"],
            3
        )

    def test_calculates_remaining_links_across_multiple_chains(self):
        monster = self.make_monster(["IceStorm", "Firebane"])
        monster.known_skills = [
            "FrigidAir",
            "IceAir",
            "Firebal"
        ]

        chains = get_bard_target_chains(monster)
        progress = get_bard_chain_progress(monster, chains)

        self.assertEqual(
            progress["FrigidAir"]["remaining_links"],
            2
        )
        self.assertEqual(
            progress["Firebal"]["remaining_links"],
            2
        )

    def test_uses_longest_remaining_chain_for_x(self):
        monster = self.make_monster(["IceStorm", "Firebane"])
        monster.known_skills = [
            "FrigidAir",
            "IceAir",
            "Firebal"
        ]

        chains = get_bard_target_chains(monster)
        progress = get_bard_chain_progress(monster, chains)

        self.assertEqual(get_bard_level_ups(progress), 2)

    def test_returns_zero_when_no_links_remain(self):
        progress = {}

        self.assertEqual(get_bard_level_ups(progress), 0)

    def test_counts_remaining_links_from_current_upgrade(self):
        monster = self.make_monster(["IceStorm"])
        monster.known_skills = ["IceStorm"]

        chains = get_bard_target_chains(monster)
        progress = get_bard_chain_progress(monster, chains)

        self.assertEqual(
            progress["FrigidAir"]["remaining_skills"],
            ["WhiteAir"]
        )
        self.assertEqual(
            get_bard_level_ups(progress),
            1
        )


    def test_upgrade_horizon_counts_remaining_links_after_known_skill(self):
        monster = self.make_monster(["IceAir"])
        monster.known_skills = ["FrigidAir"]

        self.assertEqual(get_bard_upgrade_horizon(monster), 3)

    def test_upgrade_horizon_uses_longest_of_multiple_chains(self):
        monster = self.make_monster(["IceStorm", "Firebane"])
        monster.known_skills = ["FrigidAir", "IceAir", "Firebal"]

        self.assertEqual(get_bard_upgrade_horizon(monster), 2)

    def test_upgrade_horizon_is_zero_without_pending_skills(self):
        monster = self.make_monster([])

        self.assertEqual(get_bard_upgrade_horizon(monster), 0)

class TestRunBardVisitsToThresholds(unittest.TestCase):

    def make_monster(self, stats):
        return SimpleNamespace(stats=stats.copy())

    def test_visits_until_all_six_thresholds_are_met(self):
        monster = self.make_monster({
            "hp": 10, "mp": 30, "atk": 50,
            "def": 70, "agl": 100, "int": 100
        })
        thresholds = {
            "hp": 30, "mp": 30, "atk": 50,
            "def": 70, "agl": 100, "int": 100
        }

        result = ba.run_bard_visits_to_thresholds(monster, thresholds)

        self.assertTrue(result["success"])
        self.assertEqual(result["visits"], 1)
        self.assertEqual(result["boost_order"], ["hp"])
        self.assertEqual(result["boost_totals"]["hp"], 20)

    def test_preserves_existing_bard_boosts_and_visit_history(self):
        monster = self.make_monster({
            "hp": 10, "mp": 30, "atk": 50,
            "def": 70, "agl": 100, "int": 100
        })
        thresholds = {
            "hp": 50, "mp": 30, "atk": 50,
            "def": 70, "agl": 100, "int": 100
        }
        existing_boosts = {
            "hp": 20, "mp": 0, "atk": 0,
            "def": 0, "agl": 0, "int": 0
        }

        result = ba.run_bard_visits_to_thresholds(
            monster,
            thresholds,
            bard_boosts=existing_boosts,
            boost_order=["hp"]
        )

        self.assertTrue(result["success"])
        self.assertEqual(result["visits"], 1)
        self.assertEqual(result["boost_order"], ["hp", "hp"])
        self.assertEqual(result["boost_totals"]["hp"], 40)
        self.assertEqual(existing_boosts["hp"], 20)

    def test_no_visits_when_thresholds_are_already_met(self):
        monster = self.make_monster({
            "hp": 30, "mp": 30, "atk": 50,
            "def": 70, "agl": 100, "int": 100
        })
        thresholds = {
            "hp": 30, "mp": 30, "atk": 50,
            "def": 70, "agl": 100, "int": 100
        }

        result = ba.run_bard_visits_to_thresholds(monster, thresholds)

        self.assertTrue(result["success"])
        self.assertEqual(result["visits"], 0)
        self.assertEqual(result["boost_order"], [])



class TestBardLevelUpAnalysis(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.game_data = load_game_data()

    def test_classifies_all_four_skill_change_cases_and_recalculates_x(self):
        monster = create_monster("LizardFly", "1-18", self.game_data)
        base_skill = next(
            skill for skill in self.game_data.skills
            if monster.get_upgrade_prerequisite(skill) is None
            and skill in monster.possible_skills
        )
        upgrade_skill = next(
            skill for skill in self.game_data.skills
            if monster.get_upgrade_prerequisite(skill) is not None
        )
        thresholds = {stat: 0 for stat in STATS}
        monster.level_history.append({
            "learned_skills": [base_skill, upgrade_skill],
            "unavailable_skills": [base_skill, upgrade_skill]
        })

        result = ba.analyze_bard_level_up(monster, thresholds)

        self.assertEqual(result["acquired_base_skills"], [base_skill])
        self.assertEqual(result["acquired_upgrades"], [upgrade_skill])
        self.assertEqual(result["missed_base_skills"], [base_skill])
        self.assertEqual(result["missed_upgrades"], [upgrade_skill])
        self.assertTrue(result["skill_state_changed"])
        self.assertIsInstance(result["x"], int)
        self.assertGreaterEqual(result["x"], 0)

    def test_no_skill_change_does_not_recalculate_x_or_raise_thresholds(self):
        monster = create_monster("LizardFly", "1-18", self.game_data)
        thresholds = {stat: 0 for stat in STATS}
        monster.level_history.append({
            "learned_skills": [],
            "unavailable_skills": []
        })

        result = ba.analyze_bard_level_up(monster, thresholds)

        self.assertFalse(result["skill_state_changed"])
        self.assertIsNone(result["x"])
        self.assertEqual(result["thresholds"], thresholds)
        self.assertFalse(result["thresholds_increased"])

    def test_missed_skill_recalculates_x_without_raising_existing_thresholds(self):
        original_upgrades = self.game_data.upgrades.copy()
        original_skills = {
            name: self.game_data.skills.get(name)
            for name in ("TestBase", "TestUpgrade")
        }
        try:
            self.game_data.upgrades["TestBase"] = "TestUpgrade"
            self.game_data.skills["TestBase"] = {
                "level": 1, "hp": 50, **{
                    stat: 0 for stat in STATS if stat != "hp"
                }
            }
            self.game_data.skills["TestUpgrade"] = {
                "level": 1, "hp": 80, **{
                    stat: 0 for stat in STATS if stat != "hp"
                }
            }
            monster = create_monster("LizardFly", "1-18", self.game_data)
            monster.possible_skills = ["TestBase", "TestUpgrade"]
            monster.pending_skills = ["TestBase", "TestUpgrade"]
            monster.known_skills = []
            monster.level_history.append({
                "learned_skills": [],
                "unavailable_skills": ["TestBase"]
            })
            thresholds = {stat: 0 for stat in STATS}
            thresholds["hp"] = 100

            result = ba.analyze_bard_level_up(monster, thresholds)

            self.assertTrue(result["skill_state_changed"])
            self.assertEqual(result["missed_base_skills"], ["TestBase"])
            self.assertEqual(result["x"], 2)
            self.assertEqual(result["thresholds"], thresholds)
            self.assertFalse(result["thresholds_increased"])
        finally:
            self.game_data.upgrades.clear()
            self.game_data.upgrades.update(original_upgrades)
            for name, value in original_skills.items():
                if value is None:
                    self.game_data.skills.pop(name, None)
                else:
                    self.game_data.skills[name] = value



class TestBardIteration(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.game_data = load_game_data()

    def test_no_pending_skills_levels_naturally_to_ml_plus_two(self):
        monster = create_monster("LizardFly", "1-18", self.game_data)
        monster.pending_skills.clear()
        monster.possible_skills.clear()
        original_level = monster.level
        original_stats = monster.stats.copy()

        result = ba.run_bard_iteration(
            monster,
            original_level + 1
        )

        self.assertTrue(result["success"])
        self.assertEqual(
            result["final_level"],
            monster.data.max_level + 2
        )
        self.assertEqual(result["visits"], 0)
        self.assertEqual(result["x_history"], [0])
        self.assertEqual(monster.level, original_level)
        self.assertEqual(monster.stats, original_stats)

    def test_records_level_by_level_skill_checks(self):
        monster = create_monster("LizardFly", "1-18", self.game_data)
        monster.pending_skills.clear()
        monster.possible_skills.clear()
        target_level = monster.level + 1

        result = ba.run_bard_iteration(monster, target_level)

        checked_levels = [event["level"] for event in result["events"]]
        self.assertEqual(
            checked_levels,
            list(range(target_level, monster.data.max_level + 3))
        )


    def test_retains_bard_boosts_across_two_successive_missed_skills(self):
        monster = create_monster("LizardFly", "1-18", self.game_data)
        roots = [
            skill for skill in monster.natural_skills
            if monster.get_upgrade_chain_id(skill) == skill
        ]
        self.assertGreaterEqual(len(roots), 2)
        first_skill, second_skill = roots[:2]
        target_level = monster.level + 1

        def get_chain(root):
            chain = [root]
            skill = self.game_data.upgrades.get(root)
            while skill is not None:
                chain.append(skill)
                skill = self.game_data.upgrades.get(skill)
            return chain

        first_chain = get_chain(first_skill)
        second_chain = get_chain(second_skill)
        target_skills = first_chain + second_chain
        monster.possible_skills = target_skills.copy()
        monster.pending_skills = [first_skill, second_skill]
        monster.natural_skills = [first_skill, second_skill]
        monster.known_skills = []

        hp_growth = monster.data.growth_values["hp"]
        natural_hp_at_first = monster.stats["hp"] + (
            self.game_data.growths_by_level[target_level][hp_growth]
            - self.game_data.growths_by_level[monster.level][hp_growth]
        )
        natural_hp_at_second = natural_hp_at_first + (
            self.game_data.growths_by_level[target_level + 1][hp_growth]
            - self.game_data.growths_by_level[target_level][hp_growth]
        )
        original_requirements = {
            skill: self.game_data.skills[skill].copy()
            for skill in target_skills
        }
        natural_stats_at_start = monster.stats.copy()

        def deterministic_hp_bard(_monster, boosts):
            boosts["hp"] += 20
            return "hp"

        try:
            for skill in target_skills:
                self.game_data.skills[skill].update({
                    stat: 0 for stat in STATS
                })
                self.game_data.skills[skill]["level"] = monster.data.max_level + 10

            self.game_data.skills[first_skill]["level"] = target_level
            self.game_data.skills[first_skill]["hp"] = natural_hp_at_first + 1
            self.game_data.skills[second_skill]["level"] = target_level + 1
            self.game_data.skills[second_skill]["hp"] = natural_hp_at_second + 21

            with (
                patch.object(
                    ba,
                    "initialize_bard_stat_thresholds",
                    return_value={stat: 0 for stat in STATS}
                ),
                patch.object(
                    ba,
                    "visit_bard",
                    side_effect=deterministic_hp_bard
                )
            ):
                result = ba.run_bard_iteration(monster, target_level)

            diagnostic = result["diagnostic"]
            interventions = diagnostic["interventions"]
            level_events = diagnostic["level_events"]

            # The controlled scenario focuses on the two target skills;
            # other natural/derived pending skills may remain at ML+2.
            self.assertEqual(
                result["final_level"],
                monster.data.max_level + 2
            )
            self.assertEqual(result["visits"], 2)
            self.assertEqual(
                [item["trigger"] for item in interventions],
                ["missed_skill", "missed_skill"]
            )
            self.assertEqual(
                [len(item["visits"]) for item in interventions],
                [1, 1]
            )
            self.assertEqual(
                [item["boosted_stat"] for intervention in interventions
                 for item in intervention["visits"]],
                ["hp", "hp"]
            )

            attempts = [
                event for event in level_events
                if event["attempted_level"] in (target_level, target_level + 1)
            ]
            self.assertEqual(
                [(event["attempted_level"], event["status"]) for event in attempts],
                [
                    (target_level, "rewound_for_bard"),
                    (target_level, "completed"),
                    (target_level + 1, "rewound_for_bard"),
                    (target_level + 1, "completed")
                ]
            )
            self.assertEqual(
                attempts[0]["unavailable_skills"], [first_skill]
            )
            self.assertIn(first_skill, attempts[1]["learned_skills"])
            self.assertEqual(
                attempts[2]["unavailable_skills"], [second_skill]
            )
            self.assertIn(second_skill, attempts[3]["learned_skills"])

            # The second intervention must retain the first +20 HP boost,
            # then add another +20 rather than restarting from zero.
            second_visit = interventions[1]["visits"][0]
            self.assertEqual(second_visit["boosts_before"]["hp"], 20)
            self.assertEqual(second_visit["boosts_after"]["hp"], 40)
            self.assertEqual(result["boost_totals"]["hp"], 40)
            self.assertGreaterEqual(
                attempts[3]["state_after"]["effective_stats"]["hp"],
                self.game_data.skills[second_skill]["hp"]
            )
            self.assertLess(
                attempts[3]["state_after"]["stats"]["hp"],
                self.game_data.skills[second_skill]["hp"]
            )
            self.assertEqual(
                result["monster"].stats["hp"],
                natural_stats_at_start["hp"]
                + sum(
                    event["stat_gains"]["hp"]
                    for event in level_events
                    if event["status"] == "completed"
                )
            )
            self.assertNotIn(first_skill, result["monster"].pending_skills)
            self.assertNotIn(second_skill, result["monster"].pending_skills)
            self.assertEqual(monster.stats, natural_stats_at_start)
            self.assertEqual(monster.level, target_level - 1)

        finally:
            for skill, requirements in original_requirements.items():
                self.game_data.skills[skill].clear()
                self.game_data.skills[skill].update(requirements)


    def test_rewinds_after_new_miss_bards_and_retries_same_level(self):
        monster = create_monster("LizardFly", "1-18", self.game_data)
        target_skill = next(
            skill for skill in monster.natural_skills
            if skill in monster.pending_skills
            and monster.get_upgrade_chain_id(skill) == skill
        )
        target_level = monster.level + 1

        # Isolate one natural skill and its upgrade chain so this test exercises
        # the complete rewind/Bard/retry loop without unrelated skill events.
        chain = [target_skill]
        next_skill = self.game_data.upgrades.get(target_skill)
        while next_skill is not None:
            chain.append(next_skill)
            next_skill = self.game_data.upgrades.get(next_skill)

        monster.possible_skills = chain.copy()
        monster.pending_skills = chain.copy()
        monster.natural_skills = [target_skill]
        monster.known_skills = []

        growth_value = monster.data.growth_values["hp"]
        natural_hp_after_growth = monster.stats["hp"] + (
            self.game_data.growths_by_level[target_level][growth_value]
            - self.game_data.growths_by_level[monster.level][growth_value]
        )

        original_requirements = {
            skill: self.game_data.skills[skill].copy()
            for skill in chain
        }

        def deterministic_hp_bard(_monster, boosts):
            boosts["hp"] += 20
            return "hp"

        try:
            for skill in chain:
                self.game_data.skills[skill].update({
                    stat: 0 for stat in STATS
                })
                self.game_data.skills[skill]["level"] = target_level

            # The first attempt misses by exactly one natural HP point.
            self.game_data.skills[target_skill]["hp"] = (
                natural_hp_after_growth + 1
            )
            natural_stats_at_start = monster.stats.copy()

            with (
                patch.object(
                    ba,
                    "initialize_bard_stat_thresholds",
                    return_value={stat: 0 for stat in STATS}
                ),
                patch.object(
                    ba,
                    "visit_bard",
                    side_effect=deterministic_hp_bard
                )
            ):
                result = ba.run_bard_iteration(monster, target_level)

            diagnostic = result["diagnostic"]
            level_events = diagnostic["level_events"]
            interventions = diagnostic["interventions"]

            self.assertTrue(result["success"], result["reason"])
            self.assertEqual(result["final_level"], monster.data.max_level + 2)
            self.assertEqual(result["visits"], 1)
            self.assertEqual(
                [item["trigger"] for item in interventions],
                ["missed_skill"]
            )
            self.assertEqual(len(interventions[0]["visits"]), 1)

            first_attempt = level_events[0]
            retry = level_events[1]
            self.assertEqual(first_attempt["attempted_level"], target_level)
            self.assertEqual(first_attempt["status"], "rewound_for_bard")
            self.assertEqual(first_attempt["unavailable_skills"], [target_skill])
            self.assertEqual(
                first_attempt["state_after_rewind"]["level"],
                target_level - 1
            )
            self.assertEqual(retry["attempted_level"], target_level)
            self.assertEqual(retry["status"], "completed")
            self.assertIn(target_skill, retry["learned_skills"])
            self.assertNotIn(target_skill, retry["unavailable_skills"])

            # The full iteration must refresh X from the changed skill state:
            # acquiring the base skill shortens the remaining upgrade chain.
            self.assertEqual(first_attempt["x_after"], first_attempt["x_before"])
            self.assertLess(retry["x_after"], retry["x_before"])
            self.assertIn(retry["x_after"], result["x_history"])
            self.assertEqual(retry["x_after"], retry["x_before"] - 1)

            # The Bard bonus makes the requirement pass, but never becomes a
            # permanent addition to the monster's natural stat block.
            self.assertEqual(result["boost_totals"]["hp"], 20)
            self.assertEqual(
                result["monster"].stats["hp"],
                natural_stats_at_start["hp"]
                + sum(
                    event["stat_gains"]["hp"]
                    for event in result["diagnostic"]["level_events"]
                    if event["status"] == "completed"
                )
            )
            self.assertGreaterEqual(
                retry["state_after"]["effective_stats"]["hp"],
                self.game_data.skills[target_skill]["hp"]
            )
            self.assertLess(
                retry["state_after"]["stats"]["hp"],
                self.game_data.skills[target_skill]["hp"]
            )
            # Later level-ups may upgrade the base skill, so the final known
            # skill should be the chain endpoint rather than necessarily the
            # original target skill.
            self.assertIn(chain[-1], result["monster"].known_skills)
            self.assertNotIn(target_skill, result["monster"].pending_skills)
            self.assertEqual(
                monster.stats,
                natural_stats_at_start
            )
            self.assertEqual(monster.level, target_level - 1)
        finally:
            for skill, requirements in original_requirements.items():
                self.game_data.skills[skill].clear()
                self.game_data.skills[skill].update(requirements)

    def test_rewinds_and_acquires_missed_upgrade_after_bard_intervention(self):
        monster = create_monster("LizardFly", "1-18", self.game_data)
        base_skill = next(
            skill for skill in monster.natural_skills
            if self.game_data.upgrades.get(skill) is not None
            and self.game_data.upgrades.get(
                self.game_data.upgrades[skill]
            ) is None
        )
        upgrade_skill = self.game_data.upgrades[base_skill]
        target_level = monster.level + 1

        # Start with the prerequisite already known. Only its next upgrade is
        # pending, so the full loop exercises an upgrade miss rather than a
        # base-skill miss.
        monster.possible_skills = [base_skill, upgrade_skill]
        monster.natural_skills = [base_skill]
        monster.known_skills = [base_skill]
        monster.pending_skills = [upgrade_skill]

        hp_growth = monster.data.growth_values["hp"]
        natural_hp_after_growth = monster.stats["hp"] + (
            self.game_data.growths_by_level[target_level][hp_growth]
            - self.game_data.growths_by_level[monster.level][hp_growth]
        )
        original_requirements = {
            skill: self.game_data.skills[skill].copy()
            for skill in (base_skill, upgrade_skill)
        }
        natural_stats_at_start = monster.stats.copy()

        def deterministic_hp_bard(_monster, boosts):
            boosts["hp"] += 20
            return "hp"

        try:
            for skill in (base_skill, upgrade_skill):
                self.game_data.skills[skill].update({
                    stat: 0 for stat in STATS
                })
                self.game_data.skills[skill]["level"] = target_level + 10

            self.game_data.skills[upgrade_skill]["level"] = target_level
            self.game_data.skills[upgrade_skill]["hp"] = (
                natural_hp_after_growth + 1
            )

            with (
                patch.object(
                    ba,
                    "initialize_bard_stat_thresholds",
                    return_value={stat: 0 for stat in STATS}
                ),
                patch.object(
                    ba,
                    "visit_bard",
                    side_effect=deterministic_hp_bard
                )
            ):
                result = ba.run_bard_iteration(monster, target_level)

            diagnostic = result["diagnostic"]
            events = diagnostic["level_events"]
            interventions = diagnostic["interventions"]

            self.assertTrue(result["success"], result["reason"])
            self.assertEqual(result["final_level"], monster.data.max_level + 2)
            self.assertEqual(result["visits"], 1)
            self.assertEqual(
                [item["trigger"] for item in interventions],
                ["missed_skill"]
            )
            self.assertEqual(len(interventions[0]["visits"]), 1)

            first_attempt, retry = events[:2]
            # Verify the recorded threshold transition and actual Bard visit,
            # not merely the final result of the retry.
            expected_hp_threshold = self.game_data.skills[upgrade_skill]["hp"]
            self.assertEqual(
                first_attempt["thresholds_before"]["hp"], 0
            )
            self.assertEqual(
                first_attempt["thresholds_after"]["hp"],
                expected_hp_threshold
            )
            self.assertTrue(first_attempt["thresholds_increased"])
            bard_visit = interventions[0]["visits"][0]
            self.assertEqual(bard_visit["boosted_stat"], "hp")
            self.assertEqual(bard_visit["boost_amount"], 20)
            self.assertEqual(
                bard_visit["natural_stats"]["hp"],
                natural_stats_at_start["hp"]
            )
            self.assertEqual(
                bard_visit["effective_stats_after"]["hp"],
                natural_stats_at_start["hp"] + 20
            )
            self.assertGreaterEqual(
                bard_visit["effective_stats_after"]["hp"],
                bard_visit["thresholds"]["hp"]
            )
            self.assertEqual(
                first_attempt["state_after_rewind"]["stats"],
                natural_stats_at_start
            )
            self.assertEqual(
                retry["state_before"]["stats"],
                first_attempt["state_after_rewind"]["stats"]
            )
            self.assertEqual(
                retry["state_before"]["bard_boosts"]["hp"], 20
            )
            self.assertEqual(first_attempt["attempted_level"], target_level)
            self.assertEqual(first_attempt["status"], "rewound_for_bard")
            self.assertEqual(first_attempt["unavailable_skills"], [upgrade_skill])
            self.assertEqual(first_attempt["missed_upgrades"], [upgrade_skill])
            self.assertEqual(first_attempt["x_before"], 1)
            self.assertEqual(first_attempt["x_after"], 1)
            self.assertEqual(
                first_attempt["state_after_rewind"]["level"],
                target_level - 1
            )

            self.assertEqual(retry["attempted_level"], target_level)
            self.assertEqual(retry["status"], "completed")
            self.assertIn(upgrade_skill, retry["learned_skills"])
            self.assertIn(upgrade_skill, retry["acquired_upgrades"])
            self.assertEqual(retry["x_before"], 1)
            self.assertEqual(retry["x_after"], 0)
            self.assertEqual(result["x_history"], [1, 1, 0])
            self.assertNotIn(upgrade_skill, result["monster"].pending_skills)
            self.assertIn(upgrade_skill, result["monster"].known_skills)

            self.assertEqual(result["boost_totals"]["hp"], 20)
            self.assertGreaterEqual(
                retry["state_after"]["effective_stats"]["hp"],
                self.game_data.skills[upgrade_skill]["hp"]
            )
            self.assertLess(
                retry["state_after"]["stats"]["hp"],
                self.game_data.skills[upgrade_skill]["hp"]
            )
            self.assertEqual(
                result["monster"].stats["hp"],
                natural_stats_at_start["hp"]
                + sum(
                    event["stat_gains"]["hp"]
                    for event in events
                    if event["status"] == "completed"
                )
            )
            self.assertEqual(monster.stats, natural_stats_at_start)
            self.assertEqual(monster.level, target_level - 1)
        finally:
            for skill, requirements in original_requirements.items():
                self.game_data.skills[skill].clear()
                self.game_data.skills[skill].update(requirements)


class TestBardAcquisition(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.game_data = load_game_data()

    def test_level_up_uses_bard_bonuses_without_mutating_natural_stats(self):
        monster = create_monster("LizardFly", "1-18", self.game_data)
        skill = next(
            skill for skill in monster.natural_skills
            if skill in monster.pending_skills
        )
        next_level = monster.level + 1
        natural_hp_after_growth = monster.stats["hp"] + (
            self.game_data.growths_by_level[next_level][monster.data.growth_values["hp"]]
            - self.game_data.growths_by_level[monster.level][monster.data.growth_values["hp"]]
        )
        requirements = self.game_data.skills[skill]
        original_requirements = requirements.copy()
        try:
            requirements.update({stat: 0 for stat in STATS})
            requirements["level"] = next_level
            requirements["hp"] = monster.stats["hp"] + 1
            natural_stats_before = monster.stats.copy()

            self.assertTrue(monster.level_up(stat_bonuses={"hp": 1}))

            self.assertIn(skill, monster.known_skills)
            self.assertNotIn(skill, monster.level_history[-1]["unavailable_skills"])
            self.assertEqual(
                monster.stats["hp"],
                natural_stats_before["hp"] + monster.level_history[-1]["gains"]["hp"]
            )
            self.assertEqual(
                monster.level_history[-1]["stats_after"],
                monster.stats
            )
        finally:
            requirements.clear()
            requirements.update(original_requirements)

    def test_level_up_without_bonuses_keeps_natural_requirement_check(self):
        monster = create_monster("LizardFly", "1-18", self.game_data)
        skill = next(
            skill for skill in monster.natural_skills
            if skill in monster.pending_skills
        )
        next_level = monster.level + 1
        growth_value = monster.data.growth_values["hp"]
        natural_hp_after_growth = monster.stats["hp"] + (
            self.game_data.growths_by_level[next_level][growth_value]
            - self.game_data.growths_by_level[monster.level][growth_value]
        )
        requirements = self.game_data.skills[skill]
        original_requirements = requirements.copy()
        try:
            requirements.update({stat: 0 for stat in STATS})
            requirements["level"] = next_level
            requirements["hp"] = natural_hp_after_growth + 1

            monster.level_up()

            self.assertNotIn(skill, monster.known_skills)
            self.assertIn(skill, monster.level_history[-1]["unavailable_skills"])
        finally:
            requirements.clear()
            requirements.update(original_requirements)

class TestBardIterationResult(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.game_data = load_game_data()

    def test_records_complete_iteration(self):
        monster = create_monster(
            "LizardFly",
            "1-18",
            self.game_data
        )

        # Isolate the iteration-recording behavior.
        monster.pending_skills.clear()
        monster.possible_skills.clear()

        target_level = monster.level + 1
        original_stats = monster.stats.copy()

        result = run_bard_iteration(monster, target_level)

        self.assertTrue(result["success"])
        self.assertEqual(result["target_level"], target_level)
        self.assertEqual(
            result["final_level"],
            monster.data.max_level + 2
        )
        self.assertEqual(result["level_ups"], 0)
        self.assertEqual(result["x_history"], [0])
        self.assertEqual(result["visits"], 0)
        self.assertEqual(result["boost_order"], [])
        self.assertEqual(
            result["boost_totals"],
            {stat: 0 for stat in STATS}
        )
        self.assertEqual(
            [event["level"] for event in result["events"]],
            list(range(target_level, monster.data.max_level + 3))
        )
        self.assertEqual(monster.stats, original_stats)

    def test_records_complete_structured_diagnostic_trace(self):
        monster = create_monster(
            "LizardFly",
            "1-18",
            self.game_data
        )
        target_level = monster.level + 1

        result = run_bard_iteration(monster, target_level)
        diagnostic = result["diagnostic"]

        self.assertEqual(
            diagnostic["initial_state"]["stats"],
            monster.stats
        )
        self.assertEqual(
            diagnostic["initial_state"]["pending_skills"],
            monster.pending_skills
        )
        self.assertEqual(diagnostic["initial_x"], result["level_ups"])
        self.assertEqual(
            diagnostic["initial_thresholds"],
            initialize_bard_stat_thresholds(monster)
        )
        self.assertEqual(
            len(diagnostic["level_events"]),
            len(result["events"])
        )
        self.assertEqual(
            diagnostic["final_state"]["level"],
            result["final_level"]
        )
        self.assertEqual(
            diagnostic["outcome"]["success"],
            result["success"]
        )
        self.assertTrue(diagnostic["interventions"])
        self.assertEqual(
            diagnostic["interventions"][0]["trigger"],
            "missed_skill"
        )
        for index, intervention in enumerate(diagnostic["interventions"]):
            self.assertGreater(len(intervention["visits"]), 0)
            triggering_events = [
                event for event in diagnostic["level_events"]
                if event["bard_intervention"] == index
            ]
            self.assertEqual(len(triggering_events), 1)
            self.assertTrue(triggering_events[0]["unavailable_skills"])
            self.assertEqual(triggering_events[0]["status"], "rewound_for_bard")

        recorded_visits = [
            visit
            for intervention in diagnostic["interventions"]
            for visit in intervention["visits"]
        ]
        self.assertEqual(len(recorded_visits), result["visits"])
        for visit in recorded_visits:
            self.assertIn("weighted_stats_before", visit)
            self.assertIn("boosted_stat", visit)
            self.assertEqual(visit["boost_amount"], 20)
            self.assertIn("thresholds", visit)

    def test_recalculates_x_after_base_skill_acquisition(self):
        monster = create_monster(
            "LizardFly",
            "1-18",
            self.game_data
        )
        original_upgrades = self.game_data.upgrades.copy()
        try:
            # Use a controlled two-link chain while retaining the real Monster
            # state and real chain-horizon calculation.
            self.game_data.upgrades["TestBase"] = "TestUpgrade"
            monster.possible_skills = ["TestBase", "TestUpgrade"]
            monster.known_skills = []
            monster.pending_skills = ["TestBase", "TestUpgrade"]

            initial_x = get_bard_upgrade_horizon(monster)
            self.assertEqual(initial_x, 2)

            # Model the completed level-up: the base skill is now known and
            # only its upgrade remains pending.
            monster.known_skills.append("TestBase")
            monster.pending_skills = ["TestUpgrade"]
            monster.level_history.append({
                "learned_skills": ["TestBase"],
                "unavailable_skills": []
            })

            analysis = ba.analyze_bard_level_up(monster, {
                stat: 0 for stat in STATS
            })

            self.assertTrue(analysis["skill_state_changed"])
            self.assertEqual(analysis["acquired_base_skills"], ["TestBase"])
            self.assertEqual(analysis["x"], 1)
            self.assertEqual(
                get_bard_upgrade_horizon(monster),
                1
            )
        finally:
            self.game_data.upgrades.clear()
            self.game_data.upgrades.update(original_upgrades)

    def make_transition_monster(self, known_skills, pending_skills):
        monster = create_monster(
            "LizardFly",
            "1-18",
            self.game_data
        )
        monster.possible_skills = ["TestBase", "TestUpgrade"]
        monster.known_skills = known_skills.copy()
        monster.pending_skills = pending_skills.copy()
        return monster

    def test_recalculates_x_after_upgrade_acquisition(self):
        original_upgrades = self.game_data.upgrades.copy()
        original_skills = {
            name: self.game_data.skills.get(name)
            for name in ("TestBase", "TestUpgrade")
        }
        try:
            self.game_data.upgrades["TestBase"] = "TestUpgrade"
            self.game_data.skills["TestBase"] = {
                "level": 1, **{stat: 0 for stat in STATS}
            }
            self.game_data.skills["TestUpgrade"] = {
                "level": 1, **{stat: 0 for stat in STATS}
            }
            monster = self.make_transition_monster(
                ["TestBase", "TestUpgrade"], []
            )
            monster.level_history.append({
                "learned_skills": ["TestUpgrade"],
                "unavailable_skills": []
            })

            analysis = ba.analyze_bard_level_up(
                monster, {stat: 0 for stat in STATS}
            )

            self.assertEqual(analysis["acquired_upgrades"], ["TestUpgrade"])
            self.assertTrue(analysis["skill_state_changed"])
            self.assertEqual(analysis["x"], 0)
            self.assertEqual(get_bard_upgrade_horizon(monster), 0)
        finally:
            self.game_data.upgrades.clear()
            self.game_data.upgrades.update(original_upgrades)
            for name, value in original_skills.items():
                if value is None:
                    self.game_data.skills.pop(name, None)
                else:
                    self.game_data.skills[name] = value

    def test_recalculates_x_after_base_skill_miss(self):
        original_upgrades = self.game_data.upgrades.copy()
        original_skills = {
            name: self.game_data.skills.get(name)
            for name in ("TestBase", "TestUpgrade")
        }
        try:
            self.game_data.upgrades["TestBase"] = "TestUpgrade"
            self.game_data.skills["TestBase"] = {
                "level": 1, "hp": 50, **{
                    stat: 0 for stat in STATS if stat != "hp"
                }
            }
            self.game_data.skills["TestUpgrade"] = {
                "level": 1, "hp": 80, **{
                    stat: 0 for stat in STATS if stat != "hp"
                }
            }
            monster = self.make_transition_monster([], [
                "TestBase", "TestUpgrade"
            ])
            monster.level_history.append({
                "learned_skills": [],
                "unavailable_skills": ["TestBase"]
            })

            analysis = ba.analyze_bard_level_up(
                monster, {stat: 0 for stat in STATS}
            )

            self.assertEqual(analysis["missed_base_skills"], ["TestBase"])
            self.assertTrue(analysis["thresholds_increased"])
            self.assertEqual(analysis["thresholds"]["hp"], 80)
            self.assertEqual(analysis["x"], 2)
            self.assertEqual(get_bard_upgrade_horizon(monster), 2)
        finally:
            self.game_data.upgrades.clear()
            self.game_data.upgrades.update(original_upgrades)
            for name, value in original_skills.items():
                if value is None:
                    self.game_data.skills.pop(name, None)
                else:
                    self.game_data.skills[name] = value

    def test_recalculates_x_after_upgrade_miss(self):
        original_upgrades = self.game_data.upgrades.copy()
        original_skills = {
            name: self.game_data.skills.get(name)
            for name in ("TestBase", "TestUpgrade")
        }
        try:
            self.game_data.upgrades["TestBase"] = "TestUpgrade"
            self.game_data.skills["TestBase"] = {
                "level": 1, **{stat: 0 for stat in STATS}
            }
            self.game_data.skills["TestUpgrade"] = {
                "level": 1, "hp": 80, **{
                    stat: 0 for stat in STATS if stat != "hp"
                }
            }
            monster = self.make_transition_monster(
                ["TestBase"], ["TestUpgrade"]
            )
            monster.level_history.append({
                "learned_skills": [],
                "unavailable_skills": ["TestUpgrade"]
            })

            analysis = ba.analyze_bard_level_up(
                monster, {stat: 0 for stat in STATS}
            )

            self.assertEqual(analysis["missed_upgrades"], ["TestUpgrade"])
            self.assertTrue(analysis["thresholds_increased"])
            self.assertEqual(analysis["thresholds"]["hp"], 80)
            self.assertEqual(analysis["x"], 1)
            self.assertEqual(get_bard_upgrade_horizon(monster), 1)
        finally:
            self.game_data.upgrades.clear()
            self.game_data.upgrades.update(original_upgrades)
            for name, value in original_skills.items():
                if value is None:
                    self.game_data.skills.pop(name, None)
                else:
                    self.game_data.skills[name] = value


    def test_requires_natural_state_at_target_minus_one(self):
        monster = create_monster(
            "LizardFly",
            "1-18",
            self.game_data
        )

        with self.assertRaises(ValueError):
            run_bard_iteration(monster, monster.level)


class TestBardInitialThresholdCoverage(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.game_data = load_game_data()

    def test_initial_thresholds_cover_every_pending_skill_chain_in_real_data(self):
        checked = 0
        without_misses = []

        for name, records in self.game_data.foreign_master_monsters.items():
            for record in records:
                pool = record["pool"]
                for variance in (80, 100):
                    monster = create_monster(
                        name,
                        pool,
                        self.game_data,
                        variance=variance,
                        recruitment_level=int(record["level"])
                    )

                    first_miss_level = None
                    while monster.level < monster.data.max_level:
                        monster.level_up()
                        if monster.level_history[-1]["unavailable_skills"]:
                            first_miss_level = monster.level
                            break

                    if first_miss_level is None:
                        without_misses.append((name, pool, variance))
                        continue

                    # Reconstruct the natural state at T-1, before the first
                    # missed level-up, which is where the Bard iteration starts.
                    self.assertTrue(monster.level_down())
                    thresholds = initialize_bard_stat_thresholds(monster)

                    for pending_skill in monster.pending_skills:
                        skill = pending_skill
                        chain = []
                        while skill is not None:
                            chain.append(skill)
                            skill = self.game_data.upgrades.get(skill)

                        for chain_skill in chain:
                            requirements = self.game_data.skills[chain_skill]
                            for stat in STATS:
                                with self.subTest(
                                    monster=name,
                                    pool=pool,
                                    variance=variance,
                                    pending=pending_skill,
                                    chain_skill=chain_skill,
                                    stat=stat
                                ):
                                    self.assertGreaterEqual(
                                        thresholds[stat],
                                        requirements[stat],
                                        msg=(
                                            "Initial threshold does not cover "
                                            "{} requirement for {} (pending {})."
                                            .format(stat.upper(), chain_skill, pending_skill)
                                        )
                                    )
                    checked += 1

        self.assertGreater(
            checked, 0,
            "No real Foreign Master entries reached a naturally missed skill."
        )
        self.assertTrue(
            self.game_data.foreign_master_monsters,
            "Expected authoritative Foreign Master records to be loaded."
        )


class TestBardAnalysis(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.game_data = load_game_data()

    def test_returns_no_iterations_when_no_links_remain(self):
        monster = create_monster("LizardFly", "1-18", self.game_data)
        monster.level_up(monster.data.max_level - monster.level)

        result = run_bard_analysis(
            monster,
            [],
            monster.level
        )

        self.assertTrue(result["success"])
        self.assertEqual(result["results"], [])

    def test_runs_first_iteration_when_skill_becomes_pending_at_first_missed_level(self):
        for variance in (80, 100):
            with self.subTest(variance=variance):
                monster = create_monster(
                    "LizardFly", "1-18", self.game_data, variance=variance
                )
                while monster.level < monster.data.max_level:
                    self.assertTrue(monster.level_up())

                first_missed_level = next(
                    event["level"]
                    for event in monster.level_history
                    if event["unavailable_skills"]
                )
                target_chains = get_bard_target_chains(monster)
                self.assertTrue(target_chains)

                before_first_miss = monster.copy()
                self.assertTrue(
                    before_first_miss.level_down(
                        monster.level - first_missed_level + 1
                    )
                )
                self.assertEqual(before_first_miss.level, first_missed_level - 1)
                self.assertEqual(before_first_miss.pending_skills, [])

                result = run_bard_analysis(
                    monster, target_chains, first_missed_level
                )

                self.assertTrue(result["success"], result["reason"])
                self.assertTrue(result["results"])
                self.assertEqual(
                    result["results"][0]["target_level"],
                    first_missed_level
                )

    def test_rejects_target_before_available_history(self):
        monster = create_monster(
            "LizardFly",
            "1-18",
            self.game_data
        )
        monster.level_up(monster.data.max_level - monster.level)

        result = run_bard_analysis(
            monster,
            [["FrigidAir", "IceAir"]],
            monster.data.recruitment_level
        )

        self.assertFalse(result["success"])
        self.assertIn("precedes", result["reason"])

    def test_does_not_modify_monster_at_ml(self):
        monster = create_monster("LizardFly", "1-18", self.game_data)
        monster.level_up(monster.data.max_level - monster.level)

        original_level = monster.level
        original_stats = monster.stats.copy()
        original_skills = monster.known_skills.copy()
        original_history = monster.level_history.copy()

        run_bard_analysis(
            monster,
            [],
            monster.level
        )

        self.assertEqual(monster.level, original_level)
        self.assertEqual(monster.stats, original_stats)
        self.assertEqual(monster.known_skills, original_skills)
        self.assertEqual(monster.level_history, original_history)


class TestBardAnalysisLoop(unittest.TestCase):

    class FakeMonster:
        def __init__(self, level=10):
            self.level = level
            self.data = SimpleNamespace(
                max_level=10,
                recruitment_level=1
            )

        def copy(self):
            return TestBardAnalysisLoop.FakeMonster(self.level)

        def level_down(self, amount=1):
            if self.level - amount < self.data.recruitment_level:
                return False

            self.level -= amount
            return True

        def level_up(self, amount=1):
            if self.level + amount > self.data.max_level + 2:
                return False
            self.level += amount
            return True

    def test_advances_target_and_recalculates_stopping_boundary(self):
        monster = self.FakeMonster()

        # X is determined by the natural state at T - 1.
        x_by_starting_level = {
            4: 3,
            5: 2,
            6: 2,
            7: 1,
            8: 1,
            9: 1,
            10: 1,
            11: 1
        }

        starting_levels = []
        iteration_calls = []

        def fake_run_iteration(natural_monster, target_level):
            starting_levels.append(natural_monster.level)
            iteration_calls.append(target_level)

            x = x_by_starting_level[natural_monster.level]

            return {
                "target_level": target_level,
                "final_level": natural_monster.level + x,
                "level_ups": x,
                "visits": 0,
                "boost_order": [],
                "boost_totals": {stat: 0 for stat in STATS},
                "success": True,
                "reason": None
            }

        with (
            patch.object(
                    ba,
                "get_bard_upgrade_horizon",
                side_effect=lambda natural_monster: (
                    x_by_starting_level[natural_monster.level]
                )
            ),
            patch.object(ba, "_has_natural_missed_skill", return_value=True),
            patch.object(
                    ba,
                "run_bard_iteration",
                side_effect=fake_run_iteration
            )
        ):
            result = ba.run_bard_analysis(
                monster,
                [["TestSkill"]],
                first_missed_level=5
            )

        self.assertTrue(result["success"])

        self.assertEqual(
            iteration_calls,
            [5, 6, 7, 8, 9, 10, 11, 12]
        )

        self.assertEqual(
            starting_levels,
            [4, 5, 6, 7, 8, 9, 10, 11]
        )

        self.assertEqual(
            [item["level_ups"] for item in result["results"]],
            [3, 2, 2, 1, 1, 1, 1, 1]
        )

        # The inclusive cutoff retains the final eligible level: T=12, X=1.
        final_iteration = result["results"][-1]

        self.assertEqual(final_iteration["target_level"], 12)
        self.assertEqual(final_iteration["stopping_level"], 12)
        self.assertEqual(final_iteration["final_level"], 12)

        # The original monster remains at ML.
        self.assertEqual(monster.level, 10)


    def test_returns_no_iterations_when_no_natural_miss_is_recorded(self):
        monster = self.FakeMonster()
        starting_levels = []
        target_levels = []

        def fake_run_iteration(natural_monster, target_level):
            starting_levels.append(natural_monster.level)
            target_levels.append(target_level)
            return {
                "target_level": target_level,
                "final_level": target_level,
                "level_ups": 1,
                "visits": 0,
                "boost_order": [],
                "boost_totals": {stat: 0 for stat in STATS},
                "success": True,
                "reason": None
            }

        with (
            patch.object(
                    ba,
                "get_bard_upgrade_horizon",
                side_effect=[1, 1, 0]
            ),
            patch.object(
                    ba,
                "run_bard_iteration",
                side_effect=fake_run_iteration
            )
        ):
            result = ba.run_bard_analysis(
                monster,
                [["TestSkill"]],
                first_missed_level=None
            )

        self.assertTrue(result["success"])
        self.assertEqual(target_levels, [])
        self.assertEqual(starting_levels, [])
        self.assertEqual(result["results"], [])
        self.assertEqual(monster.level, 10)

    def test_checks_every_target_level_even_when_x_is_zero(self):
        monster = self.FakeMonster()
        iteration_calls = []

        def fake_run_iteration(natural_monster, target_level):
            iteration_calls.append(target_level)
            return {
                "target_level": target_level,
                "final_level": target_level,
                "level_ups": 1,
                "visits": 0,
                "boost_order": [],
                "boost_totals": {stat: 0 for stat in STATS},
                "success": True,
                "reason": None
            }

        with (
            patch.object(
                    ba,
                "get_bard_upgrade_horizon",
                return_value=0
            ),
            patch.object(ba, "_has_natural_missed_skill", return_value=True),
            patch.object(
                    ba,
                "run_bard_iteration",
                side_effect=fake_run_iteration
            )
        ):
            result = ba.run_bard_analysis(
                monster,
                [["TestSkill"]],
                first_missed_level=5
            )

        expected_levels = list(range(5, monster.data.max_level + 3))
        self.assertTrue(result["success"])
        self.assertEqual(
            [item["target_level"] for item in result["results"]],
            expected_levels
        )
        self.assertEqual(iteration_calls, expected_levels)
        self.assertEqual(monster.level, 10)

    def test_stops_and_propagates_a_failed_iteration(self):
        monster = self.FakeMonster()
        failed_result = {
            "target_level": 5,
            "final_level": 4,
            "level_ups": 1,
            "visits": 300,
            "boost_order": [],
            "boost_totals": {stat: 0 for stat in STATS},
            "success": False,
            "reason": "Bard visit limit reached."
        }

        with (
            patch.object(
                    ba,
                "get_bard_upgrade_horizon",
                return_value=1
            ),
            patch.object(ba, "_has_natural_missed_skill", return_value=True),
            patch.object(
                    ba,
                "run_bard_iteration",
                return_value=failed_result
            ) as run_iteration
        ):
            result = ba.run_bard_analysis(
                monster,
                [["TestSkill"]],
                first_missed_level=5
            )

        self.assertFalse(result["success"])
        self.assertEqual(result["results"], [failed_result])
        self.assertEqual(result["reason"], "Bard visit limit reached.")
        run_iteration.assert_called_once()
        self.assertEqual(monster.level, 10)

    def test_real_monster_iterations_rebuild_stats_skills_and_history(self):
        game_data = load_game_data()
        monster = create_monster("LizardFly", "1-18", game_data, variance=80)
        monster.level_up(monster.data.max_level - monster.level)

        original = {
            "level": monster.level,
            "stats": monster.stats.copy(),
            "known": monster.known_skills.copy(),
            "pending": monster.pending_skills.copy(),
            "history": [event.copy() for event in monster.level_history],
        }
        observed = []

        def fake_iteration(natural_monster, target_level):
            observed.append({
                "level": natural_monster.level,
                "stats": natural_monster.stats.copy(),
                "known": natural_monster.known_skills.copy(),
                "pending": natural_monster.pending_skills.copy(),
                "history_length": len(natural_monster.level_history),
            })
            # Simulate iteration-local skill acquisition, stat changes and
            # accumulated Bard bonuses. None may leak into the next iteration.
            natural_monster.stats["hp"] += 999
            natural_monster.known_skills.append("IterationOnlySkill")
            natural_monster.pending_skills.clear()
            natural_monster.level_history.clear()
            return {
                "target_level": target_level,
                "final_level": target_level,
                "level_ups": 1,
                "visits": 1,
                "boost_order": ["hp"],
                "boost_totals": {stat: (20 if stat == "hp" else 0) for stat in STATS},
                "success": True,
                "reason": None,
            }

        with (
            patch.object(
                    ba, "get_bard_upgrade_horizon", return_value=0),
            patch.object(ba, "_has_natural_missed_skill", return_value=True),
            patch.object(
                    ba, "run_bard_iteration", side_effect=fake_iteration)
        ):
            result = ba.run_bard_analysis(
                monster,
                [["FrigidAir", "IceAir"]],
                first_missed_level=monster.data.max_level - 2
            )

        expected = []
        for target in range(
            monster.data.max_level - 2,
            monster.data.max_level + 3
        ):
            state = monster.copy()
            while state.level < target - 1:
                state.level_up()
            while state.level > target - 1:
                state.level_down()
            expected.append({
                "level": state.level,
                "stats": state.stats.copy(),
                "known": state.known_skills.copy(),
                "pending": state.pending_skills.copy(),
                "history_length": len(state.level_history),
            })

        self.assertTrue(result["success"])
        self.assertEqual(
            len(result["results"]),
            monster.data.max_level + 3 - (monster.data.max_level - 2)
        )
        self.assertEqual(observed, expected)
        self.assertEqual(monster.level, original["level"])
        self.assertEqual(monster.stats, original["stats"])
        self.assertEqual(monster.known_skills, original["known"])
        self.assertEqual(monster.pending_skills, original["pending"])
        self.assertEqual(monster.level_history, original["history"])
        self.assertNotIn("IterationOnlySkill", monster.known_skills)


    def test_reconstructs_each_iteration_from_the_original_ml_snapshot(self):
        monster = self.FakeMonster()
        reconstructed_levels = []

        def fake_run_iteration(natural_monster, target_level):
            reconstructed_levels.append(natural_monster.level)
            # Mutate the working copy to prove the next iteration is rebuilt
            # from monster_at_ml rather than the previous iteration's copy.
            natural_monster.level = 1
            return {
                "target_level": target_level,
                "final_level": target_level,
                "level_ups": 1,
                "visits": 0,
                "boost_order": [],
                "boost_totals": {stat: 0 for stat in STATS},
                "success": True,
                "reason": None
            }

        with (
            patch.object(
                    ba,
                "get_bard_upgrade_horizon",
                side_effect=[2, 1, 0, 0, 0]
            ),
            patch.object(ba, "_has_natural_missed_skill", return_value=True),
            patch.object(
                    ba,
                "run_bard_iteration",
                side_effect=fake_run_iteration
            )
        ):
            result = ba.run_bard_analysis(
                monster,
                [["TestSkill"]],
                first_missed_level=8
            )

        self.assertTrue(result["success"])
        self.assertEqual(reconstructed_levels, [7, 8, 9, 10, 11])
        self.assertEqual(monster.level, 10)


if __name__ == "__main__":
    unittest.main()
