import sys
import unittest
from pathlib import Path
from types import SimpleNamespace


SERVER_PATH = Path(__file__).resolve().parents[1]
if str(SERVER_PATH) not in sys.path:
    sys.path.insert(0, str(SERVER_PATH))

from services.scoring import (
    apply_result_point_penalty,
    auto_table_points,
    compute_missing_result_points,
    compute_result_points,
    competition_total_lower_is_better,
    normalize_point_step,
    normalize_scoring_table,
    phase_scoring_config,
)


def competition(**overrides):
    data = {
        "scoring_system": "dynamic_points",
        "scoring_scope": "category",
        "scoring_table": None,
        "scoring_tiebreak": "best_positions",
        "cumulative_direction": "higher_wins",
        "scoring_mode": "highest_wins",
    }
    data.update(overrides)
    return SimpleNamespace(**data)


def phase(**overrides):
    data = {
        "id": 1,
        "nombre": "WOD 1",
        "scoring_override_enabled": 0,
        "scoring_system": None,
        "scoring_weight_percent": 100,
        "scoring_table": None,
    }
    data.update(overrides)
    return SimpleNamespace(**data)


class ScoringServiceTest(unittest.TestCase):
    def test_virtual_category_field_preserves_other_categories_and_open(self):
        comp = competition(scoring_system="auto_table_positive")
        ph = phase(scoring_rules='{"category_field_sizes":{"Avanzado Femenino":4}}')
        def points(pos, total=2, category="Avanzado Femenino", event=ph):
            return compute_result_points(position=pos, total_ranked=total, mark=100,
                                         competition=comp, phase=event, category=category)
        self.assertEqual([points(i, 4) for i in range(1, 5)], [100, 75, 50, 25])
        self.assertEqual(points(2), 75)
        self.assertEqual(points(1, 1), 100)
        self.assertEqual(points(2, category="Avanzado Masculino"), 50)
        self.assertEqual(points(3), 0)
        self.assertEqual(points(6, 6), 16)
        cumulative = phase(scoring_override_enabled=1, scoring_system="cumulative",
                           scoring_rules=ph.scoring_rules)
        self.assertEqual(points(2, event=cumulative), 100)

    def test_virtual_field_ignores_invalid_rules_and_global_scoring(self):
        comp = competition(scoring_system="auto_table_positive")
        for rules in [None, 'bad json', '[]', {"category_field_sizes":{"Women":True}},
                      {"category_field_sizes":{"Women":-4}},
                      {"category_field_sizes":{"Women":"4"}}]:
            self.assertEqual(compute_result_points(position=2, total_ranked=2, mark=1,
                competition=comp, phase=phase(scoring_rules=rules), category="Women"), 50)
        comp.scoring_scope = "global"
        self.assertEqual(compute_result_points(position=2, total_ranked=2, mark=1,
            competition=comp, phase=phase(scoring_rules={"category_field_sizes":{"Women":4}}),
            category="Women"), 50)

    def test_athlete_penalty_preserves_automatic_score_for_other_athletes(self):
        ph = phase(scoring_rules='{"point_penalties":{"336":{"points":20,"reason":"Presentacion tardia"}}}')
        comp = competition(scoring_system="auto_table_positive")
        for _ in range(2):
            base = compute_result_points(position=1, total_ranked=5, mark=1070, competition=comp, phase=ph)
            self.assertEqual(apply_result_point_penalty(base, 336, ph), 80)
        self.assertEqual(apply_result_point_penalty(100, 318, ph), 100)
        self.assertEqual(apply_result_point_penalty(0, 336, ph), 0)

    def test_point_penalty_ignores_legacy_rules_and_invalid_deductions(self):
        for rules in [None, '[{"rank":1,"points":100}]', 'bad json', '{"point_penalties":{"336":{"points":-20}}}', '{"point_penalties":{"336":{"points":"invalid"}}}']:
            self.assertEqual(apply_result_point_penalty(100, 336, phase(scoring_rules=rules)), 100)
        self.assertEqual(apply_result_point_penalty(10, 336, phase(scoring_rules={"point_penalties":{"336":{"points":20}}})), 0)

    def test_dynamic_points_decrease_by_position(self):
        points = compute_result_points(position=2, total_ranked=10, mark=120, competition=competition())

        self.assertEqual(points, 9)

    def test_dynamic_step_uses_configured_point_gap(self):
        comp = competition(scoring_system="dynamic_step", scoring_point_step=3)

        self.assertEqual(compute_result_points(position=1, total_ranked=10, mark=120, competition=comp), 30)
        self.assertEqual(compute_result_points(position=2, total_ranked=10, mark=120, competition=comp), 27)
        self.assertEqual(compute_result_points(position=10, total_ranked=10, mark=120, competition=comp), 3)

    def test_phase_override_can_change_dynamic_step_gap(self):
        comp = competition(scoring_system="dynamic_step", scoring_point_step=3)
        ph = phase(scoring_override_enabled=1, scoring_system="dynamic_step", scoring_point_step=5)

        self.assertEqual(compute_result_points(position=2, total_ranked=10, mark=120, competition=comp, phase=ph), 45)

    def test_point_step_is_limited_to_99(self):
        self.assertEqual(normalize_point_step(0), 1)
        self.assertEqual(normalize_point_step(100), 99)

    def test_placement_uses_position_and_lower_total_wins(self):
        comp = competition(scoring_system="placement")

        points = compute_result_points(position=3, total_ranked=10, mark=120, competition=comp)

        self.assertEqual(points, 3)
        self.assertTrue(competition_total_lower_is_better(comp))

    def test_fixed_table_uses_exact_rank_and_zero_beyond_table(self):
        comp = competition(scoring_system="fixed_table", scoring_table='[{"rank":1,"points":100},{"rank":2,"points":90}]')

        self.assertEqual(compute_result_points(position=2, total_ranked=10, mark=120, competition=comp), 90)
        self.assertEqual(compute_result_points(position=3, total_ranked=10, mark=120, competition=comp), 0)

    def test_auto_table_distributes_100_to_zero_for_30_athletes(self):
        comp = competition(scoring_system="auto_table")

        self.assertEqual(compute_result_points(position=1, total_ranked=30, mark=120, competition=comp), 100)
        self.assertEqual(compute_result_points(position=2, total_ranked=30, mark=120, competition=comp), 96)
        self.assertEqual(compute_result_points(position=14, total_ranked=30, mark=120, competition=comp), 48)
        self.assertEqual(compute_result_points(position=15, total_ranked=30, mark=120, competition=comp), 45)
        self.assertEqual(compute_result_points(position=30, total_ranked=30, mark=120, competition=comp), 0)

    def test_auto_table_adapts_to_field_size(self):
        self.assertEqual([auto_table_points(position, 40) for position in (1, 2, 23, 24, 40)], [100, 97, 34, 32, 0])
        self.assertEqual([auto_table_points(position, 25) for position in (1, 2, 5, 6, 25)], [100, 95, 80, 76, 0])
        self.assertEqual(auto_table_points(1, 1), 100)

    def test_positive_auto_table_reserves_zero_for_unoccupied_place(self):
        comp = competition(scoring_system="auto_table_positive")
        for count, expected in [(1, [100]), (2, [100, 50]), (4, [100, 75, 50, 25]), (5, [100, 80, 60, 40, 20]), (6, [100, 83, 66, 49, 32, 16])]:
            with self.subTest(count=count):
                points = [compute_result_points(position=position, total_ranked=count, mark=120, competition=comp) for position in range(1, count + 1)]
                self.assertEqual(points, expected)
        self.assertEqual(compute_missing_result_points(field_size=5, competition=comp), 0)
        self.assertEqual(compute_result_points(position=6, total_ranked=5, mark=120, competition=comp), 0)

    def test_open_override_keeps_fixed_marks_with_positive_auto_table(self):
        comp = competition(scoring_system="auto_table_positive")
        ph = phase(scoring_override_enabled=1, scoring_system="cumulative")
        for mark in [0, 25, 60, 85, 100]:
            self.assertEqual(compute_result_points(position=2, total_ranked=6, mark=mark, competition=comp, phase=ph), mark)

    def test_phase_weight_is_ignored_when_override_is_disabled(self):
        comp = competition(scoring_system="auto_table")
        ph = phase(scoring_override_enabled=0, scoring_weight_percent=200)

        config = phase_scoring_config(comp, ph)
        points = compute_result_points(position=1, total_ranked=10, mark=150, competition=comp, phase=ph)

        self.assertEqual(config["system"], "auto_table")
        self.assertEqual(config["weight_percent"], 100)
        self.assertEqual(points, 100)

    def test_cumulative_uses_mark_and_direction(self):
        comp = competition(scoring_system="cumulative", cumulative_direction="lower_wins")

        points = compute_result_points(position=5, total_ranked=10, mark=312, competition=comp)

        self.assertEqual(points, 312)
        self.assertTrue(competition_total_lower_is_better(comp))

    def test_phase_override_and_weight_are_applied(self):
        comp = competition(scoring_system="dynamic_points")
        ph = phase(scoring_override_enabled=1, scoring_system="fixed_table", scoring_weight_percent=50, scoring_table=[{"rank": 1, "points": 200}])

        config = phase_scoring_config(comp, ph)
        points = compute_result_points(position=1, total_ranked=6, mark=20, competition=comp, phase=ph)

        self.assertEqual(config["system"], "fixed_table")
        self.assertEqual(points, 100)

    def test_dnf_marks_do_not_become_cumulative_points(self):
        comp = competition(scoring_system="cumulative")

        points = compute_result_points(position=10, total_ranked=10, mark=2147483647, competition=comp)

        self.assertEqual(points, 0)

    def test_dnf_keeps_last_place_penalty_when_lower_total_wins(self):
        comp = competition(scoring_system="placement")

        points = compute_result_points(position=10, total_ranked=10, mark=2147483647, competition=comp)

        self.assertEqual(points, 10)

    def test_dns_gets_last_place_plus_one_in_placement_scoring(self):
        comp = competition(scoring_system="placement")

        points = compute_missing_result_points(field_size=10, competition=comp)

        self.assertEqual(points, 11)

    def test_dns_stays_zero_in_higher_points_scoring(self):
        comp = competition(scoring_system="dynamic_points")

        points = compute_missing_result_points(field_size=10, competition=comp)

        self.assertEqual(points, 0)

    def test_scoring_table_normalization_sorts_and_deduplicates(self):
        table = normalize_scoring_table([{"rank": 2, "points": 90}, {"rank": 1, "points": 100}, {"rank": 2, "points": 95}])

        self.assertEqual(table, [{"rank": 1, "points": 100}, {"rank": 2, "points": 95}])


if __name__ == "__main__":
    unittest.main()
