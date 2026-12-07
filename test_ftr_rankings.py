import tempfile
import unittest
from pathlib import Path

import pandas as pd

from ftr_rankings import (
    add_rank_movement,
    load_previous_board_ranks,
    load_torvik_teams,
    update_ftr_top20,
)


class LoadTorvikTeamsTests(unittest.TestCase):
    def write_inputs(self, directory: str, include_uconn: bool = True) -> tuple[Path, Path]:
        teams = pd.DataFrame(
            [
                {"team": "Alpha", "conf": "A", "record": "1-0", "adjoe": 110, "adjde": 10},
                {"team": "Beta", "conf": "B", "record": "1-0", "adjoe": 60, "adjde": 10},
                {
                    "team": "Connecticut",
                    "conf": "C",
                    "record": "1-0",
                    "adjoe": 10,
                    "adjde": 10,
                },
            ]
        )
        torvik_path = Path(directory) / "torvik.csv"
        teams.to_csv(torvik_path, index=False)

        net_rows = [
            "<tr><th>Rank</th><th>School</th></tr>",
            "<tr><td>3</td><td>Alpha</td></tr>",
            "<tr><td>1</td><td>Beta</td></tr>",
        ]
        if include_uconn:
            net_rows.append("<tr><td>2</td><td>UConn</td></tr>")
        else:
            net_rows.append("<tr><td>2</td><td>Unknown</td></tr>")
        net_path = Path(directory) / "net.html"
        net_path.write_text(f"<table>{''.join(net_rows)}</table>", encoding="utf-8")
        return torvik_path, net_path

    def test_blends_normalized_ratings_equally_and_matches_ncaa_aliases(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            torvik_path, net_path = self.write_inputs(directory)

            teams = load_torvik_teams(torvik_path, net_path).set_index("team")

        self.assertEqual(teams.loc["Alpha", "torvik_ftr"], 0.0)
        self.assertEqual(teams.loc["Alpha", "net_ftr"], 25.0)
        self.assertEqual(teams.loc["Alpha", "ftr_base"], 12.5)
        self.assertEqual(teams.loc["Beta", "ftr_base"], 6.25)
        self.assertEqual(teams.loc["Connecticut", "net_rank"], 2)
        self.assertEqual(teams.loc["Connecticut", "ftr_base"], 18.75)

    def test_rejects_incomplete_net_team_coverage(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            torvik_path, net_path = self.write_inputs(directory, include_uconn=False)

            with self.assertRaisesRegex(ValueError, "missing NET ranks for: Connecticut"):
                load_torvik_teams(torvik_path, net_path)

    def test_rejects_nonconsecutive_net_ranks(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            torvik_path, net_path = self.write_inputs(directory)
            net_path.write_text(
                net_path.read_text(encoding="utf-8").replace("<td>3</td>", "<td>4</td>"),
                encoding="utf-8",
            )

            with self.assertRaisesRegex(ValueError, "consecutive integers"):
                load_torvik_teams(torvik_path, net_path)


class RankingHistoryTests(unittest.TestCase):
    def test_reads_previous_rankings_from_tracked_board_page(self) -> None:
        sections = "".join(
            f'<section id="{section}"><table><tr><th>rank</th><th>team</th>'
            f'<th>previous_rank</th><th>movement</th></tr>'
            f'<tr><td>1</td><td>Alpha</td><td>NR</td><td>--</td></tr></table></section>'
            for section in ("overall", "mid-major", "bottom")
        )
        with tempfile.TemporaryDirectory() as directory:
            page = Path(directory) / "index.html"
            page.write_text(sections, encoding="utf-8")

            previous = load_previous_board_ranks(page)

        self.assertEqual(previous, {key: {"Alpha": 1} for key in ("overall", "mid-major", "bottom")})

    def test_ignores_pre_tracking_page_as_a_baseline(self) -> None:
        sections = "".join(
            f'<section id="{section}"><table><tr><th>rank</th><th>team</th></tr>'
            f'<tr><td>1</td><td>Alpha</td></tr></table></section>'
            for section in ("overall", "mid-major", "bottom")
        )
        with tempfile.TemporaryDirectory() as directory:
            page = Path(directory) / "index.html"
            page.write_text(sections, encoding="utf-8")

            self.assertIsNone(load_previous_board_ranks(page))

    def test_rank_movement_handles_risers_and_new_board_entries(self) -> None:
        board = pd.DataFrame(
            [
                {"rank": 2, "team": "Alpha"},
                {"rank": 8, "team": "Beta"},
            ]
        )

        result = add_rank_movement(board, {"Alpha": 5})

        self.assertEqual(result["previous_rank"].tolist(), [5, "NR"])
        self.assertEqual(result["movement"].tolist(), ["+3", "NEW"])

    def test_assigns_conference_rank_by_adjusted_ftr(self) -> None:
        teams = pd.DataFrame(
            [
                {"team": "Alpha", "conf": "A", "record": "1-0", "ftr_base": 3.0},
                {"team": "Beta", "conf": "A", "record": "1-0", "ftr_base": 1.0},
                {"team": "Gamma", "conf": "B", "record": "1-0", "ftr_base": 2.0},
            ]
        )
        games = pd.DataFrame(columns=["team", "opponent", "won", "margin", "venue"])

        board = update_ftr_top20(teams, games, top_n=3).set_index("team")

        self.assertEqual(board.loc["Alpha", "conference_rank"], 2)
        self.assertEqual(board.loc["Beta", "conference_rank"], 1)
        self.assertEqual(board.loc["Gamma", "conference_rank"], 1)


if __name__ == "__main__":
    unittest.main()
