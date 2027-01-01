"""
DWM1 Foreign Master Monster Generator.

Loads the authoritative DWM1 datasets and models Foreign Master monsters,
including recruitment identity, level progression, natural and innate skill
acquisition, skill upgrades, combo prerequisites, and resistance data.
MonsterData stores shared species/encounter data; Monster stores the mutable
state of an individual recruited monster and its level history.

The module also generates and formats player-facing monster blocks, including
fixed-width skill charts and resistance displays.
"""

import argparse
import csv
import json
import sys
import textwrap
from copy import deepcopy
from dataclasses import dataclass, field
from pathlib import Path

STATS = ("hp", "mp", "atk", "def", "agl", "int")

# The game applies the lower recruitment-stat roll with integer arithmetic.
# Keep 80/100 as scenario labels while using the exact ROM fraction.
STAT_VARIANCE_FRACTIONS = {
    80: (205, 256),
    100: (256, 256),
}


def apply_stat_variance(value, variance):
    numerator, denominator = STAT_VARIANCE_FRACTIONS[variance]
    return value * numerator // denominator


RESISTANCE_SHADES = {
    "empty": "..",
    "filled": "##"
}






def format_resistances(resistances):
    # Formats the 26 resistance values as vertical, three-segment bars.
    letters = "ABCDEFGHIJKLMNOPQRSTUVWXYZ"

    rows = [
        " ".join(
            RESISTANCE_SHADES[
                "filled" if resistances[letter] >= 3 - row else "empty"
            ]
            for letter in letters
        )
        for row in range(3)
    ]

    labels = " ".join(
        "{:^2}".format(letter)
        for letter in letters
    ).rstrip()

    return "Resistances:\n{}\n{}\n{}\n {}".format(
        rows[0], rows[1], rows[2], labels
    )



def read_csv(filename):
    # Reads a CSV file and returns a list of dictionaries.
    path = Path(__file__).resolve().parent / "data" / filename

    with path.open("r", encoding="utf-8-sig", newline="") as csv_file:
        return list(csv.DictReader(csv_file))


def int_record(record, fields):
    # Converts the requested fields in a CSV record to integers.
    return {field: int(record[field]) for field in fields}


@dataclass
class MonsterData:
    # Shared information about a monster species and its Foreign Master entry.
    name: str
    family: str
    max_level: int
    exp_growth: int
    growth_values: dict
    natural_skills: list
    resistances: dict
    pool: str
    recruitment_level: int
    starting_stats: dict
    innate_skills: list


@dataclass
class GameData:
    # All datasets needed by the DWM1 generator, indexed for quick lookup.
    monsters: dict = field(default_factory=dict)
    foreign_master_monsters: dict = field(default_factory=dict)
    growths_by_level: dict = field(default_factory=dict)
    skills: dict = field(default_factory=dict)
    upgrades: dict = field(default_factory=dict)
    combos: dict = field(default_factory=dict)
    resistance_skills: dict = field(default_factory=dict)


@dataclass
class SkillScenario:
    """Results and final natural state for one ML/stat combination."""
    max_level: int
    starting_stat_percentage: int
    learned_skills: dict = field(default_factory=dict)
    monster_snapshot: "Monster" = None


@dataclass
class SkillThreshold:
    """Recruitment-stat requirements for learning a skill."""
    skill: str
    acquisition_level: int
    max_levels: list = field(default_factory=list)
    minimum_stats: dict = field(default_factory=dict)


@dataclass
class MonsterAnalysis:
    """Complete skill analysis results for one monster."""
    monster: MonsterData
    shared_skills: dict = field(default_factory=dict)
    scenarios: dict = field(default_factory=dict)
    thresholds: list = field(default_factory=list)
    diagnostic: dict = field(default_factory=dict)


def load_game_data():
    # Loads and indexes all authoritative DWM1 datasets.
    data = GameData()

    for record in read_csv("monsters_dwm1.csv"):
        name = record["name"]
        data.monsters[name] = record

    for record in read_csv("foreign_master_monsters_dwm1.csv"):
        name = record["name"]
        data.foreign_master_monsters.setdefault(name, []).append(record)

    for record in read_csv("growths_by_level_dwm1.csv"):
        level = int(record["level"])
        data.growths_by_level[level] = {
            int(growth): int(record[str(growth)]) for growth in range(32)
        }

    for record in read_csv("skills_dwm1.csv"):
        data.skills[record["name"]] = int_record(
            record, ("level", "hp", "mp", "atk", "def", "agl", "int")
        )

    for record in read_csv("upgrades_dwm1.csv"):
        data.upgrades[record["from_skill"]] = record["to_skill"]

    for record in read_csv("combo_recipes_dwm1.csv"):
        combo_skill = record["combo_skill"]

        prerequisites = [
            record["prerequisite{}".format(number)]
            for number in range(1, 6)
            if record["prerequisite{}".format(number)]
        ]

        data.combos[combo_skill] = prerequisites

    for record in read_csv("resistances_dwm1.csv"):
        resistance_id = record["resistance_id"]
        data.resistance_skills.setdefault(resistance_id, []).append(record["skill"])

    return data


def get_monster_data(name, pool, game_data, recruitment_level=None):
    # Combines the general monster record with one exact Foreign Master entry.
    if name not in game_data.monsters:
        raise KeyError("Monster '{}' was not found in monsters_dwm1.csv.".format(name))

    if name not in game_data.foreign_master_monsters:
        raise KeyError("Monster '{}' has no Foreign Master entry.".format(name))

    matching_records = [
        record
        for record in game_data.foreign_master_monsters[name]
        if (
            record["pool"] == pool
            and (
                recruitment_level is None
                or int(record["level"]) == recruitment_level
            )
        )
    ]

    if not matching_records:
        entries = [
            (record["pool"], int(record["level"]))
            for record in game_data.foreign_master_monsters[name]
        ]
        raise ValueError(
            "{} has no entry for pool {} and recruitment level {}. "
            "Available (pool, level) entries: {}".format(
                name, pool, recruitment_level, entries
            )
        )

    if len(matching_records) > 1:
        levels = [int(record["level"]) for record in matching_records]
        raise ValueError(
            "{} has multiple entries in pool {} at recruitment levels {}. "
            "Specify recruitment_level to select one exact entry.".format(
                name, pool, levels
            )
        )

    foreign_record = matching_records[0]

    monster_record = game_data.monsters[name]
    growth_values = int_record(
        monster_record, ("hp", "mp", "atk", "def", "agl", "int")
    )
    starting_stats = int_record(foreign_record, STATS)
    resistances = {
        key: int(monster_record[key])
        for key in "ABCDEFGHIJKLMNOPQRSTUVWXYZ"
        if key in monster_record
    }

    natural_skills = [
        monster_record["skill{}".format(number)]
        for number in range(1, 4)
        if monster_record["skill{}".format(number)]
    ]
    innate_skills = [
        foreign_record["skill{}".format(number)]
        for number in range(1, 4)
        if foreign_record["skill{}".format(number)]
    ]

    return MonsterData(
        name=name,
        family=monster_record["family"],
        max_level=int(monster_record["maxlevel"]),
        exp_growth=int(monster_record["exp"]),
        growth_values=growth_values,
        natural_skills=natural_skills,
        resistances=resistances,
        pool=foreign_record["pool"],
        recruitment_level=int(foreign_record["level"]),
        starting_stats=starting_stats,
        innate_skills=innate_skills
    )


def get_valid_max_levels(monster_data):
    # Returns endpoints with at least one level-up after recruitment.
    if monster_data.recruitment_level > monster_data.max_level:
        return []

    lowest_max_level = monster_data.max_level - 2
    highest_max_level = monster_data.max_level + 2

    return [
        max_level
        for max_level in range(lowest_max_level, highest_max_level + 1)
        if max_level > monster_data.recruitment_level
    ]


def get_cumulative_growth(monster_data, game_data, stat, acquisition_level):
    # Calculates total growth in one stat from recruitment to acquisition.
    recruitment_level = monster_data.recruitment_level
    growth_value = monster_data.growth_values[stat]

    starting_growth = game_data.growths_by_level[recruitment_level][growth_value]
    ending_growth = game_data.growths_by_level[acquisition_level][growth_value]

    return ending_growth - starting_growth


def get_different_skill_acquisitions(scenarios):
    # Finds skills learned at different levels by the 80% and 100% endpoints.
    different_acquisitions = {}

    max_levels = sorted({max_level for max_level, _ in scenarios})

    for max_level in max_levels:
        skills = set()

        for percentage in (80, 100):
            skills.update(
                scenarios[(max_level, percentage)].learned_skills
            )

        for skill in skills:
            level_80 = scenarios[(max_level, 80)].learned_skills.get(skill)
            level_100 = scenarios[(max_level, 100)].learned_skills.get(skill)

            if level_80 != level_100:
                different_acquisitions.setdefault(skill, {})[max_level] = {
                    80: level_80,
                    100: level_100
                }

    return different_acquisitions


def find_minimum_recruitment_stat(
        monster_data, game_data, skill, stat, acquisition_level):
    # Finds the lowest recruitment value for one stat that allows the
    # monster to learn the target skill by the specified level.
    starting_stats = monster_data.starting_stats.copy()

    minimum_value = (
        starting_stats[stat]
        if stat == "agl"
        else apply_stat_variance(starting_stats[stat], 80)
    )
    maximum_value = starting_stats[stat]

    for candidate in range(minimum_value, maximum_value + 1):
        test_stats = starting_stats.copy()
        test_stats[stat] = candidate

        monster = Monster(monster_data, game_data, variance=100)
        monster.stats = test_stats

        while monster.level < acquisition_level:
            if not monster.level_up():
                break

            learned_skills = monster.level_history[-1]["learned_skills"]

            if skill in learned_skills:
                return candidate

    return None


def validate_combined_minimums(
        monster_data, game_data, skill, acquisition_level, minimum_stats):
    # Checks whether all independently calculated minimums work together.
    starting_stats = monster_data.starting_stats.copy()
    starting_stats.update(minimum_stats)

    monster = Monster(monster_data, game_data, variance=100)
    monster.stats = starting_stats

    while monster.level < acquisition_level:
        if not monster.level_up():
            break

        learned_skills = monster.level_history[-1]["learned_skills"]

        if skill in learned_skills:
            return True

    return False


def create_skill_thresholds(monster_data, game_data, scenarios):
    # Calculates recruitment-stat minimums through level-up simulation.
    different_acquisitions = get_different_skill_acquisitions(scenarios)
    consolidated = {}

    for skill, max_levels in different_acquisitions.items():
        for max_level, acquisitions in max_levels.items():
            acquisition_level = acquisitions[100]

            # A threshold requires a known 100% acquisition level.
            if acquisition_level is None:
                continue

            # Find the minimum recruitment value for every required stat.
            minimum_stats = {}

            for stat in STATS:
                if game_data.skills[skill][stat] == 0:
                    continue

                minimum_value = find_minimum_recruitment_stat(
                    monster_data,
                    game_data,
                    skill,
                    stat,
                    acquisition_level
                )

                # Every required stat must independently pass simulation.
                if minimum_value is None:
                    break

                minimum_stats[stat] = minimum_value

            else:
                # Verify that all individual minimums work together.
                if not validate_combined_minimums(
                        monster_data,
                        game_data,
                        skill,
                        acquisition_level,
                        minimum_stats):
                    continue

                # Only display values above their normal lower endpoint.
                displayed_stats = {}

                for stat, minimum_value in minimum_stats.items():
                    minimum_endpoint = (
                        monster_data.starting_stats[stat]
                        if stat == "agl"
                        else apply_stat_variance(monster_data.starting_stats[stat], 80)
                    )

                    if minimum_value > minimum_endpoint:
                        displayed_stats[stat] = minimum_value

                threshold = SkillThreshold(
                    skill=skill,
                    max_levels=[max_level],
                    acquisition_level=acquisition_level,
                    minimum_stats=displayed_stats
                )

                # Consolidate identical requirements across ML scenarios.
                key = (
                    threshold.skill,
                    threshold.acquisition_level,
                    tuple(sorted(threshold.minimum_stats.items()))
                )

                if key in consolidated:
                    consolidated[key].max_levels.append(max_level)
                else:
                    consolidated[key] = threshold

    return list(consolidated.values())


def create_scenario_starting_states(monster_data, game_data, valid_max_levels):
    # Creates 80% and 100% monsters, then advances them to the branching level.
    if not valid_max_levels:
        return None, {}

    branch_level = min(valid_max_levels) - 1
    starting_states = {}

    for percentage in (80, 100):
        monster = Monster(monster_data, game_data, variance=percentage)

        levels_to_advance = branch_level - monster.level

        if levels_to_advance > 0:
            monster.level_up(levels_to_advance)

        starting_states[percentage] = monster

    return branch_level, starting_states


def get_endpoint_skills(starting_states):
    # Finds skills not yet learned by at least one recruitment-stat endpoint.
    endpoint_skills = set()

    for monster in starting_states.values():
        endpoint_skills.update(monster.pending_skills)

    return endpoint_skills


def format_level_range(levels):
    """Compress consecutive levels into ranges while preserving gaps."""
    levels = sorted(set(levels))
    if not levels:
        return ""

    ranges = []
    start = previous = levels[0]
    for level in levels[1:]:
        if level == previous + 1:
            previous = level
            continue
        ranges.append(
            str(start) if start == previous else "{}-{}".format(start, previous)
        )
        start = previous = level

    ranges.append(
        str(start) if start == previous else "{}-{}".format(start, previous)
    )
    return ", ".join(ranges)


def format_skill_minimum(threshold):
    # Formats one recruitment-stat threshold.
    stats = [
        "{} {}".format(stat.upper(), value)
        for stat, value in threshold.minimum_stats.items()
    ]

    if len(stats) > 1:
        stats = ", ".join(stats[:-1]) + " and " + stats[-1]
    else:
        stats = stats[0]

    max_levels = format_level_range(threshold.max_levels)

    line = "- {}: {} at recruitment to guarantee acquisition by Lv. {} (ML {})".format(
        threshold.skill,
        stats,
        threshold.acquisition_level,
        max_levels
    )
    return textwrap.fill(line, width=79, subsequent_indent="  ")


def get_skill_chart_data(analysis):
    # Separates pre-branch acquisitions from ML scenario acquisitions.
    chart_data = {}
    max_levels = sorted({
        max_level for max_level, _ in analysis.scenarios
    })

    skills = set()
    for percentage in (80, 100):
        skills.update(analysis.shared_skills[percentage])

    for scenario in analysis.scenarios.values():
        skills.update(
            skill
            for skill in scenario.learned_skills
            if skill not in analysis.shared_skills[80]
            or skill not in analysis.shared_skills[100]
        )

    for skill in skills:
        chart_data[skill] = {
            "pre_branch": {
                percentage: (
                    "*"
                    if skill in analysis.monster.innate_skills
                    else analysis.shared_skills[percentage].get(skill)
                )
                for percentage in (100, 80)
            },
            "scenarios": {
                max_level: {
                    percentage: (
                        None
                        if skill in analysis.shared_skills[percentage]
                        else analysis.scenarios[
                            (max_level, percentage)
                        ].learned_skills.get(skill)
                    )
                    for percentage in (100, 80)
                }
                for max_level in max_levels
            }
        }

    return chart_data


def get_unavailable_skills(analysis, possible_skills):
    # Finds possible skills that were never learned in any scenario.
    learned_skills = set()
    learned_skills.update(analysis.monster.innate_skills)

    # Include skills learned before the scenario simulations branched.
    for skills in analysis.shared_skills.values():
        learned_skills.update(skills)

    # Include skills learned in any maximum-level/stat-variance scenario.
    for scenario in analysis.scenarios.values():
        learned_skills.update(scenario.learned_skills)

    return [
        skill
        for skill in possible_skills
        if skill not in learned_skills
    ]


def get_skill_chains(
        chart_data, upgrades, known_skills, possible_skills,
        include_all=False):
    # Groups acquired skills into their complete possible upgrade chains.
    skills = set(possible_skills)
    skills.update(chart_data)
    skills.update(known_skills)
    chains = []

    # Start at the first possible skill in each available chain.
    starting_skills = sorted(
        skill
        for skill in skills
        if not any(
            upgraded_skill == skill and prerequisite in skills
            for prerequisite, upgraded_skill in upgrades.items()
        )
    )

    for starting_skill in starting_skills:
        chain = [starting_skill]
        current_skill = starting_skill

        while current_skill in upgrades:
            upgraded_skill = upgrades[current_skill]

            if upgraded_skill not in skills:
                break

            chain.append(upgraded_skill)
            current_skill = upgraded_skill

        # Include chains containing an acquired or known skill.
        if include_all or any(
            skill in chart_data or skill in known_skills
            for skill in chain
        ):
            chains.append(chain)

    return chains


def get_skill_chain_chart_data(
        chart_data, chains, known_skills, threshold_levels=None):
    # Combines skill acquisitions into one record per upgrade chain.
    # threshold_levels maps each skill to its calculated acquisition level
    # for each maximum-level scenario where recruitment minimums apply.
    if threshold_levels is None:
        threshold_levels = {}

    chain_data = []

    for chain in chains:
        row = {
            "label": " > ".join(chain),
            "pre_branch": {},
            "scenarios": {}
        }

        for percentage in (100, 80):
            acquisitions = []

            for skill in chain:
                if skill in known_skills:
                    acquisitions.append("*")
                    continue

                skill_data = chart_data.get(skill)

                if skill_data is None:
                    acquisitions.append(None)
                    continue

                acquisitions.append(
                    skill_data["pre_branch"][percentage]
                )

            row["pre_branch"][percentage] = acquisitions

        # Add acquisitions for each maximum-level scenario.
        max_levels = sorted({
            max_level
            for max_level, _ in next(iter(chart_data.values()))["scenarios"].items()
        }) if chart_data else []

        for max_level in max_levels:
            row["scenarios"][max_level] = {}

            for percentage in (100, 80):
                acquisitions = []

                for skill in chain:
                    if skill in known_skills:
                        acquisitions.append("*")
                        continue

                    skill_data = chart_data.get(skill)

                    if skill_data is None:
                        acquisitions.append(None)
                        continue

                    acquisition = skill_data["scenarios"][max_level][percentage]

                    # Carry pre-branch acquisitions into every ML extension.
                    # Each extension should show the complete acquisition
                    # history for that stat-variance scenario, not only skills
                    # learned after the scenarios split.
                    if (
                            acquisition is None
                            and skill_data["pre_branch"][percentage] is not None
                    ):
                        acquisition = skill_data["pre_branch"][percentage]

                    threshold_level = threshold_levels.get(
                        skill, {}
                    ).get(max_level)

                    if (
                            percentage == 80
                            and threshold_level is not None
                            and acquisition is None
                    ):
                        acquisition = "{}?".format(threshold_level)

                    acquisitions.append(acquisition)

                row["scenarios"][max_level][percentage] = acquisitions

        chain_data.append(row)

    return chain_data


def format_skill_acquisitions(acquisitions):
    # Formats an ordered sequence of skill acquisition levels.
    values = [
        str(value) if value is not None else "-"
        for value in acquisitions
    ]

    # Remove trailing missing acquisitions only when the entire chain
    # has no acquisition.
    if values and values[0] == "-":
        while values and values[-1] == "-":
            values.pop()

    return " > ".join(values) if values else "-"


def format_skill_chain_row(row):
    # Format the pre-branch acquisition columns.
    pre_branch = {
        percentage: format_skill_acquisitions(acquisitions)
        for percentage, acquisitions in row["pre_branch"].items()
    }

    # Format the ML scenario acquisition columns.
    scenarios = {
        max_level: {
            percentage: format_skill_acquisitions(acquisitions)
            for percentage, acquisitions in percentages.items()
        }
        for max_level, percentages in row["scenarios"].items()
    }

    return {
        "label": row["label"],
        "pre_branch": pre_branch,
        "scenarios": scenarios
    }


def group_matching_scenarios(rows):
    # Return no groups if there are no skill rows.
    if not rows:
        return []

    max_levels = sorted(rows[0]["scenarios"])

    # No scenario columns exist when a monster has no valid level-ups.
    if not max_levels:
        return []

    percentages = sorted(rows[0]["scenarios"][max_levels[0]])

    groups = []

    for max_level in max_levels:
        # Capture every skill's results at this ML.
        signature = tuple(
            tuple(row["scenarios"][max_level][percentage]
                  for percentage in percentages)
            for row in rows
        )

        # Merge only consecutive MLs with identical results.
        if (
            groups
            and max_level == groups[-1]["end"] + 1
            and signature == groups[-1]["signature"]
        ):
            groups[-1]["end"] = max_level
        else:
            groups.append({
                "start": max_level,
                "end": max_level,
                "representative": max_level,
                "signature": signature
            })

    # Remove internal comparison data.
    return [
        {
            "start": group["start"],
            "end": group["end"],
            "representative": group["representative"]
        }
        for group in groups
    ]


def get_skill_chart_column_widths(
        rows, scenario_groups, include_pre_branch=True, max_width=79):
    # Leave room for the longest skill-chain label, then cap the chart at
    # the document's 79-character soft limit. Long labels wrap in the body.
    # The header is "Skill"; chain labels expand the column when needed.
    skill_width = max(
        len("Skill"),
        *(len(row["label"]) for row in rows)
    )

    # Calculate the width needed for each data column.
    data_widths = (
        [5, 4] if include_pre_branch else []
    )

    for group in scenario_groups:
        max_level = group["representative"]

        for percentage in (100, 80):
            minimum_width = 5 if percentage == 100 else 4
            width = max(
                minimum_width,
                *(
                    len(row["scenarios"][max_level][percentage])
                    for row in rows
                )
            )
            data_widths.append(width)

    # Include pre-branch column widths when those columns are displayed.
    if include_pre_branch:
        data_widths[0] = max(
            data_widths[0],
            5,
            *(len(row["pre_branch"][100]) for row in rows)
        )
        data_widths[1] = max(
            data_widths[1],
            4,
            *(len(row["pre_branch"][80]) for row in rows)
        )

    available_skill_width = (
        max_width
        - sum(data_widths)
        - 3 * (len(data_widths) + 1)
        - 2
    )
    # Keep the "Skill" header intact. If the data columns leave less than
    # five characters, scenario splitting must move a group to another chart.
    skill_width = min(skill_width, max(len("Skill"), available_skill_width))

    return {
        "skill": skill_width,
        "data": data_widths
    }


def split_skill_chart_scenarios(rows, scenario_groups, max_width=79):
    # Divides consecutive ML scenario groups into charts that fit the width.
    # ML charts are self-contained, so pre-branch columns are never included.
    batches = []
    current_batch = []

    for group in scenario_groups:
        candidate = current_batch + [group]
        widths = get_skill_chart_column_widths(
            rows, candidate, include_pre_branch=False
        )

        total_width = (
            widths["skill"]
            + sum(widths["data"])
            + 3 * (len(widths["data"]) + 1)
            + 2
        )

        if total_width <= max_width:
            current_batch = candidate
            continue

        # Start a new chart when adding this group exceeds the limit.
        if current_batch:
            batches.append(current_batch)

        current_batch = [group]

    if current_batch:
        batches.append(current_batch)

    return batches


def build_skill_chart_header(widths, scenario_groups, include_pre_branch=True):
    skill_width = widths["skill"]
    data_widths = widths["data"]

    def cell(value, width):
        return str(value).center(width)

    row_1 = cell("", skill_width)
    row_2 = cell("Skill", skill_width)
    row_3 = cell("", skill_width)

    if include_pre_branch:
        row_1 += (
            " | "
            + cell("", data_widths[0])
            + " | "
            + cell("", data_widths[1])
        )
        row_2 += (
            " | "
            + cell("", data_widths[0])
            + " | "
            + cell("", data_widths[1])
        )
        row_3 += (
            " | "
            + cell("100%", data_widths[0])
            + " | "
            + cell("80%", data_widths[1])
        )

    offset = 2 if include_pre_branch else 0

    for index, group in enumerate(scenario_groups):
        start = group["start"]
        end = group["end"]
        label = f"ML {start}" if start == end else f"ML {start}-{end}"

        width_100 = data_widths[offset + index * 2]
        width_80 = data_widths[offset + index * 2 + 1]
        group_width = width_100 + width_80 + 3

        # Preserve both column boundaries in the blank row.
        row_1 += (
            " | "
            + cell("", width_100)
            + " | "
            + cell("", width_80)
        )

        # Calculate the midpoint of the complete two-column group.
        desired_center = (group_width - 1) / 2

        # Distribute padding to center the ML label at that midpoint.
        label_padding = group_width - len(label)
        left_padding = int(desired_center - (len(label) - 1) / 2 + 0.5)
        left_padding = max(0, min(left_padding, label_padding))
        right_padding = label_padding - left_padding

        row_2 += (
            " | "
            + " " * left_padding
            + label
            + " " * right_padding
        )

        # Keep the individual percentage headings.
        row_3 += (
            " | "
            + cell("100%", width_100)
            + " | "
            + cell("80%", width_80)
        )

    return "\n".join([row_1, row_2, row_3])


def wrap_skill_chain_label(label, width):
    """Wrap a skill chain at upgrade boundaries without changing its text."""
    parts = label.split(" > ")
    wrapped = []
    current = ""

    for part in parts:
        candidate = part if not current else current + " > " + part
        if current and len(candidate) > width:
            wrapped.append(current)
            current = part
        else:
            current = candidate

        if len(current) > width:
            wrapped.extend(textwrap.wrap(
                current, width=width, break_long_words=True,
                break_on_hyphens=False
            ))
            current = ""

    if current:
        wrapped.append(current)

    return wrapped or [""]


def build_skill_chart_body(rows, scenario_groups, widths, include_pre_branch=True):
    skill_width = widths["skill"]
    data_widths = widths["data"]

    def cell(value, width):
        return str(value).center(width)

    lines = []

    for row in rows:
        label_lines = wrap_skill_chain_label(row["label"], skill_width)

        for label_index, label in enumerate(label_lines):
            line = cell(label, skill_width)

            if label_index == 0 and include_pre_branch:
                line += (
                    " | "
                    + cell(row["pre_branch"][100], data_widths[0])
                    + " | "
                    + cell(row["pre_branch"][80], data_widths[1])
                )
            elif include_pre_branch:
                line += (
                    " | " + cell("", data_widths[0])
                    + " | " + cell("", data_widths[1])
                )

            offset = 2 if include_pre_branch else 0

            for index, group in enumerate(scenario_groups):
                max_level = group["representative"]
                if label_index == 0:
                    value_100 = row["scenarios"][max_level][100]
                    value_80 = row["scenarios"][max_level][80]
                else:
                    value_100 = ""
                    value_80 = ""

                line += (
                    " | "
                    + cell(value_100, data_widths[offset + index * 2])
                    + " | "
                    + cell(value_80, data_widths[offset + index * 2 + 1])
                )

            lines.append(line)

    return "\n".join(lines)


def build_skill_chart_border(widths):
    data_widths = widths["data"]

    total_width = (
        widths["skill"]
        + sum(data_widths)
        + 3 * (len(data_widths) + 1)
    )

    # total_width already includes the table separators; the outer wrapper
    # contributes five characters ("|  " on the left and " |" on the right).
    return "-" * (total_width + 2)


def build_skill_chart(rows, scenario_groups, include_pre_branch=True):
    widths = get_skill_chart_column_widths(
        rows, scenario_groups, include_pre_branch
    )

    header = build_skill_chart_header(
        widths, scenario_groups, include_pre_branch
    )
    body = build_skill_chart_body(
        rows, scenario_groups, widths, include_pre_branch
    )

    border = build_skill_chart_border(widths)

    enclosed_header = "\n".join(
        f"|  {line} |"
        for line in header.splitlines()
    )

    enclosed_body = "\n".join(
        f"|  {line} |"
        for line in body.splitlines()
    )

    return "\n".join([
        border,
        enclosed_header,
        border,
        enclosed_body,
        border
    ])


def build_innate_skill_chart(rows):
    # Shows recruitment-time skills while respecting the document width.
    value_width = max(
        len("Innate"),
        *(len(row["pre_branch"][100]) for row in rows)
    )
    skill_width = max(
        len("Skill"),
        *(len(row["label"]) for row in rows)
    )
    skill_width = min(skill_width, 79 - value_width - 8)

    border = "-" * (skill_width + value_width + 8)
    header = (
        "|  " + "Skill".center(skill_width)
        + " | " + "Innate".center(value_width) + " |"
    )
    body = []
    for row in rows:
        for index, label in enumerate(
                wrap_skill_chain_label(row["label"], skill_width)):
            value = row["pre_branch"][100] if index == 0 else ""
            body.append(
                "|  " + label.center(skill_width)
                + " | " + value.center(value_width) + " |"
            )

    return "\n".join([border, header, border, *body, border])


def build_skill_charts(rows, scenario_groups, max_width=79, include_pre_branch=True):
    # Builds self-contained ML charts without redundant pre-branch columns.
    # Monsters with no valid ML scenarios retain a compact recruitment chart
    # so their innate skills remain visible and all other skills show "-".
    if not scenario_groups:
        return build_innate_skill_chart(rows)

    scenario_batches = split_skill_chart_scenarios(
        rows, scenario_groups, max_width
    )

    # Every ML chart carries pre-branch acquisitions in its scenario values.
    # This keeps each chart independently readable and avoids duplicate columns.
    if len(scenario_batches) <= 1:
        return build_skill_chart(
            rows, scenario_groups, include_pre_branch=False
        )

    charts = []

    for batch in scenario_batches:
        chart_rows = [
            row for row in rows
            if any(
                row["scenarios"][group["representative"]][percentage] != "-"
                for group in batch
                for percentage in (100, 80)
            )
        ]

        if chart_rows:
            charts.append(
                build_skill_chart(
                    chart_rows,
                    batch,
                    include_pre_branch=False
                )
            )

    return "\n\n".join(charts)


def create_skill_scenarios(starting_states, valid_max_levels, branch_level):
    # Creates independent simulations for every ML and stat endpoint.
    scenarios = {}

    for max_level in valid_max_levels:
        for percentage, starting_monster in starting_states.items():
            monster = starting_monster.copy()
            scenario_history_start = len(monster.level_history)

            levels_to_advance = max_level - monster.level

            if levels_to_advance > 0:
                monster.level_up(levels_to_advance)

            # Capture every skill learned after the branch, including skills
            # that only become pending at a later scenario level.
            learned_skills = {}

            for history in monster.level_history[scenario_history_start:]:
                for skill in history["learned_skills"]:
                    learned_skills[skill] = history["level"]

            scenarios[(max_level, percentage)] = SkillScenario(
                max_level=max_level,
                starting_stat_percentage=percentage,
                learned_skills=learned_skills,
                monster_snapshot=monster.copy()
            )

    return scenarios

def snapshot_monster_state(monster):
    """Capture the complete natural state relevant to skill progression."""
    return {
        "level": monster.level,
        "variance": monster.variance,
        "stats": monster.stats.copy(),
        "known_skills": monster.known_skills.copy(),
        "possible_skills": monster.possible_skills.copy(),
        "pending_skills": monster.pending_skills.copy(),
        "combo_warnings": deepcopy(monster.combo_warnings)
    }


def build_level_diagnostic(history):
    """Convert one Monster.level_history entry into a structured event."""
    return {
        "level": history["level"],
        "variance": history["variance"],
        "state_before": {
            "level": history["level"] - 1,
            "variance": history["variance"],
            "stats": history["stats_before"].copy(),
            "known_skills": history["known_skills_before"].copy(),
            "possible_skills": history["possible_skills_before"].copy(),
            "pending_skills": history["pending_skills_before"].copy(),
            "combo_warnings": deepcopy(history["combo_warnings_before"])
        },
        "state_after": {
            "level": history["level"],
            "variance": history["variance"],
            "stats": history["stats_after"].copy(),
            "known_skills": history["known_skills_after"].copy(),
            "possible_skills": history["possible_skills_after"].copy(),
            "pending_skills": history["pending_skills_after"].copy(),
            "combo_warnings": deepcopy(history["combo_warnings_after"])
        },
        "stat_gains": history["gains"].copy(),
        "learned_skills": history["learned_skills"].copy(),
        "unavailable_skills": history["unavailable_skills"].copy(),
        "combo_warnings_added": deepcopy(history["combo_warnings"])
    }


def analyze_monster(monster_data, game_data):
    # Runs the complete skill scenario analysis for one monster.
    valid_max_levels = get_valid_max_levels(monster_data)

    if not valid_max_levels:
        innate_skills = {
            skill: "*"
            for skill in monster_data.innate_skills
        }
        recruitment_states = {
            percentage: snapshot_monster_state(
                Monster(monster_data, game_data, variance=percentage)
            )
            for percentage in (80, 100)
        }
        diagnostic = {
            "recruitment_states": recruitment_states,
            "branch_level": None,
            "shared_progression": {"80": [], "100": []},
            "scenarios": [],
            "outcome": "No valid maximum-level scenarios."
        }

        return MonsterAnalysis(
            monster=monster_data,
            shared_skills={
                80: innate_skills.copy(),
                100: innate_skills.copy()
            },
            diagnostic=diagnostic
        )

    branch_level, starting_states = create_scenario_starting_states(
        monster_data, game_data, valid_max_levels
    )

    shared_skills = {}
    shared_progression = {}
    recruitment_states = {}
    branch_states = {}
    shared_history_lengths = {}

    for percentage, monster in starting_states.items():
        recruitment_monster = Monster(
            monster_data, game_data, variance=percentage
        )
        recruitment_states[str(percentage)] = snapshot_monster_state(
            recruitment_monster
        )
        shared_skills[percentage] = {}

        for history in monster.level_history:
            for skill in history["learned_skills"]:
                shared_skills[percentage][skill] = history["level"]

        shared_progression[str(percentage)] = [
            build_level_diagnostic(history)
            for history in monster.level_history
        ]
        shared_history_lengths[percentage] = len(monster.level_history)
        branch_states[str(percentage)] = snapshot_monster_state(monster)

    scenarios = create_skill_scenarios(
        starting_states, valid_max_levels, branch_level
    )

    scenario_diagnostics = []
    for (max_level, percentage), scenario in sorted(scenarios.items()):
        history = scenario.monster_snapshot.level_history
        scenario_history = history[shared_history_lengths[percentage]:]
        final_state = snapshot_monster_state(scenario.monster_snapshot)
        scenario_diagnostics.append({
            "max_level": max_level,
            "variance": percentage,
            "branch_state": deepcopy(branch_states[str(percentage)]),
            "level_events": [
                build_level_diagnostic(event)
                for event in scenario_history
            ],
            "final_state": final_state,
            "learned_endpoint_skills": scenario.learned_skills.copy(),
            "outcome": {
                "pending_skills": final_state["pending_skills"].copy(),
                "success": not final_state["pending_skills"]
            }
        })

    diagnostic = {
        "recruitment_states": recruitment_states,
        "branch_level": branch_level,
        "shared_progression": shared_progression,
        "branch_states": branch_states,
        "scenarios": scenario_diagnostics,
        "outcome": "Complete"
    }

    thresholds = create_skill_thresholds(
        monster_data, game_data, scenarios
    )

    return MonsterAnalysis(
        monster=monster_data,
        shared_skills=shared_skills,
        scenarios=scenarios,
        thresholds=thresholds,
        diagnostic=diagnostic
    )


def audit_combo_recipes(game_data):
    # Checks combo recipes for invalid skills and malformed prerequisites.
    audit_messages = []

    for combo_skill, prerequisites in game_data.combos.items():

        # Check whether the combo skill exists.
        if combo_skill not in game_data.skills:
            audit_messages.append(
                "ERROR: Combo skill '{}' does not exist.".format(combo_skill)
            )
            continue

        # Check for an empty recipe.
        if not prerequisites:
            audit_messages.append(
                "ERROR: {} recipe is empty.".format(combo_skill)
            )
            continue

        # Check for duplicate prerequisites within a recipe.
        if len(prerequisites) != len(set(prerequisites)):
            audit_messages.append(
                "ERROR: {} recipe contains duplicate prerequisites.".format(
                    combo_skill
                )
            )

        # Check whether every prerequisite exists.
        for prerequisite in prerequisites:
            if prerequisite not in game_data.skills:
                audit_messages.append(
                    "ERROR: {} recipe uses unknown skill '{}'.".format(
                        combo_skill, prerequisite
                    )
                )

    return audit_messages


def get_possible_skills(monster_data, game_data):
    # Collects all innate and natural skills, including their upgrades.
    possible_skills = []
    starting_skills = monster_data.innate_skills + monster_data.natural_skills

    for skill in starting_skills:
        while skill:
            if skill not in possible_skills:
                possible_skills.append(skill)

            skill = game_data.upgrades.get(skill)

    # Repeatedly add combos whose prerequisites are all possible.
    while True:
        new_combo_found = False

        for combo_skill, prerequisites in game_data.combos.items():
            if combo_skill in possible_skills:
                continue

            if all(skill in possible_skills for skill in prerequisites):
                skill = combo_skill

                # Add the combo skill and all of its upgrades.
                while skill:
                    if skill not in possible_skills:
                        possible_skills.append(skill)

                    skill = game_data.upgrades.get(skill)

                new_combo_found = True

        if not new_combo_found:
            break

    return possible_skills


class Monster:
    def __init__(self, monster_data, game_data, variance=100):
        self.data = monster_data
        self.game_data = game_data
        self.variance = variance
        self.level = monster_data.recruitment_level
        self.stats = self.get_starting_stats()
        self.known_skills = list(monster_data.innate_skills)
        self.natural_skills = list(monster_data.natural_skills)
        self.possible_skills = get_possible_skills(monster_data, game_data)
        self.pending_skills = []
        self.level_history = []
        self.combo_warnings = []
        self.consumed_skills = []
        self.update_pending_skills()

    def update_pending_skills(self):
        # Adds skills that have become eligible by level and prerequisites.
        known_skills = set(self.known_skills)

        for skill in self.possible_skills:
            if (
                    skill in known_skills
                    or skill in self.pending_skills
                    or skill in self.consumed_skills
            ):
                continue

            if self.level < self.game_data.skills[skill]["level"]:
                continue

            prerequisite = self.get_upgrade_prerequisite(skill)
            if prerequisite is not None and prerequisite not in known_skills:
                continue

            if skill not in self.natural_skills:
                combo_prerequisites = self.game_data.combos.get(skill)
                if combo_prerequisites is not None and not all(
                        item in known_skills for item in combo_prerequisites):
                    continue

            self.pending_skills.append(skill)

    def learn_skill(self, skill):
        # Moves a skill from pending to known.
        if skill not in self.pending_skills:
            return False

        prerequisite = self.get_upgrade_prerequisite(skill)

        if prerequisite in self.known_skills:
            self.record_combo_warnings(prerequisite, skill)
            self.known_skills.remove(prerequisite)
            if prerequisite not in self.consumed_skills:
                self.consumed_skills.append(prerequisite)

        self.pending_skills.remove(skill)
        self.known_skills.append(skill)
        return True

    def record_combo_warnings(self, prerequisite, upgraded_skill):
        # Records and removes combos made unattainable by an upgrade.
        for combo_skill, prerequisites in self.game_data.combos.items():

            if combo_skill not in self.pending_skills:
                continue

            if prerequisite not in prerequisites:
                continue

            warning = {
                "monster": self.data.name,
                "combo_skill": combo_skill,
                "missing_prerequisite": prerequisite,
                "upgraded_to": upgraded_skill,
                "level": self.level            }

            self.combo_warnings.append(warning)

            # Remove the combo and its entire upgrade chain.
            skill = combo_skill

            while skill:
                if skill in self.possible_skills:
                    self.possible_skills.remove(skill)

                if skill in self.pending_skills:
                    self.pending_skills.remove(skill)

                skill = self.game_data.upgrades.get(skill)

    def meets_skill_requirements(self, skill, stat_bonuses=None):
        # Checks level and effective-stat requirements without changing stats.
        requirements = self.game_data.skills[skill]
        stat_bonuses = stat_bonuses or {}

        if self.level < requirements["level"]:
            return False

        for stat in STATS:
            effective_stat = self.stats[stat] + stat_bonuses.get(stat, 0)
            if effective_stat < requirements[stat]:
                return False

        return True

    def meets_skill_prerequisites(self, skill):
        # Checks whether the monster knows the skill's required predecessor.
        prerequisite = self.get_upgrade_prerequisite(skill)

        if prerequisite is None:
            return True

        return prerequisite in self.known_skills

    def check_skill_acquisition(self, stat_bonuses=None):
        # Checks pending skills using natural stats plus temporary bonuses.
        # Skills learned during this check cannot unlock other skills until
        # the next level-up.
        known_at_start = set(self.known_skills)
        advanced_chains = set()
        learned_skills = []

        for skill in list(self.pending_skills):

            # Check level and stat requirements.
            if not self.meets_skill_requirements(skill, stat_bonuses):
                continue

            # Check upgrade prerequisites against the original skill list.
            prerequisite = self.get_upgrade_prerequisite(skill)

            if prerequisite is not None and prerequisite not in known_at_start:
                continue

            # Check combo prerequisites unless this is a natural skill.
            if skill not in self.natural_skills:
                combo_prerequisites = self.game_data.combos.get(skill)

                if combo_prerequisites is not None:
                    if not all(
                            prerequisite in known_at_start
                            for prerequisite in combo_prerequisites
                    ):
                        continue

            # Only one skill from an upgrade chain can be learned per level.
            chain_id = self.get_upgrade_chain_id(skill)

            if chain_id in advanced_chains:
                continue

            if self.learn_skill(skill):
                learned_skills.append(skill)
                advanced_chains.add(chain_id)

        return learned_skills

    def get_stat_blocked_skills(
            self, known_at_start, learned_skills, stat_bonuses=None):
        # Finds skills blocked by effective stats after level/prerequisites pass.
        stat_bonuses = stat_bonuses or {}
        advanced_chains = {
            self.get_upgrade_chain_id(skill)
            for skill in learned_skills
        }
        unavailable = []

        for skill in self.pending_skills:
            requirements = self.game_data.skills[skill]

            if self.level < requirements["level"]:
                continue

            prerequisite = self.get_upgrade_prerequisite(skill)
            if prerequisite is not None and prerequisite not in known_at_start:
                continue

            if skill not in self.natural_skills:
                combo_prerequisites = self.game_data.combos.get(skill)
                if combo_prerequisites is not None and not all(
                        item in known_at_start for item in combo_prerequisites):
                    continue

            if self.get_upgrade_chain_id(skill) in advanced_chains:
                continue

            if any(
                    self.stats[stat] + stat_bonuses.get(stat, 0)
                    < requirements[stat]
                    for stat in STATS):
                unavailable.append(skill)

        return unavailable

    def get_upgrade_prerequisite(self, skill):
        # Returns the preceding skill in an upgrade chain, if one exists.
        for previous_skill, next_skill in self.game_data.upgrades.items():
            if next_skill == skill:
                return previous_skill

        return None

    def get_upgrade_chain_id(self, skill):
        # Finds the first skill in an upgrade chain.
        prerequisite = self.get_upgrade_prerequisite(skill)

        while prerequisite is not None:
            skill = prerequisite
            prerequisite = self.get_upgrade_prerequisite(skill)

        return skill

    def get_starting_stats(self):
        # AGL does not receive the downward variance applied to the other stats.
        stats = {}
        for stat in STATS:
            value = self.data.starting_stats[stat]
            if stat == "agl":
                stats[stat] = value
            else:
                stats[stat] = apply_stat_variance(value, self.variance)
        return stats

    def level_up(self, levels=1, stat_bonuses=None):
        # Applies natural growth; optional bonuses affect skill checks only.
        if not hasattr(self, "consumed_skills"):
            self.consumed_skills = []

        for _ in range(levels):
            if self.level >= self.data.max_level + 2:
                return False

            next_level = self.level + 1
            if self.level not in self.game_data.growths_by_level:
                raise KeyError("Missing growth data for level {}.".format(self.level))
            if next_level not in self.game_data.growths_by_level:
                raise KeyError("Missing growth data for level {}.".format(next_level))

            old_growth = self.game_data.growths_by_level[self.level]
            new_growth = self.game_data.growths_by_level[next_level]
            # Capture the true pre-level-up state before applying growth.
            stats_before = self.stats.copy()
            known_skills_before = list(self.known_skills)
            possible_skills_before = list(self.possible_skills)
            pending_skills_before = list(self.pending_skills)
            combo_warnings_before = deepcopy(self.combo_warnings)
            consumed_skills_before = self.consumed_skills.copy()

            gains = {}

            for stat in STATS:
                growth_value = self.data.growth_values[stat]
                gains[stat] = new_growth[growth_value] - old_growth[growth_value]

            # DWM1 checks skill requirements after advancing the level but
            # before applying the stat gains from that level-up.
            self.level = next_level
            warning_count = len(self.combo_warnings)

            self.update_pending_skills()
            learned_skills = self.check_skill_acquisition(stat_bonuses)
            unavailable_skills = self.get_stat_blocked_skills(
                known_skills_before,
                learned_skills,
                stat_bonuses
            )

            # Apply growth only after the skill and unavailable-skill checks.
            for stat in STATS:
                self.stats[stat] += gains[stat]

            new_warnings = self.combo_warnings[warning_count:]

            self.level_history.append({
                "level": self.level,
                "variance": self.variance,
                "stats_before": stats_before,
                "stats_after": self.stats.copy(),
                "gains": gains,
                "known_skills_before": known_skills_before,
                "known_skills_after": self.known_skills.copy(),
                "possible_skills_before": possible_skills_before,
                "possible_skills_after": self.possible_skills.copy(),
                "pending_skills_before": pending_skills_before,
                "pending_skills_after": self.pending_skills.copy(),
                "learned_skills": learned_skills,
                "unavailable_skills": unavailable_skills,
                "combo_warnings_before": combo_warnings_before,
                "combo_warnings": new_warnings,
                "combo_warnings_after": deepcopy(self.combo_warnings),
                "consumed_skills_before": consumed_skills_before,
                "consumed_skills_after": self.consumed_skills.copy()
            })

        return True

    def level_down(self, levels=1):
        # Reverses stat gains and skills from previous level-ups.
        for _ in range(levels):
            if self.level <= self.data.recruitment_level:
                return False
            if not self.level_history:
                raise ValueError("Cannot level down without a recorded level-up.")

            history = self.level_history.pop()

            # Removes warnings generated by the reversed level-up.
            for warning in history["combo_warnings"]:
                self.combo_warnings.remove(warning)

            # Restores the exact known-skill state before the level-up.
            self.known_skills = history["known_skills_before"]
            self.possible_skills = history["possible_skills_before"]

            # Restore the exact pending list captured before the level-up.
            # Recomputing from possible/known resurrects consumed prerequisites
            # when a later upgrade replaced an earlier skill in the chain.
            self.pending_skills = history["pending_skills_before"]
            self.consumed_skills = history["consumed_skills_before"]

            for stat in STATS:
                self.stats[stat] -= history["gains"][stat]

            self.level -= 1

        return True

    def copy(self):
        # Returns an independent copy for endpoint and Bard Boost simulations.
        return deepcopy(self)

    def __str__(self):
        stats = " | ".join(
            "{} {}".format(stat.upper(), self.stats[stat]) for stat in STATS
        )
        return "{} Lv. {} ({})".format(self.data.name, self.level, stats)




def create_monster(name, pool, game_data, variance=100, recruitment_level=None):
    # Builds one individual Foreign Master monster.
    monster_data = get_monster_data(name, pool, game_data, recruitment_level)
    return Monster(monster_data, game_data, variance)


def get_exp_label(exp_growth):
    # Detects and returns a label for exp growth at a glance.
    if exp_growth < 8:
        return "(fast)"
    elif 15 < exp_growth < 24:
        return "(slow)"
    elif exp_growth > 24:
        return "(very slow)"
    return "(average)"


def format_header_stats(label, stats):
    # Formats six stats with aligned labels and right-aligned values.
    values = " | ".join(
        f"{stat.upper():<3} {stats[stat]:>3}"
        for stat in STATS
    )

    return f"{label:>11} | {values} |"


def build_monster_header(monster):
    lines = []

    over_level = (
        "+"
        if monster.data.recruitment_level >= monster.data.max_level
        else ""
    )

    lines.append(
        f"~{monster.data.name} Lv. {monster.level}"
        f"/{monster.data.max_level}{over_level}"
        f" | Pool: {monster.data.pool}"
    )

    lines.append(
        f"EXP Growth: {monster.data.exp_growth} "
        f"{get_exp_label(monster.data.exp_growth).capitalize()}"
    )

    # Calculate the 80% recruitment-stat endpoint.
    monster_80 = Monster(
        monster.data,
        monster.game_data,
        variance=80
    )

    lines.append(
        format_header_stats("Growth Val:", monster.data.growth_values)
    )
    lines.append(
        format_header_stats("100% Stats:", monster.stats)
    )
    lines.append(
        format_header_stats("80% Stats:", monster_80.stats)
    )

    return "\n".join(lines)


def sort_skill_chart_rows(rows):
    # Sorts chains by displayed length, acquisition level, then name.

    def get_sort_key(row):
        acquisitions = [
            row["pre_branch"][percentage]
            for percentage in (100, 80)
        ]

        for percentages in row["scenarios"].values():
            acquisitions.extend(percentages.values())

        displayed_lengths = []
        acquisition_levels = []
        has_innate = False

        for acquisition in acquisitions:
            values = acquisition.split(" > ")

            learned_values = [
                value for value in values
                if value != "-"
            ]
            displayed_lengths.append(len(learned_values))

            for value in values:
                if value == "*":
                    has_innate = True
                elif value.isdigit():
                    acquisition_levels.append(int(value))

        chain_length = max(displayed_lengths, default=0)

        if acquisition_levels:
            first_level = min(acquisition_levels)
        elif has_innate:
            first_level = 0
        else:
            first_level = float("inf")

        starting_skill = row["label"].split(" > ")[0].lower()

        return chain_length, first_level, starting_skill

    return sorted(rows, key=get_sort_key)


def format_bard_boosts(monster_data, bard_entries):
    """Format Bard instructions with compact ML and preparation tables."""
    matching = [
        entry for entry in bard_entries
        if (
            entry["name"] == monster_data.name
            and entry["pool"] == monster_data.pool
            and entry["recruitment_level"] == monster_data.recruitment_level
        )
    ]
    if not matching:
        return ""

    mls = sorted({int(entry["actual_maximum_level"]) for entry in matching})
    skills = []
    skill_last_ml = {}
    for entry in matching:
        ml = int(entry["actual_maximum_level"])
        for skill in entry["skills"]:
            if skill not in skill_last_ml:
                skills.append(skill)
                skill_last_ml[skill] = ml
            else:
                skill_last_ml[skill] = max(skill_last_ml[skill], ml)

    skill_lines = []
    for skill in skills:
        guarantee_ml = next((ml for ml in mls if ml > skill_last_ml[skill]), None)
        annotation = (
            " (guaranteed ML {})".format(guarantee_ml)
            if guarantee_ml is not None else ""
        )
        skill_lines.append("{}{}".format(skill, annotation))

    atoms = {}
    max_prepare_by_instruction = {}
    for entry in matching:
        ml = int(entry["actual_maximum_level"])
        visits = int(entry["visits"])
        if visits <= 0:
            raise ValueError(
                "{} | pool {} | recruitment level {} | ML {}: "
                "Bard session must have a positive visit count (got {}).".format(
                    entry["name"], entry["pool"], entry["recruitment_level"],
                    ml, visits,
                )
            )
        if not entry["skills"]:
            raise ValueError(
                "{} | pool {} | recruitment level {} | ML {}: "
                "positive Bard visits but no Bard-attributable skills.".format(
                    entry["name"], entry["pool"], entry["recruitment_level"], ml,
                )
            )

        boundary = ">=" if entry["boundary_direction"] == "minimum" else "<="
        instruction_key = (ml, visits)
        for session in entry["sessions"]:
            prepare = int(session["prepare_level"])
            max_prepare_by_instruction[instruction_key] = max(
                prepare, max_prepare_by_instruction.get(instruction_key, prepare)
            )
            visible_stats = {}
            for stat in STATS:
                value = int(session["recruitment_stats"][stat])
                baseline = (
                    monster_data.starting_stats[stat]
                    if stat == "agl"
                    else apply_stat_variance(monster_data.starting_stats[stat], 80)
                )
                visible = (
                    value > baseline
                    if boundary == ">="
                    else value < monster_data.starting_stats[stat]
                )
                if visible:
                    visible_stats[stat] = value
            profile = tuple(
                (stat, visible_stats[stat])
                for stat in STATS if stat in visible_stats
            )
            atom_key = (ml, visits, prepare, profile)
            atoms.setdefault(atom_key, set()).add(boundary)

    grouped_prepares = {}
    for (ml, visits, prepare, profile), boundaries in atoms.items():
        if not profile and ">=" in boundaries and "<=" in boundaries:
            signs = ("",)
        else:
            signs = tuple(sorted(boundaries))
        for sign in signs:
            key = (ml, visits, sign, profile)
            grouped_prepares.setdefault(key, []).append(prepare)

    rows = []
    for (ml, visits, sign, profile), prepares in grouped_prepares.items():
        prepares = sorted(set(prepares))
        start_prepare = previous = prepares[0]
        for prepare in prepares[1:] + [None]:
            if prepare is not None and prepare == previous + 1:
                previous = prepare
                continue
            rows.append({
                "mls": [ml], "visits": visits, "sign": sign,
                "start": start_prepare, "end": previous,
                "profile": dict(profile),
            })
            if prepare is not None:
                start_prepare = previous = prepare

    tail_groups = {}
    for index, row in enumerate(rows):
        instruction_key = (row["mls"][0], row["visits"])
        if row["end"] != max_prepare_by_instruction[instruction_key]:
            continue
        key = (
            row["visits"], row["sign"], row["start"],
            tuple((stat, row["profile"][stat]) for stat in STATS
                  if stat in row["profile"]),
        )
        tail_groups.setdefault(key, []).append((index, row))

    consumed = set()
    open_rows = []
    for candidates in tail_groups.values():
        candidates.sort(key=lambda item: item[1]["mls"][0])
        sequence = []
        for candidate in candidates:
            if (
                sequence
                and candidate[1]["mls"][0] == sequence[-1][1]["mls"][0] + 1
                and candidate[1]["end"] == sequence[-1][1]["end"] + 1
            ):
                sequence.append(candidate)
            else:
                if len(sequence) > 1:
                    first = sequence[0][1]
                    open_rows.append({
                        **first,
                        "mls": [item[1]["mls"][0] for item in sequence],
                        "open_ended": True,
                    })
                    consumed.update(item[0] for item in sequence)
                sequence = [candidate]
        if len(sequence) > 1:
            first = sequence[0][1]
            open_rows.append({
                **first,
                "mls": [item[1]["mls"][0] for item in sequence],
                "open_ended": True,
            })
            consumed.update(item[0] for item in sequence)

    rows = [row for index, row in enumerate(rows) if index not in consumed] + open_rows

    across_ml = {}
    for row in rows:
        prepare_label = (
            "{}+".format(row["start"])
            if row.get("open_ended")
            else (
                str(row["start"])
                if row["start"] == row["end"]
                else "{}-{}".format(row["start"], row["end"])
            )
        )
        signature = (
            row["visits"], row["sign"], prepare_label,
            tuple((stat, row["profile"][stat]) for stat in STATS
                  if stat in row["profile"]),
        )
        across_ml.setdefault(signature, []).extend(row["mls"])

    merged_rows = []
    for signature, row_mls in across_ml.items():
        visits, sign, prepare_label, profile = signature
        merged_rows.append({
            "mls": sorted(set(row_mls)), "visits": visits, "sign": sign,
            "prepare": prepare_label, "profile": dict(profile),
        })

    def format_ml_range(values):
        values = sorted(set(values))
        ranges = []
        start_ml = previous = values[0]
        for value in values[1:]:
            if value == previous + 1:
                previous = value
                continue
            ranges.append((start_ml, previous))
            start_ml = previous = value
        ranges.append((start_ml, previous))
        return ", ".join(
            str(first) if first == last else "{}-{}".format(first, last)
            for first, last in ranges
        )

    merged_rows.sort(key=lambda row: (
        min(row["mls"]), row["visits"], row["prepare"], row["sign"],
        tuple((stat, row["profile"].get(stat, -1)) for stat in STATS),
    ))

    lines = [
        "BARD BOOST:",
        *skill_lines,
        "",
        "  ML     VISITS  PREP  SIGN  HP  MP  ATK DEF AGL INT",
    ]
    for row in merged_rows:
        stat_cells = " ".join(
            "{:>3}".format(row["profile"].get(stat, "--")) for stat in STATS
        )
        lines.append(
            "  {:<6} {:>6}  {:>5}  {:>2}   {}".format(
                format_ml_range(row["mls"]), row["visits"],
                row["prepare"], row["sign"], stat_cells,
            )
        )
    return "\n".join(lines)

def build_monster_block(header, body):
    return header if not body else f"{header}\n\n{body}"


def normalize_block_sections(sections=None):
    """Return the validated set of optional monster-block body sections."""
    available = {"skills", "unavailable", "minimums", "bard", "resistances"}
    if sections is None:
        return available
    selected = set(sections)
    unknown = selected - available
    if unknown:
        raise ValueError(
            "Unknown monster-block section(s): {}. Available sections: {}".format(
                ", ".join(sorted(unknown)), ", ".join(sorted(available))
            )
        )
    return selected


def generate_monster_block(monster_data, game_data, bard_entries=None, sections=None):
    """Generate a monster header and only the requested body sections.

    The header is always included so isolated sections retain their monster
    identity. By default every body section is generated, preserving the
    traditional complete-block output.
    """
    selected = normalize_block_sections(sections)
    monster = create_monster(
        monster_data.name,
        monster_data.pool,
        game_data,
        recruitment_level=monster_data.recruitment_level
    )
    header = build_monster_header(monster)
    body_sections = []

    if selected.intersection({"skills", "unavailable", "minimums"}):
        analysis = analyze_monster(monster_data, game_data)

        if "skills" in selected:
            unavailable_skills = get_unavailable_skills(
                analysis, monster.possible_skills
            )
            chart_data = get_skill_chart_data(analysis)
            chart_possible_skills = (
                monster.possible_skills
                if not analysis.scenarios
                else [
                    skill for skill in monster.possible_skills
                    if skill not in unavailable_skills
                ]
            )
            chains = get_skill_chains(
                chart_data,
                game_data.upgrades,
                monster.known_skills,
                chart_possible_skills,
                include_all=not analysis.scenarios
            )
            chain_data = get_skill_chain_chart_data(
                chart_data,
                chains,
                monster_data.innate_skills,
                {
                    threshold.skill: {
                        max_level: threshold.acquisition_level
                        for max_level in threshold.max_levels
                    }
                    for threshold in analysis.thresholds
                }
            )
            rows = sort_skill_chart_rows([
                format_skill_chain_row(row) for row in chain_data
            ])
            scenario_groups = group_matching_scenarios(rows)
            body_sections.append(
                build_skill_charts(rows, scenario_groups)
                if rows else "No skill acquisitions."
            )

        if "minimums" in selected and analysis.thresholds:
            minimums = "\n".join(
                format_skill_minimum(threshold)
                for threshold in sorted(
                    analysis.thresholds,
                    key=lambda threshold: (
                        threshold.acquisition_level, threshold.skill
                    )
                )
            )
            body_sections.append("?Minimums:\n" + minimums)

        if "unavailable" in selected:
            unavailable_skills = get_unavailable_skills(
                analysis, monster.possible_skills
            )
            if unavailable_skills:
                body_sections.append(textwrap.fill(
                    "Unavailable: " + ", ".join(unavailable_skills),
                    width=79,
                    subsequent_indent="             "
                ))

    if "bard" in selected:
        bard_block = format_bard_boosts(monster_data, bard_entries or [])
        if bard_block:
            body_sections.append(bard_block)

    if "resistances" in selected:
        body_sections.append(format_resistances(monster.data.resistances))

    return build_monster_block(header, "\n\n".join(body_sections))


def generate_full_compendium(bard_data_path=None, monster_names=None, sections=None):
    game_data = load_game_data()

    if bard_data_path is None:
        bard_data_path = Path(__file__).resolve().parent / "out" / "bard_boosts_dwm1.json"
    else:
        bard_data_path = Path(bard_data_path)

    bard_entries = []
    if bard_data_path.is_file():
        bard_data = json.loads(bard_data_path.read_text(encoding="utf-8"))
        if bard_data.get("schema_version") != 1 or not isinstance(bard_data.get("entries"), list):
            raise ValueError("Unsupported or malformed Bard block data: {}".format(bard_data_path))
        bard_entries = bard_data["entries"]

    print("=" * 79)
    print("DWM1 FOREIGN MASTER MONSTER COMPENDIUM")
    print("=" * 79)

    # Run the combo-recipe audit once before generating monsters.
    audit_messages = audit_combo_recipes(game_data)

    if audit_messages:
        print("\nDATA AUDIT WARNINGS")
        for message in audit_messages:
            print(message)
        print()

    generated = 0
    skipped = 0
    failed = 0

    # Process every Foreign Master entry in CSV order.
    pool_order = {
        "1-18": 0,
        "19-38": 1,
        "39-58": 2,
        "59-78": 3,
        "79-98": 4,
        "99-118": 5,
        "119-138": 6,
        "139+": 7
    }

    entries = sorted(
        (
            (entry["pool"], name, int(entry["level"]))
            for name, foreign_entries
            in game_data.foreign_master_monsters.items()
            if monster_names is None or name in monster_names
            for entry in foreign_entries
        ),
        key=lambda item: (pool_order[item[0]], item[1])
    )

    total_entries = len(entries)

    # Process every Foreign Master entry by pool, name, and recruitment level.
    for pool, name, recruitment_level in entries:
        try:
            monster_data = get_monster_data(
                name,
                pool,
                game_data,
                recruitment_level=recruitment_level
            )

            block = generate_monster_block(
                monster_data,
                game_data,
                bard_entries,
                sections=sections
            )

            # Selective output should contain only entries with at least
            # one requested body section; omit header-only blocks.
            if sections is not None and "\n\n" not in block:
                skipped += 1
                continue

            print("\n" + "=" * 79 + "\n")
            print(block)

            generated += 1

        except Exception as error:
            failed += 1

            print("\n" + "!" * 90)
            print(
                "GENERATION ERROR: {} | Pool {} | Recruitment Lv. {}".format(
                    name, pool, recruitment_level
                )
            )
            print("{}: {}".format(type(error).__name__, error))
            print("!" * 90)

    print("\n" + "=" * 79)
    print("GENERATION COMPLETE")
    print("=" * 79)
    print()
    print("Total Foreign Master entries: {}".format(total_entries))
    print("Successfully generated:       {}".format(generated))
    print("Skipped (no selected content): {}".format(skipped))
    print("Failed:                       {}".format(failed))


def main():
    parser = argparse.ArgumentParser(
        description="Generate complete or selectively scoped DWM1 monster blocks."
    )
    parser.add_argument(
        "--monsters",
        nargs="+",
        help="Optional monster-name filter; all matching Foreign Master entries are generated."
    )
    parser.add_argument(
        "--sections",
        nargs="+",
        choices=sorted({"skills", "unavailable", "minimums", "bard", "resistances"}),
        help=(
            "Optional body sections to include. The monster header is always "
            "included. Omit this option to generate the complete block."
        ),
    )
    args = parser.parse_args()
    generate_full_compendium(
        monster_names=set(args.monsters) if args.monsters else None,
        sections=args.sections,
    )


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()
