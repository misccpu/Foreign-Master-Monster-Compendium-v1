#!/usr/bin/env python3
"""Compare DWM1 Foreign Master analysis before/after ROM-correct skill timing."""
import argparse
import csv
import importlib.util
import subprocess
import sys
import tarfile
import tempfile
import io
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

# Explicit, reviewed spelling aliases. Never use fuzzy matching for skill IDs.
SKILL_RENAMES = {
    "Berserker": "Beserker",
}


def canonical_skill_name(name):
    return SKILL_RENAMES.get(name, name)


def canonical_skill_map(skills):
    result = {}
    original_names = {}
    for name, value in skills.items():
        canonical = canonical_skill_name(name)
        if canonical in result and result[canonical] != value:
            raise ValueError(
                f"Conflicting skill records after rename normalization: "
                f"{original_names[canonical]!r} and {name!r} -> {canonical!r}"
            )
        result[canonical] = value
        original_names[canonical] = name
    return result


def canonical_skill_set(skills):
    return {canonical_skill_name(name) for name in skills}


def matching_rename_records(old_skills, new_skills):
    count = 0
    for old_name, old_value in old_skills.items():
        canonical = canonical_skill_name(old_name)
        for new_name, new_value in new_skills.items():
            if (
                old_name != new_name
                and canonical == canonical_skill_name(new_name)
                and old_value == new_value
            ):
                count += 1
                break
    return count


def change_reason(skill, change_type, added_upgrade_targets):
    if change_type == "newly_acquired" and added_upgrade_targets.get(skill):
        sources = ", ".join(sorted(added_upgrade_targets[skill]))
        return f"new upgrade relationship: {sources} -> {skill}"
    return "not attributed to a newly added upgrade relationship"


def load_module(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


def write_csv(path, rows, fields):
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)


def threshold_map(analysis):
    result = {}
    for item in analysis.thresholds:
        key = (canonical_skill_name(item.skill), item.acquisition_level)
        value = {
            "max_levels": sorted(item.max_levels),
            "minimum_stats": dict(item.minimum_stats),
        }
        if key in result and result[key] != value:
            raise ValueError(
                f"Conflicting recruitment thresholds after rename normalization: {key!r}"
            )
        result[key] = value
    return result


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--baseline-ref", default="origin/main")
    parser.add_argument("--output", default="impact-audit")
    args = parser.parse_args()
    output = Path(args.output)
    output.mkdir(parents=True, exist_ok=True)

    # Load the baseline generator together with its own baseline data files.
    # Loading only the old Python source from a temporary path makes its
    # relative data paths resolve against the current checkout, which breaks
    # when a PR renames or splits those CSVs.
    with tempfile.TemporaryDirectory(prefix="dwm-impact-baseline-") as temp_dir:
        archive = subprocess.run(
            ["git", "archive", "--format=tar", args.baseline_ref],
            cwd=ROOT, check=True, capture_output=True,
        ).stdout
        with tarfile.open(fileobj=io.BytesIO(archive), mode="r:") as tar:
            tar.extractall(temp_dir)
        baseline_path = Path(temp_dir) / "monster_block_generator.py"
        baseline = load_module(baseline_path, "mbg_baseline")
        current = load_module(ROOT / "monster_block_generator.py", "mbg_current")
        old_data = baseline.load_game_data()
        new_data = current.load_game_data()

        entry_rows = []
        scenario_rows = []
        threshold_rows = []
        total_scenarios = 0
        changed_scenarios = 0
        changed_entries = set()
        changed_skill_events = Counter()
        changed_threshold_entries = set()
        changed_threshold_rows = 0
        rename_matches = 0
        old_upgrade_edges = set(old_data.upgrades.items())
        new_upgrade_edges = set(new_data.upgrades.items())
        added_upgrade_edges = sorted(new_upgrade_edges - old_upgrade_edges)
        added_upgrade_targets = {}
        for source_skill, target_skill in added_upgrade_edges:
            added_upgrade_targets.setdefault(target_skill, []).append(source_skill)
        upgrade_change_rows = [
            {"from_skill": source, "to_skill": target, "change_type": "added"}
            for source, target in added_upgrade_edges
        ]

        records = new_data.foreign_master_monsters
        for name in sorted(records):
            for record in records[name]:
                pool = record["pool"]
                level = int(record["level"])
                identity = (name, pool, level)
                old_monster = baseline.get_monster_data(
                    name, pool, old_data, recruitment_level=level
                )
                new_monster = current.get_monster_data(
                    name, pool, new_data, recruitment_level=level
                )
                old = baseline.analyze_monster(old_monster, old_data)
                new = current.analyze_monster(new_monster, new_data)

                entry_scenario_changes = 0
                entry_skill_changes = 0
                entry_pending_changes = 0

                keys = sorted(set(old.scenarios) | set(new.scenarios))
                for key in keys:
                    total_scenarios += 1
                    old_s = old.scenarios.get(key)
                    new_s = new.scenarios.get(key)
                    if old_s is None or new_s is None:
                        changed_scenarios += 1
                        entry_scenario_changes += 1
                        changed_entries.add(identity)
                        scenario_rows.append({
                            "name": name, "pool": pool, "recruitment_level": level,
                            "max_level": key[0], "variance": key[1],
                            "change_type": "scenario_added_or_removed",
                            "skill": "", "old_level": "", "new_level": "",
                        })
                        continue

                    old_raw_learned = old_s.learned_skills
                    new_raw_learned = new_s.learned_skills
                    rename_matches += matching_rename_records(
                        old_raw_learned, new_raw_learned
                    )
                    old_learned = canonical_skill_map(old_raw_learned)
                    new_learned = canonical_skill_map(new_raw_learned)
                    differences = []
                    for skill in sorted(set(old_learned) | set(new_learned)):
                        a, b = old_learned.get(skill), new_learned.get(skill)
                        if a != b:
                            differences.append((skill, a, b))
                            scenario_rows.append({
                                "name": name, "pool": pool,
                                "recruitment_level": level,
                                "max_level": key[0], "variance": key[1],
                                "change_type": (
                                    "newly_acquired" if a is None else
                                    "no_longer_acquired" if b is None else
                                    "later" if b > a else "earlier"
                                ),
                                "skill": skill, "old_level": a, "new_level": b,
                                "change_reason": change_reason(
                                    skill,
                                    "newly_acquired" if a is None else
                                    "no_longer_acquired" if b is None else
                                    "later" if b > a else "earlier",
                                    added_upgrade_targets,
                                ),
                            })
                    old_pending = canonical_skill_set(
                        old_s.monster_snapshot.pending_skills
                    )
                    new_pending = canonical_skill_set(
                        new_s.monster_snapshot.pending_skills
                    )
                    pending_delta = old_pending != new_pending
                    if differences or pending_delta:
                        changed_scenarios += 1
                        entry_scenario_changes += 1
                        changed_entries.add(identity)
                        entry_skill_changes += len(differences)
                        entry_pending_changes += int(pending_delta)
                        changed_skill_events.update(x[0] for x in differences)

                old_shared = old.shared_skills
                new_shared = new.shared_skills
                for variance in (80, 100):
                    rename_matches += matching_rename_records(
                        old_shared[variance], new_shared[variance]
                    )
                    old_shared_skills = canonical_skill_map(old_shared[variance])
                    new_shared_skills = canonical_skill_map(new_shared[variance])
                    for skill in sorted(
                        set(old_shared_skills) | set(new_shared_skills)
                    ):
                        a = old_shared_skills.get(skill)
                        b = new_shared_skills.get(skill)
                        if a != b:
                            scenario_rows.append({
                                "name": name, "pool": pool, "recruitment_level": level,
                                "max_level": "shared", "variance": variance,
                                "change_type": (
                                    "newly_acquired" if a is None else
                                    "no_longer_acquired" if b is None else
                                    "later" if b > a else "earlier"
                                ),
                                "skill": skill, "old_level": a, "new_level": b,
                                "change_reason": change_reason(
                                    skill,
                                    "newly_acquired" if a is None else
                                    "no_longer_acquired" if b is None else
                                    "later" if b > a else "earlier",
                                    added_upgrade_targets,
                                ),
                            })
                            entry_skill_changes += 1
                            changed_skill_events[skill] += 1
                            changed_entries.add(identity)

                old_thresholds = threshold_map(old)
                new_thresholds = threshold_map(new)
                for threshold_key in sorted(set(old_thresholds) | set(new_thresholds)):
                    a = old_thresholds.get(threshold_key)
                    b = new_thresholds.get(threshold_key)
                    if a != b:
                        skill, acquisition_level = threshold_key
                        threshold_rows.append({
                            "name": name, "pool": pool, "recruitment_level": level,
                            "skill": skill, "acquisition_level": acquisition_level,
                            "old_max_levels": "|".join(map(str, a["max_levels"])) if a else "",
                            "new_max_levels": "|".join(map(str, b["max_levels"])) if b else "",
                            "old_minimum_stats": repr(a["minimum_stats"]) if a else "",
                            "new_minimum_stats": repr(b["minimum_stats"]) if b else "",
                            "change_type": "added" if a is None else "removed" if b is None else "modified",
                        })
                        changed_threshold_rows += 1
                        changed_threshold_entries.add(identity)

                entry_rows.append({
                    "name": name, "pool": pool, "recruitment_level": level,
                    "species_ml": new_monster.max_level,
                    "valid_ml_scenarios": len(new.scenarios),
                    "changed_scenarios": entry_scenario_changes,
                    "changed_skill_acquisition_records": entry_skill_changes,
                    "scenarios_with_pending_skill_changes": entry_pending_changes,
                    "changed_recruitment_thresholds": sum(
                        1 for row in threshold_rows
                        if (row["name"], row["pool"], row["recruitment_level"]) == identity
                    ),
                })

        fields = [
            "name", "pool", "recruitment_level", "species_ml", "valid_ml_scenarios",
            "changed_scenarios", "changed_skill_acquisition_records",
            "scenarios_with_pending_skill_changes", "changed_recruitment_thresholds",
        ]
        write_csv(output / "entry_summary.csv", entry_rows, fields)
        write_csv(output / "scenario_skill_differences.csv", scenario_rows, [
            "name", "pool", "recruitment_level", "max_level", "variance",
            "change_type", "skill", "old_level", "new_level", "change_reason",
        ])
        write_csv(output / "upgrade_relationship_changes.csv", upgrade_change_rows, [
            "from_skill", "to_skill", "change_type",
        ])
        write_csv(output / "recruitment_threshold_differences.csv", threshold_rows, [
            "name", "pool", "recruitment_level", "skill", "acquisition_level",
            "old_max_levels", "new_max_levels", "old_minimum_stats",
            "new_minimum_stats", "change_type",
        ])

        changed_entry_count = len(changed_entries | changed_threshold_entries)
        report = [
            "# DWM1 Pre-growth Skill-Check Impact Audit",
            "",
            f"- Foreign Master entries analyzed: **{len(entry_rows)}**",
            f"- ML/stat-endpoint scenarios compared: **{total_scenarios}**",
            f"- Scenarios with acquisition or pending-skill changes: **{changed_scenarios}**",
            f"- Entries with scenario or acquisition changes: **{len(changed_entries)}**",
            f"- Entries with recruitment-threshold changes: **{len(changed_threshold_entries)}**",
            f"- Recruitment-threshold rows changed: **{changed_threshold_rows}**",
            f"- Matching records normalized across explicit skill renames: **{rename_matches}**",
            "- Explicit skill rename aliases: **Berserker → Beserker**",
            f"- Newly added upgrade relationships: **{len(added_upgrade_edges)}**",
            "",
            "## Most frequently affected skills",
            "",
        ]
        for skill, count in changed_skill_events.most_common(20):
            report.append(f"- {skill}: {count} changed acquisition records")
        if added_upgrade_edges:
            report += ["", "## Newly added upgrade relationships", ""]
            for source_skill, target_skill in added_upgrade_edges:
                report.append(f"- {source_skill} → {target_skill}")
        report += [
            "",
            "## Interpretation",
            "",
            "This is a before/after comparison of the same repository datasets and the same",
            "Foreign Master identities. The baseline is the selected baseline-ref generator;",
            "the current side is the integrated corrected generator. No source CSV or generated",
            "monster block was modified by this audit.",
            "",
            "Explicit spelling aliases are normalized before comparisons; matching rename records are excluded from mechanical impact counts.",
            "The scenario CSV identifies acquisitions directly enabled by newly added upgrade relationships; other changes are left unattributed rather than guessed.",
            "See the CSV files for entry-level, scenario-level, upgrade-relationship, and recruitment-threshold details.",
        ]
        (output / "README.md").write_text("\n".join(report) + "\n", encoding="utf-8")
        print("\n".join(report))
    
if __name__ == "__main__":
    main()
