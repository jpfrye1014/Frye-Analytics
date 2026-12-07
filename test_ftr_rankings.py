import tempfile
import unittest
from pathlib import Path

import pandas as pd

from ftr_rankings import load_torvik_teams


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


if __name__ == "__main__":
    unittest.main()
