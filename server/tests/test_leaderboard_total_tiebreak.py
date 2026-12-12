import sys
import unittest
from pathlib import Path


SERVER_PATH = Path(__file__).resolve().parents[1]
if str(SERVER_PATH) not in sys.path:
    sys.path.insert(0, str(SERVER_PATH))

from routers.leaderboard import _sort_total_rows, _rank_by_category


class LeaderboardTotalTiebreakTest(unittest.TestCase):
    def test_penalized_wod_keeps_result_positions_separate_from_points(self):
        rows = [
            {"id": 318, "categoria": "Rookie", "total_puntos": 80, "total_eventos": 1},
            {"id": 336, "categoria": "Rookie", "total_puntos": 80, "total_eventos": 1},
            {"id": 1, "categoria": "Rookie", "total_puntos": 0, "total_eventos": 0},
        ]
        ranked = _rank_by_category(rows, result_positions={336: 1, 318: 2, 1: None})["Rookie"]
        self.assertEqual([(r["id"], r["rank"]) for r in ranked], [(336, 1), (318, 2), (1, 3)])
        self.assertEqual([r["total_puntos"] for r in ranked], [80, 80, 0])
        # The general leaderboard continues to rank by accumulated points.
        self.assertEqual(_rank_by_category(rows)["Rookie"][0]["id"], 318)

    def test_total_tie_uses_best_phase_positions(self):
        rows = [
            {"id": 1, "total_puntos": 100, "total_eventos": 3, "total_position_tiebreak": [2, 3, 4]},
            {"id": 2, "total_puntos": 100, "total_eventos": 3, "total_position_tiebreak": [1, 7, 5]},
        ]

        ordered = _sort_total_rows(rows, lower_is_better=False)

        self.assertEqual([row["id"] for row in ordered], [2, 1])

    def test_total_tie_counts_next_best_position(self):
        rows = [
            {"id": 1, "total_puntos": 100, "total_eventos": 3, "total_position_tiebreak": [1, 3, 4]},
            {"id": 2, "total_puntos": 100, "total_eventos": 3, "total_position_tiebreak": [1, 2, 5]},
        ]

        ordered = _sort_total_rows(rows, lower_is_better=False)

        self.assertEqual([row["id"] for row in ordered], [2, 1])


if __name__ == "__main__":
    unittest.main()
