import csv
import json
import tempfile
import unittest
from pathlib import Path

from scripts.export_bard_block_data import export_bard_block_data


class TestBardBlockExportCoverage(unittest.TestCase):
    def test_missing_winning_preparation_boundary_raises(self):
        report = {
            "schema_version": 1,
            "results": [{
                "name": "TestMon",
                "pool": "1-18",
                "recruitment_level": 1,
                "actual_maximum_level": 20,
                "actual_ml_offset": 0,
                "endpoints": {
                    "100": {
                        "natural_ml_known_skills": [],
                        "iterations": [
                            {
                                "target_level": 11,
                                "visits": 2,
                                "final_pending_skills": [],
                                "final_known_skills": ["SkillA"],
                                "diagnostic": {
                                    "interventions": [{
                                        "visits": [
                                            {"boosted_stat": "hp"},
                                            {"boosted_stat": "mp"},
                                        ]
                                    }]
                                },
                            },
                            {
                                "target_level": 12,
                                "visits": 2,
                                "final_pending_skills": [],
                                "final_known_skills": ["SkillA"],
                                "diagnostic": {
                                    "interventions": [{
                                        "visits": [
                                            {"boosted_stat": "hp"},
                                            {"boosted_stat": "mp"},
                                        ]
                                    }]
                                },
                            },
                        ],
                    }
                },
            }],
        }

        fields = [
            "monster", "pool", "recruitment_level", "actual_maximum_level",
            "winning_endpoint", "preparation_level", "first_level_up",
            "minimum_bard_visits", "boundary_direction", "stat",
            "boundary_value", "combined_success",
        ]

        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            analysis_path = root / "analysis.json"
            boundary_path = root / "boundaries.csv"
            analysis_path.write_text(json.dumps(report), encoding="utf-8")
            with boundary_path.open("w", encoding="utf-8", newline="") as handle:
                writer = csv.DictWriter(handle, fieldnames=fields)
                writer.writeheader()
                for stat in ("hp", "mp", "atk", "def", "agl", "int"):
                    writer.writerow({
                        "monster": "TestMon",
                        "pool": "1-18",
                        "recruitment_level": 1,
                        "actual_maximum_level": 20,
                        "winning_endpoint": "100",
                        "preparation_level": 10,
                        "first_level_up": 11,
                        "minimum_bard_visits": 2,
                        "boundary_direction": "minimum",
                        "stat": stat,
                        "boundary_value": 1,
                        "combined_success": "true",
                    })

            with self.assertRaisesRegex(
                ValueError,
                "missing preparation levels \\[11\\]",
            ):
                export_bard_block_data(analysis_path, boundary_path)


if __name__ == "__main__":
    unittest.main()
